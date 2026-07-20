import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch


AI_ROOT = Path(__file__).resolve().parents[1] / "ai"
sys.path.insert(0, str(AI_ROOT))

from assistant.llm.groq_client import GroqClient
from assistant.llm.llm_config import LLMConfig
from assistant.llm.llm_factory import LLMFactory
from assistant.llm.llm_mode import LLMMode


class GroqClientTests(unittest.TestCase):

    @patch.dict(
        os.environ,
        {
            "GROQ_API_KEY": "test-key",
            "GROQ_FAST_MODEL": "openai/gpt-oss-20b",
            "GROQ_REASONING_MODEL": "qwen/qwen3.6-27b"
        }
    )
    def test_routes_short_and_long_tasks_to_expected_models(self):
        client = GroqClient()
        client.client = Mock()
        client.client.chat.completions.create.return_value = SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content="Phản hồi kiểm thử")
                )
            ]
        )

        result = client.generate("Câu hỏi ngắn", LLMMode.SHORT)
        short_call = client.client.chat.completions.create.call_args
        self.assertEqual(result, "Phản hồi kiểm thử")
        self.assertEqual(short_call.kwargs["model"], "openai/gpt-oss-20b")
        self.assertEqual(short_call.kwargs["max_tokens"], 160)
        self.assertEqual(
            short_call.kwargs["extra_body"]["reasoning_effort"],
            "low"
        )

        client.generate("Báo cáo dài", LLMMode.LONG)
        long_call = client.client.chat.completions.create.call_args
        self.assertEqual(long_call.kwargs["model"], "qwen/qwen3.6-27b")
        self.assertEqual(long_call.kwargs["max_tokens"], 900)
        self.assertEqual(
            long_call.kwargs["extra_body"]["reasoning_effort"],
            "none"
        )

    @patch.dict(os.environ, {"GROQ_API_KEY": "test-key"})
    @patch.object(LLMConfig, "PROVIDER", "groq")
    def test_factory_creates_groq_provider(self):
        self.assertIsInstance(LLMFactory.create(), GroqClient)


if __name__ == "__main__":
    unittest.main()
