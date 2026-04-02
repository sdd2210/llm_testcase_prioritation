# Change-Aware Test Case Prioritization (PoC)

Dự án này là một Proof of Concept (PoC) phục vụ cho nghiên cứu "Phân tích tác động thay đổi và Xếp hạng ưu tiên kiểm thử sử dụng LLM và Vector Embeddings". Hệ thống được thiết kế theo cấu trúc **4-Stage Pipeline**, cho phép thử nghiệm tách biệt khâu tiền xử lý, gọi LLM, xếp hạng offline và cuối cùng là hệ thống tính điểm Benchmark APFD giúp đánh giá hiệu quả thuật toán.

---

## 🛠️ Bước 1: Chuẩn bị Môi trường Máy tính

1. **Cài đặt thư viện:**
   Mở terminal / powershell tại thư mục gốc dự án (`d:\LuanVan`) và chạy:
   ```bash
   pip install -r requirements.txt
   ```

2. **Cấu hình API Keys:**
   - Copy file `.env.example` thành `.env`.
   - Mở file `.env` và điền các API Key của bạn tuỳ thuộc vào các model bạn định dùng để thử nghiệm:
     - `OPENAI_API_KEY`: Cho các mô hình GPT (vd: gpt-4o).
     - `GOOGLE_API_KEY`: Cho các mô hình Gemini.
     - `ANTHROPIC_API_KEY`: Cho các mô hình Claude.

---

## 📁 Bước 2: Chuẩn bị Git Repository để Kiểm thử

Hệ thống cần phân tích **sự thay đổi mã nguồn** (code diff) từ một Git Repository. Bạn sẽ gặp lỗi `git.exc.InvalidGitRepositoryError` nếu thư mục truyền vào không phải là Git Repo.

Bạn có 2 lựa chọn để chuẩn bị dữ liệu đầu vào:

### Lựa chọn A: Phân tích chính dự án hiện tại (Thử nghiệm nhanh)
Nếu bạn muốn dùng chính dự án `d:\LuanVan` này làm hệ thống mẫu:
1. Khởi tạo Git nếu chưa có:
   ```bash
   git init
   git add .
   git commit -m "Initial commit"
   ```
2. Thực hiện sửa đổi một vài đoạn code bất kì (Ví dụ: tạo thêm một hàm ảo trong file `src/prioritizer.py`).
3. Commit sự thay đổi đó:
   ```bash
   git add .
   git commit -m "Them tinh nang moi"
   ```

### Lựa chọn B: Phân tích một dự án khác (Nghiên cứu thực tế)
Bạn chỉ cần clone một dự án Github bất kỳ về máy (Ví dụ một dự án Open Source bằng Python mang tên `D:\TargetProject`). Khi chạy các lệnh ở Bước 3, bạn chỉ cần gắn cờ định vị `--repo "D:\TargetProject"`.

---

## 🚀 Bước 3: Vận hành Quy trình 4-Bước Pipeline

### Phase 0: Test Case Indexing (Xây dựng CSDL Tương Đồng)
Dự án cần một tệp dữ liệu test có sẵn để so khớp với Proxy Test. Tính năng này sẽ dùng `ast` bóc tách từng hàm test thực tế nạp vào Vector DB. Nếu bước này chưa làm, Phase 3 sẽ báo lỗi DB trống.
```bash
python src/index_tests.py --repo "D:\TargetProject"
```
➡️ **Kết quả:** Quét toàn bộ `test_*.py`, tìm thấy các hàm test và lưu chúng dưới dạng Vector trong ChromaDB.

### 📁 Cấu trúc thư mục

- `src/index_tests.py`: Cào dữ liệu test thật của dự án nạp vào VectorDB (ChromaDB).
- `src/extract.py`: Trích xuất mã nguồn thô từ Git (Không gọi LLM).
Thu thập sự khác biệt code (Diff) bằng `GitPython`. Hệ thống hỗ trợ thu thập 1 commit hoặc cào toàn bộ lịch sử.
```bash
# Phân tích 1 commit xác định trên repo mục tiêu
python src/extract.py [ma_commit_hash] --repo "D:\TargetProject"

# Trích xuất toàn bộ lịch sử (Bulk History) để lấy dataset (Tối đa 50 commit gần nhất)
python src/extract.py --all --limit 50 --repo "D:\TargetProject"
```
➡️ **Kết quả:** Sinh ra file `data/history_changes_50_commits.json` (hoặc `changes_<hash>.json`) chứa danh sách code cũ/mới của tất cả các commit.

### Phase 2: Sinh Proxy Test (Tốn phí API LLM)
Nạp file JSON từ Phase 1 vào để gọi Langchain sinh ra Test Case (Proxy). Đây là bước cho phép bạn thay phiên đổi mô hình AI để đánh giá.
```bash
# Ví dụ 1: Sinh bộ test bằng OpenAI (Mặc định)
python src/generate.py data/changes_xxxxx.json --provider openai --model gpt-4o

# Ví dụ 2: Sinh bộ test bằng Gemini
python src/generate.py data/changes_xxxxx.json --provider gemini --model gemini-1.5-pro
```
➡️ **Kết quả:** Sinh ra file `data/proxies_<hash>_<provider>.json`. File này là dữ liệu độc lập, tiết kiệm tiền gọi LLM mỗi khi bạn tinh chỉnh công thức xếp hạng.

### Phase 3: Xếp hạng Test Case (Miễn phí, Offline Ranking)
Khởi động ChromaDB nạp JSON từ Phase 2, so khớp bằng **Cosine Similarity** và áp dụng thuật toán TCP.
```bash
python src/prioritize.py data/proxies_xxxxx_openai.json
```
➡️ **Kết quả:** In ra Terminal mảng xếp hạng Top N. Đồng thời lưu kết quả vào `data/ranked_xxxxx_openai.json` để chuẩn bị chấm điểm.

### Phase 4: Đánh giá Benchmark APFD (Báo cáo Luận văn)
Khởi động Trình giả lập `TestRunner` (Mô phỏng lại quá trình `pytest` tìm ra lỗi phần mềm). Sau đó chạy phép toán **Average Percentage of Faults Detected (APFD)** để so khớp Danh sách Ưu tiên của LLM so với Việc chạy ngẫu nhiên.
```bash
python src/evaluate.py data/ranked_xxxxx_openai.json
```
➡️ **Kết quả:** Trả ra màn hình chỉ số **APFD Score** (%), từ đó làm minh chứng luận văn cho việc "Mô hình này giúp tìm ra lỗi phần mềm nhanh hơn phương pháp cũ bao nhiêu phần trăm".
