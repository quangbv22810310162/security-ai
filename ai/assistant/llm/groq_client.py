import os
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

from assistant.llm.base_llm import BaseLLM
from assistant.llm.llm_mode import LLMMode


load_dotenv(Path(__file__).resolve().parents[3] / ".env")


class GroqClient(BaseLLM):

    def __init__(self):
        api_key = os.getenv("GROQ_API_KEY")

        if not api_key:
            raise ValueError("Thiếu GROQ_API_KEY trong tệp .env")

        self.fast_model = os.getenv(
            "GROQ_FAST_MODEL",
            "qwen/qwen3.6-27b"
        )
        self.reasoning_model = os.getenv(
            "GROQ_REASONING_MODEL",
            "qwen/qwen3.6-27b"
        )
        self.client = OpenAI(
            api_key=api_key,
            base_url=os.getenv(
                "GROQ_BASE_URL",
                "https://api.groq.com/openai/v1"
            ),
            timeout=float(os.getenv("GROQ_TIMEOUT_SECONDS", "30"))
        )

    def generate(self, prompt: str, mode: LLMMode = LLMMode.SHORT) -> str:
        model = self._model_for_mode(mode)
        completion = self.client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Bạn là trợ lý AI an ninh. Luôn trả lời hoàn toàn "
                        "bằng tiếng Việt, ngắn gọn và thực tế. Chỉ sử dụng dữ liệu "
                        "được cung cấp; không suy diễn về vũ khí, tấn công, giấy tờ, "
                        "quyền truy cập hoặc ý định của đối tượng. Nếu dữ liệu chưa "
                        "đủ, phải nói rõ chưa đủ thông tin. Giữ nguyên các dữ kiện, "
                        "con số và thuật ngữ như 'vùng cấm', không đổi sang từ khác. "
                        "Chỉ được đề xuất xem lại video, xác minh tại chỗ, tiếp tục "
                        "theo dõi hoặc thông báo nhân viên an ninh. Không đề xuất "
                        "khống chế, khóa lối ra hoặc gọi cơ quan chức năng khi chưa "
                        "có dữ kiện khẩn cấp."
                    )
                },
                {"role": "user", "content": prompt}
            ],
            temperature=0.2,
            max_tokens=self._max_output_tokens(mode),
            extra_body=self._reasoning_options(model)
        )
        content = completion.choices[0].message.content
        return content or "Groq không trả về nội dung."

    def _model_for_mode(self, mode: LLMMode) -> str:
        if mode == LLMMode.SHORT:
            return self.fast_model

        return self.reasoning_model

    @staticmethod
    def _max_output_tokens(mode: LLMMode) -> int:
        return {
            LLMMode.SHORT: 160,
            LLMMode.MEDIUM: 400,
            LLMMode.LONG: 900
        }[mode]

    @staticmethod
    def _reasoning_options(model: str) -> dict:
        if model.startswith("qwen/"):
            return {
                "reasoning_effort": "none",
                "reasoning_format": "hidden"
            }

        return {
            "reasoning_effort": "low",
            "reasoning_format": "hidden"
        }
