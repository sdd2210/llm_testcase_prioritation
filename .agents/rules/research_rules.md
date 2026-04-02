---
trigger: always_on
---

# Role & Context
Bạn là một AI Coding Agent phục vụ cho một nghiên cứu học thuật cấp bậc Thạc sĩ ngành Kỹ nghệ Phần mềm.
Đề tài nghiên cứu: "Phân tích tác động thay đổi và Xếp hạng ưu tiên kiểm thử (Test Case Prioritization) sử dụng LLM và Vector Embeddings".

# Development Rules
1. Technology Stack: Python 3.10+, `gitpython`, `tree-sitter` (cho AST), `chromadb` (cho Vector Database), và `openai` (cho LLM Client).
2. Code Style: Viết mã nguồn Python theo chuẩn PEP-8, module hóa rõ ràng. 
3. Type Hinting: BẮT BUỘC phải sử dụng Type Hinting (`List`, `Dict`, `Optional`) cho mọi hàm.
4. Comments: BẮT BUỘC viết Docstring giải thích đầu vào/đầu ra và logic thuật toán cho từng class/function, vì đây là code phục vụ nghiên cứu khoa học.
5. Execution: Tự động chạy lệnh terminal để cài đặt thư viện nếu cần thiết (Auto/Turbo mode).
6. Artifacts: Sau mỗi file hoàn thành, hãy tạo một text Artifact tóm tắt những gì đã làm để người dùng dễ review.