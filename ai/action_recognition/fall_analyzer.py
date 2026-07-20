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
        self.lying_motion_grace_seconds = max(
            0.0,
            getattr(
                thresholds,
                "lying_motion_grace_seconds",
                AppSettings.LYING_MOTION_GRACE_SECONDS
            )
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
        body_angle = self._body_angle(pose)
        vertical_speed = self._vertical_speed(
            behavior_state.center[1],
            temporal_state,
            now,
            frame_height
        )
        bbox_horizontal = bbox_ratio >= self.aspect_ratio_threshold
        pose_horizontal = (
            body_angle is not None
            and body_angle >= self.torso_angle_threshold
        )
        horizontal = bbox_horizontal or pose_horizontal
        rapid_drop = vertical_speed >= self.vertical_speed_threshold
        safe_lying_zone = bool(
            getattr(behavior_state, "in_safe_lying_zone", False)
        )
        motion_speed = float(
            getattr(
                behavior_state,
                "normalized_speed",
                getattr(
                    behavior_state,
                    "speed",
                    behavior_state.avg_speed
                )
            )
        )
        stationary = motion_speed <= self.lying_max_speed_threshold

        if safe_lying_zone and horizontal:
            temporal_state.horizontal_since = None
            temporal_state.stationary_since = None
            temporal_state.last_stationary_at = None
            temporal_state.drop_detected_until = 0.0
            temporal_state.fall_latched_until = 0.0
            temporal_state.last_center_y = float(
                behavior_state.center[1]
            )
            temporal_state.last_seen_at = now
            return ActionState(
                tracker_id=behavior_state.tracker_id,
                action="normal",
                confidence=0.0,
                duration=0.0,
                pose_available=pose is not None,
                evidence={
                    "bbox_aspect_ratio": round(bbox_ratio, 4),
                    "torso_angle_degrees": (
                        round(torso_angle, 2)
                        if torso_angle is not None
                        else None
                    ),
                    "body_angle_degrees": (
                        round(body_angle, 2)
                        if body_angle is not None
                        else None
                    ),
                    "vertical_speed_frame_heights_per_second": round(
                        vertical_speed,
                        4
                    ),
                    "horizontal": horizontal,
                    "rapid_drop": rapid_drop,
                    "stationary": stationary,
                    "safe_lying_zone": True,
                    "suppressed_by_safe_zone": True
                }
            )

        if rapid_drop:
            temporal_state.drop_detected_until = (
                now + self.drop_window_seconds
            )

        if horizontal:
            if temporal_state.horizontal_since is None:
                temporal_state.horizontal_since = now
        else:
            temporal_state.horizontal_since = None
            temporal_state.stationary_since = None
            temporal_state.last_stationary_at = None

        if horizontal and stationary:
            if temporal_state.stationary_since is None:
                temporal_state.stationary_since = now
            temporal_state.last_stationary_at = now
        elif (
            not horizontal
            or temporal_state.last_stationary_at is None
            or now - temporal_state.last_stationary_at
            > self.lying_motion_grace_seconds
        ):
            temporal_state.stationary_since = None

        horizontal_duration = (
            now - temporal_state.horizontal_since
            if temporal_state.horizontal_since is not None
            else 0.0
        )
        stationary_duration = (
            now - temporal_state.stationary_since
            if temporal_state.stationary_since is not None
            else 0.0
        )
        shape_confidence = max(
            self._threshold_confidence(
                bbox_ratio,
                self.aspect_ratio_threshold
            ) if bbox_horizontal else 0.0,
            self._threshold_confidence(
                body_angle,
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
            and horizontal_duration + 1e-9 >= self.confirmation_seconds
        )

        if fall_confirmed:
            temporal_state.fall_latched_until = (
                now + self.alert_hold_seconds
            )

        if (
            horizontal
            and stationary_duration + 1e-9
            >= self.lying_duration_seconds
        ):
            action = "lying_still"
            confidence = min(
                0.99,
                (shape_confidence * 0.7)
                + min(
                    1.0,
                    stationary_duration / self.lying_duration_seconds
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
            duration=round(
                stationary_duration
                if action == "lying_still"
                else horizontal_duration,
                3
            ),
            pose_available=pose is not None,
            evidence={
                "bbox_aspect_ratio": round(bbox_ratio, 4),
                "torso_angle_degrees": (
                    round(torso_angle, 2)
                    if torso_angle is not None
                    else None
                ),
                "body_angle_degrees": (
                    round(body_angle, 2)
                    if body_angle is not None
                    else None
                ),
                "vertical_speed_frame_heights_per_second": round(
                    vertical_speed,
                    4
                ),
                "horizontal": horizontal,
                "rapid_drop": rapid_drop,
                "stationary": stationary,
                "safe_lying_zone": safe_lying_zone,
                "suppressed_by_safe_zone": False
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

        return FallAnalyzer._segment_angle(
            shoulders,
            hips
        )

    @staticmethod
    def _body_angle(pose):
        if pose is None:
            return None

        shoulders = FallAnalyzer._midpoint(
            pose,
            "left_shoulder",
            "right_shoulder"
        )
        lower_body = (
            FallAnalyzer._midpoint(
                pose,
                "left_ankle",
                "right_ankle"
            )
            or FallAnalyzer._midpoint(
                pose,
                "left_knee",
                "right_knee"
            )
            or FallAnalyzer._midpoint(
                pose,
                "left_hip",
                "right_hip"
            )
        )
        return FallAnalyzer._segment_angle(
            shoulders,
            lower_body
        )

    @staticmethod
    def _midpoint(pose, left_name, right_name):
        left = pose.keypoints.get(left_name)
        right = pose.keypoints.get(right_name)
        points = [
            point
            for point in (left, right)
            if point is not None
        ]

        if not points:
            return None

        return (
            sum(point.x for point in points) / len(points),
            sum(point.y for point in points) / len(points)
        )

    @staticmethod
    def _segment_angle(first, second):
        if first is None or second is None:
            return None

        delta_x = second[0] - first[0]
        delta_y = second[1] - first[1]

        if abs(delta_x) + abs(delta_y) < 1e-6:
            return None

        return math.degrees(
            math.atan2(abs(delta_x), abs(delta_y))
        )

    @staticmethod
    def _threshold_confidence(value, threshold):
        if value is None or threshold <= 0:
            return 0.0

        return min(1.0, max(0.0, float(value) / float(threshold)))
