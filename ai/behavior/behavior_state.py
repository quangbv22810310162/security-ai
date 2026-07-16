from dataclasses import dataclass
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