import os

from dotenv import load_dotenv
from google import genai

from assistant.llm.base_llm import BaseLLM
from assistant.llm.llm_mode import LLMMode


load_dotenv()


class GeminiClient(BaseLLM):

    def __init__(self):
        api_key = os.getenv("GEMINI_API_KEY")

        if not api_key:
            raise ValueError("GEMINI_API_KEY is missing in .env")

        self.client = genai.Client(api_key=api_key)

        self.model = os.getenv(
            "GEMINI_MODEL",
            "gemini-2.5-flash"
        )

    def generate(self, prompt: str, mode: LLMMode = LLMMode.SHORT) -> str:
        response = self.client.models.generate_content(
            model=self.model,
            contents=prompt
        )

        return response.text or "No response from Gemini."