from assistant.llm.llm_config import LLMConfig
from assistant.llm.llm_mode import LLMMode
from assistant.llm.ollama_client import OllamaClient
from assistant.llm.openai_client import OpenAIClient
from assistant.llm.gemini_client import GeminiClient


class AutoLLMClient:

    def generate(self, prompt: str, mode: LLMMode = LLMMode.SHORT) -> str:
        providers = [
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

        raise RuntimeError("No AI assistant provider is available.")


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
