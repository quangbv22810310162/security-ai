import sys
import unittest
from pathlib import Path
from types import SimpleNamespace


AI_ROOT = Path(__file__).resolve().parents[1] / "ai"
sys.path.insert(0, str(AI_ROOT))

from security_state.state_builder import StateBuilder


class StateBuilderTests(unittest.TestCase):

    def test_includes_frame_geometry_for_browser_overlay(self):
        object_type = SimpleNamespace(value="person")
        behavior = SimpleNamespace(
            tracker_id=7,
            object_type=object_type,
            status="normal",
            confidence=0.91,
            duration=1.5,
            speed=2.0,
            avg_speed=1.0,
            in_restricted_zone=False,
            is_loitering=False,
            bbox=(10.25, 20.5, 110.75, 220.0)
        )
        officer = SimpleNamespace(
            risk_level="LOW",
            summary="Bình thường",
            recommendation="Tiếp tục theo dõi"
        )

        state = StateBuilder().build(
            [behavior],
            [],
            [],
            [],
            [],
            officer,
            frame_shape=(720, 1280, 3),
            camera_id="camera-01",
            camera_name="Camera 01"
        )

        self.assertEqual(state.stats["frame_width"], 1280)
        self.assertEqual(state.stats["frame_height"], 720)
        self.assertEqual(
            state.objects[0]["bbox"],
            [10.2, 20.5, 110.8, 220.0]
        )


if __name__ == "__main__":
    unittest.main()
