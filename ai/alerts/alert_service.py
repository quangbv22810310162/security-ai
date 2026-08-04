import math
import time

from alerts.alert import Alert
from alerts.alert_status import AlertStatus
from risk.risk_level import RiskLevel
from settings.app_settings import AppSettings


class AlertService:

    def __init__(self, clock=None):
        self.active_alerts = {}
        self.last_seen = {}
        self.recent_signatures = {}
        self.clock = clock or time.time
        self.resolve_after_seconds = AppSettings.ALERT_RESOLVE_AFTER_SECONDS
        self.duplicate_cooldown_seconds = (
            AppSettings.ALERT_DUPLICATE_COOLDOWN_SECONDS
        )
        self.duplicate_distance_pixels = (
            AppSettings.ALERT_DUPLICATE_DISTANCE_PIXELS
        )

    def process(self, risk_states):
        alerts = []
        now = self.clock()
        self._discard_expired_signatures(now)

        for risk in risk_states:
            tracker_id = risk.tracker_id
            self.last_seen[tracker_id] = now

            if risk.risk_level not in [
                RiskLevel.MEDIUM,
                RiskLevel.HIGH,
                RiskLevel.CRITICAL
            ]:
                continue

            previous = self.active_alerts.get(tracker_id)

            if previous is None:
                if self._is_duplicate(risk, now):
                    continue

                status = AlertStatus.CREATED
            elif (
                previous.risk_level != risk.risk_level.value
                or previous.event_type
                != getattr(risk, "event_type", "unknown")
            ):
                status = AlertStatus.UPDATED
            else:
                continue

            alert = Alert(
                tracker_id=tracker_id,
                object_type=risk.object_type.value,
                risk_level=risk.risk_level.value,
                score=risk.score,
                reason=risk.reason,
                timestamp=now,
                status=status,
                event_type=getattr(risk, "event_type", "unknown"),
                center=getattr(risk, "center", None)
            )

            self.active_alerts[tracker_id] = alert
            alerts.append(alert)

            if status == AlertStatus.CREATED:
                self._remember_signature(alert, now)

        for tracker_id, alert in list(self.active_alerts.items()):
            last_seen_time = self.last_seen.get(tracker_id, now)

            if now - last_seen_time < self.resolve_after_seconds:
                continue

            resolved_alert = Alert(
                tracker_id=alert.tracker_id,
                object_type=alert.object_type,
                risk_level=alert.risk_level,
                score=alert.score,
                reason=alert.reason,
                timestamp=now,
                status=AlertStatus.RESOLVED,
                event_type=alert.event_type,
                center=alert.center
            )

            alerts.append(resolved_alert)

            del self.active_alerts[tracker_id]
            del self.last_seen[tracker_id]

        return alerts

    def _is_duplicate(self, risk, now):
        center = getattr(risk, "center", None)

        if center is None or self.duplicate_cooldown_seconds <= 0:
            return False

        event_type = getattr(risk, "event_type", "unknown")

        for timestamp, previous_center in self.recent_signatures.get(
            event_type,
            []
        ):
            if now - timestamp > self.duplicate_cooldown_seconds:
                continue

            if math.dist(center, previous_center) <= self.duplicate_distance_pixels:
                return True

        return False

    def _remember_signature(self, alert, now):
        if alert.center is None:
            return

        self.recent_signatures.setdefault(alert.event_type, []).append(
            (now, alert.center)
        )

    def _discard_expired_signatures(self, now):
        cutoff = now - self.duplicate_cooldown_seconds

        for event_type, items in list(self.recent_signatures.items()):
            active_items = [item for item in items if item[0] >= cutoff]

            if active_items:
                self.recent_signatures[event_type] = active_items
            else:
                del self.recent_signatures[event_type]
