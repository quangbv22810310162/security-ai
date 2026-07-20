from assistant.llm.llm_config import LLMConfig
from assistant.llm.llm_mode import LLMMode
from assistant.llm.ollama_client import OllamaClient
from assistant.llm.openai_client import OpenAIClient
from assistant.llm.gemini_client import GeminiClient
from assistant.llm.groq_client import GroqClient


class AutoLLMClient:

    def generate(self, prompt: str, mode: LLMMode = LLMMode.SHORT) -> str:
        providers = [
            ("Groq", GroqClient),
            ("OpenAI", OpenAIClient),
            ("Gemini", GeminiClient),
            ("Ollama", OllamaClient)
        ]

        for name, client_class in providers:
            try:
                print(f"[LLM] Trying {name}...")
                return client_class().generate(prompt, mode)
            except Exception as error:
                print(f"[LLM] {name} failed: {error}")

        raise RuntimeError("Không có nhà cung cấp trợ lý AI nào sẵn sàng.")


class LLMFactory:

    @staticmethod
    def create():
        provider = LLMConfig.PROVIDER.lower()

        if provider == "openai":
            return OpenAIClient()

        if provider == "groq":
            return GroqClient()

        if provider == "gemini":
            return GeminiClient()

        if provider == "ollama":
            return OllamaClient()

        return AutoLLMClient()
