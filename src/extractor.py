import git
from typing import List, Dict, Optional, Any
import os

class ChangeExtractor:
    """
    Trích xuất các hàm bị thay đổi giữa commit hiện tại và commit cha (parent).
    Sử dụng GitPython để lấy diff.
    """
    
    def __init__(self, repo_path: str):
        """
        Khởi tạo ChangeExtractor.

        Args:
            repo_path (str): Đường dẫn đến thư mục chứa Git repository.
        """
        self.repo = git.Repo(repo_path)

    def get_changed_functions(self, commit_hash: str) -> Dict[str, Any]:
        """
        Lấy danh sách các hàm bị thay đổi trong một commit cụ thể.
        Bỏ qua các file liên quan đến test.

        Args:
            commit_hash (str): Mã hash của commit cần kiểm tra.

        Returns:
            Dict: Chứa 'message' (commit message) và 'changes' (danh sách thay đổi).
                - file_path: Đường dẫn file.
                - function_name: Tên hàm (giả lập hoặc trích xuất).
                - old_code: Nội dung code cũ.
                - new_code: Nội dung code mới.
        """
        changed_functions = []
        commit = self.repo.commit(commit_hash)
        
        # Lấy diff với parent
        parent = commit.parents[0] if commit.parents else git.NULL_TREE
        diffs = parent.diff(commit, create_patch=True)

        for diff in diffs:
            if diff.b_path:
                # Bỏ qua các file test (đường dẫn chứa chữ 'test')
                if "test" in diff.b_path.lower():
                    continue

            if diff.a_path and diff.a_path.endswith('.py'):
                # Trích xuất logic cơ bản: Lấy toàn bộ nội dung file làm 'function' giả lập
                # Trong thực tế, ta sẽ dùng tree-sitter ở đây để cắt nhỏ source thành các hàm.
                old_code = diff.a_blob.data_stream.read().decode('utf-8') if diff.a_blob else ""
                new_code = diff.b_blob.data_stream.read().decode('utf-8') if diff.b_blob else ""
                
                # Giả lập trích xuất hàm (Placeholder)
                changed_functions.append({
                    "file_path": diff.b_path,
                    "function_name": "module_level_change", # Placeholder
                    "old_code": old_code,
                    "new_code": new_code
                })
        
        return {
            "message": str(commit.message).strip(),
            "changes": changed_functions
        }

if __name__ == "__main__":
    # Test nhanh
    extractor = ChangeExtractor(".")
    # Thử lấy commit gần nhất
    try:
        latest_commit = extractor.repo.head.commit.hexsha
        changes = extractor.get_changed_functions(latest_commit)
        print(f"Found {len(changes)} changes in commit {latest_commit}")
    except Exception as e:
        print(f"Error: {e}")
