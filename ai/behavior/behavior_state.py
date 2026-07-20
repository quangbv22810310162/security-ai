from dataclasses import dataclass, field
from typing import List, Tuple

from objects.object_type import ObjectType


@dataclass
class BehaviorState:
    tracker_id: int

    class_id: int
    object_type: ObjectType
    confidence: float

    center: Tuple[int, int]
    history: List[Tuple[int, int]]

    first_seen: float
    last_seen: float
    duration: float

    speed: float
    avg_speed: float
    is_loitering: bool
    running_count: int
    standing_count: int

    in_restricted_zone: bool

    status: str
    bbox: Tuple[float, float, float, float] = (
        0.0,
        0.0,
        0.0,
        0.0
    )
    action: str = "normal"
    action_confidence: float = 0.0
    action_duration: float = 0.0
    pose_available: bool = False
    action_evidence: dict = field(default_factory=dict)
