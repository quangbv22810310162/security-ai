import math

from action_recognition.models import (
    ActionState,
    PoseObservation,
    TemporalActionState
)
from settings.app_settings import AppSettings


class FallAnalyzer:

    def __init__(self, thresholds=None):
        self.aspect_ratio_threshold = getattr(
            thresholds,
            "fall_aspect_ratio_threshold",
            AppSettings.FALL_ASPECT_RATIO_THRESHOLD
        )
        self.torso_angle_threshold = getattr(
            thresholds,
            "fall_torso_angle_threshold",
            AppSettings.FALL_TORSO_ANGLE_THRESHOLD
        )
        self.vertical_speed_threshold = getattr(
            thresholds,
            "fall_vertical_speed_threshold",
            AppSettings.FALL_VERTICAL_SPEED_THRESHOLD
        )
        self.confirmation_seconds = getattr(
            thresholds,
            "fall_confirmation_seconds",
            AppSettings.FALL_CONFIRMATION_SECONDS
        )
        self.drop_window_seconds = getattr(
            thresholds,
            "fall_drop_window_seconds",
            AppSettings.FALL_DROP_WINDOW_SECONDS
        )
        self.alert_hold_seconds = getattr(
            thresholds,
            "fall_alert_hold_seconds",
            AppSettings.FALL_ALERT_HOLD_SECONDS
        )
        self.lying_duration_seconds = max(
            0.1,
            getattr(
                thresholds,
                "lying_duration_seconds",
                AppSettings.LYING_DURATION_SECONDS
            )
        )
        self.lying_max_speed_threshold = getattr(
            thresholds,
            "lying_max_speed_threshold",
            AppSettings.LYING_MAX_SPEED_THRESHOLD
        )

    def analyze(
        self,
        behavior_state,
        pose: PoseObservation | None,
        temporal_state: TemporalActionState,
        now: float,
        frame_height: int
    ) -> ActionState:
        bbox_ratio = self._bbox_aspect_ratio(behavior_state.bbox)
        torso_angle = self._torso_angle(pose)
        vertical_speed = self._vertical_speed(
            behavior_state.center[1],
            temporal_state,
            now,
            frame_height
        )
        bbox_horizontal = bbox_ratio >= self.aspect_ratio_threshold
        pose_horizontal = (
            torso_angle is not None
            and torso_angle >= self.torso_angle_threshold
        )
        horizontal = bbox_horizontal or pose_horizontal
        rapid_drop = vertical_speed >= self.vertical_speed_threshold

        if rapid_drop:
            temporal_state.drop_detected_until = (
                now + self.drop_window_seconds
            )

        if horizontal:
            if temporal_state.horizontal_since is None:
                temporal_state.horizontal_since = now
        else:
            temporal_state.horizontal_since = None

        horizontal_duration = (
            now - temporal_state.horizontal_since
            if temporal_state.horizontal_since is not None
            else 0.0
        )
        shape_confidence = max(
            self._threshold_confidence(
                bbox_ratio,
                self.aspect_ratio_threshold
            ) if bbox_horizontal else 0.0,
            self._threshold_confidence(
                torso_angle,
                self.torso_angle_threshold
            ) if pose_horizontal else 0.0
        )
        drop_confidence = self._threshold_confidence(
            vertical_speed,
            self.vertical_speed_threshold
        ) if rapid_drop else 0.0
        recent_drop = (
            temporal_state.drop_detected_until > 0
            and now <= temporal_state.drop_detected_until
        )
        fall_confirmed = (
            horizontal
            and recent_drop
            and horizontal_duration >= self.confirmation_seconds
        )

        if fall_confirmed:
            temporal_state.fall_latched_until = (
                now + self.alert_hold_seconds
            )

        if (
            horizontal
            and horizontal_duration >= self.lying_duration_seconds
            and behavior_state.avg_speed <= self.lying_max_speed_threshold
        ):
            action = "lying_still"
            confidence = min(
                0.99,
                (shape_confidence * 0.7)
                + min(
                    1.0,
                    horizontal_duration / self.lying_duration_seconds
                ) * 0.3
            )
        elif fall_confirmed or (
            temporal_state.fall_latched_until > 0
            and now <= temporal_state.fall_latched_until
        ):
            action = "fall_detected"
            confidence = min(
                0.99,
                (shape_confidence * 0.6)
                + (drop_confidence * 0.4)
            )
        elif horizontal and recent_drop:
            action = "possible_fall"
            confidence = min(
                0.79,
                (shape_confidence * 0.65)
                + (drop_confidence * 0.35)
            )
        else:
            action = "normal"
            confidence = 0.0

        temporal_state.last_center_y = float(behavior_state.center[1])
        temporal_state.last_seen_at = now
        return ActionState(
            tracker_id=behavior_state.tracker_id,
            action=action,
            confidence=round(confidence, 4),
            duration=round(horizontal_duration, 3),
            pose_available=pose is not None,
            evidence={
                "bbox_aspect_ratio": round(bbox_ratio, 4),
                "torso_angle_degrees": (
                    round(torso_angle, 2)
                    if torso_angle is not None
                    else None
                ),
                "vertical_speed_frame_heights_per_second": round(
                    vertical_speed,
                    4
                ),
                "horizontal": horizontal,
                "rapid_drop": rapid_drop
            }
        )

    @staticmethod
    def _bbox_aspect_ratio(bbox):
        x1, y1, x2, y2 = bbox
        width = max(0.0, float(x2) - float(x1))
        height = max(1.0, float(y2) - float(y1))
        return width / height

    @staticmethod
    def _vertical_speed(center_y, state, now, frame_height):
        if (
            state.last_center_y is None
            or state.last_seen_at is None
            or now <= state.last_seen_at
            or frame_height <= 0
        ):
            return 0.0

        delta_y = float(center_y) - state.last_center_y
        delta_seconds = now - state.last_seen_at
        return max(0.0, delta_y / frame_height / delta_seconds)

    @staticmethod
    def _torso_angle(pose):
        if pose is None:
            return None

        shoulders = FallAnalyzer._midpoint(
            pose,
            "left_shoulder",
            "right_shoulder"
        )
        hips = FallAnalyzer._midpoint(
            pose,
            "left_hip",
            "right_hip"
        )

        if shoulders is None or hips is None:
            return None

        delta_x = hips[0] - shoulders[0]
        delta_y = hips[1] - shoulders[1]

        if abs(delta_x) + abs(delta_y) < 1e-6:
            return None

        return math.degrees(
            math.atan2(abs(delta_x), abs(delta_y))
        )

    @staticmethod
    def _midpoint(pose, left_name, right_name):
        left = pose.keypoints.get(left_name)
        right = pose.keypoints.get(right_name)

        if left is None or right is None:
            return None

        return (
            (left.x + right.x) / 2,
            (left.y + right.y) / 2
        )

    @staticmethod
    def _threshold_confidence(value, threshold):
        if value is None or threshold <= 0:
            return 0.0

        return min(1.0, max(0.0, float(value) / float(threshold)))
