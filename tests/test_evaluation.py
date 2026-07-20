import sys
import unittest
from pathlib import Path

import cv2
import numpy as np


AI_ROOT = Path(__file__).resolve().parents[1] / "ai"
sys.path.insert(0, str(AI_ROOT))

from evaluation.manifest import load_manifest
from evaluation.metrics import (
    ExpectedEvent,
    ObservedEvent,
    aggregate_metrics,
    calculate_metrics
)
from evaluation.video_evaluator import VideoEvaluator


class EvaluationTests(unittest.TestCase):

    manifest_path = (
        Path(__file__).parent
        / "fixtures"
        / "evaluation-manifest.json"
    )

    def test_metrics_calculate_tp_fp_fn_and_false_alarms_per_hour(self):
        expected = [
            ExpectedEvent("person_running", 5, 10, "medium"),
            ExpectedEvent(
                "person_in_restricted_zone",
                20,
                25,
                "high"
            )
        ]
        observed = [
            ObservedEvent("person_running", 6, "medium", 1),
            ObservedEvent("person_running", 40, "medium", 2)
        ]

        metrics = calculate_metrics(expected, observed, 60)

        self.assertEqual(metrics["true_positives"], 1)
        self.assertEqual(metrics["false_positives"], 1)
        self.assertEqual(metrics["false_negatives"], 1)
        self.assertEqual(metrics["precision"], 0.5)
        self.assertEqual(metrics["recall"], 0.5)
        self.assertEqual(metrics["f1"], 0.5)
        self.assertEqual(metrics["false_positives_per_hour"], 60)

    def test_manifest_and_video_evaluator_support_injected_pipeline(self):
        manifest = load_manifest(self.manifest_path)
        self.assertEqual(manifest["scenarios"][0]["id"], "synthetic-running")
        self.assertEqual(
            manifest["scenarios"][0]["thresholds"]["confidence"],
            0.5
        )
        self.assertFalse(
            manifest["scenarios"][0]["thresholds"]["pose_enabled"]
        )
        evaluator = VideoEvaluator(
            pipeline_factory=lambda scenario, events: _FakePipeline(),
            capture_factory=lambda path: _FakeCapture()
        )

        report = evaluator.evaluate(
            self.manifest_path,
            sample_fps=5,
            tolerance_seconds=0
        )

        self.assertEqual(report["summary"]["true_positives"], 1)
        self.assertEqual(report["summary"]["false_positives"], 0)
        self.assertEqual(report["summary"]["false_negatives"], 0)
        self.assertEqual(report["summary"]["precision"], 1)
        self.assertGreater(report["summary"]["processing_fps"], 0)

    def test_aggregate_metrics_weights_counts_not_scenario_averages(self):
        scenarios = [
            {
                "duration_seconds": 1800,
                "processed_frames": 100,
                "processing_seconds": 10,
                "metrics": {
                    "true_positives": 3,
                    "false_positives": 1,
                    "false_negatives": 0
                }
            },
            {
                "duration_seconds": 1800,
                "processed_frames": 50,
                "processing_seconds": 5,
                "metrics": {
                    "true_positives": 0,
                    "false_positives": 0,
                    "false_negatives": 1
                }
            }
        ]

        summary = aggregate_metrics(scenarios)

        self.assertEqual(summary["precision"], 0.75)
        self.assertEqual(summary["recall"], 0.75)
        self.assertEqual(summary["false_positives_per_hour"], 1)
        self.assertEqual(summary["processing_fps"], 10)


class _FakeCapture:

    def __init__(self):
        self.index = 0
        self.frames = [
            np.zeros((24, 32, 3), dtype=np.uint8)
            for _ in range(10)
        ]

    def isOpened(self):
        return True

    def get(self, property_id):
        if property_id == cv2.CAP_PROP_FPS:
            return 10

        if property_id == cv2.CAP_PROP_FRAME_COUNT:
            return len(self.frames)

        return 0

    def read(self):
        if self.index >= len(self.frames):
            return False, None

        frame = self.frames[self.index]
        self.index += 1
        return True, frame

    def release(self):
        return None


class _FakePipeline:

    def __init__(self):
        self.emitted = False

    def process(self, frame, timestamp):
        if self.emitted or timestamp < 0.4:
            return []

        self.emitted = True
        return [
            {
                "event": "person_running",
                "timestamp": timestamp,
                "risk": "medium",
                "tracker_id": 1
            }
        ]


if __name__ == "__main__":
    unittest.main()
