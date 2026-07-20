import os

from dotenv import load_dotenv
from openai import OpenAI

from assistant.llm.base_llm import BaseLLM
from assistant.llm.llm_mode import LLMMode


load_dotenv()


class OpenAIClient(BaseLLM):

    def __init__(self):
        api_key = os.getenv("OPENAI_API_KEY")

        if not api_key:
            raise ValueError("Thiếu OPENAI_API_KEY trong tệp .env")

        self.client = OpenAI(api_key=api_key)

        self.model = os.getenv(
            "OPENAI_MODEL",
            "gpt-5"
        )

    def generate(self, prompt: str, mode: LLMMode = LLMMode.SHORT) -> str:
        response = self.client.responses.create(
            model=self.model,
            input=prompt,
            timeout=60
        )

        return response.output_text
