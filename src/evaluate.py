import argparse
import json
import os
import random
from typing import List
from git import Repo

from runner import TrueTestRunner
from vector_store import TestVectorDB

def calculate_apfd(ranked_test_ids: List[str], failed_test_ids: List[str]) -> float:
    n = len(ranked_test_ids)
    m = len(failed_test_ids)

    if n == 0 or m == 0:
        return 0.0

    rank_sum = 0
    for fault_id in failed_test_ids:
        try:
            rank = ranked_test_ids.index(fault_id) + 1
            rank_sum += rank
        except ValueError:
            pass

    apfd = 1 - (rank_sum / (n * m)) + (1 / (2 * n))
    return apfd

def run_benchmark(data_file: str, repo_path: str):
    """
    STAGE 4: Đánh giá hiệu quả (Benchmark Thực Tế).
    """
    if not os.path.exists(data_file):
        print(f"Lỗi: Không tìm thấy file dữ liệu '{data_file}'")
        return
        
    if not os.path.exists(repo_path):
        print(f"Lỗi: Không tìm thấy thư mục repository mục tiêu '{repo_path}'")
        return

    with open(data_file, 'r', encoding='utf-8') as f:
        ranked_commits = json.load(f)

    if isinstance(ranked_commits, dict):
        ranked_commits = [ranked_commits]

    print(f"--- [STAGE 4] Chạy Thực Nghiệm Benchmark Đánh giá (APFD) ---")
    print(f"Dữ liệu nguồn: {data_file}")
    print(f"Dự án mục tiêu: {repo_path}")

    random.seed(42)  
    runner = TrueTestRunner(repo_path=repo_path)
    
    # Kết nối ChromaDB để đếm TỔNG THỂ bộ Test Case của toàn dự án (n)
    try:
        db = TestVectorDB(persist_directory="./data/chroma_db")
        all_suite_ids = db.collection.get()['ids']
        n_total = len(all_suite_ids)
        print(f"Tổng dung lượng Test Suite nội bộ: {n_total} test cases")
    except Exception as e:
        print(f"Lỗi khi đọc Vector DB: {e}")
        return
        
    if n_total == 0:
        print("Vector DB trống! Hãy chạy STAGE 0 trước.")
        return

    try:
        repo = Repo(repo_path)
        # Lưu lại HEAD ban đầu để khôi phục (xử lý detached HEAD)
        try:
            original_head = repo.active_branch.name
        except TypeError:
            original_head = repo.head.commit.hexsha

        initial_is_dirty = repo.is_dirty(untracked_files=True)
        if initial_is_dirty:
            print("   [Git] Repository đang có code chưa commit. Tiến hành Git Stash để bảo vệ code...")
            repo.git.add(A=True)
            repo.git.stash('save', "APFD Benchmark Auto Stash")
            
    except Exception as e:
        print(f"Lỗi Git: {e}")
        return

    total_llm_apfd = 0
    total_random_apfd = 0
    valid_commits = 0

    for c_idx, commit_data in enumerate(ranked_commits):
        commit_hash = commit_data.get("commit_hash", "Unknown")
        ranked_tests = commit_data.get("ranked_tests", [])
        
        if not ranked_tests:
            continue
            
        print(f"\n[{c_idx+1}/{len(ranked_commits)}] Đánh giá Commit {commit_hash[:7]}...")
        
        # 1. Quay ngược thời gian về commit này (Sử dụng force checkout để đè lên các thay đổi rác do test sinh ra)
        try:
            print(f"   - [Git] Checkout (force) về commit {commit_hash[:7]}")
            # Reset hard trước để xóa sạch các thay đổi
            repo.git.reset('--hard')
            repo.git.checkout(commit_hash, force=True)
        except Exception as e:
            print(f"   [!] Lỗi checkout commit: {e}. Bỏ qua commit này.")
            continue
        
        # 2. Trích xuất danh sách ID theo đúng thứ tự Ranking của Model (Top K)
        llm_ranked_ids = [t['id'] for t in ranked_tests]

        # Kiến tạo Full LLM Suite: Đẩy các test ưu tiên lên đầu, các test còn lại nằm ngẫu nhiên ở sau
        remaining_tests = [tid for tid in all_suite_ids if tid not in llm_ranked_ids]
        random.shuffle(remaining_tests)
        full_llm_suite = llm_ranked_ids + remaining_tests

        # Kiến tạo Full Random Suite: So sánh với một hệ thống không có trí tuệ nhân tạo (Chạy ngẫu nhiên toàn bộ)
        full_random_suite = list(all_suite_ids)
        random.shuffle(full_random_suite)

        # 3. Để tiết kiệm thời gian, trong PoC học thuật ta chỉ chạy Pytest trên tệp LLM đã xếp hạng
        # Các lỗi tìm thấy sẽ đại diện cho "Ground Truth Faults" của commit này.
        # Lưu ý: pytest chạy khá tốn thời gian.
        print("   - Đang chạy Pytest thực tế cho các Test Case dự đoán...")
        test_results = runner.run_tests(llm_ranked_ids)
        
        failed_tests = []
        error_tests = []
        for t_id, status in test_results.items():
            if status == "FAILED":
                failed_tests.append(t_id)
            elif status == "ERROR":
                error_tests.append(t_id)

        print(f"   - Tổng số Tests xử lý: {len(test_results)}")
        print(f"   - Số Tests FAILED (Phát hiện Lỗi): {len(failed_tests)}")
        if error_tests:
            print(f"   - Số Tests bị Trục trặc (Syntax, Dependency..): {len(error_tests)}")

        if not failed_tests:
            print("   - (Danh sách Top N ưu tiên không bắt được lỗi nào. Bỏ qua APFD hoặc coi như Tỉ lệ dò tìm quá yếu)")
            continue

        # 5. Tính toán điểm chuẩn dựa trên TOÀN BỘ TEST SUITE của dự án
        llm_apfd = calculate_apfd(full_llm_suite, failed_tests)
        random_apfd = calculate_apfd(full_random_suite, failed_tests)
        
        print(f"   ► Điểm ngẫu nhiên (Random APFD):  {random_apfd*100:.2f}%")
        print(f"   ► Điểm mô hình (LLM APFD):        {llm_apfd*100:.2f}%")
        
        improvement = llm_apfd - random_apfd
        if improvement > 0:
            print(f"   => Mô hình phát hiện lỗi nhanh hơn {improvement*100:.2f}% so với chạy chay!")
        else:
            print(f"   => Mô hình làm việc chưa hiệu quả (kém cạnh {abs(improvement)*100:.2f}%)")

        total_llm_apfd += llm_apfd
        total_random_apfd += random_apfd
        valid_commits += 1

    # Khôi phục trạng thái code trở về lúc chưa chạy script
    print(f"\n[Git] Trả lại trạng thái repository về móc: '{original_head}'")
    try:
        repo.git.reset('--hard') 
        repo.git.checkout(original_head, force=True)
        if initial_is_dirty:
            print(f"   [Git] Đang nhả code chưa commit ra lại (Git Stash Pop)...")
            repo.git.stash("pop")
    except Exception as e:
        print(f"   [CẢNH BÁO] Phục hồi nhánh thất bại: {e}")

    if valid_commits > 0:
        avg_llm = total_llm_apfd / valid_commits
        avg_random = total_random_apfd / valid_commits
        print("\n==================================================")
        print("TỔNG KẾT BENCHMARK THỰC TẾ (EMPIRICAL STUDY)")
        print("==================================================")
        print(f"Xử lý thành công {valid_commits} commits chứa lỗi (Fault-revealing).")
        print(f"Trung bình Điểm Ngẫu nhiên:   {avg_random*100:.2f}%")
        print(f"Trung bình Điểm Mô hình LLM:  {avg_llm*100:.2f}%")
        print(f"Mức độ cải thiện (Effect):    +{(avg_llm - avg_random)*100:.2f}%")
    else:
         print("\nKhông có commit nào trong tập dữ liệu phát hiện ra lỗi thực tế.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="STAGE 4: Tính toán Benchmark & APFD Score bằng cách chạy Pytest thực tế")
    parser.add_argument("data_file", help="Đường dẫn tới file JSON từ STAGE 3 (prioritize.py)")
    parser.add_argument("--repo", required=True, type=str, help="Đường dẫn đến Git repository mục tiêu để chạy test")
    
    args = parser.parse_args()
    
    run_benchmark(args.data_file, repo_path=args.repo)
