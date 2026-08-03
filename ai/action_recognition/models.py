from dataclasses import dataclass, field


@dataclass(frozen=True)
class PoseKeypoint:
    x: float
    y: float
    confidence: float


@dataclass(frozen=True)
class PoseObservation:
    tracker_id: int
    bbox: tuple[float, float, float, float]
    confidence: float
    keypoints: dict[str, PoseKeypoint]


@dataclass(frozen=True)
class ActionState:
    tracker_id: int
    action: str
    confidence: float
    duration: float
    pose_available: bool
    evidence: dict[str, float | bool | str | None] = field(
        default_factory=dict
    )


@dataclass
class TemporalActionState:
    last_center_y: float | None = None
    last_seen_at: float | None = None
    last_detection_at: float | None = None
    horizontal_since: float | None = None
    stationary_since: float | None = None
    last_stationary_at: float | None = None
    upright_seen_at: float | None = None
    drop_detected_until: float = 0.0
    strong_drop_detected_until: float = 0.0
    strong_drop_seen_at: float | None = None
    impact_candidate_since: float | None = None
    fall_latched_until: float = 0.0
    fall_announced: bool = False
