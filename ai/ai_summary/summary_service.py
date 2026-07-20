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

        lines.append(f"Số người đang hoạt động: {persons}")
        lines.append(f"Số động vật: {animals}")
        lines.append(f"Đối tượng rủi ro cao: {len(high_risks)}")
        lines.append(f"Đối tượng rủi ro trung bình: {len(medium_risks)}")

        if latest_alert:
            lines.append(f"Cảnh báo mới nhất: {latest_alert}")

        if overall == "HIGH":
            lines.append("Khuyến nghị xử lý ngay.")
        elif overall == "MEDIUM":
            lines.append("Tiếp tục giám sát tình hình.")
        else:
            lines.append("Môi trường hiện ở trạng thái bình thường.")

        return {
            "overall_risk": overall,
            "text": "\n".join(lines)
        }
