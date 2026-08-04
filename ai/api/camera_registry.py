from api.runtime_state import RuntimeState
from api.video_stream import VideoStream
from settings.camera_config import (
    CALIBRATION_FIELDS,
    load_camera_configs,
    with_camera_overrides
)
from storage.calibration_repository import CalibrationRepository


class CameraRegistry:

    def __init__(
        self,
        event_bus=None,
        zone_provider=None,
        notification_service=None,
        calibration_repository=None
    ):
        self.event_bus = event_bus
        self.zone_provider = zone_provider
        self.notification_service = notification_service
        self.calibration_repository = (
            calibration_repository or CalibrationRepository()
        )
        self.base_configs = load_camera_configs()
        self.configs = [
            self._configured(config)
            for config in self.base_configs
        ]
        self.streams = {
            config.camera_id: self._new_stream(config)
            for config in self.configs
        }
        self.default_camera_id = self.configs[0].camera_id
        RuntimeState.configure_default(self.default_camera_id)

    @property
    def default_stream(self):
        return self.streams[self.default_camera_id]

    def start(self, event_loop=None):
        for stream in self.streams.values():
            stream.start(event_loop)

    def stop(self):
        for stream in self.streams.values():
            stream.stop()

    def get(self, camera_id):
        return self.streams.get(camera_id)

    def calibration(self, camera_id):
        config = self._config(camera_id)
        stored = self.calibration_repository.get(camera_id)
        return {
            "camera_id": camera_id,
            "thresholds": {
                field: getattr(config, field)
                for field in sorted(CALIBRATION_FIELDS)
            },
            "overrides": (
                stored["thresholds"]
                if stored is not None
                else {}
            ),
            "updated_by_username": (
                stored.get("updated_by_username")
                if stored is not None
                else None
            ),
            "updated_at": (
                stored.get("updated_at")
                if stored is not None
                else None
            )
        }

    def update_calibration(self, camera_id, thresholds, identity):
        base_config = self._base_config(camera_id)
        calibrated = with_camera_overrides(base_config, thresholds)
        self.calibration_repository.save(
            camera_id,
            {
                field: getattr(calibrated, field)
                for field in thresholds
            },
            identity
        )
        self._replace_stream(camera_id, calibrated)
        return self.calibration(camera_id)

    def reset_calibration(self, camera_id):
        base_config = self._base_config(camera_id)
        self.calibration_repository.delete(camera_id)
        self._replace_stream(camera_id, base_config)
        return self.calibration(camera_id)

    def _configured(self, config):
        stored = self.calibration_repository.get(config.camera_id)

        if stored is None:
            return config

        return with_camera_overrides(config, stored["thresholds"])

    def _new_stream(self, config):
        return VideoStream(
            event_bus=self.event_bus,
            camera_config=config,
            zone_provider=self.zone_provider,
            notification_service=self.notification_service
        )

    def _base_config(self, camera_id):
        for config in self.base_configs:
            if config.camera_id == camera_id:
                return config

        raise KeyError(camera_id)

    def _config(self, camera_id):
        for config in self.configs:
            if config.camera_id == camera_id:
                return config

        raise KeyError(camera_id)

    def _replace_stream(self, camera_id, config):
        old_stream = self.streams[camera_id]
        event_loop = old_stream.event_loop
        was_running = (
            old_stream.worker is not None
            and old_stream.worker.is_alive()
        )
        old_stream.stop()
        new_stream = self._new_stream(config)
        self.streams[camera_id] = new_stream
        self.configs = [
            config if item.camera_id == camera_id else item
            for item in self.configs
        ]

        if was_running:
            new_stream.start(event_loop)

    def health(self):
        cameras = [
            {
                "camera_id": camera_id,
                **stream.health()
            }
            for camera_id, stream in self.streams.items()
        ]
        running_count = sum(
            1
            for camera in cameras
            if camera["status"] == "running"
        )
        failed_count = sum(
            1
            for camera in cameras
            if camera["status"] in {
                "failed",
                "camera_offline",
                "degraded"
            }
        )

        if running_count == len(cameras):
            status = "running"
        elif running_count > 0 or failed_count > 0:
            status = "degraded"
        elif any(camera["running"] for camera in cameras):
            status = "starting"
        else:
            status = "stopped"

        return {
            "status": status,
            "camera_count": len(cameras),
            "running_count": running_count,
            "offline_count": failed_count,
            "default_camera_id": self.default_camera_id,
            "cameras": cameras
        }
