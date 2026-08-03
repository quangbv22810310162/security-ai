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
    normalized_speed: float
    normalized_avg_speed: float
    motion_scale: float
    is_loitering: bool
    running_count: int
    standing_count: int

    in_restricted_zone: bool
    in_safe_lying_zone: bool
    on_support_surface: bool
    support_surface_type: str | None
    support_overlap_ratio: float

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
    motion_geometry_reliable: bool = True
    bbox_clipped: bool = False
    bbox_area_ratio: float = 0.0
    bbox_aspect_ratio: float = 0.0
    in_climb_zone: bool = False
    wrong_way: bool = False
    crowd_detected: bool = False
    crowd_anchor: bool = False
    crowd_size: int = 0
    unattended_object: bool = False
    unattended_duration: float = 0.0
    suspected_fight: bool = False
    fight_anchor: bool = False
    suspected_climbing: bool = False
