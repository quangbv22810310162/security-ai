class SummaryService:

    def build_summary(
        self,
        behavior_states,
        risk_states,
        alerts
    ):
        persons = sum(
            1 for x in behavior_states
            if x.object_type.value == "person"
        )

        animals = sum(
            1 for x in behavior_states
            if x.object_type.value in ["cat", "dog", "animal"]
        )

        high_risks = [
            x for x in risk_states
            if x.risk_level.value == "high"
        ]

        medium_risks = [
            x for x in risk_states
            if x.risk_level.value == "medium"
        ]

        latest_alert = alerts[-1].reason if alerts else None

        if high_risks:
            overall = "HIGH"
        elif medium_risks:
            overall = "MEDIUM"
        else:
            overall = "LOW"

        lines = []

        lines.append(f"Active persons: {persons}")
        lines.append(f"Animals: {animals}")
        lines.append(f"High risk objects: {len(high_risks)}")
        lines.append(f"Medium risk objects: {len(medium_risks)}")

        if latest_alert:
            lines.append(f"Latest alert: {latest_alert}")

        if overall == "HIGH":
            lines.append("Immediate attention is recommended.")
        elif overall == "MEDIUM":
            lines.append("Monitor the situation.")
        else:
            lines.append("Environment appears normal.")

        return {
            "overall_risk": overall,
            "text": "\n".join(lines)
        }