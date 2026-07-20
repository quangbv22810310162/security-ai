import csv
import json
import time
from pathlib import Path

import cv2

from evaluation.manifest import load_manifest
from evaluation.metrics import (
    ObservedEvent,
    aggregate_metrics,
    calculate_metrics
)


class VideoEvaluator:

    def __init__(
        self,
        pipeline_factory=None,
        capture_factory=None
    ):
        self.pipeline_factory = (
            pipeline_factory or self._default_pipeline_factory
        )
        self.capture_factory = capture_factory or cv2.VideoCapture

    def evaluate(
        self,
        manifest_path,
        sample_fps=5,
        tolerance_seconds=1.0
    ):
        if sample_fps <= 0:
            raise ValueError("sample_fps must be greater than zero.")

        manifest = load_manifest(manifest_path)
        results = [
            self._evaluate_scenario(
                scenario,
                manifest["monitored_events"],
                sample_fps,
                tolerance_seconds
            )
            for scenario in manifest["scenarios"]
        ]
        return {
            "manifest": str(manifest["manifest_path"]),
            "summary": aggregate_metrics(results),
            "scenarios": results
        }

    def _evaluate_scenario(
        self,
        scenario,
        monitored_events,
        sample_fps,
        tolerance_seconds
    ):
        capture = self.capture_factory(str(scenario["video"]))

        if not capture.isOpened():
            raise ValueError(f"Cannot open video: {scenario['video']}")

        source_fps = capture.get(cv2.CAP_PROP_FPS) or sample_fps
        frame_count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        duration_seconds = (
            frame_count / source_fps
            if frame_count > 0 and source_fps > 0
            else 0.0
        )
        sample_interval = max(1, round(source_fps / sample_fps))
        pipeline = self.pipeline_factory(
            scenario,
            monitored_events
        )
        observations = []
        frame_index = 0
        processed_frames = 0
        processing_seconds = 0.0

        try:
            while True:
                success, frame = capture.read()

                if not success or frame is None:
                    break

                if frame_index % sample_interval == 0:
                    timestamp = frame_index / source_fps
                    started = time.perf_counter()
                    observations.extend(
                        pipeline.process(frame, timestamp)
                    )
                    processing_seconds += time.perf_counter() - started
                    processed_frames += 1

                frame_index += 1
        finally:
            capture.release()

        if duration_seconds <= 0 and source_fps > 0:
            duration_seconds = frame_index / source_fps

        observed_events = [
            ObservedEvent(**item)
            for item in observations
        ]
        metrics = calculate_metrics(
            scenario["expected"],
            observed_events,
            duration_seconds,
            tolerance_seconds
        )

        return {
            "id": scenario["id"],
            "video": str(scenario["video"]),
            "duration_seconds": round(duration_seconds, 3),
            "processed_frames": processed_frames,
            "processing_seconds": processing_seconds,
            "processing_fps": round(
                processed_frames / processing_seconds,
                2
            ) if processing_seconds else 0.0,
            "metrics": metrics,
            "expected": [event.__dict__ for event in scenario["expected"]],
            "observed": [event.__dict__ for event in observed_events]
        }

    @staticmethod
    def _default_pipeline_factory(scenario, monitored_events):
        from evaluation.pipeline import EvaluationPipeline

        return EvaluationPipeline(
            scenario["camera_id"],
            scenario["zones"],
            scenario["thresholds"],
            monitored_events
        )


def save_evaluation_report(report, output_directory):
    output_directory = Path(output_directory)
    output_directory.mkdir(parents=True, exist_ok=True)
    json_path = output_directory / "evaluation-report.json"
    csv_path = output_directory / "evaluation-summary.csv"
    json_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    with csv_path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(
            [
                "scenario",
                "duration_seconds",
                "tp",
                "fp",
                "fn",
                "precision",
                "recall",
                "f1",
                "false_positives_per_hour",
                "processing_fps"
            ]
        )

        for scenario in report["scenarios"]:
            metrics = scenario["metrics"]
            writer.writerow(
                [
                    scenario["id"],
                    scenario["duration_seconds"],
                    metrics["true_positives"],
                    metrics["false_positives"],
                    metrics["false_negatives"],
                    metrics["precision"],
                    metrics["recall"],
                    metrics["f1"],
                    metrics["false_positives_per_hour"],
                    scenario["processing_fps"]
                ]
            )

    return json_path, csv_path
