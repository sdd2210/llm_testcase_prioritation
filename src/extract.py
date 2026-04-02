import os
import argparse
import json
from git import Repo
from extractor import ChangeExtractor

def extract_single_commit(extractor: ChangeExtractor, commit_hash: str) -> dict:
    """Trích xuất dữ liệu từ một commit duy nhất."""
    try:
        extraction_result = extractor.get_changed_functions(commit_hash)
        
        # extraction_result is now a Dict with 'message' and 'changes'
        commit_message = extraction_result.get("message", "No commit message")
        changes = extraction_result.get("changes", [])
        
        if not changes:
            return None
            
        commit_data = {
            "commit_hash": commit_hash,
            "commit_message": commit_message,
            "items": []
        }
        for change in changes:
            commit_data["items"].append({
                "file_path": change['file_path'],
                "old_code": change['old_code'],
                "new_code": change['new_code']
            })
        return commit_data
    except Exception as e:
        print(f"Lỗi khi trích xuất commit {commit_hash[:7]}: {e}")
        return None

def run_extraction(repo_path: str, extract_all: bool, limit: int, specific_commit: str = None):
    """
    STAGE 1: Trích xuất Dữ liệu Lịch sử (No LLM).
    """
    print(f"--- [STAGE 1] Bắt đầu Trích xuất Dữ liệu (Repo: {repo_path}) ---")
    
    extractor = ChangeExtractor(repo_path)
    extracted_data = []

    if extract_all:
        print(f"Chế độ: Quét dữ liệu lịch sử (Limit: {limit} commits)")
        try:
            repo = Repo(repo_path)
            # Lặp qua lịch sử commit
            commits = list(repo.iter_commits('HEAD', max_count=limit))
            for i, commit in enumerate(commits):
                print(f"[{i+1}/{len(commits)}] Đang phân tích commit {commit.hexsha[:7]}...")
                data = extract_single_commit(extractor, commit.hexsha)
                if data:
                    extracted_data.append(data)
        except Exception as e:
            print(f"Lỗi đọc lịch sử repo: {e}")
            return
    else:
        # Chế độ 1 commit
        commit_hash = specific_commit
        if not commit_hash:
            try:
                repo = Repo(repo_path)
                commit_hash = repo.head.commit.hexsha
            except Exception:
                commit_hash = "HEAD"
        print(f"Chế độ: Phân tích 1 commit ({commit_hash[:7]})")
        data = extract_single_commit(extractor, commit_hash)
        if data:
            extracted_data.append(data)

    if not extracted_data:
        print("Không tìm thấy thay đổi nào để trích xuất.")
        return

    # Lưu kết quả
    os.makedirs("./data", exist_ok=True)
    
    if extract_all:
        out_file = f"./data/history_changes_{len(extracted_data)}_commits.json"
    else:
        out_file = f"./data/changes_{extracted_data[0]['commit_hash'][:7]}.json"
    
    with open(out_file, 'w', encoding='utf-8') as f:
        json.dump(extracted_data, f, indent=4, ensure_ascii=False)
        
    print(f"--- Đã lưu kết quả thành công tại: {out_file} ---")
    print(f"Tổng số commit thu thập được: {len(extracted_data)}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="STAGE 1: Trích xuất thay đổi từ Git")
    parser.add_argument("commit", nargs='?', default=None, help="Commit hash để phân tích (Ghi đè nếu dùng --all)")
    parser.add_argument("--repo", type=str, default=".", help="Đường dẫn đến Git repository")
    parser.add_argument("--all", action="store_true", help="Quét toàn bộ lịch sử commit trong quá khứ")
    parser.add_argument("--limit", type=int, default=50, help="Giới hạn số lượng commit khi dùng cờ --all (Mặc định: 50)")

    args = parser.parse_args()

    run_extraction(args.repo, extract_all=args.all, limit=args.limit, specific_commit=args.commit)
