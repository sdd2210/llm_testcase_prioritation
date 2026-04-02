---
description: khởi t
---

Hãy khởi tạo một dự án Proof of Concept (PoC) cho hệ thống "Change-Aware Test Case Prioritization". 
Dưới đây là lộ trình triển khai (Implementation Plan) dành cho bạn. Hãy thực hiện tuần tự và báo cáo bằng Artifact sau mỗi bước:

## 1. Setup Môi trường
- Tạo file `requirements.txt` chứa các thư viện: `gitpython`, `tree-sitter`, `chromadb`, `openai`, `python-dotenv`.
- Thực thi lệnh trên terminal để cài đặt các thư viện này.

## 2. Xây dựng Cấu trúc Thư mục
Hãy tạo cấu trúc dự án như sau:
data/
src/
  ├── __init__.py
  ├── extractor.py
  ├── llm_client.py
  ├── vector_store.py
  ├── prioritizer.py
  └── main.py
README.md
.env.example

## 3. Lập trình các Module cốt lõi
Hãy mở editor và sinh mã nguồn cho từng file trong thư mục `src/` theo thiết kế sau:

- **extractor.py**: Khởi tạo class `ChangeExtractor` dùng `gitpython` để đọc diff giữa 2 commit. Cung cấp hàm `get_changed_functions(commit_hash)` trả về danh sách các thay đổi (chứa file_path, function_name, old_code, new_code). Hiện tại có thể dùng regex hoặc text diff cơ bản để giả lập việc lấy code function.
- **llm_client.py**: Khởi tạo class `LLMTestGenerator`. Viết hàm `generate_proxy_test(old_code, new_code)` nhận đầu vào là code thay đổi, và gọi OpenAI API (dùng mô hình gpt-4o) để sinh ra một hàm unit test duy nhất đánh vào luồng logic mới.
- **vector_store.py**: Khởi tạo class `TestVectorDB` sử dụng `chromadb`. Viết hàm `index_existing_tests()` để lưu code test vào DB, và hàm `search_similar_tests(proxy_test, top_k)` dùng Cosine Similarity để lấy ra top các test cũ giống với test do LLM sinh ra nhất.
- **prioritizer.py**: Khởi tạo class `TestPrioritizer`. Viết hàm `rank_tests(proxy_test, candidate_tests)` để tính điểm tổng hợp (dựa trên khoảng cách vector) và trả về danh sách test đã được xếp hạng ưu tiên (từ cao xuống thấp).
- **main.py**: Viết pipeline kết nối 4 module trên lại với nhau. Pipeline nhận đầu vào là đường dẫn repo Git và một mã commit, sau đó in ra terminal danh sách Top 5 Test Case cần chạy ưu tiên.

## 4. Tài liệu hóa
- Tạo file `.env.example` với biến OPENAI_API_KEY.
- Viết file `README.md` mô tả kiến trúc 2 giai đoạn của hệ thống (Dense Retrieval + Reranking) và cách chạy file `main.py`.

Hãy bắt đầu với Bước 1 và 2 trước, sau đó tự động chuyển sang lập trình các module. Nếu gặp lỗi thư viện trong quá trình cài đặt, hãy tự động phân tích log trên terminal và sửa lỗi.