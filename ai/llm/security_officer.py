from llm.llm_response import LLMResponse
from localization.vietnamese import translate_legacy_text


class SecurityOfficer:

    def analyze(self, behavior_states, risk_states, alerts, decisions):
        persons = [x for x in behavior_states if x.object_type.value == "person"]
        animals = [x for x in behavior_states if x.object_type.value in ["cat", "dog", "animal"]]

        critical_risks = [
            x for x in risk_states
            if x.risk_level.value == "critical"
        ]
        high_risks = [x for x in risk_states if x.risk_level.value == "high"]
        medium_risks = [x for x in risk_states if x.risk_level.value == "medium"]

        falls = [
            x for x in persons
            if getattr(x, "action", "normal") == "fall_detected"
        ]
        lying = [
            x for x in persons
            if getattr(x, "action", "normal") == "lying_still"
        ]

        restricted = [
            x for x in behavior_states
            if x.object_type.value == "person" and x.in_restricted_zone
        ]

        running = [
            x for x in behavior_states
            if x.object_type.value == "person" and x.status == "running"
        ]

        loitering = [
            x for x in behavior_states
            if x.object_type.value == "person" and x.is_loitering
        ]
        wrong_way = [
            x for x in persons
            if getattr(x, "wrong_way", False)
        ]
        crowds = [
            x for x in persons
            if getattr(x, "crowd_anchor", False)
        ]
        fights = [
            x for x in persons
            if getattr(x, "fight_anchor", False)
        ]
        climbing = [
            x for x in persons
            if getattr(x, "suspected_climbing", False)
        ]
        unattended = [
            x for x in behavior_states
            if getattr(x, "unattended_object", False)
        ]

        if critical_risks:
            risk_level = "CRITICAL"
        elif high_risks:
            risk_level = "HIGH"
        elif medium_risks:
            risk_level = "MEDIUM"
        else:
            risk_level = "LOW"

        summary_lines = []

        if persons:
            summary_lines.append(
                f"Hiện phát hiện {len(persons)} người trong khu vực giám sát."
            )
        else:
            summary_lines.append(
                "Hiện không phát hiện người trong khu vực giám sát."
            )

        if animals:
            summary_lines.append(
                f"Hiện phát hiện {len(animals)} động vật và chưa ghi nhận "
                "nguy cơ."
            )

        if restricted:
            longest = max(restricted, key=lambda x: x.duration)
            summary_lines.append(
                f"Người có ID {longest.tracker_id} đã ở trong vùng cấm khoảng "
                f"{longest.duration:.1f} giây."
            )

        if running:
            ids = ", ".join(str(x.tracker_id) for x in running)
            summary_lines.append(f"Phát hiện hành vi chạy ở ID: {ids}.")

        if loitering:
            ids = ", ".join(str(x.tracker_id) for x in loitering)
            summary_lines.append(f"Phát hiện hành vi lang thang ở ID: {ids}.")

        if falls:
            ids = ", ".join(str(x.tracker_id) for x in falls)
            summary_lines.append(f"Phát hiện té ngã ở người có ID: {ids}.")

        if lying:
            longest = max(
                lying,
                key=lambda x: getattr(x, "action_duration", 0.0)
            )
            summary_lines.append(
                f"Người có ID {longest.tracker_id} đã nằm bất động khoảng "
                f"{getattr(longest, 'action_duration', 0.0):.1f} giây."
            )

        if wrong_way:
            ids = ", ".join(str(x.tracker_id) for x in wrong_way)
            summary_lines.append(
                f"Phát hiện di chuyển ngược chiều ở ID: {ids}."
            )

        if crowds:
            summary_lines.append(
                "Phát hiện một nhóm tụ tập gồm khoảng "
                f"{getattr(crowds[0], 'crowd_size', 0)} người."
            )

        if fights:
            summary_lines.append(
                "Phát hiện chuyển động gần nhau tốc độ cao, nghi có đánh nhau."
            )

        if climbing:
            ids = ", ".join(str(x.tracker_id) for x in climbing)
            summary_lines.append(
                f"Phát hiện dấu hiệu nghi leo trèo ở ID: {ids}."
            )

        if unattended:
            longest = max(
                unattended,
                key=lambda x: getattr(x, "unattended_duration", 0.0)
            )
            summary_lines.append(
                "Phát hiện hành lý không có người trông coi khoảng "
                f"{getattr(longest, 'unattended_duration', 0.0):.1f} giây."
            )

        if alerts:
            latest = alerts[-1]
            summary_lines.append(
                f"Cảnh báo mới nhất: "
                f"{translate_legacy_text(latest.reason).rstrip('.')}."
            )

        if risk_level == "CRITICAL":
            recommendation = (
                "Xác minh ngay tình huống khẩn cấp y tế có thể xảy ra. "
                "Liên hệ nhân viên an ninh tại chỗ hoặc lực lượng hỗ trợ "
                "khẩn cấp và duy trì giám sát liên tục qua camera."
            )
        elif risk_level == "HIGH":
            recommendation = (
                "Cần xác minh ngay trên camera và tại hiện trường. Nhân viên an "
                "ninh nên kiểm tra khu vực, giữ khoảng cách an toàn và xử lý theo "
                "quy trình phù hợp với loại sự cố."
            )
        elif risk_level == "MEDIUM":
            recommendation = (
                "Tiếp tục giám sát đối tượng. Nâng mức xử lý nếu hành vi "
                "kéo dài hoặc người này đi vào khu vực được bảo vệ."
            )
        else:
            recommendation = (
                "Chưa cần can thiệp ngay. Tiếp tục giám sát thụ động."
            )

        return LLMResponse(
            risk_level=risk_level,
            summary=" ".join(summary_lines),
            recommendation=recommendation
        )
