import sys
import unittest
from pathlib import Path
from types import SimpleNamespace


AI_ROOT = Path(__file__).resolve().parents[1] / "ai"
sys.path.insert(0, str(AI_ROOT))

from behavior.behavior_service import BehaviorService
from events.event_service import EventService
from events.event_type import EventType
from object_manager.tracked_object import TrackedObject
from objects.object_mapper import ObjectMapper
from objects.object_type import ObjectType
from risk.risk_level import RiskLevel
from risk.risk_service import RiskService


class AdvancedBehaviorTests(unittest.TestCase):

    def test_crowd_creates_one_group_event_and_risk(self):
        thresholds = self._thresholds(
            crowd_count_threshold=4,
            crowd_confirmation_seconds=1
        )
        service = BehaviorService(thresholds=thresholds)
        people = [
            self._person(index, (20 + index * 10, 50))
            for index in range(1, 5)
        ]

        service.process(people, (100, 100, 3), now=0)
        states = service.process(people, (100, 100, 3), now=1.1)
        events = EventService().process(states)
        risks = RiskService().process(states)

        self.assertTrue(all(state.crowd_detected for state in states))
        self.assertEqual(sum(state.crowd_anchor for state in states), 1)
        self.assertEqual(states[0].crowd_size, 4)
        self.assertEqual(
            sum(event.event_type == EventType.CROWD_DETECTED for event in events),
            1
        )
        self.assertEqual(
            sum(risk.risk_level == RiskLevel.MEDIUM for risk in risks),
            1
        )

    def test_wrong_way_uses_configured_camera_direction(self):
        thresholds = self._thresholds(
            wrong_way_direction_x=1,
            wrong_way_direction_y=0,
            wrong_way_min_displacement_ratio=0.2,
            wrong_way_confirmation_seconds=0.5
        )
        service = BehaviorService(thresholds=thresholds)
        person = self._person(
            7,
            (30, 50),
            history=[(90, 50), (30, 50)]
        )

        service.process([person], (100, 100, 3), now=0)
        state = service.process(
            [person],
            (100, 100, 3),
            now=0.6
        )[0]
        risk = RiskService().process([state])[0]

        self.assertTrue(state.wrong_way)
        self.assertEqual(state.status, "wrong_way")
        self.assertEqual(risk.risk_level, RiskLevel.MEDIUM)

    def test_close_high_speed_people_are_marked_as_possible_fight(self):
        thresholds = self._thresholds(
            fight_distance_ratio=0.2,
            fight_speed_threshold=80,
            fight_confirmation_seconds=0.5
        )
        service = BehaviorService(thresholds=thresholds)
        first = self._person(3, (45, 50), speed=120)
        second = self._person(9, (55, 50), speed=130)
        third = self._person(12, (50, 55), speed=125)

        service.process([first, second, third], (100, 100, 3), now=0)
        states = service.process(
            [first, second, third],
            (100, 100, 3),
            now=0.6
        )
        events = EventService().process(states)
        risks = RiskService().process(states)

        self.assertTrue(all(state.suspected_fight for state in states))
        self.assertEqual(sum(state.fight_anchor for state in states), 1)
        self.assertEqual(
            sum(event.event_type == EventType.POSSIBLE_FIGHT for event in events),
            1
        )
        self.assertEqual(
            sum(risk.risk_level == RiskLevel.HIGH for risk in risks),
            1
        )

    def test_upward_motion_in_climb_zone_is_marked(self):
        zone_provider = SimpleNamespace(
            get=lambda camera_id: [
                {
                    "name": "Hàng rào",
                    "type": "climb",
                    "points": [
                        {"x": 0.1, "y": 0.1},
                        {"x": 0.9, "y": 0.1},
                        {"x": 0.9, "y": 0.9},
                        {"x": 0.1, "y": 0.9}
                    ]
                }
            ]
        )
        thresholds = self._thresholds(
            climbing_vertical_ratio=0.2,
            climbing_confirmation_seconds=0.5
        )
        service = BehaviorService(
            "camera-a",
            zone_provider,
            thresholds
        )
        person = self._person(
            4,
            (50, 30),
            history=[(50, 80), (50, 30)],
            bbox=(40, 10, 60, 80)
        )

        service.process([person], (100, 100, 3), now=0)
        state = service.process(
            [person],
            (100, 100, 3),
            now=0.6
        )[0]

        self.assertTrue(state.in_climb_zone)
        self.assertTrue(state.suspected_climbing)
        self.assertEqual(state.status, "possible_climbing")

    def test_stationary_baggage_without_nearby_person_is_unattended(self):
        thresholds = self._thresholds(
            unattended_object_seconds=1,
            unattended_person_distance_ratio=0.2,
            unattended_max_speed_threshold=5
        )
        service = BehaviorService(thresholds=thresholds)
        bag = self._object(11, ObjectType.BAG, 26, (80, 80))

        service.process([bag], (100, 100, 3), now=0)
        state = service.process(
            [bag],
            (100, 100, 3),
            now=1.1
        )[0]
        event = EventService().process([state])[0]
        risk = RiskService().process([state])[0]

        self.assertTrue(state.unattended_object)
        self.assertGreaterEqual(state.unattended_duration, 1)
        self.assertEqual(event.event_type, EventType.UNATTENDED_OBJECT)
        self.assertEqual(risk.risk_level, RiskLevel.HIGH)

    def test_coco_knife_class_reaches_weapon_risk(self):
        self.assertEqual(ObjectMapper.map_coco(43), ObjectType.KNIFE)
        knife = self._object(12, ObjectType.KNIFE, 43, (20, 20))
        state = BehaviorService(
            thresholds=self._thresholds()
        ).process([knife], (100, 100, 3), now=0)[0]
        risk = RiskService().process([state])[0]

        self.assertEqual(risk.risk_level, RiskLevel.HIGH)

    @staticmethod
    def _thresholds(**overrides):
        values = {
            "motion_reference_width": 100,
            "running_speed_threshold": 1000,
            "standing_speed_threshold": 1,
            "standing_duration_seconds": 1000,
            "loitering_seconds": 1000,
            "crowd_count_threshold": 99,
            "crowd_confirmation_seconds": 1,
            "wrong_way_direction_x": 0,
            "wrong_way_direction_y": 0,
            "wrong_way_min_displacement_ratio": 0.1,
            "wrong_way_confirmation_seconds": 1,
            "unattended_object_seconds": 1000,
            "unattended_person_distance_ratio": 0.2,
            "unattended_max_speed_threshold": 5,
            "fight_distance_ratio": 0.1,
            "fight_speed_threshold": 1000,
            "fight_confirmation_seconds": 1,
            "climbing_vertical_ratio": 0.1,
            "climbing_confirmation_seconds": 1
        }
        values.update(overrides)
        return SimpleNamespace(**values)

    @staticmethod
    def _person(
        tracker_id,
        center,
        history=None,
        speed=0,
        bbox=(40, 20, 60, 90)
    ):
        person = AdvancedBehaviorTests._object(
            tracker_id,
            ObjectType.PERSON,
            0,
            center,
            history,
            speed,
            bbox
        )
        return person

    @staticmethod
    def _object(
        tracker_id,
        object_type,
        class_id,
        center,
        history=None,
        speed=0,
        bbox=(10, 10, 30, 30)
    ):
        return TrackedObject(
            tracker_id=tracker_id,
            class_id=class_id,
            object_type=object_type,
            confidence=0.9,
            first_seen=0,
            last_seen=1,
            center=center,
            history=list(history or [center]),
            speed=speed,
            avg_speed=speed,
            bbox=bbox
        )


if __name__ == "__main__":
    unittest.main()
