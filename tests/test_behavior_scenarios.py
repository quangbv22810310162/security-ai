import sys
import unittest
from pathlib import Path
from types import SimpleNamespace


AI_ROOT = Path(__file__).resolve().parents[1] / "ai"
sys.path.insert(0, str(AI_ROOT))

from alerts.alert_service import AlertService
from alerts.alert_status import AlertStatus
from behavior.analyzers.motion_analyzer import MotionAnalyzer
from behavior.behavior_service import BehaviorService
from object_manager.tracked_object import TrackedObject
from objects.object_type import ObjectType
from risk.risk_level import RiskLevel
from risk.risk_service import RiskService
from settings.app_settings import AppSettings


class BehaviorScenarioTests(unittest.TestCase):

    def test_motion_speed_is_normalized_across_frame_widths(self):
        thresholds = SimpleNamespace(
            motion_reference_width=640,
            running_speed_threshold=100,
            standing_speed_threshold=8,
            standing_duration_seconds=10
        )
        analyzer = MotionAnalyzer(thresholds)
        low_resolution_state = SimpleNamespace(
            object_type=ObjectType.PERSON,
            speed=60,
            avg_speed=60,
            duration=1
        )
        high_resolution_state = SimpleNamespace(
            object_type=ObjectType.PERSON,
            speed=240,
            avg_speed=240,
            duration=1
        )
        low_resolution_track = SimpleNamespace(
            running_count=0,
            standing_count=0
        )
        high_resolution_track = SimpleNamespace(
            running_count=0,
            standing_count=0
        )

        analyzer.set_frame_shape((240, 320, 3))

        for _ in range(5):
            low_result = analyzer.analyze(
                low_resolution_state,
                low_resolution_track
            )

        analyzer.set_frame_shape((720, 1280, 3))

        for _ in range(5):
            high_result = analyzer.analyze(
                high_resolution_state,
                high_resolution_track
            )

        self.assertEqual(low_result["normalized_avg_speed"], 120)
        self.assertEqual(high_result["normalized_avg_speed"], 120)
        self.assertEqual(low_result["status"], "running")
        self.assertEqual(high_result["status"], "running")

    def test_close_up_partial_person_does_not_trigger_running(self):
        thresholds = SimpleNamespace(
            motion_reference_width=640,
            running_speed_threshold=100,
            running_max_aspect_ratio=0.95,
            person_bbox_edge_margin_ratio=0.02,
            person_bbox_max_area_ratio=0.65,
            standing_speed_threshold=8,
            standing_duration_seconds=10
        )
        analyzer = MotionAnalyzer(thresholds)
        analyzer.set_frame_shape((480, 640, 3))
        close_up_state = SimpleNamespace(
            object_type=ObjectType.PERSON,
            bbox=(0, 40, 640, 480),
            speed=220,
            avg_speed=180,
            duration=2
        )
        tracked_object = SimpleNamespace(
            running_count=0,
            standing_count=0
        )

        for _ in range(8):
            result = analyzer.analyze(close_up_state, tracked_object)

        self.assertEqual(result["status"], "normal")
        self.assertEqual(result["running_count"], 0)
        self.assertTrue(result["bbox_clipped"])
        self.assertFalse(result["motion_geometry_reliable"])

    def test_running_intrusion_escalation_and_resolution(self):
        zone_provider = SimpleNamespace(
            get=lambda camera_id: [
                {
                    "name": "Front yard",
                    "points": [
                        {"x": 0.25, "y": 0.25},
                        {"x": 0.75, "y": 0.25},
                        {"x": 0.75, "y": 0.75},
                        {"x": 0.25, "y": 0.75}
                    ]
                }
            ]
        )
        behavior_service = BehaviorService("camera-a", zone_provider)
        risk_service = RiskService()
        alert_service = AlertService()
        tracked_object = self._person(center=(15, 15), avg_speed=150)

        for _ in range(5):
            behavior_states = behavior_service.process(
                [tracked_object],
                (100, 100, 3)
            )

        self.assertEqual(behavior_states[0].status, "running")
        self.assertFalse(behavior_states[0].in_restricted_zone)
        risk_states = risk_service.process(behavior_states)
        self.assertEqual(risk_states[0].risk_level, RiskLevel.MEDIUM)
        alerts = alert_service.process(risk_states)
        self.assertEqual(alerts[0].status, AlertStatus.CREATED)

        self.assertEqual(alert_service.process(risk_states), [])

        tracked_object.center = (50, 50)
        behavior_states = behavior_service.process(
            [tracked_object],
            (100, 100, 3)
        )
        risk_states = risk_service.process(behavior_states)
        self.assertTrue(behavior_states[0].in_restricted_zone)
        self.assertEqual(risk_states[0].risk_level, RiskLevel.HIGH)
        alerts = alert_service.process(risk_states)
        self.assertEqual(alerts[0].status, AlertStatus.UPDATED)

        alert_service.resolve_after_seconds = 0
        alerts = alert_service.process([])
        self.assertEqual(alerts[0].status, AlertStatus.RESOLVED)

    def test_person_overlapping_couch_is_marked_as_supported(self):
        service = BehaviorService("camera-a")
        person = self._person(
            center=(75, 55),
            avg_speed=0
        )
        person.bbox = (40, 20, 110, 90)
        couch = TrackedObject(
            tracker_id=2,
            class_id=57,
            object_type=ObjectType.COUCH,
            confidence=0.8,
            first_seen=0,
            last_seen=1,
            center=(80, 85),
            bbox=(45, 55, 120, 110),
            history=[(80, 85)]
        )

        first = service.process(
            [person, couch],
            (120, 160, 3),
            now=0
        )
        states = service.process(
            [person, couch],
            (120, 160, 3),
            now=0.5
        )

        self.assertFalse(first[0].on_support_surface)
        self.assertTrue(states[0].on_support_surface)
        self.assertEqual(states[0].support_surface_type, "couch")
        self.assertGreater(states[0].support_overlap_ratio, 0.4)

    def test_loitering_and_non_person_scenarios(self):
        zone_provider = SimpleNamespace(
            get=lambda camera_id: [
                {
                    "points": [
                        {"x": 0.1, "y": 0.1},
                        {"x": 0.9, "y": 0.1},
                        {"x": 0.9, "y": 0.9},
                        {"x": 0.1, "y": 0.9}
                    ]
                }
            ]
        )
        service = BehaviorService("camera-a", zone_provider)
        loitering_person = self._person(
            center=(50, 50),
            avg_speed=0,
            duration=AppSettings.LOITERING_SECONDS + 1
        )
        cat = TrackedObject(
            tracker_id=2,
            class_id=15,
            object_type=ObjectType.CAT,
            confidence=0.9,
            first_seen=0,
            last_seen=1,
            center=(5, 5)
        )

        states = service.process(
            [loitering_person, cat],
            (100, 100, 3)
        )
        risks = RiskService().process(states)

        self.assertTrue(states[0].is_loitering)
        self.assertEqual(risks[0].risk_level, RiskLevel.HIGH)
        self.assertEqual(states[1].status, "object_detected")
        self.assertEqual(risks[1].risk_level, RiskLevel.NONE)

    @staticmethod
    def _person(center, avg_speed, duration=1):
        half_width = 5
        half_height = 10
        return TrackedObject(
            tracker_id=1,
            class_id=0,
            object_type=ObjectType.PERSON,
            confidence=0.95,
            first_seen=0,
            last_seen=duration,
            center=center,
            bbox=(
                center[0] - half_width,
                center[1] - half_height,
                center[0] + half_width,
                center[1] + half_height
            ),
            history=[center],
            speed=avg_speed,
            avg_speed=avg_speed,
            duration=duration
        )


if __name__ == "__main__":
    unittest.main()
