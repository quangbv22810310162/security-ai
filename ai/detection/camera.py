import time
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import cv2

from settings.app_settings import AppSettings


class Camera:

    def __init__(self, source=None, name=None):
        self.name = name or AppSettings.CAMERA_NAME
        self.source = self._normalize_source(
            AppSettings.CAMERA_SOURCE
            if source is None
            else source
        )
        self.reconnect_seconds = (
            AppSettings.CAMERA_RECONNECT_SECONDS
        )
        self.loop_file = AppSettings.CAMERA_LOOP_FILE
        self.use_ffmpeg = AppSettings.CAMERA_USE_FFMPEG
        self.open_timeout_ms = AppSettings.CAMERA_OPEN_TIMEOUT_MS
        self.read_timeout_ms = AppSettings.CAMERA_READ_TIMEOUT_MS

        self.cap = None
        self.connected = False
        self.last_frame_at = None
        self.last_error = None
        self.reconnect_attempts = 0
        self.next_reconnect_at = 0.0

        self.open()

    @property
    def display_source(self):
        if isinstance(self.source, int):
            return f"webcam:{self.source}"

        source = str(self.source)

        if not self._is_network_source(source):
            return source

        parts = urlsplit(source)
        hostname = parts.hostname or ""
        netloc = hostname

        if parts.port:
            netloc = f"{netloc}:{parts.port}"

        return urlunsplit(
            (
                parts.scheme,
                netloc,
                parts.path,
                parts.query,
                parts.fragment
            )
        )

    def open(self):
        self.release()

        backend = (
            cv2.CAP_FFMPEG
            if self.use_ffmpeg
            and self._is_network_source(self.source)
            else cv2.CAP_ANY
        )

        try:
            self.cap = self._create_capture(backend)
            self.connected = self.cap.isOpened()
        except Exception as error:
            self.cap = None
            self.connected = False
            self.last_error = str(error)

        if self.connected:
            self.last_error = None
            print(f"[CAMERA] Connected: {self.display_source}")
            return True

        self.last_error = (
            f"Cannot open camera source: {self.display_source}"
        )
        self.reconnect_attempts += 1
        self.next_reconnect_at = (
            time.time() + self.reconnect_seconds
        )
        print(f"[CAMERA] {self.last_error}")
        return False

    def read(self):
        if self.cap is None or not self.cap.isOpened():
            if time.time() < self.next_reconnect_at:
                return False, None

            if not self.open():
                return False, None

        success, frame = self.cap.read()

        if success and frame is not None:
            self.connected = True
            self.last_frame_at = time.time()
            self.last_error = None
            return True, frame

        if self.loop_file and self._is_file_source():
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            success, frame = self.cap.read()

            if success and frame is not None:
                self.connected = True
                self.last_frame_at = time.time()
                return True, frame

        self.connected = False
        self.last_error = (
            f"Lost camera source: {self.display_source}"
        )
        self.reconnect_attempts += 1
        self.next_reconnect_at = (
            time.time() + self.reconnect_seconds
        )
        self.release()
        return False, None

    def status(self):
        return {
            "name": self.name,
            "source": self.display_source,
            "connected": self.connected,
            "last_frame_at": self.last_frame_at,
            "last_error": self.last_error,
            "reconnect_attempts": self.reconnect_attempts
        }

    def release(self):
        if self.cap is not None:
            self.cap.release()

        self.cap = None
        self.connected = False

    def _normalize_source(self, source):
        if isinstance(source, int):
            return source

        value = str(source).strip()

        if value.isdigit():
            return int(value)

        if value.lower().startswith("file://"):
            value = value[7:]

        if self._is_network_source(value):
            return value

        path = Path(value).expanduser()

        if not path.is_absolute():
            candidates = [
                AppSettings.AI_ROOT / path,
                AppSettings.PROJECT_ROOT / path
            ]

            for candidate in candidates:
                if candidate.exists():
                    return str(candidate.resolve())

        return str(path)

    def _is_file_source(self):
        return (
            isinstance(self.source, str)
            and not self._is_network_source(self.source)
            and Path(self.source).is_file()
        )

    def _create_capture(self, backend):
        if (
            backend == cv2.CAP_FFMPEG
            and hasattr(cv2, "CAP_PROP_OPEN_TIMEOUT_MSEC")
            and hasattr(cv2, "CAP_PROP_READ_TIMEOUT_MSEC")
        ):
            params = [
                cv2.CAP_PROP_OPEN_TIMEOUT_MSEC,
                self.open_timeout_ms,
                cv2.CAP_PROP_READ_TIMEOUT_MSEC,
                self.read_timeout_ms
            ]

            try:
                return cv2.VideoCapture(
                    self.source,
                    backend,
                    params
                )
            except (TypeError, cv2.error):
                pass

        return cv2.VideoCapture(self.source, backend)

    @staticmethod
    def _is_network_source(source):
        if not isinstance(source, str):
            return False

        return source.lower().startswith(
            ("rtsp://", "rtsps://", "http://", "https://")
        )
