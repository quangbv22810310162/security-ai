class DecisionAgent:

    def decide(self, context):
        decisions = []

        for alert in context.alerts:
            if alert.status.value not in ["created", "updated"]:
                continue

            if alert.risk_level in ["high", "critical"]:
                decisions.append({
                    "tracker_id": alert.tracker_id,
                    "action": "send_alert",
                    "reason": alert.reason,
                    "risk_level": alert.risk_level,
                })

            elif alert.risk_level == "medium":
                decisions.append({
                    "tracker_id": alert.tracker_id,
                    "action": "monitor",
                    "reason": alert.reason,
                    "risk_level": alert.risk_level,
                })

        return decisions