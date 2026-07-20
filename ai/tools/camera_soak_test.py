import argparse
import csv
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from pathlib import Path

from detection.camera import Camera
from settings.app_settings import AppSettings
from settings.camera_config import load_camera_configs


def parse_args():
    parser = argparse.ArgumentParser(
        description="Run an 8-24 hour reliability test on camera sources."
    )
    parser.add_argument("--camera-id")
    parser.add_argument("--duration-hours", type=float, default=8)
    parser.add_argument("--sample-fps", type=float, default=1)
    parser.add_argument("--checkpoint-seconds", type=float, default=60)
    parser.add_argument("--minimum-success-rate", type=float, default=0.95)
    parser.add_argument("--maximum-consecutive-failures", type=int, default=30)
    parser.add_argument(
        "--output-directory",
        default=str(AppSettings.PROJECT_ROOT / "exports" / "soak-tests")
    )
    return parser.parse_args()


def validate_args(args):
    if not 0 < args.duration_hours <= 72:
        raise ValueError("duration-hours must be between 0 and 72.")

    if args.sample_fps <= 0:
        raise ValueError("sample-fps must be greater than zero.")

    if args.checkpoint_seconds <= 0:
        raise ValueError("checkpoint-seconds must be greater than zero.")

    if not 0 <= args.minimum_success_rate <= 1:
        raise ValueError("minimum-success-rate must be between 0 and 1.")

    if args.maximum_consecutive_failures < 0:
        raise ValueError(
            "maximum-consecutive-failures cannot be negative."
        )


def selected_configs(camera_id):
    configs = load_camera_configs()

    if not camera_id:
        return configs

    selected = [
        config
        for config in configs
        if config.camera_id == camera_id
    ]

    if not selected:
        raise ValueError(f"Camera not found: {camera_id}.")

    return selected


def run_camera_soak(config, args, output_directory):
    started_at = time.time()
    deadline = time.monotonic() + args.duration_hours * 3600
    sample_interval = 1 / args.sample_fps
    next_checkpoint = time.monotonic()
    attempts = 0
    successful_frames = 0
    current_failures = 0
    longest_failure_streak = 0
    first_frame_seconds = None
    dimensions = None
    output_directory.mkdir(parents=True, exist_ok=True)
    csv_path = output_directory / f"{config.camera_id}-checkpoints.csv"

    with redirect_stdout(sys.stderr):
        camera = Camera(source=config.source, name=config.name)

    with csv_path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "timestamp",
                "elapsed_seconds",
                "attempts",
                "successful_frames",
                "success_rate",
                "current_failure_streak",
                "longest_failure_streak",
                "reconnect_attempts",
                "successful_reconnects",
                "width",
                "height",
                "last_error"
            ]
        )
        writer.writeheader()

        try:
            while time.monotonic() < deadline:
                cycle_started = time.monotonic()
                attempts += 1

                with redirect_stdout(sys.stderr):
                    success, frame = camera.read()

                if success and frame is not None:
                    successful_frames += 1
                    current_failures = 0

                    if first_frame_seconds is None:
                        first_frame_seconds = time.time() - started_at

                    dimensions = (int(frame.shape[1]), int(frame.shape[0]))
                else:
                    current_failures += 1
                    longest_failure_streak = max(
                        longest_failure_streak,
                        current_failures
                    )

                if time.monotonic() >= next_checkpoint:
                    _write_checkpoint(
                        writer,
                        file,
                        camera,
                        started_at,
                        attempts,
                        successful_frames,
                        current_failures,
                        longest_failure_streak,
                        dimensions
                    )
                    next_checkpoint = (
                        time.monotonic() + args.checkpoint_seconds
                    )

                remaining = sample_interval - (
                    time.monotonic() - cycle_started
                )

                if remaining > 0:
                    time.sleep(remaining)
        finally:
            camera.release()
            _write_checkpoint(
                writer,
                file,
                camera,
                started_at,
                attempts,
                successful_frames,
                current_failures,
                longest_failure_streak,
                dimensions
            )

    success_rate = (
        successful_frames / attempts
        if attempts
        else 0.0
    )
    status = camera.status()
    passed = (
        success_rate >= args.minimum_success_rate
        and longest_failure_streak
        <= args.maximum_consecutive_failures
        and successful_frames > 0
    )

    return {
        "camera_id": config.camera_id,
        "name": config.name,
        "source": status["source"],
        "passed": passed,
        "duration_seconds": round(time.time() - started_at, 2),
        "attempts": attempts,
        "successful_frames": successful_frames,
        "success_rate": round(success_rate, 4),
        "first_frame_seconds": (
            round(first_frame_seconds, 3)
            if first_frame_seconds is not None
            else None
        ),
        "longest_failure_streak": longest_failure_streak,
        "reconnect_attempts": status["reconnect_attempts"],
        "successful_reconnects": status["successful_reconnects"],
        "dimensions": (
            {"width": dimensions[0], "height": dimensions[1]}
            if dimensions
            else None
        ),
        "checkpoint_csv": str(csv_path)
    }


def _write_checkpoint(
    writer,
    file,
    camera,
    started_at,
    attempts,
    successful_frames,
    current_failures,
    longest_failure_streak,
    dimensions
):
    status = camera.status()
    writer.writerow(
        {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "elapsed_seconds": round(time.time() - started_at, 2),
            "attempts": attempts,
            "successful_frames": successful_frames,
            "success_rate": round(
                successful_frames / attempts if attempts else 0,
                4
            ),
            "current_failure_streak": current_failures,
            "longest_failure_streak": longest_failure_streak,
            "reconnect_attempts": status["reconnect_attempts"],
            "successful_reconnects": status["successful_reconnects"],
            "width": dimensions[0] if dimensions else "",
            "height": dimensions[1] if dimensions else "",
            "last_error": status["last_error"] or ""
        }
    )
    file.flush()


def main():
    args = parse_args()

    try:
        validate_args(args)
        configs = selected_configs(args.camera_id)
        output_directory = (
            Path(args.output_directory)
            / time.strftime("%Y%m%d-%H%M%S")
        )

        with ThreadPoolExecutor(max_workers=len(configs)) as executor:
            results = list(
                executor.map(
                    lambda config: run_camera_soak(
                        config,
                        args,
                        output_directory
                    ),
                    configs
                )
            )
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False))
        return 2

    report = {
        "passed": all(item["passed"] for item in results),
        "duration_hours_requested": args.duration_hours,
        "camera_count": len(results),
        "results": results
    }
    report_path = output_directory / "soak-test-report.json"
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"Report: {report_path}", file=sys.stderr)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
