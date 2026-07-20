import threading

from zones.zone_repository import ZoneRepository


class ZoneStore:

    def __init__(self, repository=None):
        self.repository = repository or ZoneRepository()
        self.lock = threading.RLock()
        self.zones_by_camera = {}
        self.refresh()

    def refresh(self):
        zones_by_camera = {}

        for zone in self.repository.list_all():
            zones_by_camera.setdefault(zone["camera_id"], []).append(zone)

        with self.lock:
            self.zones_by_camera = zones_by_camera

    def get(self, camera_id):
        with self.lock:
            zones = self.zones_by_camera.get(camera_id, [])
            return [self._copy_zone(zone) for zone in zones]

    def replace(self, camera_id, zones, identity):
        saved = self.repository.replace(camera_id, zones, identity)

        with self.lock:
            if saved:
                self.zones_by_camera[camera_id] = saved
            else:
                self.zones_by_camera.pop(camera_id, None)

        return [self._copy_zone(zone) for zone in saved]

    @staticmethod
    def _copy_zone(zone):
        result = dict(zone)
        result["points"] = [dict(point) for point in zone["points"]]
        return result
