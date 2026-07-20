from api.runtime_state import RuntimeState
from api.video_stream import VideoStream
from settings.camera_config import load_camera_configs


class CameraRegistry:

    def __init__(
        self,
        event_bus=None,
        zone_provider=None,
        notification_service=None
    ):
        self.configs = load_camera_configs()
        self.streams = {
            config.camera_id: VideoStream(
                event_bus=event_bus,
                camera_config=config,
                zone_provider=zone_provider,
                notification_service=notification_service
            )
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
