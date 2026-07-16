from enum import Enum


class LLMMode(str, Enum):
    SHORT = "short"
    MEDIUM = "medium"
    LONG = "long"