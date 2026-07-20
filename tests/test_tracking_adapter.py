import sys
import unittest
from pathlib import Path
from unittest.mock import Mock


AI_ROOT = Path(__file__).resolve().parents[1] / "ai"
sys.path.insert(0, str(AI_ROOT))

from tracking.tracker import Tracker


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


class _LegacyTracker:

    def update_with_detections(self, detections):
        self.received = detections
        return "legacy-tracked"


if __name__ == "__main__":
    unittest.main()
