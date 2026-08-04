from dataclasses import dataclass

from alerts.alert_status import AlertStatus


@dataclass
class Alert:

    tracker_id: int

    object_type: str

    risk_level: str

    score: float

    reason: str

    timestamp: float

    status: AlertStatus

    event_type: str = "unknown"

    center: tuple[float, float] | None = None
