from objects.object_type import ObjectType
from risk.risk_level import RiskLevel
from risk.risk_state import RiskState


class ObjectRiskAnalyzer:

    def analyze(self, behavior_state) -> RiskState:
        risk_level = RiskLevel.NONE
        score = 0.0
        reason = "No risk"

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
                    "Person is lying still for "
                    f"{action_duration:.1f} seconds"
                )

            elif action == "fall_detected":
                risk_level = RiskLevel.HIGH
                score = 0.9
                reason = "Person fall detected"

            elif behavior_state.in_restricted_zone:
                risk_level = RiskLevel.HIGH
                score = 0.8
                reason = "Person entered restricted zone"

            elif behavior_state.status == "running":
                risk_level = RiskLevel.MEDIUM
                score = 0.6
                reason = "Person is running"

            elif behavior_state.status == "standing_still":
                risk_level = RiskLevel.LOW
                score = 0.2
                reason = "Person standing for a long time"

            else:
                risk_level = RiskLevel.LOW
                score = 0.1
                reason = "Normal person"

        elif behavior_state.object_type in [
            ObjectType.CAT,
            ObjectType.DOG,
            ObjectType.ANIMAL
        ]:
            risk_level = RiskLevel.NONE
            score = 0.0
            reason = "Animal detected"

        elif behavior_state.object_type in [
            ObjectType.BACKPACK,
            ObjectType.BAG,
            ObjectType.SUITCASE
        ]:
            risk_level = RiskLevel.LOW
            score = 0.3
            reason = "Bag detected"

        elif behavior_state.object_type in [
            ObjectType.KNIFE,
            ObjectType.GUN,
            ObjectType.WEAPON
        ]:
            risk_level = RiskLevel.HIGH
            score = 0.9
            reason = "Weapon detected"

        return RiskState(
            tracker_id=behavior_state.tracker_id,
            object_type=behavior_state.object_type,
            status=behavior_state.status,
            risk_level=risk_level,
            score=score,
            reason=reason
        )
