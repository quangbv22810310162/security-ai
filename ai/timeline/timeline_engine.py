import time


class TimelineEngine:

    def __init__(self):
        self.items = []

        self.last_event_by_id = {}
        self.last_risk_by_id = {}
        self.last_action_by_id = {}
        self.last_alert_by_id = {}

        self.max_items = 50

    def update(self, events, risk_states, alerts, decisions):
        new_items = []
        now = time.time()

        for event in events:
            key = event.tracker_id
            current = event.event_type.value

            if self.last_event_by_id.get(key) != current:
                self.last_event_by_id[key] = current

                new_items.append({
                    "timestamp": now,
                    "category": "event",
                    "level": "info",
                    "tracker_id": event.tracker_id,
                    "object_type": event.object_type.value,
                    "title": event.event_type.value,
                    "message": event.message
                })

        for risk in risk_states:
            key = risk.tracker_id
            current = risk.risk_level.value

            if self.last_risk_by_id.get(key) != current:
                self.last_risk_by_id[key] = current

                new_items.append({
                    "timestamp": now,
                    "category": "risk",
                    "level": risk.risk_level.value,
                    "tracker_id": risk.tracker_id,
                    "object_type": risk.object_type.value,
                    "title": f"Risk changed to {risk.risk_level.value}",
                    "message": risk.reason
                })

        for decision in decisions:
            key = decision.tracker_id
            current = decision.action

            if self.last_action_by_id.get(key) != current:
                self.last_action_by_id[key] = current

                new_items.append({
                    "timestamp": now,
                    "category": "decision",
                    "level": decision.risk_level,
                    "tracker_id": decision.tracker_id,
                    "object_type": decision.object_type,
                    "title": f"Decision: {decision.action}",
                    "message": decision.reason
                })

        for alert in alerts:
            key = alert.tracker_id
            current = f"{alert.status.value}_{alert.risk_level}_{alert.reason}"

            if self.last_alert_by_id.get(key) != current:
                self.last_alert_by_id[key] = current

                new_items.append({
                    "timestamp": alert.timestamp,
                    "category": "alert",
                    "level": alert.risk_level,
                    "tracker_id": alert.tracker_id,
                    "object_type": alert.object_type,
                    "title": f"Alert {alert.status.value}",
                    "message": alert.reason
                })

        if new_items:
            self.items = new_items + self.items
            self.items = self.items[:self.max_items]

        return self.items, new_items