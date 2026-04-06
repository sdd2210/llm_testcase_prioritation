---
description: 
---

# Context & Objective
Dự án "Change-Aware Test Case Prioritization" cần bổ sung thêm module "Mutation Testing" (Kiểm thử đột biến) để tạo ra các trường hợp test fail nhân tạo. Vì các test có sẵn trong repo luôn pass, ta cần tạo ra mutants (lỗi giả) trên Focal Method để đánh giá xem test nào "kill" (phát hiện) được nhiều mutants nhất.

Hãy thực hiện tuần tự các bước sau và tạo Artifact báo cáo sau mỗi bước:

## 1. Cập nhật Môi trường
- Thêm thư viện `mutmut` (thư viện mutation testing tiêu chuẩn của Python) vào `requirements.txt`.
- Chạy lệnh cài đặt.

## 2. Tạo Module mới: `src/mutator.py`
Hãy tạo một file mới hoàn toàn đảm nhiệm logic Mutation:
- Khởi tạo class `MutationEvaluator`.
- Viết hàm `generate_mutants_for_function(file_path, function_name)`: Sử dụng subprocess gọi lệnh `mutmut` để tạo ra các bản sao đột biến (mutants) DUY NHẤT cho hàm (Focal Method) đang được xét.
- Viết hàm `evaluate_test_kill_score(test_code, focal_method_mutants)`: Chạy bài test cụ thể qua tập mutants vừa tạo. Tính toán và trả về "Kill Score" (tỷ lệ phần trăm mutants bị bài test làm fail). Bắt buộc phải có xử lý timeout vì mutant có thể gây ra infinite loop.

## 3. Nâng cấp `src/prioritizer.py` (Tích hợp Điểm Đột Biến)
Cập nhật class `TestPrioritizer`:
- Import `MutationEvaluator`.
- Thay đổi logic của hàm `rank_tests`: 
  1. Thay vì chạy Mutation cho toàn bộ test cũ, CHỈ lấy Top 10 hoặc Top 20 candidate tests (được lọc từ Vector DB) để chạy hàm `evaluate_test_kill_score`.
  2. Lấy "Kill Score" làm một trọng số cực kỳ quan trọng (ví dụ: chiếm 50% tổng điểm) để tính `final_score`.
  3. Nếu $Test_{LLM}$ (Proxy Test) kill được một mutant mà không có test cũ nào kill được, hãy ưu tiên cảnh báo điều này (Đây là coverage hole do LLM phát hiện ra).

## 4. Nâng cấp `src/main.py`
- Kết nối `MutationEvaluator` vào Pipeline. Luồng sẽ là: Diff -> Extract Focal Method -> Generate Mutants (chạy background) -> Vector DB lọc Top 20 -> Chạy Test qua Mutants -> Reranking ra Top 5 cuối cùng.

## Yêu cầu kỹ thuật
- Tối ưu hiệu năng: Việc chạy mutation mất nhiều thời gian, hãy in ra console log (ví dụ: `print("Đang đánh giá Mutation Score cho test 1/20...")`) để người dùng không tưởng hệ thống bị treo.
- Xử lý cô lập (Isolation): Các bài test chạy qua mutant nên được thực thi trong môi trường an toàn (sandbox) hoặc subprocess tách biệt để không làm hỏng state của dự án thật.

Hãy bắt đầu phân tích và tiến hành code.