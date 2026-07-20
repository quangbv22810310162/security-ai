import os
from pathlib import Path

from dotenv import load_dotenv


load_dotenv(Path(__file__).resolve().parents[3] / ".env")


class LLMConfig:

    PROVIDER = os.getenv("LLM_PROVIDER", "ollama")

    OLLAMA_URL = os.getenv(
        "OLLAMA_URL",
        "http://localhost:11434/api/generate"
    )
    OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2:3b")

    TIMEOUT_SECONDS = int(os.getenv("LLM_TIMEOUT_SECONDS", "180"))
