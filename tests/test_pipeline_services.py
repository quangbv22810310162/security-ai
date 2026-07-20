import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np


AI_ROOT = Path(__file__).resolve().parents[1] / "ai"
sys.path.insert(0, str(AI_ROOT))

from decision.decision_engine import DecisionEngine
from events.event_service import EventService
from events.event_type import EventType
from object_manager.object_manager import ObjectManager
from objects.object_type import ObjectType
from risk.object_risk_analyzer import ObjectRiskAnalyzer
from risk.risk_level import RiskLevel


class PipelineServiceTests(unittest.TestCase):

    def test_object_manager_tracks_motion_and_empty_detections(self):
        manager = ObjectManager()
        empty = SimpleNamespace(tracker_id=None)
        self.assertEqual(manager.update(empty), [])
        first = self._detections([0, 0, 10, 10])
        second = self._detections([10, 0, 20, 10])

        with patch(
            "object_manager.object_manager.time.time",
            side_effect=[100.0, 101.0]
        ):
            first_objects = manager.update(first)
            second_objects = manager.update(second)

        self.assertIs(first_objects[0], second_objects[0])
        self.assertEqual(second_objects[0].center, (15, 5))
        self.assertEqual(second_objects[0].object_type, ObjectType.PERSON)
        self.assertGreater(second_objects[0].speed, 0)
        self.assertEqual(second_objects[0].duration, 1)

        invalid = self._detections([0, 0, 10, 10], tracker_id=-1)
        self.assertEqual(manager.update(invalid), [])

    def test_object_manager_removes_stale_tracker_state(self):
        manager = ObjectManager(object_ttl_seconds=1)
        manager.update(
            self._detections([0, 0, 10, 10]),
            current_time=0
        )
        empty = SimpleNamespace(tracker_id=None)

        manager.update(empty, current_time=0.5)
        self.assertEqual(len(manager.objects), 1)

        manager.update(empty, current_time=1.1)
        self.assertEqual(manager.objects, {})

    def test_event_service_maps_security_scenarios(self):
        states = [
            self._state(
                9,
                ObjectType.PERSON,
                action="lying_still",
                action_duration=35
            ),
            self._state(
                10,
                ObjectType.PERSON,
                action="fall_detected"
            ),
            self._state(1, ObjectType.PERSON, in_zone=True),
            self._state(2, ObjectType.PERSON, status="running"),
            self._state(3, ObjectType.PERSON, status="standing_still"),
            self._state(4, ObjectType.PERSON),
            self._state(5, ObjectType.CAT),
            self._state(6, ObjectType.BACKPACK),
            self._state(7, ObjectType.KNIFE),
            self._state(8, ObjectType.CAR)
        ]

        events = EventService().process(states)

        self.assertEqual(
            [event.event_type for event in events],
            [
                EventType.PERSON_LYING_STILL,
                EventType.PERSON_FALL_DETECTED,
                EventType.PERSON_IN_RESTRICTED_ZONE,
                EventType.PERSON_RUNNING,
                EventType.PERSON_STANDING_LONG,
                EventType.PERSON_DETECTED,
                EventType.ANIMAL_DETECTED,
                EventType.BAG_DETECTED,
                EventType.WEAPON_DETECTED,
                EventType.OBJECT_DETECTED
            ]
        )

    def test_risk_analyzer_prioritizes_fall_and_lying_still(self):
        analyzer = ObjectRiskAnalyzer()
        fall = analyzer.analyze(
            self._state(
                1,
                ObjectType.PERSON,
                in_zone=True,
                action="fall_detected"
            )
        )
        lying = analyzer.analyze(
            self._state(
                2,
                ObjectType.PERSON,
                action="lying_still",
                action_duration=45
            )
        )

        self.assertEqual(fall.risk_level, RiskLevel.HIGH)
        self.assertEqual(fall.reason, "Phát hiện người té ngã")
        self.assertEqual(lying.risk_level, RiskLevel.CRITICAL)
        self.assertIn("45.0 giây", lying.reason)

    def test_decision_engine_maps_every_risk_level(self):
        risks = [
            self._risk(1, RiskLevel.CRITICAL),
            self._risk(2, RiskLevel.HIGH),
            self._risk(3, RiskLevel.MEDIUM),
            self._risk(4, RiskLevel.LOW),
            self._risk(5, RiskLevel.NONE)
        ]

        decisions = DecisionEngine().decide(risks)

        self.assertEqual(
            [decision.action for decision in decisions],
            [
                "emergency_alert",
                "send_alert",
                "monitor",
                "log_only",
                "ignore"
            ]
        )

    @staticmethod
    def _detections(xyxy, tracker_id=1):
        return SimpleNamespace(
            xyxy=np.array([xyxy], dtype=float),
            tracker_id=np.array([tracker_id]),
            class_id=np.array([0]),
            confidence=np.array([0.9])
        )

    @staticmethod
    def _state(
        tracker_id,
        object_type,
        status="normal",
        in_zone=False,
        action="normal",
        action_duration=0
    ):
        return SimpleNamespace(
            tracker_id=tracker_id,
            object_type=object_type,
            in_restricted_zone=in_zone,
            status=status,
            center=(10, 10),
            duration=5,
            action=action,
            action_duration=action_duration
        )

    @staticmethod
    def _risk(tracker_id, risk_level):
        return SimpleNamespace(
            tracker_id=tracker_id,
            object_type=ObjectType.PERSON,
            risk_level=risk_level,
            reason="test"
        )


if __name__ == "__main__":
    unittest.main()
