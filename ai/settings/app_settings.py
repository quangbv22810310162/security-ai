import os
from pathlib import Path

from dotenv import load_dotenv


AI_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = AI_ROOT.parent

load_dotenv(PROJECT_ROOT / ".env")
load_dotenv(AI_ROOT / ".env")


def _env_bool(name, default):
    value = os.getenv(name)

    if value is None:
        return default

    return value.strip().lower() in {
        "1",
        "true",
        "yes",
        "on"
    }


def _env_int(name, default):
    return int(os.getenv(name, str(default)))


def _env_float(name, default):
    return float(os.getenv(name, str(default)))


def _env_int_list(name, default):
    value = os.getenv(name)

    if not value:
        return default

    return [
        int(item.strip())
        for item in value.split(",")
        if item.strip()
    ]


def _env_zone(name, default):
    values = _env_int_list(name, list(default))

    if len(values) != 4:
        raise ValueError(
            f"{name} must contain four comma-separated integers."
        )

    return tuple(values)


def _resolve_path(value):
    path = Path(value).expanduser()

    if path.is_absolute():
        return str(path)

    candidates = [
        AI_ROOT / path,
        PROJECT_ROOT / path,
        AI_ROOT / "detection" / path
    ]

    for candidate in candidates:
        if candidate.exists():
            return str(candidate.resolve())

    return str((AI_ROOT / path).resolve())


class AppSettings:
    AI_ROOT = AI_ROOT
    PROJECT_ROOT = PROJECT_ROOT

    DATABASE_URL = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{(PROJECT_ROOT / 'security_ai.db').as_posix()}"
    )

    MODEL_PATH = _resolve_path(
        os.getenv("MODEL_PATH", "yolo11m.pt")
    )

    IMAGE_SIZE = _env_int("IMAGE_SIZE", 640)
    CONFIDENCE = _env_float("CONFIDENCE", 0.6)
    IOU = _env_float("IOU", 0.5)

    DETECT_CLASSES = _env_int_list(
        "DETECT_CLASSES",
        [0, 15]
    )

    CAMERA_NAME = os.getenv("CAMERA_NAME", "Camera 01")
    CAMERA_SOURCE = os.getenv("CAMERA_SOURCE", "0")
    CAMERA_RECONNECT_SECONDS = _env_float(
        "CAMERA_RECONNECT_SECONDS",
        3
    )
    CAMERA_RECONNECT_MAX_SECONDS = _env_float(
        "CAMERA_RECONNECT_MAX_SECONDS",
        30
    )
    CAMERA_OPEN_TIMEOUT_MS = _env_int(
        "CAMERA_OPEN_TIMEOUT_MS",
        10000
    )
    CAMERA_READ_TIMEOUT_MS = _env_int(
        "CAMERA_READ_TIMEOUT_MS",
        5000
    )
    CAMERA_LOOP_FILE = _env_bool("CAMERA_LOOP_FILE", True)
    CAMERA_USE_FFMPEG = _env_bool("CAMERA_USE_FFMPEG", True)
    CAMERA_RTSP_TRANSPORT = os.getenv(
        "CAMERA_RTSP_TRANSPORT",
        "tcp"
    ).strip().lower()

    PROCESS_FPS = _env_float("PROCESS_FPS", 10)
    RECORDING_ENABLED = _env_bool("RECORDING_ENABLED", True)
    RECORDING_SEGMENT_SECONDS = _env_int(
        "RECORDING_SEGMENT_SECONDS",
        300
    )
    RECORDING_RETENTION_DAYS = _env_int(
        "RECORDING_RETENTION_DAYS",
        7
    )
    SNAPSHOT_ENABLED = _env_bool("SNAPSHOT_ENABLED", True)
    SNAPSHOT_COOLDOWN_SECONDS = _env_float(
        "SNAPSHOT_COOLDOWN_SECONDS",
        10
    )

    RESTRICTED_ZONE = _env_zone(
        "RESTRICTED_ZONE",
        (220, 150, 420, 330)
    )

    RUNNING_SPEED_THRESHOLD = _env_float(
        "RUNNING_SPEED_THRESHOLD",
        100
    )
    STANDING_SPEED_THRESHOLD = _env_float(
        "STANDING_SPEED_THRESHOLD",
        8
    )
    STANDING_DURATION_SECONDS = _env_float(
        "STANDING_DURATION_SECONDS",
        10
    )
    LOITERING_SECONDS = _env_float("LOITERING_SECONDS", 15)

    ALERT_RESOLVE_AFTER_SECONDS = _env_float(
        "ALERT_RESOLVE_AFTER_SECONDS",
        3
    )

    AUTH_ENABLED = _env_bool("AUTH_ENABLED", False)
    AUTH_USERNAME = os.getenv("AUTH_USERNAME", "admin")
    AUTH_PASSWORD = os.getenv(
        "AUTH_PASSWORD",
        "change-this-password"
    )
    AUTH_SECRET = os.getenv(
        "AUTH_SECRET",
        "development-secret-change-before-production"
    )
    AUTH_SESSION_SECONDS = _env_int(
        "AUTH_SESSION_SECONDS",
        28800
    )
    AUTH_COOKIE_NAME = os.getenv(
        "AUTH_COOKIE_NAME",
        "security_ai_session"
    )
    AUTH_COOKIE_SECURE = _env_bool(
        "AUTH_COOKIE_SECURE",
        False
    )
    AUTH_RATE_LIMIT_ATTEMPTS = _env_int(
        "AUTH_RATE_LIMIT_ATTEMPTS",
        5
    )
    AUTH_RATE_LIMIT_WINDOW_SECONDS = _env_int(
        "AUTH_RATE_LIMIT_WINDOW_SECONDS",
        300
    )
