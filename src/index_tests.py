import os
import ast
import argparse
from typing import List, Dict
from vector_store import TestVectorDB

def extract_test_functions(file_path: str, repo_path: str) -> List[Dict[str, str]]:
    """
    Sử dụng AST (Abstract Syntax Tree) để quét file Python và lấy ra 
    toàn bộ các hàm bắt đầu bằng chữ `test_` (Quy ước của Pytest/Unittest).
    """
    with open(file_path, 'r', encoding='utf-8') as f:
        source_code = f.read()

    try:
        tree = ast.parse(source_code)
    except SyntaxError:
        print(f"Bỏ qua (Syntax Error): {file_path}")
        return []

    # Chuyển đổi sang đường dẫn tương đối (Ví dụ: tests/test_auth.py)
    rel_file_path = os.path.relpath(file_path, repo_path).replace("\\", "/")
    
    tests = []
    
    class TestVisitor(ast.NodeVisitor):
        def visit_FunctionDef(self, node):
            if node.name.startswith("test_"):
                # Lấy nội dung code của hàm dựa trên số dòng
                lines = source_code.splitlines()
                # ast node lineno là 1-indexed
                func_code = "\n".join(lines[node.lineno - 1 : node.end_lineno])
                
                # Tạo ID duy nhất tương đối (Ví dụ: tests/test_auth.py::test_login)
                test_id = f"{rel_file_path}::{node.name}"
                
                tests.append({
                    "id": test_id,
                    "code": func_code,
                    "file_path": rel_file_path
                })
            self.generic_visit(node)

    visitor = TestVisitor()
    visitor.visit(tree)
    
    return tests

def run_indexing(repo_path: str, clear_db: bool = False):
    """
    STAGE 0: Quét toàn bộ repository để bóc tách và nạp Test Case vào Vector DB.
    """
    print(f"--- [STAGE 0] Bắt đầu Index Test Cases ---")
    
    os.makedirs("./data", exist_ok=True)
    db = TestVectorDB(persist_directory="./data/chroma_db")
    
    if clear_db:
        print("Đang dọn dẹp sạch sẽ Vector DB cũ...")
        db.clear_db()

    print(f"Đang quét thư mục: {repo_path}")

    all_tests = []
    
    # Duyệt file đệ quy (chỉ tìm file test_*.py hoặc *_test.py theo chuẩn Pytest)
    for root, dirs, files in os.walk(repo_path):
        # Bỏ qua các thư mục ảo
        if '.git' in root or '.venv' in root or '__pycache__' in root or 'node_modules' in root:
            continue
            
        for file in files:
            if file.endswith(".py") and (file.startswith("test_") or file.endswith("_test.py")):
                file_path = os.path.join(root, file)
                # Parse AST (truyền repo_path để tạo ID tương đối)
                file_tests = extract_test_functions(file_path, repo_path)
                if file_tests:
                    all_tests.extend(file_tests)

    if not all_tests:
        print("Không tìm thấy hàm test nào trong Repository này!")
        return

    # Lọc bỏ trùng lặp (Deduplicate) do AST có thể đi ngang qua các hàm cùng tên bị override
    unique_tests_map = {}
    for t in all_tests:
        unique_tests_map[t['id']] = t
    
    unique_tests = list(unique_tests_map.values())

    print(f"Đã tìm thấy tổng cộng {len(unique_tests)} Test Cases thực tế (sau khi lọc trùng lặp).")
    print("Đang nạp dữ liệu vào ChromaDB Vector Store...")

    # Không cần dòng code khởi tạo db nữa do đã gộp lên đầu hàm

    # Batched insertion để tránh quá tải
    batch_size = 100
    for i in range(0, len(unique_tests), batch_size):
        batch = unique_tests[i:i + batch_size]
        db.index_existing_tests(batch)
        print(f"   - Đã nạp batch {i//batch_size + 1} ({len(batch)} tests).")

    print(f"--- HOÀN TẤT. VectorDB hiện chứa {db.collection.count()} vectors ---")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="STAGE 0: Bóc tách test case thực tế nạp vào Vector DB")
    parser.add_argument("--repo", type=str, default=".", help="Đường dẫn đến Git repository mục tiêu")
    parser.add_argument("--clear", action="store_true", help="Xoá sạch Vector DB cũ trước khi nạp dự án mới")
    
    args = parser.parse_args()
    
    run_indexing(args.repo, clear_db=args.clear)
