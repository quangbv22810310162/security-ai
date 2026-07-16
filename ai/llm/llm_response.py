from dataclasses import dataclass


@dataclass
class LLMResponse:
    risk_level: str
    summary: str
    recommendation: str