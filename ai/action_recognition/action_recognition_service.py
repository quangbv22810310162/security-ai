import time
from copy import deepcopy

from action_recognition.fall_analyzer import FallAnalyzer
from action_recognition.models import TemporalActionState
from objects.object_type import ObjectType
from settings.app_settings import AppSettings


class ActionRecognitionService:

    def __init__(self, thresholds=None, clock=None):
        self.fall_analyzer = FallAnalyzer(thresholds)
        self.clock = clock or time.time
        self.states = {}
        self.last_behavior_states = {}
        self.state_ttl_seconds = 10.0
        self.missing_grace_seconds = max(
            0.0,
            getattr(
                thresholds,
                "action_missing_grace_seconds",
                AppSettings.ACTION_MISSING_GRACE_SECONDS
            )
        )

    def process(
        self,
        behavior_states,
        pose_observations=None,
        frame_shape=None,
        now=None
    ):
        now = self.clock() if now is None else float(now)
        frame_height = int(frame_shape[0]) if frame_shape else 1
        frame_width = int(frame_shape[1]) if frame_shape else 1
        poses = {
            pose.tracker_id: pose
            for pose in (pose_observations or [])
        }
        active_ids = set()

        for behavior_state in behavior_states:
            if behavior_state.object_type != ObjectType.PERSON:
                continue

            tracker_id = behavior_state.tracker_id
            active_ids.add(tracker_id)
            temporal_state = self.states.setdefault(
                tracker_id,
                TemporalActionState()
            )
            action_state = self.fall_analyzer.analyze(
                behavior_state,
                poses.get(tracker_id),
                temporal_state,
                now,
                frame_height,
                frame_width
            )
            temporal_state.last_detection_at = now
            self._apply_action_state(behavior_state, action_state)
            self.last_behavior_states[tracker_id] = deepcopy(
                behavior_state
            )

        behavior_states.extend(
            self._retain_missing_states(
                active_ids,
                now,
                frame_height,
                frame_width
            )
        )

        self._cleanup(active_ids, now)
        return behavior_states

    def _retain_missing_states(
        self,
        active_ids,
        now,
        frame_height,
        frame_width
    ):
        retained_states = []
        retained_actions = {
            "possible_fall",
            "fall_detected",
            "lying_still"
        }

        for tracker_id, temporal_state in self.states.items():
            if tracker_id in active_ids:
                continue

            last_detection_at = temporal_state.last_detection_at
            behavior_state = self.last_behavior_states.get(tracker_id)

            if (
                behavior_state is None
                or last_detection_at is None
                or now - last_detection_at > self.missing_grace_seconds
                or getattr(behavior_state, "action", "normal")
                not in retained_actions
            ):
                continue

            retained = deepcopy(behavior_state)
            retained.speed = 0.0
            retained.avg_speed = 0.0

            if hasattr(retained, "normalized_speed"):
                retained.normalized_speed = 0.0

            if hasattr(retained, "normalized_avg_speed"):
                retained.normalized_avg_speed = 0.0

            if hasattr(retained, "last_seen"):
                retained.last_seen = now

            if hasattr(retained, "first_seen"):
                retained.duration = max(
                    0.0,
                    now - retained.first_seen
                )

            action_state = self.fall_analyzer.analyze(
                retained,
                None,
                temporal_state,
                now,
                frame_height,
                frame_width
            )
            self._apply_action_state(retained, action_state)
            retained.action_evidence = {
                **retained.action_evidence,
                "retained_during_detection_gap": True,
                "detection_gap_seconds": round(
                    now - last_detection_at,
                    3
                )
            }

            if retained.action not in retained_actions:
                continue

            self.last_behavior_states[tracker_id] = deepcopy(retained)
            retained_states.append(retained)

        return retained_states

    @staticmethod
    def _apply_action_state(behavior_state, action_state):
        behavior_state.action = action_state.action
        behavior_state.action_confidence = action_state.confidence
        behavior_state.action_duration = action_state.duration
        behavior_state.pose_available = action_state.pose_available
        behavior_state.action_evidence = action_state.evidence

        if action_state.action in {"fall_detected", "lying_still"}:
            behavior_state.status = action_state.action

    def _cleanup(self, active_ids, now):
        for tracker_id, state in list(self.states.items()):
            if tracker_id in active_ids:
                continue

            if (
                state.last_detection_at is None
                or now - state.last_detection_at >= self.state_ttl_seconds
            ):
                self.states.pop(tracker_id, None)
                self.last_behavior_states.pop(tracker_id, None)
