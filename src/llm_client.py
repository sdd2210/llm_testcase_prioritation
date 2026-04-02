import os
from typing import Optional
from dotenv import load_dotenv

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.language_models.chat_models import BaseChatModel

# Load biến môi trường từ file .env
load_dotenv()

class LLMTestGenerator:
    """
    Sử dụng LLM (qua Langchain) để sinh ra Proxy Test từ các thay đổi trong mã nguồn.
    Proxy Test là một đoạn code Unit Test giả lập bao quát logic mới được thêm vào.
    Hỗ trợ nhiều loại Model khác nhau (OpenAI, Gemini, Claude...).
    """
    
    def __init__(self, provider: str = "openai", model_name: Optional[str] = None):
        """
        Khởi tạo LLM Client thông qua Langchain.

        Args:
            provider (str): Tên nhà cung cấp ('openai', 'gemini', 'anthropic').
            model_name (Optional[str]): Tên model cụ thể. Nếu không có sẽ dùng default của provider.
        """
        self.provider = provider.lower()
        self.llm = self._initialize_llm(model_name)
        self.prompt_template = self._create_prompt_template()

    def _initialize_llm(self, model_name: Optional[str]) -> BaseChatModel:
        if self.provider == "openai":
            from langchain_openai import ChatOpenAI
            api_key = os.getenv("OPENAI_API_KEY")
            if not api_key:
                raise ValueError("Bổ sung OPENAI_API_KEY vào .env")
            model = model_name or "gpt-4o"
            return ChatOpenAI(model=model, temperature=0.3, api_key=api_key)
            
        elif self.provider == "gemini":
            from langchain_google_genai import ChatGoogleGenerativeAI
            api_key = os.getenv("GOOGLE_API_KEY")
            if not api_key:
                raise ValueError("Bổ sung GOOGLE_API_KEY vào .env")
            model = model_name or "gemini-1.5-pro"
            return ChatGoogleGenerativeAI(model=model, temperature=0.3, google_api_key=api_key)
            
        elif self.provider == "anthropic":
            from langchain_anthropic import ChatAnthropic
            api_key = os.getenv("ANTHROPIC_API_KEY")
            if not api_key:
                raise ValueError("Bổ sung ANTHROPIC_API_KEY vào .env")
            model = model_name or "claude-3-opus-20240229"
            return ChatAnthropic(model=model, temperature=0.3, api_key=api_key)
            
        else:
            raise ValueError(f"Provider '{self.provider}' chưa được hỗ trợ. Hãy dùng 'openai', 'gemini' hoặc 'anthropic'.")

    def _create_prompt_template(self) -> ChatPromptTemplate:
        system_msg = "Bạn là một chuyên gia kiểm thử phần mềm Senior. Nhiệm vụ của bạn là viết mã kiểm thử (Proxy Test) sao cho bao phủ chính xác ý định sửa đổi mã nguồn."
        
        human_msg = """
        Dưới đây là một đoạn mã nguồn trước và sau khi được sửa đổi (Diff).
        Tôi cũng cung cấp "Commit Message" (lý do nhà phát triển thay đổi mã nguộn).
        Mục tiêu của bạn là viết MỘT hàm Unit Test duy nhất (theo định dạng Python pytest) 
        tập trung test chính xác sự thay đổi này.

        [COMMIT MESSAGE TỪ LẬP TRÌNH VIÊN]
        {commit_message}

        [CODE CŨ]
        {old_code}

        [CODE MỚI]
        {new_code}

        Yêu cầu:
        1. Chỉ trả về mã Python hoàn chỉnh, KHÔNG BAO GỒM bất kỳ giải thích, markdown gạch chéo (```), hay lời chào hỏi nào cả.
        2. Tên hàm test luôn bắt đầu bằng `def test_...`
        3. Bên trong hàm test phải chứa logic phù hợp với thông điệp thay đổi ở mục Commit Message.
        """
        return ChatPromptTemplate.from_messages([
            ("system", system_msg),
            ("human", human_msg)
        ])

    def generate_proxy_test(self, commit_message: str, old_code: str, new_code: str) -> str:
        """Sinh mã kiểm thử dựa trên code changes và commit message."""
        try:
            chain = self.prompt_template | self.llm
            response = chain.invoke({
                "commit_message": commit_message,
                "old_code": old_code,
                "new_code": new_code
            })
            # Xoá markdown backticks nếu LLM vẫn cố tình nhét vào
            clean_code = response.content.replace("```python", "").replace("```", "").strip()
            return clean_code
        except Exception as e:
             # Fallback cho PoC
            return f"def test_proxy_placeholder():\n    # Lỗi khi gọi LLM ({self.provider}): {str(e)}\n    pass"

if __name__ == "__main__":
    # Test nhanh (Cần setup .env)
    try:
        generator = LLMTestGenerator(provider="openai")
        old = "def add(a, b): return a + b"
        new = "def add(a, b, c=0): return a + b + c"
        print("Generated Proxy Test:")
        print(generator.generate_proxy_test(old, new))
    except Exception as e:
        print(f"Error: {e}")
