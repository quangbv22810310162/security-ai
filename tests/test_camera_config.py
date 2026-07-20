import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch


AI_ROOT = Path(__file__).resolve().parents[1] / "ai"
sys.path.insert(0, str(AI_ROOT))

from settings.camera_config import load_camera_configs


class CameraConfigTests(unittest.TestCase):

    def test_each_camera_can_override_ai_thresholds(self):
        configs = [
            {
                "id": "front-gate",
                "name": "Front gate",
                "source": 0,
                "confidence": 0.42,
                "running_speed_threshold": 75,
                "standing_speed_threshold": 4,
                "standing_duration_seconds": 20,
                "loitering_seconds": 30,
                "fall_aspect_ratio_threshold": 1.25,
                "fall_confirmation_seconds": 0.7,
                "lying_duration_seconds": 25,
                "lying_motion_grace_seconds": 0.8
            }
        ]

        with patch.dict(
            os.environ,
            {"CAMERAS_JSON": json.dumps(configs)},
            clear=False
        ):
            config = load_camera_configs()[0]

        self.assertEqual(config.confidence, 0.42)
        self.assertEqual(config.running_speed_threshold, 75)
        self.assertEqual(config.standing_speed_threshold, 4)
        self.assertEqual(config.standing_duration_seconds, 20)
        self.assertEqual(config.loitering_seconds, 30)
        self.assertEqual(config.fall_aspect_ratio_threshold, 1.25)
        self.assertEqual(config.fall_confirmation_seconds, 0.7)
        self.assertEqual(config.lying_duration_seconds, 25)
        self.assertEqual(config.lying_motion_grace_seconds, 0.8)

    def test_invalid_camera_confidence_is_rejected(self):
        configs = [
            {
                "id": "front-gate",
                "source": 0,
                "confidence": 1.5
            }
        ]

        with patch.dict(
            os.environ,
            {"CAMERAS_JSON": json.dumps(configs)},
            clear=False
        ):
            with self.assertRaises(ValueError):
                load_camera_configs()


if __name__ == "__main__":
    unittest.main()
