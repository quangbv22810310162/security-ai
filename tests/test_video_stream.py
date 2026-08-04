import importlib
import sys
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import cv2
import numpy as np


AI_ROOT = Path(__file__).resolve().parents[1] / "ai"
sys.path.insert(0, str(AI_ROOT))

from settings.app_settings import AppSettings


class VideoStreamTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.original_modules = {
            name: sys.modules.get(name)
            for name in ("app", "storage.recording_service")
        }
        app_module = types.ModuleType("app")
        app_module.SecurityAIApp = _UnusedSecurityAIApp
        recording_module = types.ModuleType("storage.recording_service")
        recording_module.RecordingService = _UnusedRecordingService
        sys.modules["app"] = app_module
        sys.modules["storage.recording_service"] = recording_module
        sys.modules.pop("api.video_stream", None)
        cls.video_stream_module = importlib.import_module(
            "api.video_stream"
        )
        cls.VideoStream = cls.video_stream_module.VideoStream

    @classmethod
    def tearDownClass(cls):
        sys.modules.pop("api.video_stream", None)

        for name, module in cls.original_modules.items():
            if module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = module

    def test_health_masks_credentials_and_exposes_threshold_profile(self):
        stream = self._stream()
        health = stream.health()

        self.assertEqual(
            health["camera"]["source"],
            "rtsp://192.168.1.10:554/stream"
        )
        self.assertEqual(health["thresholds"]["confidence"], 0.45)
        self.assertEqual(
            health["thresholds"]["running_speed_threshold"],
            70
        )
        self.assertEqual(
            health["thresholds"]["motion_reference_width"],
            AppSettings.MOTION_REFERENCE_WIDTH
        )
        self.assertEqual(
            health["thresholds"]["running_max_aspect_ratio"],
            0.9
        )
        self.assertEqual(
            health["thresholds"]["person_bbox_edge_margin_ratio"],
            0.03
        )
        self.assertEqual(
            health["thresholds"]["person_bbox_max_area_ratio"],
            0.6
        )
        frame = stream._build_status_frame()
        self.assertIsInstance(frame, bytes)
        self.assertGreater(len(frame), 100)

    def test_process_frame_updates_state_stream_and_notifications(self):
        notification_service = Mock()
        stream = self._stream(notification_service)
        stream.state_builder = _FakeStateBuilder()
        stream.app = _FakeProcessingApp()
        stream.recording_service = Mock()
        frame = np.zeros((48, 64, 3), dtype=np.uint8)

        with patch.object(AppSettings, "SNAPSHOT_ENABLED", False):
            stream._process_frame(frame)

        self.assertEqual(stream.frame_sequence, 1)
        self.assertIsInstance(stream.latest_frame_bytes, bytes)
        stream.recording_service.write.assert_called_once()
        stream.app.alert_repository.save.assert_called_once()
        notification_service.enqueue_alert.assert_called_once()
        self.assertEqual(stream.health()["frames_processed"], 1)
        self.assertEqual(stream.current_frame(), stream.latest_frame_bytes)

        generator = stream.generate_frames()
        chunk = next(generator)
        self.assertIn(b"Content-Type: image/jpeg", chunk)
        stream.stop_event.set()
        generator.close()

    def test_snapshot_cooldown_and_frame_rate_helpers(self):
        stream = self._stream()
        frame = np.zeros((24, 32, 3), dtype=np.uint8)
        risk = SimpleNamespace(
            tracker_id=3,
            risk_level=SimpleNamespace(value="high")
        )

        with (
            patch.object(AppSettings, "SNAPSHOT_ENABLED", True),
            patch.object(AppSettings, "SNAPSHOT_COOLDOWN_SECONDS", 10),
            patch.object(
                self.video_stream_module.cv2,
                "imwrite",
                return_value=True
            )
        ):
            path = stream._save_snapshot_if_needed(frame, [risk])
            second = stream._save_snapshot_if_needed(frame, [risk])

        self.assertIn("tracker_3_high.jpg", path)
        self.assertIsNone(second)
        stream.stop_event = Mock()

        with patch.object(AppSettings, "PROCESS_FPS", 10):
            stream._limit_processing_rate(
                self.video_stream_module.time.monotonic()
            )

        stream.stop_event.wait.assert_called_once()

        with patch.object(AppSettings, "PROCESS_FPS", 0):
            stream.stop_event.reset_mock()
            stream._limit_processing_rate(0)

        stream.stop_event.wait.assert_not_called()

    def test_preview_is_resized_without_changing_source_frame(self):
        stream = self._stream()
        frame = np.zeros((720, 1280, 3), dtype=np.uint8)

        with (
            patch.object(AppSettings, "STREAM_MAX_WIDTH", 640),
            patch.object(AppSettings, "STREAM_JPEG_QUALITY", 70)
        ):
            frame_bytes = stream._encode_preview_frame(frame)

        decoded = cv2.imdecode(
            np.frombuffer(frame_bytes, dtype=np.uint8),
            cv2.IMREAD_COLOR
        )
        self.assertEqual(frame.shape, (720, 1280, 3))
        self.assertEqual(decoded.shape, (360, 640, 3))

    def test_latest_frame_mode_drops_older_captured_frames(self):
        stream = self._stream()
        stream.latest_frame_mode = True
        stream.latest_camera_frame = np.full(
            (24, 32, 3),
            77,
            dtype=np.uint8
        )
        stream.capture_sequence = 5

        success, frame = stream._read_camera_frame()

        self.assertTrue(success)
        self.assertEqual(stream.processed_capture_sequence, 5)
        self.assertEqual(int(frame[0, 0, 0]), 77)
        frame[0, 0, 0] = 0
        self.assertEqual(int(stream.latest_camera_frame[0, 0, 0]), 77)

    def test_capture_worker_keeps_only_latest_network_frame(self):
        stream = self._stream()
        camera = SimpleNamespace(last_error=None)
        source_frames = [
            np.full((8, 8, 3), value, dtype=np.uint8)
            for value in (10, 20)
        ]

        def read_frame():
            if source_frames:
                return True, source_frames.pop(0)

            stream.stop_event.set()
            return False, None

        camera.read = read_frame
        stream.app = SimpleNamespace(camera=camera)

        stream._capture_latest_frames()

        self.assertEqual(stream.capture_sequence, 2)
        self.assertEqual(int(stream.latest_camera_frame[0, 0, 0]), 20)

    def test_publish_guards_and_future_errors_do_not_escape(self):
        stream = self._stream()
        stream._publish_state(SimpleNamespace())
        success = Mock()
        success.result.return_value = None
        stream._handle_publish_result(success)
        success.result.assert_called_once()
        failed = Mock()
        failed.result.side_effect = RuntimeError("socket closed")
        stream._handle_publish_result(failed)

    def _stream(self, notification_service=None):
        config = SimpleNamespace(
            camera_id="coverage-camera",
            name="Coverage camera",
            source="rtsp://admin:secret@192.168.1.10:554/stream",
            confidence=0.45,
            running_speed_threshold=70,
            running_max_aspect_ratio=0.9,
            person_bbox_edge_margin_ratio=0.03,
            person_bbox_max_area_ratio=0.6,
            standing_speed_threshold=5,
            standing_duration_seconds=12,
            loitering_seconds=20
        )

        with patch.object(Path, "mkdir"):
            return self.VideoStream(
                camera_config=config,
                notification_service=notification_service
            )


class _FakeStateBuilder:

    def build(self, *args, **kwargs):
        return SimpleNamespace(
            camera_id=kwargs["camera_id"],
            snapshot_path=kwargs["snapshot_path"]
        )


class _FakeProcessingApp:

    def __init__(self):
        detection = SimpleNamespace(tracker_id=np.array([1]))
        behavior = SimpleNamespace(tracker_id=1)
        risk = SimpleNamespace(
            tracker_id=1,
            risk_level=SimpleNamespace(value="high")
        )
        alert = SimpleNamespace(
            tracker_id=1,
            risk_level="high",
            status=SimpleNamespace(value="created")
        )
        self.camera = SimpleNamespace(
            status=lambda: {
                "name": "Coverage camera",
                "source": "synthetic",
                "connected": True
            }
        )
        self.inference = SimpleNamespace(run=Mock(return_value=detection))
        self.tracking_service = SimpleNamespace(
            process=Mock(return_value=detection)
        )
        self.object_manager = SimpleNamespace(
            update=Mock(return_value=[SimpleNamespace()])
        )
        self.behavior_service = SimpleNamespace(
            process=Mock(return_value=[behavior])
        )
        self.event_service = SimpleNamespace(
            process=Mock(return_value=[])
        )
        self.risk_service = SimpleNamespace(
            process=Mock(return_value=[risk])
        )
        self.alert_service = SimpleNamespace(
            process=Mock(return_value=[alert])
        )
        self.decision_engine = SimpleNamespace(
            decide=Mock(return_value=[])
        )
        self.security_officer = SimpleNamespace(
            analyze=Mock(return_value=SimpleNamespace())
        )
        self.timeline_engine = SimpleNamespace(
            update=Mock(return_value=([], True))
        )
        self.visualizer = SimpleNamespace(
            draw=Mock(side_effect=lambda frame, *args: frame)
        )
        self.event_logger = SimpleNamespace(log=Mock())
        self.alert_repository = SimpleNamespace(
            save=Mock(return_value=42)
        )


class _UnusedSecurityAIApp:
    pass


class _UnusedRecordingService:
    pass


if __name__ == "__main__":
    unittest.main()
