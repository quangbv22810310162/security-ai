import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch


AI_ROOT = Path(__file__).resolve().parents[1] / "ai"
sys.path.insert(0, str(AI_ROOT))

from assistant.llm.gemini_client import GeminiClient
from assistant.llm.llm_mode import LLMMode


class GeminiClientTests(unittest.TestCase):

    @patch.dict(
        os.environ,
        {
            "GEMINI_API_KEY": "test-key",
            "GEMINI_MODEL": "gemini-3.1-flash-lite"
        }
    )
    def test_uses_low_latency_generation_config(self):
        client = GeminiClient()
        client.client = Mock()
        client.client.models.generate_content.return_value = SimpleNamespace(
            text="Phản hồi kiểm thử"
        )

        result = client.generate("Câu hỏi kiểm thử", LLMMode.SHORT)

        call = client.client.models.generate_content.call_args
        config = call.kwargs["config"]
        self.assertEqual(result, "Phản hồi kiểm thử")
        self.assertEqual(call.kwargs["model"], "gemini-3.1-flash-lite")
        self.assertEqual(config.max_output_tokens, 160)
        self.assertEqual(
            config.thinking_config.thinking_level.value.lower(),
            "minimal"
        )

    def test_output_limits_match_response_modes(self):
        self.assertEqual(GeminiClient._max_output_tokens(LLMMode.SHORT), 160)
        self.assertEqual(GeminiClient._max_output_tokens(LLMMode.MEDIUM), 400)
        self.assertEqual(GeminiClient._max_output_tokens(LLMMode.LONG), 900)


if __name__ == "__main__":
    unittest.main()
