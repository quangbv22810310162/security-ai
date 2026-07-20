from objects.object_type import ObjectType
from settings.app_settings import AppSettings


class MotionAnalyzer:

    def __init__(self, thresholds=None):
        self.frame_width = None
        self.reference_width = max(
            1.0,
            float(
                getattr(
                    thresholds,
                    "motion_reference_width",
                    AppSettings.MOTION_REFERENCE_WIDTH
                )
            )
        )
        self.running_speed_threshold = getattr(
            thresholds,
            "running_speed_threshold",
            AppSettings.RUNNING_SPEED_THRESHOLD
        )
        self.standing_speed_threshold = getattr(
            thresholds,
            "standing_speed_threshold",
            AppSettings.STANDING_SPEED_THRESHOLD
        )
        self.standing_duration_seconds = getattr(
            thresholds,
            "standing_duration_seconds",
            AppSettings.STANDING_DURATION_SECONDS
        )

    def set_frame_shape(self, frame_shape):
        self.frame_width = (
            int(frame_shape[1])
            if frame_shape and len(frame_shape) >= 2
            else None
        )

    def analyze(self, behavior_state, tracked_object):

        if behavior_state.object_type != ObjectType.PERSON:
            return {
                "status": "object_detected"
            }

        motion_scale = (
            self.reference_width / self.frame_width
            if self.frame_width and self.frame_width > 0
            else 1.0
        )
        normalized_speed = behavior_state.speed * motion_scale
        normalized_avg_speed = behavior_state.avg_speed * motion_scale
        duration = behavior_state.duration

        if normalized_avg_speed > self.running_speed_threshold:
            tracked_object.running_count += 1
        else:
            tracked_object.running_count = 0

        if (
            normalized_avg_speed < self.standing_speed_threshold
            and duration > self.standing_duration_seconds
        ):
            tracked_object.standing_count += 1
        else:
            tracked_object.standing_count = 0

        if tracked_object.running_count >= 5:
            status = "running"
        elif tracked_object.standing_count >= 30:
            status = "standing_still"
        else:
            status = "normal"

        return {
            "status": status,
            "running_count": tracked_object.running_count,
            "standing_count": tracked_object.standing_count,
            "normalized_speed": normalized_speed,
            "normalized_avg_speed": normalized_avg_speed,
            "motion_scale": motion_scale
        }
