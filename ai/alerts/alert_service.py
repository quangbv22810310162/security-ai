import time

from alerts.alert import Alert
from alerts.alert_status import AlertStatus
from risk.risk_level import RiskLevel
from settings.app_settings import AppSettings


class AlertService:

    def __init__(self):
        self.active_alerts = {}
        self.last_seen = {}
        self.resolve_after_seconds = AppSettings.ALERT_RESOLVE_AFTER_SECONDS

    def process(self, risk_states):
        alerts = []
        now = time.time()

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
                status = AlertStatus.CREATED
            elif previous.risk_level != risk.risk_level.value:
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
                status=status
            )

            self.active_alerts[tracker_id] = alert
            alerts.append(alert)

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
                status=AlertStatus.RESOLVED
            )

            alerts.append(resolved_alert)

            del self.active_alerts[tracker_id]
            del self.last_seen[tracker_id]

        return alerts