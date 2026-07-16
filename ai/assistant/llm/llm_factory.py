from assistant.llm.llm_config import LLMConfig
from assistant.llm.llm_mode import LLMMode
from assistant.llm.ollama_client import OllamaClient
from assistant.llm.openai_client import OpenAIClient
from assistant.llm.gemini_client import GeminiClient


class AutoLLMClient:

    def __init__(self):
        self.openai = OpenAIClient()
        self.gemini = GeminiClient()
        self.ollama = OllamaClient()

    def generate(self, prompt: str, mode: LLMMode = LLMMode.SHORT) -> str:
        try:
            print("[LLM] Trying OpenAI...")
            return self.openai.generate(prompt, mode)
        except Exception as e:
            print(f"[LLM] OpenAI failed: {e}")

        try:
            print("[LLM] Trying Gemini...")
            return self.gemini.generate(prompt, mode)
        except Exception as e:
            print(f"[LLM] Gemini failed: {e}")

        print("[LLM] Switching to Ollama...")
        return self.ollama.generate(prompt, mode)


class LLMFactory:

    @staticmethod
    def create():
        provider = LLMConfig.PROVIDER.lower()

        if provider == "openai":
            return OpenAIClient()

        if provider == "gemini":
            return GeminiClient()

        if provider == "ollama":
            return OllamaClient()

        return AutoLLMClient()