import os

from dotenv import load_dotenv
from google import genai
from google.genai import types

from assistant.llm.base_llm import BaseLLM
from assistant.llm.llm_mode import LLMMode


load_dotenv()


class GeminiClient(BaseLLM):

    def __init__(self):
        api_key = os.getenv("GEMINI_API_KEY")

        if not api_key:
            raise ValueError("Thiếu GEMINI_API_KEY trong tệp .env")

        self.client = genai.Client(api_key=api_key)

        self.model = os.getenv(
            "GEMINI_MODEL",
            "gemini-3.1-flash-lite"
        )

    def generate(self, prompt: str, mode: LLMMode = LLMMode.SHORT) -> str:
        response = self.client.models.generate_content(
            model=self.model,
            contents=prompt,
            config=types.GenerateContentConfig(
                max_output_tokens=self._max_output_tokens(mode),
                thinking_config=types.ThinkingConfig(
                    thinking_level="minimal"
                )
            )
        )

        return response.text or "Gemini không trả về nội dung."

    @staticmethod
    def _max_output_tokens(mode: LLMMode) -> int:
        return {
            LLMMode.SHORT: 160,
            LLMMode.MEDIUM: 400,
            LLMMode.LONG: 900
        }[mode]
