from decision.decision import Decision


class DecisionEngine:

    def decide(self, risk_states):
        decisions = []

        for risk in risk_states:
            action = "ignore"

            if risk.risk_level.value == "critical":
                action = "emergency_alert"
            elif risk.risk_level.value == "high":
                action = "send_alert"
            elif risk.risk_level.value == "medium":
                action = "monitor"
            elif risk.risk_level.value == "low":
                action = "log_only"

            decisions.append(
                Decision(
                    tracker_id=risk.tracker_id,
                    object_type=risk.object_type.value,
                    risk_level=risk.risk_level.value,
                    action=action,
                    reason=risk.reason
                )
            )

        return decisions