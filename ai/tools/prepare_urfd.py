import argparse
import json
import logging
import subprocess
import sys
from pathlib import Path

import cv2
import imageio_ffmpeg


LOGGER = logging.getLogger(__name__)


def prepare_directory(
    source_directory: str | Path,
    output_directory: str | Path
) -> list[dict]:
    source_directory = Path(source_directory)
    output_directory = Path(output_directory)
    videos = sorted(source_directory.glob("*.mp4"))

    if not videos:
        raise ValueError(f"No MP4 videos found in {source_directory}.")

    output_directory.mkdir(parents=True, exist_ok=True)
    return [
        crop_rgb_stream(video, output_directory / video.name)
        for video in videos
    ]


def _video_metadata(video_path: str | Path) -> dict:
    video_path = Path(video_path)
    capture = cv2.VideoCapture(str(video_path))

    if not capture.isOpened():
        raise ValueError(f"Cannot open video: {video_path}")

    try:
        fps = float(capture.get(cv2.CAP_PROP_FPS) or 0)
        frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    finally:
        capture.release()

    if fps <= 0 or frames <= 0 or width <= 0 or height <= 0:
        raise ValueError(f"Invalid video metadata: {video_path}")

    return {
        "fps": round(fps, 3),
        "frames": frames,
        "resolution": f"{width}x{height}",
        "duration_seconds": round(frames / fps, 3)
    }


def crop_rgb_stream(
    source_path: str | Path,
    output_path: str | Path
) -> dict:
    source_path = Path(source_path)
    output_path = Path(output_path)
    source_metadata = _video_metadata(source_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    command = [
        imageio_ffmpeg.get_ffmpeg_exe(),
        "-y",
        "-i",
        str(source_path),
        "-vf",
        "crop=iw/2:ih:iw/2:0",
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "18",
        "-pix_fmt",
        "yuv420p",
        str(output_path)
    ]
    process = subprocess.run(
        command,
        capture_output=True,
        text=True,
        check=False
    )

    if process.returncode != 0 or not output_path.is_file():
        error_lines = process.stderr.strip().splitlines()
        error_message = error_lines[-1] if error_lines else "Unknown FFmpeg error"
        raise ValueError(f"Cannot create video {output_path}: {error_message}")

    output_metadata = _video_metadata(output_path)
    LOGGER.info("Prepared %s", output_path.name)
    return {
        "source": str(source_path),
        "output": str(output_path),
        "source_resolution": source_metadata["resolution"],
        **output_metadata
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Crop the RGB half from UR Fall Detection composite videos."
        )
    )
    parser.add_argument("--source-directory", required=True)
    parser.add_argument("--output-directory", required=True)
    return parser.parse_args()


def main() -> int:
    logging.basicConfig(level=logging.INFO)
    args = parse_args()

    try:
        results = prepare_directory(
            args.source_directory,
            args.output_directory
        )
    except (OSError, ValueError) as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False))
        return 2

    print(
        json.dumps(
            {
                "prepared": len(results),
                "videos": results
            },
            ensure_ascii=False,
            indent=2
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
