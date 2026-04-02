import os
import argparse
import json
from dotenv import load_dotenv
from llm_client import LLMTestGenerator

# Load .env
load_dotenv()

def run_generation(data_file: str, provider: str, model_name: str = None):
    """
    STAGE 2: Khởi tạo/Sinh Test (LLM Phase).
    Đọc dữ liệu thô (mảng các commit) từ file, gọi LLM để sinh Proxy Test.
    """
    if not os.path.exists(data_file):
        print(f"Lỗi: Không tìm thấy file dữ liệu '{data_file}'")
        return

    with open(data_file, 'r', encoding='utf-8') as f:
        commits_data = json.load(f)

    # Nếu data cũ là 1 object dạng dict, ép kiểu thành mảng 1 phần tử
    if isinstance(commits_data, dict):
        commits_data = [commits_data]

    print(f"--- [STAGE 2] Bắt đầu sinh Proxy Test cho {len(commits_data)} commits ---")
    print(f"Sử dụng Provider: {provider.upper()}" + (f" (Model: {model_name})" if model_name else ""))

    try:
        llm_gen = LLMTestGenerator(provider=provider, model_name=model_name)
    except Exception as e:
        print(f"Lỗi khởi tạo LLM Client: {e}")
        return

    generated_data_list = []

    for c_idx, commit_data in enumerate(commits_data):
        commit_hash = commit_data.get("commit_hash", "Unknown")
        commit_message = commit_data.get("commit_message", "")
        items = commit_data.get("items", [])
        
        print(f"\n[{c_idx+1}/{len(commits_data)}] Xử lý commit {commit_hash[:7]}:")
        
        generated_commit = {
            "commit_hash": commit_hash,
            "commit_message": commit_message,
            "provider": provider,
            "model_name": model_name or "default",
            "items": []
        }

        for idx, item in enumerate(items):
            file_path = item.get("file_path", "")
            old_code = item.get("old_code", "")
            new_code = item.get("new_code", "")

            print(f"   - File {file_path} (Item {idx + 1}/{len(items)})...")
            proxy_test = llm_gen.generate_proxy_test(commit_message, old_code, new_code)
            
            generated_commit["items"].append({
                "file_path": file_path,
                "old_code": old_code,
                "new_code": new_code,
                "proxy_test": proxy_test
            })
            
        generated_data_list.append(generated_commit)

    # Lưu file
    out_file = data_file.replace("changes_", f"proxies_").replace(".json", f"_{provider}.json")
    if "data\\" not in out_file and "data/" not in out_file:
        out_file = f"./data/" + os.path.basename(out_file)
        
    with open(out_file, 'w', encoding='utf-8') as f:
        json.dump(generated_data_list, f, indent=4, ensure_ascii=False)

    print(f"\n--- Đã lưu kết quả LLM tại: {out_file} ---")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="STAGE 2: Cấp test case (Sinh Proxy Test) thông qua LLM")
    parser.add_argument("data_file", help="Đường dẫn tới file JSON đã xuất từ STAGE 1 (extract.py)")
    parser.add_argument("--provider", type=str, default="openai", choices=["openai", "gemini", "anthropic"], help="LLM Provider")
    parser.add_argument("--model", type=str, default=None, help="Tên model cụ thể (VD: gpt-4o)")

    args = parser.parse_args()
    
    run_generation(args.data_file, provider=args.provider, model_name=args.model)
