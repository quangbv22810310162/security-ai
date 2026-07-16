from dataclasses import dataclass
from typing import List

from behavior.behavior_state import BehaviorState
from events.security_event import SecurityEvent
from risk.risk_state import RiskState
from alerts.alert import Alert


@dataclass
class SecurityContext:

    behavior_states: List[BehaviorState]

    events: List[SecurityEvent]

    risk_states: List[RiskState]

    alerts: List[Alert]