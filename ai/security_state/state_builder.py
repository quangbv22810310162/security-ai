import time

from security_state.security_state import SecurityState


class StateBuilder:

    def build(
        self,
        behavior_states,
        events,
        risk_states,
        alerts,
        decisions,
        officer_response,
        timeline_items=None,
        snapshot_path=None,
        camera_id=None,
        camera_name=None,
        frame_shape=None
    ):
        risk_by_id = {
            risk.tracker_id: risk
            for risk in risk_states
        }

        objects = []

        for state in behavior_states:
            risk = risk_by_id.get(state.tracker_id)

            objects.append({
                "tracker_id": state.tracker_id,
                "object_type": state.object_type.value,
                "status": state.status,
                "confidence": round(state.confidence, 2),
                "duration": round(state.duration, 1),
                "speed": round(state.speed, 1),
                "avg_speed": round(state.avg_speed, 1),
                "normalized_speed": round(
                    getattr(state, "normalized_speed", state.speed),
                    1
                ),
                "normalized_avg_speed": round(
                    getattr(
                        state,
                        "normalized_avg_speed",
                        state.avg_speed
                    ),
                    1
                ),
                "motion_scale": round(
                    getattr(state, "motion_scale", 1.0),
                    4
                ),
                "risk_level": (
                    risk.risk_level.value
                    if risk
                    else "none"
                ),
                "in_restricted_zone": state.in_restricted_zone,
                "in_safe_lying_zone": getattr(
                    state,
                    "in_safe_lying_zone",
                    False
                ),
                "is_loitering": state.is_loitering,
                "in_climb_zone": getattr(state, "in_climb_zone", False),
                "wrong_way": getattr(state, "wrong_way", False),
                "crowd_detected": getattr(
                    state,
                    "crowd_detected",
                    False
                ),
                "crowd_size": getattr(state, "crowd_size", 0),
                "unattended_object": getattr(
                    state,
                    "unattended_object",
                    False
                ),
                "unattended_duration": round(
                    getattr(state, "unattended_duration", 0.0),
                    1
                ),
                "suspected_fight": getattr(
                    state,
                    "suspected_fight",
                    False
                ),
                "suspected_climbing": getattr(
                    state,
                    "suspected_climbing",
                    False
                ),
                "action": getattr(state, "action", "normal"),
                "action_confidence": round(
                    getattr(state, "action_confidence", 0.0),
                    2
                ),
                "action_duration": round(
                    getattr(state, "action_duration", 0.0),
                    1
                ),
                "pose_available": getattr(
                    state,
                    "pose_available",
                    False
                ),
                "action_evidence": getattr(
                    state,
                    "action_evidence",
                    {}
                ),
                "bbox": [
                    round(float(value), 1)
                    for value in getattr(state, "bbox", (0, 0, 0, 0))
                ]
            })

        event_items = [
            {
                "tracker_id": event.tracker_id,
                "event_type": event.event_type.value,
                "object_type": event.object_type.value,
                "message": event.message,
                "duration": round(event.duration, 1)
            }
            for event in events
        ]

        risk_items = [
            {
                "tracker_id": risk.tracker_id,
                "object_type": risk.object_type.value,
                "risk_level": risk.risk_level.value,
                "score": risk.score,
                "reason": risk.reason,
                "event_type": getattr(risk, "event_type", "unknown")
            }
            for risk in risk_states
        ]

        alert_items = [
            {
                "tracker_id": alert.tracker_id,
                "object_type": alert.object_type,
                "risk_level": alert.risk_level,
                "score": alert.score,
                "reason": alert.reason,
                "timestamp": alert.timestamp,
                "status": alert.status.value,
                "event_type": getattr(alert, "event_type", "unknown")
            }
            for alert in alerts
        ]

        decision_items = [
            {
                "tracker_id": decision.tracker_id,
                "object_type": decision.object_type,
                "risk_level": decision.risk_level,
                "action": decision.action,
                "reason": decision.reason
            }
            for decision in decisions
        ]

        stats = {
            "timestamp": time.time(),
            "active_objects": len(behavior_states),
            "persons": sum(
                1
                for item in behavior_states
                if item.object_type.value == "person"
            ),
            "animals": sum(
                1
                for item in behavior_states
                if item.object_type.value
                in ["cat", "dog", "animal"]
            ),
            "high_risk": sum(
                1
                for item in risk_states
                if item.risk_level.value in {"high", "critical"}
            ),
            "critical_risk": sum(
                1
                for item in risk_states
                if item.risk_level.value == "critical"
            ),
            "medium_risk": sum(
                1
                for item in risk_states
                if item.risk_level.value == "medium"
            ),
            "alerts_in_frame": len(alerts),
            "falls": sum(
                1
                for item in behavior_states
                if getattr(item, "action", "normal") == "fall_detected"
            ),
            "lying_people": sum(
                1
                for item in behavior_states
                if getattr(item, "action", "normal") == "lying_still"
            ),
            "wrong_way": sum(
                1
                for item in behavior_states
                if getattr(item, "wrong_way", False)
            ),
            "crowds": int(any(
                getattr(item, "crowd_detected", False)
                for item in behavior_states
            )),
            "unattended_objects": sum(
                1
                for item in behavior_states
                if getattr(item, "unattended_object", False)
            ),
            "possible_fights": int(any(
                getattr(item, "suspected_fight", False)
                for item in behavior_states
            )),
            "possible_climbing": sum(
                1
                for item in behavior_states
                if getattr(item, "suspected_climbing", False)
            ),
            "frame_width": (
                int(frame_shape[1])
                if frame_shape is not None and len(frame_shape) >= 2
                else None
            ),
            "frame_height": (
                int(frame_shape[0])
                if frame_shape is not None and len(frame_shape) >= 2
                else None
            )
        }

        officer = {
            "risk_level": officer_response.risk_level,
            "summary": officer_response.summary,
            "recommendation": officer_response.recommendation
        }

        timeline = (
            timeline_items
            if timeline_items is not None
            else alert_items
        )

        return SecurityState(
            stats=stats,
            objects=objects,
            events=event_items,
            risks=risk_items,
            alerts=alert_items,
            decisions=decision_items,
            officer=officer,
            timeline=timeline,
            snapshot_path=snapshot_path,
            camera_id=camera_id,
            camera_name=camera_name
        )
