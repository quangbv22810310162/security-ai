from types import SimpleNamespace

from action_recognition.action_recognition_service import (
    ActionRecognitionService
)
from action_recognition.pose_estimator import PoseEstimator
from behavior.behavior_service import BehaviorService
from detection.detector import Detector
from detection.inference import Inference
from events.event_service import EventService
from object_manager.object_manager import ObjectManager
from risk.risk_service import RiskService
from settings.app_settings import AppSettings
from tracking.tracking_service import TrackingService


class EvaluationPipeline:

    def __init__(
        self,
        camera_id,
        zones,
        thresholds,
        monitored_events
    ):
        profile = SimpleNamespace(
            motion_reference_width=float(
                thresholds.get(
                    "motion_reference_width",
                    AppSettings.MOTION_REFERENCE_WIDTH
                )
            ),
            confidence=float(
                thresholds.get("confidence", AppSettings.CONFIDENCE)
            ),
            running_speed_threshold=float(
                thresholds.get(
                    "running_speed_threshold",
                    AppSettings.RUNNING_SPEED_THRESHOLD
                )
            ),
            standing_speed_threshold=float(
                thresholds.get(
                    "standing_speed_threshold",
                    AppSettings.STANDING_SPEED_THRESHOLD
                )
            ),
            standing_duration_seconds=float(
                thresholds.get(
                    "standing_duration_seconds",
                    AppSettings.STANDING_DURATION_SECONDS
                )
            ),
            support_surface_overlap_ratio=float(
                thresholds.get(
                    "support_surface_overlap_ratio",
                    AppSettings.SUPPORT_SURFACE_OVERLAP_RATIO
                )
            ),
            support_surface_confirmation_seconds=float(
                thresholds.get(
                    "support_surface_confirmation_seconds",
                    AppSettings.SUPPORT_SURFACE_CONFIRMATION_SECONDS
                )
            ),
            support_surface_missing_grace_seconds=float(
                thresholds.get(
                    "support_surface_missing_grace_seconds",
                    AppSettings.SUPPORT_SURFACE_MISSING_GRACE_SECONDS
                )
            ),
            loitering_seconds=float(
                thresholds.get(
                    "loitering_seconds",
                    AppSettings.LOITERING_SECONDS
                )
            ),
            fall_aspect_ratio_threshold=float(
                thresholds.get(
                    "fall_aspect_ratio_threshold",
                    AppSettings.FALL_ASPECT_RATIO_THRESHOLD
                )
            ),
            fall_torso_angle_threshold=float(
                thresholds.get(
                    "fall_torso_angle_threshold",
                    AppSettings.FALL_TORSO_ANGLE_THRESHOLD
                )
            ),
            fall_vertical_speed_threshold=float(
                thresholds.get(
                    "fall_vertical_speed_threshold",
                    AppSettings.FALL_VERTICAL_SPEED_THRESHOLD
                )
            ),
            fall_strong_drop_speed_threshold=float(
                thresholds.get(
                    "fall_strong_drop_speed_threshold",
                    AppSettings.FALL_STRONG_DROP_SPEED_THRESHOLD
                )
            ),
            fall_upright_transition_seconds=float(
                thresholds.get(
                    "fall_upright_transition_seconds",
                    AppSettings.FALL_UPRIGHT_TRANSITION_SECONDS
                )
            ),
            fall_impact_confirmation_window_seconds=float(
                thresholds.get(
                    "fall_impact_confirmation_window_seconds",
                    AppSettings.FALL_IMPACT_CONFIRMATION_WINDOW_SECONDS
                )
            ),
            fall_confirmation_seconds=float(
                thresholds.get(
                    "fall_confirmation_seconds",
                    AppSettings.FALL_CONFIRMATION_SECONDS
                )
            ),
            fall_drop_window_seconds=float(
                thresholds.get(
                    "fall_drop_window_seconds",
                    AppSettings.FALL_DROP_WINDOW_SECONDS
                )
            ),
            fall_alert_hold_seconds=float(
                thresholds.get(
                    "fall_alert_hold_seconds",
                    AppSettings.FALL_ALERT_HOLD_SECONDS
                )
            ),
            lying_duration_seconds=float(
                thresholds.get(
                    "lying_duration_seconds",
                    AppSettings.LYING_DURATION_SECONDS
                )
            ),
            lying_max_speed_threshold=float(
                thresholds.get(
                    "lying_max_speed_threshold",
                    AppSettings.LYING_MAX_SPEED_THRESHOLD
                )
            ),
            lying_motion_grace_seconds=float(
                thresholds.get(
                    "lying_motion_grace_seconds",
                    AppSettings.LYING_MOTION_GRACE_SECONDS
                )
            ),
            action_missing_grace_seconds=float(
                thresholds.get(
                    "action_missing_grace_seconds",
                    AppSettings.ACTION_MISSING_GRACE_SECONDS
                )
            )
        )
        zone_provider = _EvaluationZoneProvider(camera_id, zones)
        self.inference = Inference(
            Detector(),
            confidence=profile.confidence
        )
        self.tracking = TrackingService()
        self.objects = ObjectManager()
        self.behavior = BehaviorService(
            camera_id,
            zone_provider,
            profile
        )
        self.pose = PoseEstimator(
            enabled=bool(
                thresholds.get("pose_enabled", AppSettings.POSE_ENABLED)
            )
        )
        self.actions = ActionRecognitionService(profile)
        self.risk = RiskService()
        self.events = EventService()
        self.monitored_events = set(monitored_events)
        self.previous_event_by_tracker = {}
        self.last_emitted_at_by_tracker_event = {}
        self.event_cooldown_seconds = float(
            thresholds.get("evaluation_event_cooldown_seconds", 3)
        )

    def process(self, frame, timestamp):
        detections = self.inference.run(frame)
        tracked_detections = self.tracking.process(detections)
        tracked_objects = self.objects.update(
            tracked_detections,
            current_time=timestamp
        )
        behavior_states = self.behavior.process(
            tracked_objects,
            frame.shape,
            now=timestamp
        )
        pose_observations = self.pose.estimate(frame, tracked_objects)
        behavior_states = self.actions.process(
            behavior_states,
            pose_observations,
            frame.shape,
            now=timestamp
        )
        risk_states = self.risk.process(behavior_states)
        events = self.events.process(behavior_states)
        risk_by_tracker = {
            risk.tracker_id: risk.risk_level.value
            for risk in risk_states
        }
        observations = []
        active_trackers = set()

        for event in events:
            tracker_id = event.tracker_id
            event_name = event.event_type.value
            active_trackers.add(tracker_id)

            if event_name not in self.monitored_events:
                self.previous_event_by_tracker[tracker_id] = event_name
                continue

            if self.previous_event_by_tracker.get(tracker_id) == event_name:
                continue

            event_key = (tracker_id, event_name)
            last_emitted_at = self.last_emitted_at_by_tracker_event.get(
                event_key
            )

            if (
                last_emitted_at is not None
                and timestamp - last_emitted_at
                < self.event_cooldown_seconds
            ):
                self.previous_event_by_tracker[tracker_id] = event_name
                continue

            observations.append(
                {
                    "event": event_name,
                    "timestamp": timestamp,
                    "risk": risk_by_tracker.get(tracker_id),
                    "tracker_id": tracker_id
                }
            )
            self.last_emitted_at_by_tracker_event[event_key] = timestamp
            self.previous_event_by_tracker[tracker_id] = event_name

        for tracker_id in set(self.previous_event_by_tracker) - active_trackers:
            self.previous_event_by_tracker.pop(tracker_id, None)

        return observations


class _EvaluationZoneProvider:

    def __init__(self, camera_id, zones):
        self.camera_id = camera_id
        self.zones = zones

    def get(self, camera_id):
        if camera_id != self.camera_id:
            return []

        return self.zones
