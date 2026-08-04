import os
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
        self.reconnect_max_seconds = max(
            self.reconnect_seconds,
            AppSettings.CAMERA_RECONNECT_MAX_SECONDS
        )
        self.loop_file = AppSettings.CAMERA_LOOP_FILE
        self.use_ffmpeg = AppSettings.CAMERA_USE_FFMPEG
        self.webcam_backend = AppSettings.CAMERA_WEBCAM_BACKEND
        self.open_timeout_ms = AppSettings.CAMERA_OPEN_TIMEOUT_MS
        self.read_timeout_ms = AppSettings.CAMERA_READ_TIMEOUT_MS
        self.rtsp_transport = AppSettings.CAMERA_RTSP_TRANSPORT
        self.buffer_size = AppSettings.CAMERA_BUFFER_SIZE

        if self.rtsp_transport not in {"tcp", "udp"}:
            raise ValueError(
                "CAMERA_RTSP_TRANSPORT must be tcp or udp."
            )

        if self.webcam_backend not in {
            "auto",
            "any",
            "dshow",
            "msmf"
        }:
            raise ValueError(
                "CAMERA_WEBCAM_BACKEND must be auto, any, dshow or msmf."
            )

        self.cap = None
        self.active_backend = None
        self.webcam_backend_offset = 0
        self.connected = False
        self.last_frame_at = None
        self.last_error = None
        self.reconnect_attempts = 0
        self.successful_reconnects = 0
        self.consecutive_failures = 0
        self.connected_at = None
        self.disconnected_at = None
        self.last_reconnect_at = None
        self.next_reconnect_at = 0.0
        self.pending_reconnect = False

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

        if self._is_rtsp_source(self.source):
            os.environ.setdefault(
                "OPENCV_FFMPEG_CAPTURE_OPTIONS",
                f"rtsp_transport;{self.rtsp_transport}"
            )

        open_error = None

        for backend_index, backend in self._capture_backends():
            try:
                self.cap = self._create_capture(backend)
                self.connected = self.cap.isOpened()
            except Exception as error:
                self.cap = None
                self.connected = False
                open_error = str(error)

            if self.connected:
                self.active_backend = backend
                self.webcam_backend_offset = backend_index
                self._configure_capture()
                break

            if self.cap is not None:
                self.cap.release()

            self.cap = None

        if self.connected:
            now = time.time()

            if self.pending_reconnect:
                self.successful_reconnects += 1
                self.last_reconnect_at = now

            self.connected_at = now
            self.disconnected_at = None
            self.consecutive_failures = 0
            self.next_reconnect_at = 0.0
            self.pending_reconnect = False
            self.last_error = None
            print(f"[CAMERA] Connected: {self.display_source}")
            return True

        error_message = (
            f"Cannot open camera source: {self.display_source}"
        )

        if open_error:
            error_message = f"{error_message} ({open_error})"

        self._mark_failure(error_message)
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

        self._mark_failure(
            f"Lost camera source: {self.display_source}"
        )

        if (
            isinstance(self.source, int)
            and self.webcam_backend == "auto"
        ):
            candidates = self._webcam_backend_candidates()
            self.webcam_backend_offset = (
                self.webcam_backend_offset + 1
            ) % len(candidates)

        self.release()
        return False, None

    def status(self):
        now = time.time()

        return {
            "name": self.name,
            "source": self.display_source,
            "connected": self.connected,
            "last_frame_at": self.last_frame_at,
            "last_frame_age_seconds": (
                round(now - self.last_frame_at, 2)
                if self.last_frame_at is not None
                else None
            ),
            "last_error": self.last_error,
            "connected_at": self.connected_at,
            "disconnected_at": self.disconnected_at,
            "reconnect_attempts": self.reconnect_attempts,
            "successful_reconnects": self.successful_reconnects,
            "consecutive_failures": self.consecutive_failures,
            "last_reconnect_at": self.last_reconnect_at,
            "next_reconnect_at": self.next_reconnect_at or None,
            "next_reconnect_in_seconds": (
                round(max(0.0, self.next_reconnect_at - now), 2)
                if self.next_reconnect_at
                else 0.0
            ),
            "rtsp_transport": (
                self.rtsp_transport
                if self._is_rtsp_source(self.source)
                else None
            ),
            "buffer_size": (
                self.buffer_size
                if self._is_network_source(self.source)
                else None
            ),
            "webcam_backend": (
                self._backend_name(self.active_backend)
                if (
                    isinstance(self.source, int)
                    and self.active_backend is not None
                )
                else self.webcam_backend
                if isinstance(self.source, int)
                else None
            ),
            "webcam_backend_requested": (
                self.webcam_backend
                if isinstance(self.source, int)
                else None
            )
        }

    def release(self):
        if self.cap is not None:
            self.cap.release()

        self.cap = None
        self.connected = False
        self.active_backend = None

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

    def _configure_capture(self):
        if (
            self.cap is None
            or not self._is_network_source(self.source)
            or self.buffer_size <= 0
            or not hasattr(cv2, "CAP_PROP_BUFFERSIZE")
        ):
            return

        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, self.buffer_size)

    def _capture_backends(self):
        if self.use_ffmpeg and self._is_network_source(self.source):
            return [(0, cv2.CAP_FFMPEG)]

        if not isinstance(self.source, int):
            return [(0, cv2.CAP_ANY)]

        candidates = self._webcam_backend_candidates()
        offset = self.webcam_backend_offset % len(candidates)
        rotated = candidates[offset:] + candidates[:offset]
        return [
            ((offset + index) % len(candidates), backend)
            for index, backend in enumerate(rotated)
        ]

    def _webcam_backend_candidates(self):
        if self.webcam_backend != "auto":
            return [{
                "any": cv2.CAP_ANY,
                "dshow": cv2.CAP_DSHOW,
                "msmf": cv2.CAP_MSMF
            }[self.webcam_backend]]

        if os.name != "nt":
            return [cv2.CAP_ANY]

        return [cv2.CAP_DSHOW, cv2.CAP_MSMF, cv2.CAP_ANY]

    @staticmethod
    def _backend_name(backend):
        return {
            cv2.CAP_ANY: "any",
            cv2.CAP_DSHOW: "dshow",
            cv2.CAP_MSMF: "msmf",
            cv2.CAP_FFMPEG: "ffmpeg"
        }.get(backend, str(backend))

    def _mark_failure(self, message):
        now = time.time()
        self.connected = False
        self.last_error = message
        self.disconnected_at = now
        self.reconnect_attempts += 1
        self.consecutive_failures += 1
        self.pending_reconnect = True

        delay = min(
            self.reconnect_seconds
            * (2 ** min(10, max(0, self.consecutive_failures - 1))),
            self.reconnect_max_seconds
        )
        self.next_reconnect_at = now + delay

    @staticmethod
    def _is_network_source(source):
        if not isinstance(source, str):
            return False

        return source.lower().startswith(
            ("rtsp://", "rtsps://", "http://", "https://")
        )

    @staticmethod
    def _is_rtsp_source(source):
        return (
            isinstance(source, str)
            and source.lower().startswith(("rtsp://", "rtsps://"))
        )
