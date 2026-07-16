from enum import Enum


class AlertStatus(Enum):
    CREATED = "created"
    UPDATED = "updated"
    RESOLVED = "resolved"