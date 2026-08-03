import sys
import unittest
from pathlib import Path
from unittest.mock import Mock

import numpy as np
import supervision as sv


AI_ROOT = Path(__file__).resolve().parents[1] / "ai"
sys.path.insert(0, str(AI_ROOT))

from tracking.tracker import Tracker
from tracking.tracking_service import TrackingService


class TrackingAdapterTests(unittest.TestCase):

    def test_uses_current_tracker_update_api(self):
        backend = Mock()
        backend.update.return_value = "tracked"
        tracker = Tracker(backend)

        result = tracker.update("detections")

        self.assertEqual(result, "tracked")
        backend.update.assert_called_once_with("detections")

    def test_supports_legacy_supervision_fallback(self):
        backend = _LegacyTracker()
        tracker = Tracker(backend)

        result = tracker.update("detections")

        self.assertEqual(result, "legacy-tracked")
        self.assertEqual(backend.received, "detections")

    def test_tracking_service_isolates_person_and_furniture_ids(self):
        service = TrackingService(tracker_factory=_FixedIdTracker)
        detections = sv.Detections(
            xyxy=np.array(
                [
                    [10, 10, 50, 100],
                    [5, 60, 80, 120]
                ],
                dtype=float
            ),
            confidence=np.array([0.9, 0.8]),
            class_id=np.array([0, 57])
        )

        tracked = service.process(detections)
        ids_by_class = {
            int(class_id): int(tracker_id)
            for class_id, tracker_id in zip(
                tracked.class_id,
                tracked.tracker_id
            )
        }

        self.assertEqual(ids_by_class[0], 7)
        self.assertEqual(ids_by_class[57], 57_000_007)
        self.assertNotEqual(ids_by_class[0], ids_by_class[57])


class _LegacyTracker:

    def update_with_detections(self, detections):
        self.received = detections
        return "legacy-tracked"


class _FixedIdTracker:

    def update(self, detections):
        detections.tracker_id = np.full(
            len(detections),
            7,
            dtype=int
        )
        return detections


if __name__ == "__main__":
    unittest.main()
