from settings.app_settings import AppSettings


class ZoneAnalyzer:

    def __init__(self):
        self.restricted_zone = AppSettings.RESTRICTED_ZONE

    def analyze(self, behavior_state, tracked_object):
        center_x, center_y = behavior_state.center
        x1, y1, x2, y2 = self.restricted_zone

        in_zone = (
            x1 <= center_x <= x2
            and y1 <= center_y <= y2
        )

        return {
            "in_restricted_zone": in_zone
        }