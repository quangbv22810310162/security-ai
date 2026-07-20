from settings.app_settings import AppSettings


class ZoneAnalyzer:

    def __init__(self, camera_id=None, zone_provider=None):
        self.camera_id = camera_id
        self.zone_provider = zone_provider
        self.restricted_zone = AppSettings.RESTRICTED_ZONE
        self.frame_width = None
        self.frame_height = None

    def set_frame_shape(self, frame_shape):
        if frame_shape is None or len(frame_shape) < 2:
            self.frame_width = None
            self.frame_height = None
            return

        self.frame_height = frame_shape[0]
        self.frame_width = frame_shape[1]

    def analyze(self, behavior_state, tracked_object):
        center_x, center_y = behavior_state.center

        if self.zone_provider is not None:
            return {
                "in_restricted_zone": self._inside_configured_zone(
                    center_x,
                    center_y,
                    "restricted"
                ),
                "in_safe_lying_zone": self._inside_configured_zone(
                    center_x,
                    center_y,
                    "safe_lying"
                ),
                "in_climb_zone": self._inside_configured_zone(
                    center_x,
                    center_y,
                    "climb"
                )
            }

        x1, y1, x2, y2 = self.restricted_zone

        in_zone = (
            x1 <= center_x <= x2
            and y1 <= center_y <= y2
        )

        return {
            "in_restricted_zone": in_zone,
            "in_safe_lying_zone": False,
            "in_climb_zone": False
        }

    def _inside_configured_zone(self, center_x, center_y, zone_type):
        if not self.frame_width or not self.frame_height:
            return False

        point = (
            center_x / self.frame_width,
            center_y / self.frame_height
        )

        return any(
            self._point_in_polygon(point, zone["points"])
            for zone in self.zone_provider.get(self.camera_id)
            if zone.get("type", "restricted") == zone_type
        )

    @staticmethod
    def _point_in_polygon(point, polygon):
        point_x, point_y = point
        inside = False
        previous = polygon[-1]

        for current in polygon:
            current_x = float(current["x"])
            current_y = float(current["y"])
            previous_x = float(previous["x"])
            previous_y = float(previous["y"])

            cross = (
                (point_x - previous_x) * (current_y - previous_y)
                - (point_y - previous_y) * (current_x - previous_x)
            )
            on_segment = (
                abs(cross) <= 1e-9
                and min(previous_x, current_x) - 1e-9
                <= point_x
                <= max(previous_x, current_x) + 1e-9
                and min(previous_y, current_y) - 1e-9
                <= point_y
                <= max(previous_y, current_y) + 1e-9
            )

            if on_segment:
                return True

            intersects = (
                (current_y > point_y) != (previous_y > point_y)
                and point_x
                < (
                    (previous_x - current_x)
                    * (point_y - current_y)
                    / (previous_y - current_y)
                    + current_x
                )
            )

            if intersects:
                inside = not inside

            previous = current

        return inside
