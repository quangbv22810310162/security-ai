from objects.object_type import ObjectType
from settings.app_settings import AppSettings


class LoiteringAnalyzer:

    def __init__(self, thresholds=None):
        self.loitering_seconds = getattr(
            thresholds,
            "loitering_seconds",
            AppSettings.LOITERING_SECONDS
        )

    def analyze(self, behavior_state, tracked_object):

        if behavior_state.object_type != ObjectType.PERSON:
            return {
                "is_loitering": False
            }

        is_loitering = (
            behavior_state.in_restricted_zone
            and behavior_state.duration >= self.loitering_seconds
        )

        return {
            "is_loitering": is_loitering
        }
