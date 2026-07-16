from dataclasses import dataclass
from typing import Tuple

from events.event_type import EventType
from objects.object_type import ObjectType


@dataclass
class SecurityEvent:
    tracker_id: int
    event_type: EventType
    object_type: ObjectType

    center: Tuple[int, int]
    duration: float

    message: str