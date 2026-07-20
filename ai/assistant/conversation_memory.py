import threading
import time
from collections import OrderedDict


class ConversationMemory:

    def __init__(self, max_items=10, max_scopes=1000):
        self.max_items = max_items
        self.max_scopes = max_scopes
        self.messages = OrderedDict()
        self.lock = threading.Lock()

    def add(self, scope, question, answer):
        scope = self._normalize_scope(scope)

        with self.lock:
            items = self.messages.pop(scope, [])
            items.append({
                "timestamp": time.time(),
                "question": question,
                "answer": answer
            })
            self.messages[scope] = items[-self.max_items:]

            while len(self.messages) > self.max_scopes:
                self.messages.popitem(last=False)

    def get_recent(self, scope):
        scope = self._normalize_scope(scope)

        with self.lock:
            items = self.messages.pop(scope, [])

            if items:
                self.messages[scope] = items

            return [item.copy() for item in items[-self.max_items:]]

    def clear(self, scope):
        scope = self._normalize_scope(scope)

        with self.lock:
            self.messages.pop(scope, None)

    @staticmethod
    def _normalize_scope(scope):
        value = str(scope or "").strip()

        if not value:
            raise ValueError("Conversation scope is required.")

        return value
