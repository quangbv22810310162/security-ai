import requests

from assistant.llm.base_llm import BaseLLM
from assistant.llm.llm_config import LLMConfig
from assistant.llm.llm_mode import LLMMode


class OllamaClient(BaseLLM):

    def generate(self, prompt: str, mode: LLMMode = LLMMode.SHORT) -> str:
        try:
            print("[LLM] Using Ollama...")
            print(f"[LLM] Ollama model: {LLMConfig.OLLAMA_MODEL}")
            print(f"[LLM] Mode: {mode.value}")

            response = requests.post(
                LLMConfig.OLLAMA_URL,
                json={
                    "model": LLMConfig.OLLAMA_MODEL,
                    "prompt": prompt,
                    "stream": False,
                    "options": self._options(mode)
                },
                timeout=LLMConfig.TIMEOUT_SECONDS
            )

            print(f"[LLM] Ollama status: {response.status_code}")

            response.raise_for_status()

            data = response.json()

            print("[LLM] Ollama response received.")

            return data.get("response", "Ollama không trả về nội dung.")

        except Exception as error:
            print(f"[LLM] Ollama failed: {error}")
            raise RuntimeError(
                "Ollama chưa sẵn sàng."
            ) from error

    def _options(self, mode: LLMMode):
        if mode == LLMMode.SHORT:
            return {
                "temperature": 0.2,
                "num_ctx": 512,
                "num_predict": 80
            }

        if mode == LLMMode.MEDIUM:
            return {
                "temperature": 0.2,
                "num_ctx": 1024,
                "num_predict": 220
            }

        return {
            "temperature": 0.2,
            "num_ctx": 2048,
            "num_predict": 600
        }
