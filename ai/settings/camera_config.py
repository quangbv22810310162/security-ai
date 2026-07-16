import json
import os
import re
from dataclasses import dataclass

from settings.app_settings import AppSettings


CAMERA_ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")


@dataclass(frozen=True)
class CameraConfig:
    camera_id: str
    name: str
    source: str | int


def load_camera_configs():
    raw_configs = os.getenv("CAMERAS_JSON", "").strip()

    if not raw_configs:
        return [
            CameraConfig(
                camera_id=os.getenv("CAMERA_ID", "camera-01"),
                name=AppSettings.CAMERA_NAME,
                source=AppSettings.CAMERA_SOURCE
            )
        ]

    parsed = json.loads(raw_configs)

    if not isinstance(parsed, list) or not parsed:
        raise ValueError("CAMERAS_JSON must be a non-empty JSON array.")

    configs = []
    camera_ids = set()

    for item in parsed:
        if not isinstance(item, dict):
            raise ValueError("Each camera configuration must be an object.")

        camera_id = str(item.get("id", "")).strip().lower()
        name = str(item.get("name", camera_id)).strip()
        source = item.get("source")

        if not CAMERA_ID_PATTERN.fullmatch(camera_id):
            raise ValueError(
                f"Invalid camera id: {camera_id}."
            )

        if camera_id in camera_ids:
            raise ValueError(f"Duplicate camera id: {camera_id}.")

        if source is None or str(source).strip() == "":
            raise ValueError(
                f"Camera {camera_id} must define a source."
            )

        camera_ids.add(camera_id)
        configs.append(
            CameraConfig(
                camera_id=camera_id,
                name=name or camera_id,
                source=source
            )
        )

    return configs
