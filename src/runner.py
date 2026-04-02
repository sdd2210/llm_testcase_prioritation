import subprocess
import os
import sys
from typing import List, Dict

class TrueTestRunner:
    """
    Test Runner thực tế: Gọi trực tiếp framework `pytest` thông qua subprocess 
    trên thư mục dự án mục tiêu.
    """

    def __init__(self, repo_path: str):
        """
        Args:
            repo_path (str): Đường dẫn đến thư mục chứa mã nguồn thật.
        """
        self.repo_path = os.path.abspath(repo_path)

    def run_tests(self, test_ids: List[str]) -> Dict[str, str]:
        """
        Nhận vào danh sách Test IDs (file_path::function_name),
        chạy thực tế và trả về dictionary ghi nhận trạng thái.

        Returns:
            dict: { "test_id": "FAILED" / "PASSED" / "ERROR" }
        """
        results = {}
        for test_id in test_ids:
            # Fix pathing: Đôi khi STAGE 0 quét ra đường dẫn chứa cả folder cha (VD: repo/tests/...)
            # Ta cần format nó về đường dẫn tương đối gốc của repo để pytest nhận diện.
            clean_test_id = test_id
            repo_basename = os.path.basename(self.repo_path)
            # Nếu đường dẫn bắt đầu bằng tên thư mục repo, cắt bỏ nó đi
            if clean_test_id.replace("\\", "/").startswith(repo_basename + "/"):
                clean_test_id = clean_test_id[len(repo_basename)+1:]

            # Dùng sys.executable -m pytest để tránh lỗi [WinError 2] The system cannot find the file specified
            cmd = [sys.executable, "-m", "pytest", clean_test_id, "-q", "--disable-warnings"]
            
            try:
                # Chạy process không in ra stdout để tránh nhiễu log terminal
                process = subprocess.run(
                    cmd, 
                    cwd=self.repo_path, 
                    stdout=subprocess.DEVNULL, 
                    stderr=subprocess.DEVNULL
                )
                
                # Ý nghĩa returncode của pytest:
                # 0: All tests were collected and passed successfully
                # 1: Tests were collected and run but some of the tests failed
                # 2: Test execution was interrupted by the user
                # 3: Internal error happened while executing tests
                # 4: pytest command line usage error
                # 5: No tests were collected
                if process.returncode == 0:
                    results[test_id] = "PASSED"
                elif process.returncode == 1:
                    results[test_id] = "FAILED"
                else:
                    results[test_id] = "ERROR" # Các lỗi setup / không tìm thấy test

            except Exception as e:
                print(f"  [Lỗi hệ thống] Không thể thực thi pytest cho {test_id}: {e}")
                results[test_id] = "ERROR"

        return results

if __name__ == "__main__":
    # Test thử trực tiếp
    # Cần một repo path hợp lệ có cài sẵn pytest
    print("Mô phỏng TrueTestRunner (Cần chạy thông qua evaluate.py)")
