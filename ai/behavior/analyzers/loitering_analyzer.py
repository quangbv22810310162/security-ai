from objects.object_type import ObjectType
from settings.app_settings import AppSettings


class LoiteringAnalyzer:

    def analyze(self, behavior_state, tracked_object):

        if behavior_state.object_type != ObjectType.PERSON:
            return {
                "is_loitering": False
            }

        is_loitering = (
            behavior_state.in_restricted_zone
            and behavior_state.duration >= AppSettings.LOITERING_SECONDS
        )

        return {
            "is_loitering": is_loitering
        }