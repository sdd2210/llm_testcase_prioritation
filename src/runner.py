import subprocess
import os
import sys
import xml.etree.ElementTree as ET
from typing import List, Dict

class TrueTestRunner:
    """
    Test Runner thực tế: Gọi trực tiếp framework `pytest` thông qua subprocess 
    trên thư mục dự án mục tiêu.
    """

    def __init__(self, repo_path: str, python_path: str = None):
        """
        Args:
            repo_path (str): Đường dẫn đến thư mục chứa mã nguồn thật.
            python_path (str): Đường dẫn tới python.exe của môi trường ảo (tùy chọn).
        """
        self.repo_path = os.path.abspath(repo_path)
        self.python_exe = python_path if python_path else sys.executable
        
        # Thiết lập PYTHONPATH để pytest tìm thấy thư viện trong repo
        self.env = os.environ.copy()
        # Thêm repo_path vào đầu PYTHONPATH
        current_pythonpath = self.env.get("PYTHONPATH", "")
        self.env["PYTHONPATH"] = f"{self.repo_path}{os.pathsep}{current_pythonpath}"
        
        print(f"   [Runner] Sử dụng Python: {self.python_exe}")

    def run_tests(self, test_ids: List[str]) -> Dict[str, str]:
        """
        [CŨ] Giữ nguyên tính tương thích ngược cho việc chạy từng phần.
        Nhận vào danh sách Test IDs (file_path::function_name),
        chạy thực tế và trả về dictionary ghi nhận trạng thái.
        """
        results = {}
        for test_id in test_ids:
            clean_test_id = self._normalize_test_id(test_id)
            cmd = [self.python_exe, "-m", "pytest", clean_test_id, "-q", "--disable-warnings"]
            
            try:
                process = subprocess.run(
                    cmd, 
                    cwd=self.repo_path, 
                    stdout=subprocess.DEVNULL, 
                    stderr=subprocess.DEVNULL,
                    env=self.env
                )
                
                if process.returncode == 0:
                    results[test_id] = "PASSED"
                elif process.returncode == 1:
                    results[test_id] = "FAILED"
                else:
                    results[test_id] = "ERROR"

            except Exception as e:
                print(f"  [Lỗi hệ thống] Không thể thực thi pytest cho {test_id}: {e}")
                results[test_id] = "ERROR"

        return results

    def run_all_tests(self) -> List[str]:
        """
        [MỚI] Chạy TOÀN BỘ bộ test một lần duy nhất để tìm ra Ground Truth (m).
        Sử dụng JUnit XML để lấy ra danh sách các test bị FAILED.
        Đã sửa lỗi WinError 206 bằng cách không truyền trực tiếp danh sách ID dài.

        Returns:
            List[str]: Danh sách các Test IDs bị FAILED (Ground Truth Faults).
        """
        report_path = os.path.join(self.repo_path, "pytest_report.xml")
        
        # Xoá report cũ nếu có
        if os.path.exists(report_path):
            os.remove(report_path)

        print(f"   - [OS] Khởi chạy pytest trên toàn bộ project...")
        
        # Thay vì truyền 300 IDs bài test (gây lỗi command too long trên Windows),
        # Ta chỉ cần gọi pytest trên toàn bộ project. 
        # Pytest sẽ tự collect 300+ bài test đó và chạy.
        cmd = [self.python_exe, "-m", "pytest", f"--junit-xml={report_path}", "-q", "--disable-warnings"]

        try:
            # Chạy toàn bộ suite trong repo_path
            subprocess.run(
                cmd, 
                cwd=self.repo_path, 
                stdout=subprocess.DEVNULL, 
                stderr=subprocess.DEVNULL,
                env=self.env
            )
            
            # Parse XML report để lấy danh sách lỗi
            return self._parse_failures(report_path)

        except Exception as e:
            print(f"  [Lỗi hệ thống] Không thể thực thi pytest suite: {e}")
            return []

    def _normalize_test_id(self, test_id: str) -> str:
        """Chuẩn hoá ID test về dạng pytest nhận diện được từ gốc repo."""
        clean_test_id = test_id
        repo_basename = os.path.basename(self.repo_path)
        if clean_test_id.replace("\\", "/").startswith(repo_basename + "/"):
            clean_test_id = clean_test_id[len(repo_basename)+1:]
        return clean_test_id

    def _parse_failures(self, report_path: str) -> List[str]:
        """Đọc file JUnit XML và liệt kê các test case bị failure/error."""
        if not os.path.exists(report_path):
            return []

        failed_ids = []
        try:
            tree = ET.parse(report_path)
            root = tree.getroot()

            for testcase in root.iter('testcase'):
                failure = testcase.find('failure')
                error = testcase.find('error')
                
                if failure is not None or error is not None:
                    # Lấy classname và name để khớp lại với test_id
                    classname = testcase.get('classname', '')
                    name = testcase.get('name', '')
                    
                    # Một số phiên bản pytest có thuộc tính 'file' trực tiếp
                    file_attr = testcase.get('file')
                    if file_attr:
                        # Đảm bảo dùng forward slash
                        file_path = file_attr.replace("\\", "/")
                    else:
                        # Fallback: Convert classname (tests.test_api -> tests/test_api.py)
                        file_path = classname.replace('.', '/') + ".py"
                    
                    test_id_key = f"{file_path}::{name}"
                    failed_ids.append(test_id_key)
        except Exception as e:
            print(f"  [Lỗi hệ thống] Không thể parse report XML: {e}")

        return failed_ids

    def install_dependencies(self):
        """Tự động cài đặt các thư viện phụ thuộc của dự án mục tiêu."""
        print(f"   [Setup] Đang kiểm tra và cài đặt dependencies cho dự án tại {self.repo_path}...")
        
        # Các lệnh phổ biến để cài đặt dependency
        commands = []
        if os.path.exists(os.path.join(self.repo_path, "requirements.txt")):
            commands.append([self.python_exe, "-m", "pip", "install", "-r", "requirements.txt"])
        
        if os.path.exists(os.path.join(self.repo_path, "setup.py")) or os.path.exists(os.path.join(self.repo_path, "pyproject.toml")):
            commands.append([self.python_exe, "-m", "pip", "install", "-e", "."])

        if not commands:
            print("   [!] Không tìm thấy file requirements.txt hoặc setup.py để cài đặt.")
            return

        for cmd in commands:
            try:
                print(f"     => Chạy lệnh: {' '.join(cmd)}")
                subprocess.run(cmd, cwd=self.repo_path, check=True)
            except Exception as e:
                print(f"   [!] Lỗi khi cài đặt: {e}")

if __name__ == "__main__":
    # Test thử trực tiếp
    # Cần một repo path hợp lệ có cài sẵn pytest
    print("Mô phỏng TrueTestRunner (Cần chạy thông qua evaluate.py)")
