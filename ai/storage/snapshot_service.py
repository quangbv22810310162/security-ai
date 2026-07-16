import time
from pathlib import Path

import cv2


class SnapshotService:

    def __init__(self):
        self.output_dir = (
            Path(__file__).resolve().parents[1]
            / "snapshots"
        )

        self.output_dir.mkdir(
            parents=True,
            exist_ok=True
        )

    def save(
        self,
        frame,
        tracker_id=None,
        risk_level="unknown"
    ):
        if frame is None:
            return None

        timestamp = int(time.time())

        tracker_part = (
            f"tracker_{tracker_id}"
            if tracker_id is not None
            else "scene"
        )

        filename = (
            f"incident_{timestamp}_"
            f"{tracker_part}_"
            f"{risk_level.lower()}.jpg"
        )

        output_path = self.output_dir / filename

        success = cv2.imwrite(
            str(output_path),
            frame
        )

        if not success:
            return None

        return str(output_path)