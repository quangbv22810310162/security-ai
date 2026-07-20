import sys
import unittest
from pathlib import Path


AI_ROOT = Path(__file__).resolve().parents[1] / "ai"
sys.path.insert(0, str(AI_ROOT))

from assistant.conversation_memory import ConversationMemory


class ConversationMemoryTests(unittest.TestCase):

    def test_messages_are_isolated_by_scope(self):
        memory = ConversationMemory(max_items=2)

        memory.add("user:1:camera:a", "question-a", "answer-a")
        memory.add("user:2:camera:a", "question-b", "answer-b")

        self.assertEqual(
            memory.get_recent("user:1:camera:a")[0]["question"],
            "question-a"
        )
        self.assertEqual(
            memory.get_recent("user:2:camera:a")[0]["question"],
            "question-b"
        )

    def test_clear_only_removes_selected_scope(self):
        memory = ConversationMemory()
        memory.add("scope-a", "a", "a")
        memory.add("scope-b", "b", "b")

        memory.clear("scope-a")

        self.assertEqual(memory.get_recent("scope-a"), [])
        self.assertEqual(len(memory.get_recent("scope-b")), 1)

    def test_scope_and_message_limits_are_bounded(self):
        memory = ConversationMemory(max_items=2, max_scopes=2)
        memory.add("oldest", "q1", "a1")
        memory.add("newer", "q2", "a2")
        memory.add("newest", "q3", "a3")
        memory.add("newest", "q4", "a4")
        memory.add("newest", "q5", "a5")

        self.assertEqual(memory.get_recent("oldest"), [])
        self.assertEqual(
            [item["question"] for item in memory.get_recent("newest")],
            ["q4", "q5"]
        )


if __name__ == "__main__":
    unittest.main()
