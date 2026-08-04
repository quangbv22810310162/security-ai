from events.event_type import EventType
from objects.object_type import ObjectType
from risk.risk_level import RiskLevel
from risk.risk_state import RiskState


class ObjectRiskAnalyzer:

    def analyze(self, behavior_state) -> RiskState:
        risk_level = RiskLevel.NONE
        score = 0.0
        reason = "Không có rủi ro"
        event_type = EventType.UNKNOWN_OBJECT.value

        if behavior_state.object_type == ObjectType.PERSON:
            risk_level, score, reason, event_type = self._person_risk(
                behavior_state
            )
        elif behavior_state.object_type in {
            ObjectType.CAT,
            ObjectType.DOG,
            ObjectType.ANIMAL
        }:
            event_type = EventType.ANIMAL_DETECTED.value
            reason = "Phát hiện động vật"
        elif behavior_state.object_type in {
            ObjectType.BACKPACK,
            ObjectType.BAG,
            ObjectType.SUITCASE
        }:
            if getattr(behavior_state, "unattended_object", False):
                risk_level = RiskLevel.HIGH
                score = 0.82
                event_type = EventType.UNATTENDED_OBJECT.value
                reason = (
                    "Hành lý không có người trông coi trong "
                    f"{getattr(behavior_state, 'unattended_duration', 0.0):.1f} giây"
                )
            else:
                risk_level = RiskLevel.LOW
                score = 0.3
                event_type = EventType.BAG_DETECTED.value
                reason = "Phát hiện hành lý"
        elif behavior_state.object_type in {
            ObjectType.KNIFE,
            ObjectType.GUN,
            ObjectType.WEAPON
        }:
            risk_level = RiskLevel.HIGH
            score = 0.9
            event_type = EventType.WEAPON_DETECTED.value
            reason = "Phát hiện vũ khí"

        return RiskState(
            tracker_id=behavior_state.tracker_id,
            object_type=behavior_state.object_type,
            status=behavior_state.status,
            risk_level=risk_level,
            score=score,
            reason=reason,
            event_type=event_type,
            center=getattr(behavior_state, "center", None)
        )

    @staticmethod
    def _person_risk(behavior_state):
        action = getattr(behavior_state, "action", "normal")
        action_duration = getattr(
            behavior_state,
            "action_duration",
            0.0
        )

        if action == "lying_still":
            return (
                RiskLevel.CRITICAL,
                0.98,
                f"Người đã nằm bất động trong {action_duration:.1f} giây",
                EventType.PERSON_LYING_STILL.value
            )

        if action == "fall_detected":
            return (
                RiskLevel.HIGH,
                0.9,
                "Phát hiện người té ngã",
                EventType.PERSON_FALL_DETECTED.value
            )

        if (
            getattr(behavior_state, "suspected_fight", False)
            and getattr(behavior_state, "fight_anchor", False)
        ):
            return (
                RiskLevel.HIGH,
                0.92,
                "Phát hiện dấu hiệu nghi đánh nhau",
                EventType.POSSIBLE_FIGHT.value
            )

        if getattr(behavior_state, "suspected_climbing", False):
            return (
                RiskLevel.HIGH,
                0.86,
                "Phát hiện dấu hiệu nghi leo trèo",
                EventType.POSSIBLE_CLIMBING.value
            )

        if behavior_state.in_restricted_zone:
            return (
                RiskLevel.HIGH,
                0.8,
                "Người đi vào vùng cấm",
                EventType.PERSON_IN_RESTRICTED_ZONE.value
            )

        if getattr(behavior_state, "wrong_way", False):
            return (
                RiskLevel.MEDIUM,
                0.68,
                "Người di chuyển ngược chiều quy định",
                EventType.PERSON_WRONG_WAY.value
            )

        if (
            getattr(behavior_state, "crowd_detected", False)
            and getattr(behavior_state, "crowd_anchor", False)
        ):
            crowd_size = getattr(behavior_state, "crowd_size", 0)
            return (
                RiskLevel.MEDIUM,
                0.58,
                f"Phát hiện tụ tập đông người: {crowd_size} người",
                EventType.CROWD_DETECTED.value
            )

        if behavior_state.status == "running":
            return (
                RiskLevel.MEDIUM,
                0.6,
                "Người đang chạy",
                EventType.PERSON_RUNNING.value
            )

        if behavior_state.status == "standing_still":
            return (
                RiskLevel.LOW,
                0.2,
                "Người đã đứng lâu",
                EventType.PERSON_STANDING_LONG.value
            )

        return (
            RiskLevel.LOW,
            0.1,
            "Người có trạng thái bình thường",
            EventType.PERSON_DETECTED.value
        )
