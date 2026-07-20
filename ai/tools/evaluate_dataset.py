import argparse
import json
import sys

from evaluation.video_evaluator import (
    VideoEvaluator,
    save_evaluation_report
)
from settings.app_settings import AppSettings


def parse_args():
    parser = argparse.ArgumentParser(
        description="Evaluate Security AI on labeled videos."
    )
    parser.add_argument("--manifest", required=True)
    parser.add_argument(
        "--output-directory",
        default=str(AppSettings.PROJECT_ROOT / "exports" / "evaluation")
    )
    parser.add_argument("--sample-fps", type=float, default=5)
    parser.add_argument(
        "--tolerance-seconds",
        type=float,
        default=1
    )
    return parser.parse_args()


def main():
    args = parse_args()

    try:
        report = VideoEvaluator().evaluate(
            args.manifest,
            args.sample_fps,
            args.tolerance_seconds
        )
        json_path, csv_path = save_evaluation_report(
            report,
            args.output_directory
        )
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False))
        return 2

    print(
        json.dumps(
            {
                "summary": report["summary"],
                "json_report": str(json_path),
                "csv_report": str(csv_path)
            },
            ensure_ascii=False,
            indent=2
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
