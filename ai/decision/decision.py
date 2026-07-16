from dataclasses import dataclass


@dataclass
class Decision:
    tracker_id: int
    object_type: str
    risk_level: str
    action: str
    reason: str