import time

from action_recognition.fall_analyzer import FallAnalyzer
from action_recognition.models import TemporalActionState
from objects.object_type import ObjectType


class ActionRecognitionService:

    def __init__(self, thresholds=None, clock=None):
        self.fall_analyzer = FallAnalyzer(thresholds)
        self.clock = clock or time.time
        self.states = {}
        self.state_ttl_seconds = 10.0

    def process(
        self,
        behavior_states,
        pose_observations=None,
        frame_shape=None,
        now=None
    ):
        now = self.clock() if now is None else float(now)
        frame_height = int(frame_shape[0]) if frame_shape else 1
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
                frame_height
            )
            behavior_state.action = action_state.action
            behavior_state.action_confidence = action_state.confidence
            behavior_state.action_duration = action_state.duration
            behavior_state.pose_available = action_state.pose_available
            behavior_state.action_evidence = action_state.evidence

            if action_state.action in {"fall_detected", "lying_still"}:
                behavior_state.status = action_state.action

        self._cleanup(active_ids, now)
        return behavior_states

    def _cleanup(self, active_ids, now):
        for tracker_id, state in list(self.states.items()):
            if tracker_id in active_ids:
                continue

            if (
                state.last_seen_at is None
                or now - state.last_seen_at >= self.state_ttl_seconds
            ):
                self.states.pop(tracker_id, None)
