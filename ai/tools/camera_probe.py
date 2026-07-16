import argparse
import json
import sys
import time
from contextlib import redirect_stdout

from detection.camera import Camera
from settings.camera_config import load_camera_configs


def parse_args():
    parser = argparse.ArgumentParser(
        description=(
            "Test configured camera streams without loading the AI model."
        )
    )
    parser.add_argument(
        "--camera-id",
        help="Only test one configured camera id."
    )
    parser.add_argument(
        "--duration-seconds",
        type=float,
        default=10,
        help="Sampling duration for each camera."
    )
    parser.add_argument(
        "--sample-fps",
        type=float,
        default=5,
        help="Maximum frame samples per second."
    )
    parser.add_argument(
        "--minimum-frames",
        type=int,
        default=5,
        help="Minimum successful frames required."
    )
    parser.add_argument(
        "--minimum-success-rate",
        type=float,
        default=0.8,
        help="Minimum successful read ratio from 0 to 1."
    )
    return parser.parse_args()


def validate_args(args):
    if args.duration_seconds <= 0:
        raise ValueError("duration-seconds must be greater than 0.")

    if args.sample_fps <= 0:
        raise ValueError("sample-fps must be greater than 0.")

    if args.minimum_frames < 1:
        raise ValueError("minimum-frames must be at least 1.")

    if not 0 <= args.minimum_success_rate <= 1:
        raise ValueError(
            "minimum-success-rate must be between 0 and 1."
        )


def select_configs(camera_id):
    configs = load_camera_configs()

    if camera_id is None:
        return configs

    selected = [
        config
        for config in configs
        if config.camera_id == camera_id
    ]

    if not selected:
        raise ValueError(f"Camera not found: {camera_id}.")

    return selected


def probe_camera(config, args):
    started_at = time.time()

    with redirect_stdout(sys.stderr):
        camera = Camera(source=config.source, name=config.name)
    deadline = time.monotonic() + args.duration_seconds
    sample_interval = 1 / args.sample_fps
    attempts = 0
    successful_frames = 0
    first_frame_seconds = None
    dimensions = None

    try:
        while time.monotonic() < deadline:
            cycle_started = time.monotonic()
            attempts += 1
            with redirect_stdout(sys.stderr):
                success, frame = camera.read()

            if success and frame is not None:
                successful_frames += 1

                if first_frame_seconds is None:
                    first_frame_seconds = round(
                        time.time() - started_at,
                        3
                    )

                dimensions = {
                    "width": int(frame.shape[1]),
                    "height": int(frame.shape[0])
                }

            remaining = sample_interval - (
                time.monotonic() - cycle_started
            )

            if remaining > 0:
                time.sleep(remaining)
    finally:
        camera.release()

    success_rate = (
        successful_frames / attempts
        if attempts
        else 0.0
    )
    passed = (
        successful_frames >= args.minimum_frames
        and success_rate >= args.minimum_success_rate
    )
    status = camera.status()

    return {
        "camera_id": config.camera_id,
        "name": config.name,
        "source": status["source"],
        "passed": passed,
        "duration_seconds": round(time.time() - started_at, 2),
        "attempts": attempts,
        "successful_frames": successful_frames,
        "success_rate": round(success_rate, 4),
        "first_frame_seconds": first_frame_seconds,
        "dimensions": dimensions,
        "last_error": status["last_error"],
        "reconnect_attempts": status["reconnect_attempts"],
        "successful_reconnects": status["successful_reconnects"]
    }


def main():
    args = parse_args()

    try:
        validate_args(args)
        configs = select_configs(args.camera_id)
        results = [
            probe_camera(config, args)
            for config in configs
        ]
    except (ValueError, json.JSONDecodeError) as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False))
        return 2

    passed = all(result["passed"] for result in results)
    print(
        json.dumps(
            {
                "passed": passed,
                "camera_count": len(results),
                "results": results
            },
            ensure_ascii=False,
            indent=2
        )
    )
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
