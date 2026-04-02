import random
import csv
from typing import List, Dict
from git import Repo
import argparse
import json
import os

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

def run_benchmark(data_file: str, repo_path: str, limit_tests: int = None, venv_path: str = None, install: bool = False, target_commit: str = None):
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
    runner = TrueTestRunner(repo_path=repo_path, python_path=venv_path)
    
    if install:
        runner.install_dependencies()
    
    summary_data = []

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

    if target_commit:
        ranked_commits = [c for c in ranked_commits if c.get("commit_hash", "").startswith(target_commit)]
        if not ranked_commits:
            print(f"   [!] Không tìm thấy commit {target_commit} trong file dữ liệu.")
            return
        print(f"   [!] Đang chạy chế độ lọc: Chỉ xử lý commit {target_commit}")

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

        # 3. Chạy TỪNG Test Case để tìm danh sách lỗi thực tế (Ground Truth)
        # Cách này đảm bảo tính độc lập hoàn toàn của từng phép thử (m-Faults).
        print(f"   - Đang quét Ground Truth trên {len(all_suite_ids)} test cases (Chạy từng cái)...")
        
        failed_tests = []
        total_to_check = len(all_suite_ids)
        
        # Nếu có tham số limit_tests (tuỳ chọn để chạy nhanh nháp)
        tests_to_run = all_suite_ids
        if limit_tests and limit_tests < total_to_check:
            tests_to_run = all_suite_ids[:limit_tests]
            print(f"     [!] Chỉ quét nháp {limit_tests} cái đầu tiên.")

        for idx, tid in enumerate(tests_to_run):
            # Hiển thị progress trên cùng một dòng để tránh trôi log
            print(f"\r     Progress: [{'#' * (20 * (idx+1) // len(tests_to_run))}{'.' * (20 - (20 * (idx+1) // len(tests_to_run)))}] {idx+1}/{len(tests_to_run)}", end="", flush=True)
            
            res = runner.run_tests([tid])
            if res.get(tid) == "FAILED":
                failed_tests.append(tid)
        
        print(f"\n   - Tổng lỗi (Ground Truth Faults) tìm thấy: {len(failed_tests)}")

        if not failed_tests:
            print("   - (Commit này không chứa lỗi nào trong toàn bộ suite. Bỏ qua APFD)")
            continue

        # 4. Tính toán điểm chuẩn dựa trên danh sách lỗi thực tế
        llm_apfd = calculate_apfd(full_llm_suite, failed_tests)
        random_apfd = calculate_apfd(full_random_suite, failed_tests)
        
        # Xác định vị trí các Faults (thứ hạng)
        fault_ranks = []
        for f_id in failed_tests:
            rank = full_llm_suite.index(f_id) + 1
            fault_ranks.append(rank)
        fault_ranks.sort()

        print(f"   ► Vị trí các lỗi tìm thấy (Ranks): {fault_ranks}")
        print(f"   ► Tổng lỗi tìm thấy: {len(failed_tests)}")
        print(f"   ► Điểm ngẫu nhiên (Random APFD):  {random_apfd*100:.2f}%")
        print(f"   ► Điểm mô hình (LLM APFD):        {llm_apfd*100:.2f}%")
        
        improvement = llm_apfd - random_apfd
        if improvement > 0:
            print(f"   => Mô hình phát hiện lỗi nhanh hơn {improvement*100:.2f}% so với chạy chay!")
        else:
            print(f"   => Mô hình làm việc chưa hiệu quả (kém cạnh {abs(improvement)*100:.2f}%)")

        # Lưu vào danh sách để xuất CSV
        summary_data.append({
            "commit": commit_hash[:7],
            "num_tests": len(all_suite_ids),
            "num_faults": len(failed_tests),
            "fault_ranks": str(fault_ranks),
            "llm_apfd": round(llm_apfd, 4),
            "random_apfd": round(random_apfd, 4),
            "improvement": round(improvement, 4)
        })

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

    # Xuất báo cáo CSV
    if summary_data:
        csv_file = data_file.replace("ranked_", "report_").replace(".json", ".csv")
        if "data\\" not in csv_file and "data/" not in csv_file:
            csv_file = f"./data/" + os.path.basename(csv_file)
            
        keys = summary_data[0].keys()
        with open(csv_file, 'w', newline='', encoding='utf-8') as f:
            dict_writer = csv.DictWriter(f, fieldnames=keys)
            dict_writer.writeheader()
            dict_writer.writerows(summary_data)
        print(f"\n✅ Đã xuất báo cáo chi tiết từng Priority tại: {csv_file}")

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
    parser.add_argument("--limit-tests", type=int, help="Giới hạn số lượng test case chạy để kiểm tra nhanh (Option)")
    parser.add_argument("--venv", type=str, help="Đường dẫn tới python.exe của môi trường ảo (ví dụ: .venv/Scripts/python.exe)")
    parser.add_argument("--install", action="store_true", help="Tự động cài đặt dependencies của repo (pip install)")
    parser.add_argument("--commit", type=str, help="Chỉ chạy Benchmark cho 1 commit cụ thể (truyền mã hash)")
    
    args = parser.parse_args()
    
    run_benchmark(args.data_file, repo_path=args.repo, limit_tests=args.limit_tests, venv_path=args.venv, install=args.install, target_commit=args.commit)
