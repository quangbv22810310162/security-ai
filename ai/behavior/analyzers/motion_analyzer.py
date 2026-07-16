from objects.object_type import ObjectType
from settings.app_settings import AppSettings


class MotionAnalyzer:

    def analyze(self, behavior_state, tracked_object):

        if behavior_state.object_type != ObjectType.PERSON:
            return {
                "status": "object_detected"
            }

        avg_speed = behavior_state.avg_speed
        duration = behavior_state.duration

        if avg_speed > AppSettings.RUNNING_SPEED_THRESHOLD:
            tracked_object.running_count += 1
        else:
            tracked_object.running_count = 0

        if (
            avg_speed < AppSettings.STANDING_SPEED_THRESHOLD
            and duration > AppSettings.STANDING_DURATION_SECONDS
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