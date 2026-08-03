import math

from action_recognition.models import (
    ActionState,
    PoseObservation,
    TemporalActionState
)
from behavior.bbox_geometry import assess_bbox_quality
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
        self.strong_drop_speed_threshold = max(
            self.vertical_speed_threshold,
            getattr(
                thresholds,
                "fall_strong_drop_speed_threshold",
                AppSettings.FALL_STRONG_DROP_SPEED_THRESHOLD
            )
        )
        self.upright_transition_seconds = max(
            0.1,
            getattr(
                thresholds,
                "fall_upright_transition_seconds",
                AppSettings.FALL_UPRIGHT_TRANSITION_SECONDS
            )
        )
        self.confirmation_seconds = getattr(
            thresholds,
            "fall_confirmation_seconds",
            AppSettings.FALL_CONFIRMATION_SECONDS
        )
        self.impact_confirmation_window_seconds = max(
            self.confirmation_seconds,
            getattr(
                thresholds,
                "fall_impact_confirmation_window_seconds",
                AppSettings.FALL_IMPACT_CONFIRMATION_WINDOW_SECONDS
            )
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
        self.bbox_edge_margin_ratio = getattr(
            thresholds,
            "person_bbox_edge_margin_ratio",
            AppSettings.PERSON_BBOX_EDGE_MARGIN_RATIO
        )
        self.bbox_max_area_ratio = getattr(
            thresholds,
            "person_bbox_max_area_ratio",
            AppSettings.PERSON_BBOX_MAX_AREA_RATIO
        )

    def analyze(
        self,
        behavior_state,
        pose: PoseObservation | None,
        temporal_state: TemporalActionState,
        now: float,
        frame_height: int,
        frame_width: int | None = None
    ) -> ActionState:
        bbox_quality = assess_bbox_quality(
            behavior_state.bbox,
            frame_width,
            frame_height,
            self.bbox_edge_margin_ratio,
            self.bbox_max_area_ratio
        )
        bbox_ratio = bbox_quality.aspect_ratio
        torso_angle = self._torso_angle(pose)
        body_angle = self._body_angle(pose)
        vertical_speed = self._vertical_speed(
            behavior_state.center[1],
            temporal_state,
            now,
            frame_height
        )
        raw_bbox_horizontal = (
            bbox_ratio >= self.aspect_ratio_threshold
        )
        upright_bbox_threshold = min(
            0.85,
            self.aspect_ratio_threshold * 0.75
        )
        upright = (
            bbox_quality.reliable
            and bbox_ratio <= upright_bbox_threshold
        ) or (
            body_angle is not None
            and body_angle <= self.torso_angle_threshold * 0.55
        )

        if upright:
            temporal_state.upright_seen_at = now

        recent_upright = (
            temporal_state.upright_seen_at is not None
            and now - temporal_state.upright_seen_at
            <= self.upright_transition_seconds
        )
        rapid_drop = vertical_speed >= self.vertical_speed_threshold
        strong_drop = (
            vertical_speed >= self.strong_drop_speed_threshold
        )

        if rapid_drop:
            temporal_state.drop_detected_until = (
                now + self.drop_window_seconds
            )

        if strong_drop:
            temporal_state.strong_drop_detected_until = (
                now + self.drop_window_seconds
            )
            temporal_state.strong_drop_seen_at = now

        recent_drop = (
            temporal_state.drop_detected_until > 0
            and now <= temporal_state.drop_detected_until
        )
        recent_strong_drop = (
            temporal_state.strong_drop_detected_until > 0
            and now <= temporal_state.strong_drop_detected_until
        )
        impact_confirmation_open = (
            temporal_state.strong_drop_seen_at is not None
            and now - temporal_state.strong_drop_seen_at
            <= self.impact_confirmation_window_seconds
        )

        if (
            upright
            and not recent_drop
            and now > temporal_state.fall_latched_until
        ):
            temporal_state.fall_announced = False
        clipped_horizontal_continuation = (
            raw_bbox_horizontal
            and temporal_state.horizontal_since is not None
        )
        clipped_bbox_horizontal = (
            raw_bbox_horizontal
            and bbox_quality.area_ratio <= self.bbox_max_area_ratio
            and (
                recent_strong_drop
                or clipped_horizontal_continuation
            )
        )
        bbox_horizontal = (
            raw_bbox_horizontal
            and (
                bbox_quality.reliable
                or clipped_bbox_horizontal
            )
        )
        pose_horizontal = (
            body_angle is not None
            and body_angle >= self.torso_angle_threshold
            and self._has_lower_body_support(pose)
        )
        horizontal = bbox_horizontal or pose_horizontal
        safe_lying_zone = bool(
            getattr(behavior_state, "in_safe_lying_zone", False)
        )
        on_support_surface = bool(
            getattr(behavior_state, "on_support_surface", False)
        )
        supported_rest = (
            on_support_surface
            and horizontal
            and not strong_drop
            and not recent_strong_drop
            and not temporal_state.fall_announced
        )
        horizontal_before_strong_drop = (
            temporal_state.horizontal_since is not None
            and temporal_state.horizontal_since < now
        )
        impact_edge_candidate = (
            recent_strong_drop
            and impact_confirmation_open
            and recent_upright
            and not horizontal_before_strong_drop
            and bbox_quality.clipped_bottom
            and bbox_quality.area_ratio <= self.bbox_max_area_ratio
            and bbox_ratio >= self.aspect_ratio_threshold * 0.6
            and not on_support_surface
        )

        if impact_edge_candidate:
            if temporal_state.impact_candidate_since is None:
                temporal_state.impact_candidate_since = now
        else:
            temporal_state.impact_candidate_since = None

        impact_edge_duration = (
            now - temporal_state.impact_candidate_since
            if temporal_state.impact_candidate_since is not None
            else 0.0
        )
        impact_edge_confirmed = (
            impact_edge_candidate
            and impact_edge_duration + 1e-9
            >= self.confirmation_seconds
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

        if (safe_lying_zone or supported_rest) and horizontal:
            temporal_state.horizontal_since = None
            temporal_state.stationary_since = None
            temporal_state.last_stationary_at = None
            temporal_state.drop_detected_until = 0.0
            temporal_state.strong_drop_detected_until = 0.0
            temporal_state.strong_drop_seen_at = None
            temporal_state.impact_candidate_since = None
            temporal_state.fall_latched_until = 0.0
            temporal_state.fall_announced = False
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
                    "bbox_area_ratio": round(
                        bbox_quality.area_ratio,
                        4
                    ),
                    "bbox_clipped": bbox_quality.clipped,
                    "bbox_reliable": bbox_quality.reliable,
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
                    "recent_upright": recent_upright,
                    "rapid_drop": rapid_drop,
                    "strong_drop": strong_drop,
                    "on_support_surface": on_support_surface,
                    "support_surface_type": getattr(
                        behavior_state,
                        "support_surface_type",
                        None
                    ),
                    "support_overlap_ratio": getattr(
                        behavior_state,
                        "support_overlap_ratio",
                        0.0
                    ),
                    "stationary": stationary,
                    "safe_lying_zone": safe_lying_zone,
                    "suppressed_by_safe_zone": safe_lying_zone,
                    "suppressed_by_support_surface": supported_rest
                }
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
        edge_shape_confidence = self._threshold_confidence(
            bbox_ratio,
            self.aspect_ratio_threshold * 0.6
        )
        shape_confidence = max(
            shape_confidence,
            edge_shape_confidence if impact_edge_candidate else 0.0
        )
        drop_confidence = max(
            self._threshold_confidence(
                vertical_speed,
                self.vertical_speed_threshold
            ) if rapid_drop else 0.0,
            0.9 if recent_strong_drop else 0.0
        )
        fall_confirmed = (
            horizontal
            and recent_drop
            and recent_upright
            and horizontal_duration + 1e-9 >= self.confirmation_seconds
        ) or impact_edge_confirmed

        if fall_confirmed:
            temporal_state.fall_latched_until = (
                now + self.alert_hold_seconds
            )

        new_fall = fall_confirmed and not temporal_state.fall_announced

        if new_fall:
            temporal_state.fall_announced = True

        if new_fall:
            action = "fall_detected"
            confidence = min(
                0.99,
                (shape_confidence * 0.6)
                + (drop_confidence * 0.4)
            )
        elif (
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
        elif (
            horizontal
            and recent_drop
            and recent_upright
        ) or impact_edge_candidate:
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
                else max(horizontal_duration, impact_edge_duration),
                3
            ),
            pose_available=pose is not None,
            evidence={
                "bbox_aspect_ratio": round(bbox_ratio, 4),
                "bbox_area_ratio": round(
                    bbox_quality.area_ratio,
                    4
                ),
                "bbox_clipped": bbox_quality.clipped,
                "bbox_clipped_left": bbox_quality.clipped_left,
                "bbox_clipped_right": bbox_quality.clipped_right,
                "bbox_clipped_top": bbox_quality.clipped_top,
                "bbox_clipped_bottom": bbox_quality.clipped_bottom,
                "bbox_reliable": bbox_quality.reliable,
                "raw_bbox_horizontal": raw_bbox_horizontal,
                "clipped_bbox_horizontal": clipped_bbox_horizontal,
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
                "upright": upright,
                "recent_upright": recent_upright,
                "rapid_drop": rapid_drop,
                "strong_drop": strong_drop,
                "recent_strong_drop": recent_strong_drop,
                "impact_edge_candidate": impact_edge_candidate,
                "impact_edge_confirmed": impact_edge_confirmed,
                "impact_confirmation_open": impact_confirmation_open,
                "new_fall": new_fall,
                "horizontal_before_strong_drop": (
                    horizontal_before_strong_drop
                ),
                "stationary": stationary,
                "on_support_surface": on_support_surface,
                "support_surface_type": getattr(
                    behavior_state,
                    "support_surface_type",
                    None
                ),
                "support_overlap_ratio": getattr(
                    behavior_state,
                    "support_overlap_ratio",
                    0.0
                ),
                "safe_lying_zone": safe_lying_zone,
                "suppressed_by_safe_zone": False,
                "suppressed_by_support_surface": False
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
    def _has_lower_body_support(pose):
        if pose is None:
            return False

        return any(
            name in pose.keypoints
            for name in (
                "left_knee",
                "right_knee",
                "left_ankle",
                "right_ankle"
            )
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
