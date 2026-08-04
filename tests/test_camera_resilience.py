import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np


AI_ROOT = Path(__file__).resolve().parents[1] / "ai"
sys.path.insert(0, str(AI_ROOT))

from detection.camera import Camera
from settings.app_settings import AppSettings


class CameraResilienceTests(unittest.TestCase):

    def setUp(self):
        self.original_settings = {
            "CAMERA_LOOP_FILE": AppSettings.CAMERA_LOOP_FILE,
            "CAMERA_RECONNECT_SECONDS": AppSettings.CAMERA_RECONNECT_SECONDS,
            "CAMERA_RECONNECT_MAX_SECONDS": (
                AppSettings.CAMERA_RECONNECT_MAX_SECONDS
            ),
            "CAMERA_RTSP_TRANSPORT": AppSettings.CAMERA_RTSP_TRANSPORT,
            "CAMERA_BUFFER_SIZE": AppSettings.CAMERA_BUFFER_SIZE,
            "CAMERA_USE_FFMPEG": AppSettings.CAMERA_USE_FFMPEG,
            "CAMERA_WEBCAM_BACKEND": AppSettings.CAMERA_WEBCAM_BACKEND
        }
        AppSettings.CAMERA_LOOP_FILE = True
        AppSettings.CAMERA_RECONNECT_SECONDS = 0.01
        AppSettings.CAMERA_RECONNECT_MAX_SECONDS = 0.04
        AppSettings.CAMERA_RTSP_TRANSPORT = "tcp"
        AppSettings.CAMERA_BUFFER_SIZE = 1
        AppSettings.CAMERA_USE_FFMPEG = False
        AppSettings.CAMERA_WEBCAM_BACKEND = "any"

    def tearDown(self):
        for name, value in self.original_settings.items():
            setattr(AppSettings, name, value)

    def test_synthetic_file_frames_loop_at_end(self):
        frames = [
            np.full((24, 32, 3), value, dtype=np.uint8)
            for value in (10, 20, 30)
        ]
        capture = _FakeCapture(frames)

        with (
            patch.object(
                Camera,
                "_create_capture",
                return_value=capture
            ),
            patch.object(Camera, "_is_file_source", return_value=True)
        ):
            camera = Camera(source="synthetic.avi", name="Synthetic")
            values = []

            for _ in range(5):
                success, frame = camera.read()
                self.assertTrue(success)
                values.append(int(frame[0, 0, 0]))

        self.assertEqual(values, [10, 20, 30, 10, 20])

    def test_camera_waits_then_recovers_after_read_failure(self):
        first = _FakeCapture([], opened=True)
        recovered_frame = np.full((24, 32, 3), 99, dtype=np.uint8)
        second = _FakeCapture([recovered_frame], opened=True)

        with patch.object(
            Camera,
            "_create_capture",
            side_effect=[first, second]
        ) as create_capture:
            camera = Camera(source=0, name="Synthetic")
            success, frame = camera.read()
            self.assertFalse(success)
            self.assertIsNone(frame)

            success, frame = camera.read()
            self.assertFalse(success)
            self.assertEqual(create_capture.call_count, 1)

            camera.next_reconnect_at = 0
            success, frame = camera.read()

        self.assertTrue(success)
        self.assertEqual(int(frame[0, 0, 0]), 99)
        self.assertEqual(camera.successful_reconnects, 1)
        self.assertGreaterEqual(camera.reconnect_attempts, 1)

    def test_rtsp_credentials_are_never_exposed_in_status(self):
        capture = _FakeCapture([], opened=False)

        with patch.object(
            Camera,
            "_create_capture",
            return_value=capture
        ):
            camera = Camera(
                source="rtsp://admin:secret@192.168.1.10:554/stream1"
            )

        status = camera.status()
        self.assertEqual(
            status["source"],
            "rtsp://192.168.1.10:554/stream1"
        )
        self.assertNotIn("secret", status["last_error"])
        self.assertEqual(status["buffer_size"], 1)

    def test_network_capture_requests_single_frame_buffer(self):
        capture = _FakeCapture([], opened=True)

        with patch.object(
            Camera,
            "_create_capture",
            return_value=capture
        ):
            Camera(
                source="rtsp://admin:secret@192.168.1.10:554/stream1"
            )

        self.assertIn(
            (cv2.CAP_PROP_BUFFERSIZE, 1),
            capture.set_calls
        )

    def test_invalid_rtsp_transport_is_rejected(self):
        AppSettings.CAMERA_RTSP_TRANSPORT = "invalid"

        with self.assertRaises(ValueError):
            Camera(source=0)

    def test_explicit_dshow_backend_is_used_for_webcam(self):
        AppSettings.CAMERA_WEBCAM_BACKEND = "dshow"
        capture = _FakeCapture([], opened=True)

        with patch.object(
            Camera,
            "_create_capture",
            return_value=capture
        ) as create_capture:
            Camera(source=0)

        create_capture.assert_called_once_with(cv2.CAP_DSHOW)

    def test_auto_backend_falls_back_when_dshow_cannot_open(self):
        AppSettings.CAMERA_WEBCAM_BACKEND = "auto"
        unavailable = _FakeCapture([], opened=False)
        available = _FakeCapture([], opened=True)

        with (
            patch("detection.camera.os.name", "nt"),
            patch.object(
                Camera,
                "_create_capture",
                side_effect=[unavailable, available]
            ) as create_capture
        ):
            camera = Camera(source=0)

        self.assertTrue(camera.connected)
        self.assertEqual(camera.active_backend, cv2.CAP_MSMF)
        self.assertEqual(
            [call.args[0] for call in create_capture.call_args_list],
            [cv2.CAP_DSHOW, cv2.CAP_MSMF]
        )


class _FakeCapture:

    def __init__(self, frames, opened=True):
        self.frames = [frame.copy() for frame in frames]
        self.opened = opened
        self.index = 0
        self.set_calls = []

    def isOpened(self):
        return self.opened

    def read(self):
        if self.index >= len(self.frames):
            return False, None

        frame = self.frames[self.index].copy()
        self.index += 1
        return True, frame

    def set(self, property_id, value):
        self.set_calls.append((property_id, value))
        self.index = 0
        return True

    def release(self):
        self.opened = False


if __name__ == "__main__":
    unittest.main()
