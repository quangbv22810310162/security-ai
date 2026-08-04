import sys
import shutil
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np


AI_ROOT = Path(__file__).resolve().parents[1] / "ai"
sys.path.insert(0, str(AI_ROOT))

from alerts.alert_service import AlertService
from alerts.alert_status import AlertStatus
from objects.object_type import ObjectType
from risk.risk_level import RiskLevel
from risk.risk_state import RiskState
from settings.app_settings import AppSettings
from storage.incident_clip_service import IncidentClipService


class IncidentWorkflowTests(unittest.TestCase):

    def setUp(self):
        self.original_settings = {
            name: getattr(AppSettings, name)
            for name in [
                "INCIDENT_CLIP_PRE_SECONDS",
                "INCIDENT_CLIP_POST_SECONDS",
                "INCIDENT_CLIP_RETENTION_DAYS",
                "INCIDENT_CLIP_JPEG_QUALITY",
                "PROCESS_FPS",
                "ALERT_DUPLICATE_COOLDOWN_SECONDS",
                "ALERT_DUPLICATE_DISTANCE_PIXELS"
            ]
        }
        AppSettings.INCIDENT_CLIP_PRE_SECONDS = 10
        AppSettings.INCIDENT_CLIP_POST_SECONDS = 15
        AppSettings.INCIDENT_CLIP_RETENTION_DAYS = 30
        AppSettings.INCIDENT_CLIP_JPEG_QUALITY = 75
        AppSettings.PROCESS_FPS = 5
        AppSettings.ALERT_DUPLICATE_COOLDOWN_SECONDS = 8
        AppSettings.ALERT_DUPLICATE_DISTANCE_PIXELS = 50

    def tearDown(self):
        for name, value in self.original_settings.items():
            setattr(AppSettings, name, value)

    def test_incident_clip_contains_pre_and_post_event_frames(self):
        updates = []
        written_frames = []
        written_fps = []
        repository = SimpleNamespace(
            update_clip=lambda *args: updates.append(args)
        )

        def writer(frames, output_path, fps):
            written_frames.extend(frames)
            written_fps.append(fps)
            output_path.write_bytes(b"incident-video")

        directory = Path(__file__).resolve().parent / "incident-clip-work"
        shutil.rmtree(directory, ignore_errors=True)

        try:
            service = IncidentClipService(
                "camera-a",
                alert_repository=repository,
                base_dir=directory,
                clip_writer=writer
            )
            frame = np.zeros((24, 32, 3), dtype=np.uint8)
            event_time = 2_000_000_000.0

            for timestamp in [
                event_time - 11,
                event_time - 10,
                event_time - 5,
                event_time
            ]:
                service.capture_frame(frame, timestamp)

            alert = SimpleNamespace(event_type="person_fall_detected")
            self.assertTrue(service.start_alert(7, alert, event_time))
            service.capture_frame(frame, event_time + 10)
            service.capture_frame(frame, event_time + 15)
            service.close()

            self.assertEqual(written_frames[0][0], event_time - 10)
            self.assertEqual(written_frames[-1][0], event_time + 15)
            self.assertEqual(updates[0][0], 7)
            self.assertAlmostEqual(written_fps[0], 0.16, places=2)
            self.assertEqual(
                updates[0][2:],
                (event_time - 10, event_time + 15)
            )
            self.assertTrue((directory / updates[0][1]).is_file())
        finally:
            shutil.rmtree(directory, ignore_errors=True)

    def test_duplicate_alert_is_suppressed_after_tracker_id_churn(self):
        now = [100.0]
        service = AlertService(clock=lambda: now[0])
        first = self._risk(1, (100, 100), "person_running")
        nearby_new_tracker = self._risk(
            2,
            (125, 120),
            "person_running"
        )
        distant_new_tracker = self._risk(
            3,
            (400, 400),
            "person_running"
        )

        self.assertEqual(
            service.process([first])[0].status,
            AlertStatus.CREATED
        )
        now[0] = 101.0
        self.assertEqual(service.process([nearby_new_tracker]), [])
        distant_alert = service.process([distant_new_tracker])
        self.assertEqual(distant_alert[0].status, AlertStatus.CREATED)

    def test_same_tracker_changed_behavior_emits_update(self):
        service = AlertService(clock=lambda: 100.0)
        service.process([self._risk(1, (100, 100), "person_running")])
        changed = self._risk(
            1,
            (100, 100),
            "crowd_detected"
        )
        alerts = service.process([changed])

        self.assertEqual(alerts[0].status, AlertStatus.UPDATED)
        self.assertEqual(alerts[0].event_type, "crowd_detected")

    @staticmethod
    def _risk(tracker_id, center, event_type):
        return RiskState(
            tracker_id=tracker_id,
            object_type=ObjectType.PERSON,
            status="running",
            risk_level=RiskLevel.MEDIUM,
            score=0.6,
            reason="Người đang chạy",
            event_type=event_type,
            center=center
        )


if __name__ == "__main__":
    unittest.main()
