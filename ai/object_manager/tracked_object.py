from dataclasses import dataclass, field
from typing import List, Tuple

from objects.object_type import ObjectType


@dataclass
class TrackedObject:
    tracker_id: int
    class_id: int
    object_type: ObjectType
    confidence: float

    first_seen: float
    last_seen: float

    center: Tuple[int, int]
    history: List[Tuple[int, int]] = field(default_factory=list)

    speed_history: List[float] = field(default_factory=list)

    speed: float = 0.0
    avg_speed: float = 0.0
    normalized_speed: float = 0.0
    normalized_avg_speed: float = 0.0
    motion_scale: float = 1.0
    duration: float = 0.0

    running_count: int = 0
    standing_count: int = 0

    status: str = "normal"

    in_restricted_zone: bool = False
    in_safe_lying_zone: bool = False
    on_support_surface: bool = False
    support_surface_type: str | None = None
    support_overlap_ratio: float = 0.0
    in_climb_zone: bool = False
    is_loitering: bool = False
    wrong_way: bool = False
    crowd_detected: bool = False
    crowd_anchor: bool = False
    crowd_size: int = 0
    unattended_object: bool = False
    unattended_duration: float = 0.0
    suspected_fight: bool = False
    fight_anchor: bool = False
    suspected_climbing: bool = False
    bbox: Tuple[float, float, float, float] = (
        0.0,
        0.0,
        0.0,
        0.0
    )
