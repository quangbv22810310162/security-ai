from objects.object_type import ObjectType
from settings.app_settings import AppSettings


class MotionAnalyzer:

    def __init__(self, thresholds=None):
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

    def analyze(self, behavior_state, tracked_object):

        if behavior_state.object_type != ObjectType.PERSON:
            return {
                "status": "object_detected"
            }

        avg_speed = behavior_state.avg_speed
        duration = behavior_state.duration

        if avg_speed > self.running_speed_threshold:
            tracked_object.running_count += 1
        else:
            tracked_object.running_count = 0

        if (
            avg_speed < self.standing_speed_threshold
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
            "standing_count": tracked_object.standing_count
        }
