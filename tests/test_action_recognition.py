import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np


AI_ROOT = Path(__file__).resolve().parents[1] / "ai"
sys.path.insert(0, str(AI_ROOT))

from action_recognition.action_recognition_service import (
    ActionRecognitionService
)
from action_recognition.models import PoseKeypoint, PoseObservation
from action_recognition.pose_estimator import PoseEstimator
from llm.security_officer import SecurityOfficer
from objects.object_type import ObjectType
from risk.risk_level import RiskLevel
from security_state.state_builder import StateBuilder


class ActionRecognitionTests(unittest.TestCase):

    def setUp(self):
        self.thresholds = SimpleNamespace(
            fall_aspect_ratio_threshold=1.1,
            fall_torso_angle_threshold=55,
            fall_vertical_speed_threshold=0.2,
            fall_strong_drop_speed_threshold=0.45,
            fall_upright_transition_seconds=1.0,
            fall_impact_confirmation_window_seconds=0.8,
            fall_confirmation_seconds=0.4,
            fall_drop_window_seconds=2.5,
            fall_alert_hold_seconds=3,
            lying_duration_seconds=3,
            lying_max_speed_threshold=12,
            lying_motion_grace_seconds=0.5,
            action_missing_grace_seconds=1.0,
            person_bbox_edge_margin_ratio=0.02,
            person_bbox_max_area_ratio=0.65
        )

    def test_bbox_motion_confirms_fall_then_lying_still(self):
        service = ActionRecognitionService(self.thresholds)

        standing = service.process(
            [self._state((40, 20, 80, 180), (60, 100))],
            frame_shape=(400, 300, 3),
            now=0
        )[0]
        possible = service.process(
            [self._state((20, 190, 180, 250), (100, 220))],
            frame_shape=(400, 300, 3),
            now=0.5
        )[0]
        fallen = service.process(
            [self._state((20, 190, 180, 250), (100, 220))],
            frame_shape=(400, 300, 3),
            now=1
        )[0]
        lying = service.process(
            [self._state((20, 190, 180, 250), (100, 220))],
            frame_shape=(400, 300, 3),
            now=4
        )[0]

        self.assertEqual(standing.action, "normal")
        self.assertEqual(possible.action, "possible_fall")
        self.assertEqual(fallen.action, "fall_detected")
        self.assertEqual(fallen.status, "fall_detected")
        self.assertEqual(lying.action, "lying_still")
        self.assertEqual(lying.status, "lying_still")
        self.assertGreater(lying.action_confidence, 0.8)
        self.assertFalse(lying.pose_available)

    def test_pose_can_confirm_horizontal_body(self):
        thresholds = SimpleNamespace(
            **{
                **vars(self.thresholds),
                "fall_aspect_ratio_threshold": 5.0
            }
        )
        service = ActionRecognitionService(thresholds)
        pose = self._horizontal_pose()

        service.process(
            [self._state((70, 20, 130, 180), (100, 100))],
            frame_shape=(400, 300, 3),
            now=0
        )
        service.process(
            [self._state((70, 140, 130, 260), (100, 200))],
            [pose],
            (400, 300, 3),
            now=0.5
        )
        fallen = service.process(
            [self._state((70, 140, 130, 260), (100, 200))],
            [pose],
            (400, 300, 3),
            now=1
        )[0]

        self.assertEqual(fallen.action, "fall_detected")
        self.assertTrue(fallen.pose_available)
        self.assertGreater(
            fallen.action_evidence["torso_angle_degrees"],
            80
        )

    def test_clipped_close_up_sitting_does_not_trigger_fall(self):
        service = ActionRecognitionService(self.thresholds)
        close_up = self._state(
            (0, 45, 640, 480),
            (320, 285)
        )
        moved_close_up = self._state(
            (0, 100, 640, 480),
            (320, 350)
        )

        service.process(
            [close_up],
            frame_shape=(480, 640, 3),
            now=0
        )
        possible = service.process(
            [moved_close_up],
            frame_shape=(480, 640, 3),
            now=0.2
        )[0]
        result = service.process(
            [moved_close_up],
            frame_shape=(480, 640, 3),
            now=1
        )[0]

        self.assertEqual(possible.action, "normal")
        self.assertEqual(result.action, "normal")
        self.assertTrue(result.action_evidence["bbox_clipped"])
        self.assertFalse(result.action_evidence["bbox_reliable"])
        self.assertFalse(result.action_evidence["horizontal"])

    def test_strong_drop_recovers_floor_fall_at_frame_edge(self):
        service = ActionRecognitionService(self.thresholds)
        standing = self._state(
            (100, 30, 140, 190),
            (120, 110)
        )
        floor_impact = self._state(
            (80, 170, 250, 240),
            (165, 205)
        )

        service.process(
            [standing],
            frame_shape=(240, 320, 3),
            now=0
        )
        possible = service.process(
            [floor_impact],
            frame_shape=(240, 320, 3),
            now=0.2
        )[0]
        self.assertEqual(possible.action, "possible_fall")

        fallen = service.process(
            [floor_impact],
            frame_shape=(240, 320, 3),
            now=0.7
        )[0]

        self.assertEqual(fallen.action, "fall_detected")
        self.assertTrue(fallen.action_evidence["bbox_clipped_bottom"])
        self.assertTrue(
            fallen.action_evidence["clipped_bbox_horizontal"]
        )

    def test_resting_on_support_surface_does_not_trigger_fall(self):
        service = ActionRecognitionService(self.thresholds)
        standing = self._state(
            (70, 20, 130, 180),
            (100, 100)
        )
        resting = self._state(
            (20, 170, 180, 250),
            (100, 210)
        )
        resting.on_support_surface = True
        resting.support_surface_type = "couch"
        resting.support_overlap_ratio = 0.72

        service.process(
            [standing],
            frame_shape=(400, 300, 3),
            now=0
        )
        possible = service.process(
            [resting],
            frame_shape=(400, 300, 3),
            now=1.5
        )[0]
        result = service.process(
            [resting],
            frame_shape=(400, 300, 3),
            now=5
        )[0]

        self.assertEqual(possible.action, "normal")
        self.assertEqual(result.action, "normal")
        self.assertTrue(
            result.action_evidence["suppressed_by_support_surface"]
        )
        self.assertEqual(
            result.action_evidence["support_surface_type"],
            "couch"
        )

    def test_bending_over_is_not_classified_as_fall(self):
        service = ActionRecognitionService(self.thresholds)

        service.process(
            [self._state((70, 20, 130, 180), (100, 100))],
            frame_shape=(400, 300, 3),
            now=0
        )
        bent = service.process(
            [self._state((70, 100, 150, 280), (110, 190))],
            [self._bending_pose()],
            (400, 300, 3),
            now=0.5
        )[0]
        confirmed = service.process(
            [self._state((70, 100, 150, 280), (110, 190))],
            [self._bending_pose()],
            (400, 300, 3),
            now=1
        )[0]

        self.assertEqual(bent.action, "normal")
        self.assertEqual(confirmed.action, "normal")
        self.assertGreater(
            confirmed.action_evidence["torso_angle_degrees"],
            80
        )
        self.assertLess(
            confirmed.action_evidence["body_angle_degrees"],
            30
        )

    def test_lying_uses_current_stationary_period(self):
        service = ActionRecognitionService(self.thresholds)
        falling = self._state((20, 190, 180, 250), (100, 220))
        falling.speed = 100
        falling.avg_speed = 100
        still = self._state((20, 190, 180, 250), (100, 220))
        still.speed = 0
        still.avg_speed = 100

        service.process(
            [self._state((40, 20, 80, 180), (60, 100))],
            frame_shape=(400, 300, 3),
            now=0
        )
        service.process(
            [falling],
            frame_shape=(400, 300, 3),
            now=0.5
        )
        service.process(
            [still],
            frame_shape=(400, 300, 3),
            now=1
        )
        lying = service.process(
            [still],
            frame_shape=(400, 300, 3),
            now=4
        )[0]

        self.assertEqual(lying.action, "lying_still")

    def test_lying_tolerates_brief_detection_jitter(self):
        thresholds = SimpleNamespace(
            **{
                **vars(self.thresholds),
                "lying_duration_seconds": 0.4,
                "lying_motion_grace_seconds": 0.3
            }
        )
        service = ActionRecognitionService(thresholds)
        horizontal = self._state((20, 190, 180, 250), (100, 220))
        jitter = self._state((20, 190, 180, 250), (100, 220))
        jitter.speed = 80

        service.process(
            [horizontal],
            frame_shape=(400, 300, 3),
            now=1
        )
        service.process(
            [jitter],
            frame_shape=(400, 300, 3),
            now=1.2
        )
        lying = service.process(
            [horizontal],
            frame_shape=(400, 300, 3),
            now=1.4
        )[0]

        self.assertEqual(lying.action, "lying_still")

    def test_safe_lying_zone_suppresses_fall_and_lying_alerts(self):
        service = ActionRecognitionService(self.thresholds)
        horizontal = self._state(
            (20, 190, 180, 250),
            (100, 220)
        )
        horizontal.in_safe_lying_zone = True

        service.process(
            [self._state((40, 20, 80, 180), (60, 100))],
            frame_shape=(400, 300, 3),
            now=0
        )
        suppressed = service.process(
            [horizontal],
            frame_shape=(400, 300, 3),
            now=0.5
        )[0]
        still_suppressed = service.process(
            [horizontal],
            frame_shape=(400, 300, 3),
            now=4
        )[0]

        self.assertEqual(suppressed.action, "normal")
        self.assertEqual(still_suppressed.action, "normal")
        self.assertTrue(
            still_suppressed.action_evidence[
                "suppressed_by_safe_zone"
            ]
        )

    def test_confirmed_fall_is_retained_during_detection_gap(self):
        thresholds = SimpleNamespace(
            **{
                **vars(self.thresholds),
                "fall_confirmation_seconds": 0.2,
                "lying_duration_seconds": 0.4
            }
        )
        service = ActionRecognitionService(thresholds)
        standing = self._state((40, 20, 80, 180), (60, 100))
        falling = self._state((20, 190, 180, 250), (100, 220))
        falling.speed = 100
        fallen = self._state((20, 190, 180, 250), (100, 220))

        service.process(
            [standing],
            frame_shape=(400, 300, 3),
            now=0
        )
        service.process(
            [falling],
            frame_shape=(400, 300, 3),
            now=0.2
        )
        confirmed = service.process(
            [fallen],
            frame_shape=(400, 300, 3),
            now=0.4
        )[0]
        service.process([], frame_shape=(400, 300, 3), now=0.6)
        retained = service.process(
            [],
            frame_shape=(400, 300, 3),
            now=0.8
        )[0]
        expired = service.process(
            [],
            frame_shape=(400, 300, 3),
            now=1.5
        )

        self.assertEqual(confirmed.action, "fall_detected")
        self.assertEqual(retained.action, "lying_still")
        self.assertTrue(
            retained.action_evidence[
                "retained_during_detection_gap"
            ]
        )
        self.assertEqual(expired, [])

    def test_pose_estimator_matches_pose_to_tracker_by_iou(self):
        keypoints = np.zeros((1, 17, 3), dtype=float)
        keypoints[:, :, 2] = 0.9
        result = SimpleNamespace(
            boxes=SimpleNamespace(
                xyxy=np.array([[10, 10, 110, 210]], dtype=float),
                conf=np.array([0.92], dtype=float)
            ),
            keypoints=SimpleNamespace(data=keypoints)
        )
        model = _FakePoseModel([result])
        estimator = PoseEstimator(
            settings=self._pose_settings(interval_frames=2),
            model=model
        )
        tracked = [
            SimpleNamespace(
                tracker_id=7,
                object_type=ObjectType.PERSON,
                bbox=(12, 12, 108, 208)
            )
        ]
        frame = np.zeros((240, 160, 3), dtype=np.uint8)

        first = estimator.estimate(frame, tracked)
        cached = estimator.estimate(frame, tracked)

        self.assertEqual(len(first), 1)
        self.assertEqual(first[0].tracker_id, 7)
        self.assertAlmostEqual(first[0].confidence, 0.92)
        self.assertIn("left_shoulder", first[0].keypoints)
        self.assertEqual(cached, first)
        self.assertEqual(model.calls, 1)

    def test_pose_estimator_is_optional_and_ignores_non_person(self):
        frame = np.zeros((32, 32, 3), dtype=np.uint8)
        disabled = PoseEstimator(
            settings=self._pose_settings(),
            model=_FakePoseModel([]),
            enabled=False
        )
        animal = SimpleNamespace(
            tracker_id=3,
            object_type=ObjectType.CAT,
            bbox=(0, 0, 10, 10)
        )

        self.assertEqual(disabled.estimate(frame, [animal]), [])

    def test_critical_action_reaches_officer_and_dashboard_state(self):
        behavior = self._state((20, 190, 180, 250), (100, 220))
        behavior.confidence = 0.91
        behavior.duration = 50
        behavior.speed = 0
        behavior.in_restricted_zone = False
        behavior.is_loitering = False
        behavior.action = "lying_still"
        behavior.action_confidence = 0.94
        behavior.action_duration = 45
        behavior.pose_available = True
        behavior.action_evidence = {"horizontal": True}
        risk = SimpleNamespace(
            tracker_id=1,
            object_type=ObjectType.PERSON,
            risk_level=RiskLevel.CRITICAL,
            score=0.98,
            reason="Người đã nằm bất động trong 45.0 giây"
        )
        officer = SecurityOfficer().analyze(
            [behavior],
            [risk],
            [],
            []
        )
        state = StateBuilder().build(
            [behavior],
            [],
            [risk],
            [],
            [],
            officer
        )

        self.assertEqual(officer.risk_level, "CRITICAL")
        self.assertIn("khẩn cấp y tế", officer.recommendation)
        self.assertEqual(state.stats["critical_risk"], 1)
        self.assertEqual(state.stats["high_risk"], 1)
        self.assertEqual(state.stats["lying_people"], 1)
        self.assertEqual(state.objects[0]["action"], "lying_still")
        self.assertTrue(state.objects[0]["pose_available"])

    @staticmethod
    def _state(bbox, center):
        return SimpleNamespace(
            tracker_id=1,
            object_type=ObjectType.PERSON,
            bbox=bbox,
            center=center,
            speed=0.0,
            avg_speed=0.0,
            in_safe_lying_zone=False,
            on_support_surface=False,
            support_surface_type=None,
            support_overlap_ratio=0.0,
            status="normal"
        )

    @staticmethod
    def _horizontal_pose():
        return PoseObservation(
            tracker_id=1,
            bbox=(70, 140, 130, 260),
            confidence=0.9,
            keypoints={
                "left_shoulder": PoseKeypoint(90, 190, 0.9),
                "right_shoulder": PoseKeypoint(90, 210, 0.9),
                "left_hip": PoseKeypoint(170, 195, 0.9),
                "right_hip": PoseKeypoint(170, 215, 0.9),
                "left_knee": PoseKeypoint(230, 198, 0.9),
                "right_knee": PoseKeypoint(230, 218, 0.9)
            }
        )

    @staticmethod
    def _bending_pose():
        return PoseObservation(
            tracker_id=1,
            bbox=(70, 100, 150, 280),
            confidence=0.9,
            keypoints={
                "left_shoulder": PoseKeypoint(80, 140, 0.9),
                "right_shoulder": PoseKeypoint(80, 160, 0.9),
                "left_hip": PoseKeypoint(150, 140, 0.9),
                "right_hip": PoseKeypoint(150, 160, 0.9),
                "left_ankle": PoseKeypoint(100, 260, 0.9),
                "right_ankle": PoseKeypoint(120, 260, 0.9)
            }
        )

    @staticmethod
    def _pose_settings(interval_frames=1):
        return SimpleNamespace(
            POSE_ENABLED=True,
            POSE_MODEL_PATH="unused.pt",
            POSE_IMAGE_SIZE=320,
            POSE_CONFIDENCE=0.4,
            POSE_KEYPOINT_CONFIDENCE=0.35,
            POSE_MATCH_IOU=0.25,
            POSE_INTERVAL_FRAMES=interval_frames,
            POSE_DEVICE=""
        )


class _FakePoseModel:

    def __init__(self, result):
        self.result = result
        self.calls = 0

    def __call__(self, frame, **kwargs):
        self.calls += 1
        return self.result


if __name__ == "__main__":
    unittest.main()
