from objects.object_type import ObjectType
from risk.risk_level import RiskLevel
from risk.risk_state import RiskState


class ObjectRiskAnalyzer:

    def analyze(self, behavior_state) -> RiskState:
        risk_level = RiskLevel.NONE
        score = 0.0
        reason = "Không có rủi ro"

        if behavior_state.object_type == ObjectType.PERSON:
            action = getattr(behavior_state, "action", "normal")
            action_duration = getattr(
                behavior_state,
                "action_duration",
                0.0
            )

            if action == "lying_still":
                risk_level = RiskLevel.CRITICAL
                score = 0.98
                reason = (
                    "Người đã nằm bất động trong "
                    f"{action_duration:.1f} giây"
                )

            elif action == "fall_detected":
                risk_level = RiskLevel.HIGH
                score = 0.9
                reason = "Phát hiện người té ngã"

            elif (
                getattr(behavior_state, "suspected_fight", False)
                and getattr(behavior_state, "fight_anchor", False)
            ):
                risk_level = RiskLevel.HIGH
                score = 0.92
                reason = "Phát hiện dấu hiệu nghi đánh nhau"

            elif getattr(behavior_state, "suspected_climbing", False):
                risk_level = RiskLevel.HIGH
                score = 0.86
                reason = "Phát hiện dấu hiệu nghi leo trèo"

            elif behavior_state.in_restricted_zone:
                risk_level = RiskLevel.HIGH
                score = 0.8
                reason = "Người đi vào vùng cấm"

            elif getattr(behavior_state, "wrong_way", False):
                risk_level = RiskLevel.MEDIUM
                score = 0.68
                reason = "Người di chuyển ngược chiều quy định"

            elif (
                getattr(behavior_state, "crowd_detected", False)
                and getattr(behavior_state, "crowd_anchor", False)
            ):
                risk_level = RiskLevel.MEDIUM
                score = 0.58
                reason = (
                    "Phát hiện tụ tập đông người: "
                    f"{getattr(behavior_state, 'crowd_size', 0)} người"
                )

            elif behavior_state.status == "running":
                risk_level = RiskLevel.MEDIUM
                score = 0.6
                reason = "Người đang chạy"

            elif behavior_state.status == "standing_still":
                risk_level = RiskLevel.LOW
                score = 0.2
                reason = "Người đã đứng lâu"

            else:
                risk_level = RiskLevel.LOW
                score = 0.1
                reason = "Người có trạng thái bình thường"

        elif behavior_state.object_type in [
            ObjectType.CAT,
            ObjectType.DOG,
            ObjectType.ANIMAL
        ]:
            risk_level = RiskLevel.NONE
            score = 0.0
            reason = "Phát hiện động vật"

        elif behavior_state.object_type in [
            ObjectType.BACKPACK,
            ObjectType.BAG,
            ObjectType.SUITCASE
        ]:
            if getattr(behavior_state, "unattended_object", False):
                risk_level = RiskLevel.HIGH
                score = 0.82
                reason = (
                    "Hành lý không có người trông coi trong "
                    f"{getattr(behavior_state, 'unattended_duration', 0.0):.1f} giây"
                )
            else:
                risk_level = RiskLevel.LOW
                score = 0.3
                reason = "Phát hiện hành lý"

        elif behavior_state.object_type in [
            ObjectType.KNIFE,
            ObjectType.GUN,
            ObjectType.WEAPON
        ]:
            risk_level = RiskLevel.HIGH
            score = 0.9
            reason = "Phát hiện vũ khí"

        return RiskState(
            tracker_id=behavior_state.tracker_id,
            object_type=behavior_state.object_type,
            status=behavior_state.status,
            risk_level=risk_level,
            score=score,
            reason=reason
        )
