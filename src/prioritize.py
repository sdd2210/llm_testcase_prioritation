import argparse
import json
import os

from vector_store import TestVectorDB
from prioritizer import TestPrioritizer

def run_ranking(data_file: str):
    """
    STAGE 3: Xếp hạng ưu tiên (Vector Search & Ranking).
    Chạy Offline hoàn toàn, trả về kết quả xếp hạng và in ra file JSON.
    """
    if not os.path.exists(data_file):
        print(f"Lỗi: Không tìm thấy file dữ liệu '{data_file}'")
        return

    with open(data_file, 'r', encoding='utf-8') as f:
        commits_data = json.load(f)

    if isinstance(commits_data, dict):
        commits_data = [commits_data]

    print(f"--- [STAGE 3] Bắt đầu Xếp hạng Thực thi ---")
    print(f"Dữ liệu nguồn: {data_file} ({len(commits_data)} commits)")

    db = TestVectorDB(persist_directory="./data/chroma_db")
    
    if db.collection.count() == 0:
        print("   [!] CẢNH BÁO: Vector DB hiện đang rỗng!")
        print("   Vui lòng chạy STAGE 0 (`python src/index_tests.py --repo <path>`) để nạp test case thực tế trước khi phân tích RANKING.")
        return

    ranker = TestPrioritizer()
    ranked_results = []

    for c_idx, commit_data in enumerate(commits_data):
        commit_hash = commit_data.get("commit_hash", "Unknown")
        provider = commit_data.get("provider", "Unknown")
        items = commit_data.get("items", [])
        
        print(f"\n[{c_idx+1}/{len(commits_data)}] Xếp hạng cho Commit {commit_hash[:7]} (Model: {provider.upper()}):")
        
        if not items:
            print("  Không có data proxy test để xếp hạng.")
            continue
            
        all_candidates = []
        for item in items:
            proxy_test = item.get("proxy_test", "")
            if proxy_test:
                results = db.search_similar_tests(proxy_test, top_k=5)
                # Đánh dấu nguồn gốc proxy test nào trigger test case nào (tùy chọn theo dõi)
                for r in results:
                    r["source_file"] = item.get("file_path")
                all_candidates.extend(results)

        prioritized_list = ranker.rank_tests(all_candidates)
        
        # Loại bỏ trùng lặp giữ nguyên thứ tự ưu tiên cao nhất
        unique_ranked_list = []
        seen_ids = set()
        for test in prioritized_list:
            if test['id'] not in seen_ids:
                unique_ranked_list.append(test)
                seen_ids.add(test['id'])

        # In top 5 ra màn hình
        top_n = min(5, len(unique_ranked_list))
        for test in unique_ranked_list[:top_n]:
            print(f"  Rank: {test['id']} | Score: {test['priority_score']:.4f} | File: {test['metadata']['file_path']}")

        ranked_results.append({
            "commit_hash": commit_hash,
            "provider": provider,
            "ranked_tests": unique_ranked_list
        })

    # Lưu kết quả
    out_file = data_file.replace("proxies_", "ranked_")
    if "data\\" not in out_file and "data/" not in out_file:
        out_file = f"./data/" + os.path.basename(out_file)
        
    with open(out_file, 'w', encoding='utf-8') as f:
        json.dump(ranked_results, f, indent=4, ensure_ascii=False)

    print(f"\n--- Đã lưu kết quả xếp hạng vào: {out_file} ---")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="STAGE 3: Chạy thuật toán xếp hạng TCP")
    parser.add_argument("data_file", help="Đường dẫn tới file JSON đã xuất ra từ STAGE 2 (generate.py)")
    
    args = parser.parse_args()
    
    run_ranking(args.data_file)
