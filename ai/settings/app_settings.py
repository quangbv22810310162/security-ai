import os
import re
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


def _env_string_list(name, default):
    value = os.getenv(name)

    if value is None:
        return list(default)

    return [
        item.strip().lower()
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
    ENVIRONMENT = os.getenv(
        "APP_ENV",
        "development"
    ).strip().lower()

    DATABASE_URL = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{(PROJECT_ROOT / 'security_ai.db').as_posix()}"
    )

    MODEL_PATH = _resolve_path(
        os.getenv("MODEL_PATH", "yolo11n.pt")
    )
    MODEL_VERSION = os.getenv(
        "MODEL_VERSION",
        Path(MODEL_PATH).stem
    ).strip()
    MODEL_SHA256 = os.getenv("MODEL_SHA256", "").strip().lower()

    IMAGE_SIZE = _env_int("IMAGE_SIZE", 640)
    CONFIDENCE = _env_float("CONFIDENCE", 0.6)
    IOU = _env_float("IOU", 0.5)

    DETECT_CLASSES = _env_int_list(
        "DETECT_CLASSES",
        [
            0, 1, 2, 3, 5, 7, 15, 16, 24, 26, 28,
            43, 56, 57, 59, 63, 67
        ]
    )
    SUPPORT_SURFACE_CLASS_IDS = _env_int_list(
        "SUPPORT_SURFACE_CLASS_IDS",
        [57, 59]
    )
    SUPPORT_SURFACE_CONFIDENCE = min(
        1.0,
        max(
            0.01,
            _env_float("SUPPORT_SURFACE_CONFIDENCE", 0.1)
        )
    )
    SUPPORT_SURFACE_CONFIRMATION_SECONDS = _env_float(
        "SUPPORT_SURFACE_CONFIRMATION_SECONDS",
        0.4
    )
    SUPPORT_SURFACE_MISSING_GRACE_SECONDS = _env_float(
        "SUPPORT_SURFACE_MISSING_GRACE_SECONDS",
        0.5
    )
    KNIFE_CLASS_IDS = _env_int_list("KNIFE_CLASS_IDS", [43])
    GUN_CLASS_IDS = _env_int_list("GUN_CLASS_IDS", [])
    WEAPON_CLASS_IDS = _env_int_list("WEAPON_CLASS_IDS", [])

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
    CAMERA_WEBCAM_BACKEND = os.getenv(
        "CAMERA_WEBCAM_BACKEND",
        "auto"
    ).strip().lower()
    CAMERA_RTSP_TRANSPORT = os.getenv(
        "CAMERA_RTSP_TRANSPORT",
        "tcp"
    ).strip().lower()
    CAMERA_BUFFER_SIZE = max(
        0,
        _env_int("CAMERA_BUFFER_SIZE", 1)
    )
    CAMERA_LATEST_FRAME_ENABLED = _env_bool(
        "CAMERA_LATEST_FRAME_ENABLED",
        True
    )
    MEDIA_GATEWAY_ENABLED = _env_bool(
        "MEDIA_GATEWAY_ENABLED",
        False
    )
    MEDIA_PATH = os.getenv("MEDIA_PATH", "camera").strip().lower()
    MEDIA_WEBRTC_TIMEOUT_MS = max(
        1000,
        _env_int("MEDIA_WEBRTC_TIMEOUT_MS", 6000)
    )
    MEDIA_HLS_TIMEOUT_MS = max(
        2000,
        _env_int("MEDIA_HLS_TIMEOUT_MS", 10000)
    )

    PROCESS_FPS = _env_float("PROCESS_FPS", 10)
    VISION_BROADCAST_FPS = max(
        1.0,
        _env_float("VISION_BROADCAST_FPS", 8)
    )
    STREAM_MAX_WIDTH = max(
        0,
        _env_int("STREAM_MAX_WIDTH", 1280)
    )
    STREAM_JPEG_QUALITY = min(
        100,
        max(30, _env_int("STREAM_JPEG_QUALITY", 75))
    )
    RECORDING_ENABLED = _env_bool("RECORDING_ENABLED", True)
    RECORDING_MODE = os.getenv(
        "RECORDING_MODE",
        "gateway" if MEDIA_GATEWAY_ENABLED else "processed"
    ).strip().lower()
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
    SNAPSHOT_RETENTION_DAYS = _env_int(
        "SNAPSHOT_RETENTION_DAYS",
        30
    )
    INCIDENT_CLIP_ENABLED = _env_bool(
        "INCIDENT_CLIP_ENABLED",
        True
    )
    INCIDENT_CLIP_PRE_SECONDS = max(
        0.0,
        _env_float("INCIDENT_CLIP_PRE_SECONDS", 10)
    )
    INCIDENT_CLIP_POST_SECONDS = max(
        1.0,
        _env_float("INCIDENT_CLIP_POST_SECONDS", 15)
    )
    INCIDENT_CLIP_RETENTION_DAYS = max(
        1,
        _env_int("INCIDENT_CLIP_RETENTION_DAYS", 30)
    )
    INCIDENT_CLIP_JPEG_QUALITY = min(
        95,
        max(50, _env_int("INCIDENT_CLIP_JPEG_QUALITY", 80))
    )
    ALERT_RETENTION_DAYS = _env_int(
        "ALERT_RETENTION_DAYS",
        90
    )
    REPORT_RETENTION_DAYS = _env_int(
        "REPORT_RETENTION_DAYS",
        180
    )
    AUDIT_RETENTION_DAYS = _env_int(
        "AUDIT_RETENTION_DAYS",
        365
    )
    NOTIFICATION_RETENTION_DAYS = _env_int(
        "NOTIFICATION_RETENTION_DAYS",
        30
    )

    RESTRICTED_ZONE = _env_zone(
        "RESTRICTED_ZONE",
        (220, 150, 420, 330)
    )

    RUNNING_SPEED_THRESHOLD = _env_float(
        "RUNNING_SPEED_THRESHOLD",
        100
    )
    RUNNING_MAX_ASPECT_RATIO = max(
        0.1,
        _env_float("RUNNING_MAX_ASPECT_RATIO", 0.95)
    )
    PERSON_BBOX_EDGE_MARGIN_RATIO = min(
        0.2,
        max(
            0.0,
            _env_float("PERSON_BBOX_EDGE_MARGIN_RATIO", 0.02)
        )
    )
    PERSON_BBOX_MAX_AREA_RATIO = min(
        1.0,
        max(
            0.1,
            _env_float("PERSON_BBOX_MAX_AREA_RATIO", 0.65)
        )
    )
    MOTION_REFERENCE_WIDTH = max(
        1.0,
        _env_float("MOTION_REFERENCE_WIDTH", 640)
    )
    OBJECT_STATE_TTL_SECONDS = max(
        1.0,
        _env_float("OBJECT_STATE_TTL_SECONDS", 30)
    )
    STANDING_SPEED_THRESHOLD = _env_float(
        "STANDING_SPEED_THRESHOLD",
        8
    )
    STANDING_DURATION_SECONDS = _env_float(
        "STANDING_DURATION_SECONDS",
        30
    )
    SUPPORT_SURFACE_OVERLAP_RATIO = min(
        1.0,
        max(
            0.05,
            _env_float("SUPPORT_SURFACE_OVERLAP_RATIO", 0.3)
        )
    )
    LOITERING_SECONDS = _env_float("LOITERING_SECONDS", 15)
    CROWD_COUNT_THRESHOLD = _env_int("CROWD_COUNT_THRESHOLD", 4)
    CROWD_CONFIRMATION_SECONDS = _env_float(
        "CROWD_CONFIRMATION_SECONDS",
        3
    )
    WRONG_WAY_DIRECTION_X = _env_float("WRONG_WAY_DIRECTION_X", 0)
    WRONG_WAY_DIRECTION_Y = _env_float("WRONG_WAY_DIRECTION_Y", 0)
    WRONG_WAY_MIN_DISPLACEMENT_RATIO = _env_float(
        "WRONG_WAY_MIN_DISPLACEMENT_RATIO",
        0.08
    )
    WRONG_WAY_CONFIRMATION_SECONDS = _env_float(
        "WRONG_WAY_CONFIRMATION_SECONDS",
        1.5
    )
    UNATTENDED_OBJECT_SECONDS = _env_float(
        "UNATTENDED_OBJECT_SECONDS",
        20
    )
    UNATTENDED_PERSON_DISTANCE_RATIO = _env_float(
        "UNATTENDED_PERSON_DISTANCE_RATIO",
        0.15
    )
    UNATTENDED_MAX_SPEED_THRESHOLD = _env_float(
        "UNATTENDED_MAX_SPEED_THRESHOLD",
        5
    )
    FIGHT_DISTANCE_RATIO = _env_float("FIGHT_DISTANCE_RATIO", 0.12)
    FIGHT_SPEED_THRESHOLD = _env_float("FIGHT_SPEED_THRESHOLD", 80)
    FIGHT_CONFIRMATION_SECONDS = _env_float(
        "FIGHT_CONFIRMATION_SECONDS",
        1.5
    )
    CLIMBING_VERTICAL_RATIO = _env_float(
        "CLIMBING_VERTICAL_RATIO",
        0.08
    )
    CLIMBING_CONFIRMATION_SECONDS = _env_float(
        "CLIMBING_CONFIRMATION_SECONDS",
        1
    )

    POSE_ENABLED = _env_bool("POSE_ENABLED", False)
    POSE_MODEL_PATH = os.getenv(
        "POSE_MODEL_PATH",
        "yolo11n-pose.pt"
    ).strip()
    POSE_IMAGE_SIZE = _env_int("POSE_IMAGE_SIZE", 640)
    POSE_CONFIDENCE = _env_float("POSE_CONFIDENCE", 0.45)
    POSE_KEYPOINT_CONFIDENCE = _env_float(
        "POSE_KEYPOINT_CONFIDENCE",
        0.35
    )
    POSE_MATCH_IOU = _env_float("POSE_MATCH_IOU", 0.25)
    POSE_INTERVAL_FRAMES = _env_int("POSE_INTERVAL_FRAMES", 2)
    POSE_DEVICE = os.getenv("POSE_DEVICE", "").strip()

    FALL_ASPECT_RATIO_THRESHOLD = _env_float(
        "FALL_ASPECT_RATIO_THRESHOLD",
        1.1
    )
    FALL_TORSO_ANGLE_THRESHOLD = _env_float(
        "FALL_TORSO_ANGLE_THRESHOLD",
        55
    )
    FALL_VERTICAL_SPEED_THRESHOLD = _env_float(
        "FALL_VERTICAL_SPEED_THRESHOLD",
        0.22
    )
    FALL_STRONG_DROP_SPEED_THRESHOLD = _env_float(
        "FALL_STRONG_DROP_SPEED_THRESHOLD",
        0.45
    )
    FALL_UPRIGHT_TRANSITION_SECONDS = _env_float(
        "FALL_UPRIGHT_TRANSITION_SECONDS",
        1.0
    )
    FALL_IMPACT_CONFIRMATION_WINDOW_SECONDS = _env_float(
        "FALL_IMPACT_CONFIRMATION_WINDOW_SECONDS",
        0.8
    )
    FALL_CONFIRMATION_SECONDS = _env_float(
        "FALL_CONFIRMATION_SECONDS",
        0.4
    )
    FALL_DROP_WINDOW_SECONDS = _env_float(
        "FALL_DROP_WINDOW_SECONDS",
        2.5
    )
    FALL_ALERT_HOLD_SECONDS = _env_float(
        "FALL_ALERT_HOLD_SECONDS",
        3
    )
    LYING_DURATION_SECONDS = _env_float(
        "LYING_DURATION_SECONDS",
        30
    )
    LYING_MAX_SPEED_THRESHOLD = _env_float(
        "LYING_MAX_SPEED_THRESHOLD",
        12
    )
    LYING_MOTION_GRACE_SECONDS = _env_float(
        "LYING_MOTION_GRACE_SECONDS",
        0.5
    )
    ACTION_MISSING_GRACE_SECONDS = _env_float(
        "ACTION_MISSING_GRACE_SECONDS",
        1.0
    )

    ALERT_RESOLVE_AFTER_SECONDS = _env_float(
        "ALERT_RESOLVE_AFTER_SECONDS",
        3
    )
    ALERT_DUPLICATE_COOLDOWN_SECONDS = max(
        0.0,
        _env_float("ALERT_DUPLICATE_COOLDOWN_SECONDS", 8)
    )
    ALERT_DUPLICATE_DISTANCE_PIXELS = max(
        0.0,
        _env_float("ALERT_DUPLICATE_DISTANCE_PIXELS", 160)
    )
    AI_QUALITY_WINDOW_DAYS = _env_int(
        "AI_QUALITY_WINDOW_DAYS",
        30
    )
    AI_QUALITY_MIN_LABELED_ALERTS = _env_int(
        "AI_QUALITY_MIN_LABELED_ALERTS",
        20
    )
    AI_QUALITY_TARGET_PRECISION = _env_float(
        "AI_QUALITY_TARGET_PRECISION",
        0.9
    )
    AI_QUALITY_TARGET_RECALL = _env_float(
        "AI_QUALITY_TARGET_RECALL",
        0.85
    )
    AI_QUALITY_TARGET_REVIEW_COVERAGE = _env_float(
        "AI_QUALITY_TARGET_REVIEW_COVERAGE",
        0.8
    )

    METRICS_ENABLED = _env_bool("METRICS_ENABLED", True)
    METRICS_TOKEN = os.getenv("METRICS_TOKEN", "").strip()

    AUTH_ENABLED = _env_bool("AUTH_ENABLED", True)
    AUTH_USERNAME = os.getenv("AUTH_USERNAME", "admin")
    AUTH_PASSWORD = os.getenv("AUTH_PASSWORD", "")
    AUTH_SECRET = os.getenv("AUTH_SECRET", "")
    AUTH_REGISTRATION_CODE = os.getenv(
        "AUTH_REGISTRATION_CODE",
        ""
    )
    AUTH_PUBLIC_REGISTRATION = _env_bool(
        "AUTH_PUBLIC_REGISTRATION",
        ENVIRONMENT != "production"
    )
    AUTH_DEFAULT_CAMERA_ACCESS = _env_string_list(
        "AUTH_DEFAULT_CAMERA_ACCESS",
        ["*"] if ENVIRONMENT != "production" else []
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
        900
    )
    API_RATE_LIMIT_REQUESTS = _env_int(
        "API_RATE_LIMIT_REQUESTS",
        600
    )
    API_RATE_LIMIT_WINDOW_SECONDS = _env_int(
        "API_RATE_LIMIT_WINDOW_SECONDS",
        60
    )
    API_RATE_LIMIT_MAX_KEYS = _env_int(
        "API_RATE_LIMIT_MAX_KEYS",
        20000
    )
    MAX_REQUEST_BODY_BYTES = _env_int(
        "MAX_REQUEST_BODY_BYTES",
        1048576
    )
    AUTH_MAX_REQUEST_BODY_BYTES = _env_int(
        "AUTH_MAX_REQUEST_BODY_BYTES",
        16384
    )
    WEBSOCKET_RATE_LIMIT_CONNECTIONS = _env_int(
        "WEBSOCKET_RATE_LIMIT_CONNECTIONS",
        10
    )
    WEBSOCKET_RATE_LIMIT_MESSAGES = _env_int(
        "WEBSOCKET_RATE_LIMIT_MESSAGES",
        60
    )
    WEBSOCKET_RATE_LIMIT_WINDOW_SECONDS = _env_int(
        "WEBSOCKET_RATE_LIMIT_WINDOW_SECONDS",
        60
    )
    WEBSOCKET_MAX_MESSAGE_BYTES = _env_int(
        "WEBSOCKET_MAX_MESSAGE_BYTES",
        4096
    )
    TRUST_PROXY_HEADERS = _env_bool(
        "TRUST_PROXY_HEADERS",
        False
    )
    SECURITY_ALLOWED_ORIGINS = _env_string_list(
        "SECURITY_ALLOWED_ORIGINS",
        []
    )

    FIREBASE_API_KEY = os.getenv("FIREBASE_API_KEY", "").strip()
    FIREBASE_AUTH_DOMAIN = os.getenv(
        "FIREBASE_AUTH_DOMAIN",
        ""
    ).strip()
    FIREBASE_PROJECT_ID = os.getenv(
        "FIREBASE_PROJECT_ID",
        ""
    ).strip()
    FIREBASE_AUTH_PROXY_TARGET = os.getenv(
        "FIREBASE_AUTH_PROXY_TARGET",
        (
            f"https://{FIREBASE_PROJECT_ID}.firebaseapp.com"
            if FIREBASE_PROJECT_ID
            else ""
        )
    ).strip().rstrip("/")
    FIREBASE_APP_ID = os.getenv("FIREBASE_APP_ID", "").strip()
    FIREBASE_MESSAGING_SENDER_ID = os.getenv(
        "FIREBASE_MESSAGING_SENDER_ID",
        ""
    ).strip()
    FIREBASE_VAPID_PUBLIC_KEY = os.getenv(
        "FIREBASE_VAPID_PUBLIC_KEY",
        ""
    ).strip()
    FIREBASE_WEB_SDK_VERSION = os.getenv(
        "FIREBASE_WEB_SDK_VERSION",
        "12.15.0"
    ).strip()

    NOTIFICATION_ENABLED = _env_bool(
        "NOTIFICATION_ENABLED",
        True
    )
    NOTIFICATION_REQUEST_TIMEOUT_SECONDS = _env_float(
        "NOTIFICATION_REQUEST_TIMEOUT_SECONDS",
        10
    )
    NOTIFICATION_MAX_ATTEMPTS = _env_int(
        "NOTIFICATION_MAX_ATTEMPTS",
        4
    )
    NOTIFICATION_RETRY_BASE_SECONDS = _env_float(
        "NOTIFICATION_RETRY_BASE_SECONDS",
        5
    )
    NOTIFICATION_RETRY_MAX_SECONDS = _env_float(
        "NOTIFICATION_RETRY_MAX_SECONDS",
        300
    )
    NOTIFICATION_POLL_SECONDS = _env_float(
        "NOTIFICATION_POLL_SECONDS",
        1
    )
    PUSH_TOKEN_STALE_DAYS = _env_int(
        "PUSH_TOKEN_STALE_DAYS",
        90
    )
    PUBLIC_BASE_URL = os.getenv(
        "PUBLIC_BASE_URL",
        ""
    ).strip().rstrip("/")
    TELEGRAM_BOT_TOKEN = os.getenv(
        "TELEGRAM_BOT_TOKEN",
        ""
    ).strip()
    ZALO_OA_ACCESS_TOKEN = os.getenv(
        "ZALO_OA_ACCESS_TOKEN",
        ""
    ).strip()

    @classmethod
    def validate_security(cls):
        positive_values = {
            "API_RATE_LIMIT_REQUESTS": cls.API_RATE_LIMIT_REQUESTS,
            "API_RATE_LIMIT_WINDOW_SECONDS": (
                cls.API_RATE_LIMIT_WINDOW_SECONDS
            ),
            "AUTH_RATE_LIMIT_ATTEMPTS": cls.AUTH_RATE_LIMIT_ATTEMPTS,
            "AUTH_RATE_LIMIT_WINDOW_SECONDS": (
                cls.AUTH_RATE_LIMIT_WINDOW_SECONDS
            ),
            "MAX_REQUEST_BODY_BYTES": cls.MAX_REQUEST_BODY_BYTES,
            "AUTH_MAX_REQUEST_BODY_BYTES": (
                cls.AUTH_MAX_REQUEST_BODY_BYTES
            ),
            "WEBSOCKET_RATE_LIMIT_CONNECTIONS": (
                cls.WEBSOCKET_RATE_LIMIT_CONNECTIONS
            ),
            "WEBSOCKET_RATE_LIMIT_MESSAGES": (
                cls.WEBSOCKET_RATE_LIMIT_MESSAGES
            ),
            "WEBSOCKET_RATE_LIMIT_WINDOW_SECONDS": (
                cls.WEBSOCKET_RATE_LIMIT_WINDOW_SECONDS
            ),
            "WEBSOCKET_MAX_MESSAGE_BYTES": (
                cls.WEBSOCKET_MAX_MESSAGE_BYTES
            )
        }

        for name, value in positive_values.items():
            if int(value) <= 0:
                raise ValueError(f"{name} must be greater than zero.")

        if cls.RECORDING_MODE not in {"gateway", "processed"}:
            raise ValueError(
                "RECORDING_MODE must be gateway or processed."
            )

        if not re.fullmatch(r"[a-z0-9][a-z0-9.-]{0,63}", cls.MEDIA_PATH):
            raise ValueError("MEDIA_PATH contains invalid characters.")

        if cls.AUTH_MAX_REQUEST_BODY_BYTES > cls.MAX_REQUEST_BODY_BYTES:
            raise ValueError(
                "AUTH_MAX_REQUEST_BODY_BYTES cannot exceed "
                "MAX_REQUEST_BODY_BYTES."
            )

        if cls.ENVIRONMENT != "production":
            return

        if cls.AUTH_ENABLED and len(cls.AUTH_PASSWORD) < 12:
            raise ValueError(
                "AUTH_PASSWORD must contain at least 12 characters in "
                "production."
            )

        if cls.AUTH_ENABLED and len(cls.AUTH_SECRET) < 32:
            raise ValueError(
                "AUTH_SECRET must contain at least 32 characters in "
                "production."
            )

        if cls.METRICS_ENABLED and len(cls.METRICS_TOKEN) < 32:
            raise ValueError(
                "METRICS_TOKEN must contain at least 32 characters in "
                "production."
            )
