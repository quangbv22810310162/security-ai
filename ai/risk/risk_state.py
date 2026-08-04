from dataclasses import dataclass

from objects.object_type import ObjectType
from risk.risk_level import RiskLevel


@dataclass
class RiskState:
    tracker_id: int
    object_type: ObjectType
    status: str
    risk_level: RiskLevel
    score: float
    reason: str
    event_type: str = "unknown"
    center: tuple[float, float] | None = None
