import time


class ConversationMemory:

    def __init__(self, max_items=10):
        self.max_items = max_items
        self.messages = []

    def add(self, question, answer):
        self.messages.append({
            "timestamp": time.time(),
            "question": question,
            "answer": answer
        })

        self.messages = self.messages[-self.max_items:]

    def get_recent(self):
        return self.messages[-self.max_items:]

    def clear(self):
        self.messages = []