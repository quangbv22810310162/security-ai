import sys
import unittest
from pathlib import Path


AI_ROOT = Path(__file__).resolve().parents[1] / "ai"
sys.path.insert(0, str(AI_ROOT))

from settings.app_settings import AppSettings
from settings.camera_config import _camera_config, with_camera_overrides
from storage.calibration_repository import CalibrationRepository
from storage.database import Database


class CameraCalibrationTests(unittest.TestCase):

    def setUp(self):
        self.original_database_url = AppSettings.DATABASE_URL
        AppSettings.DATABASE_URL = "sqlite:///:memory:"
        Database.engines = {}
        Database.initialized_urls = set()
        self.database = Database()

    def tearDown(self):
        for engine in Database.engines.values():
            engine.dispose()

        Database.engines = {}
        Database.initialized_urls = set()
        AppSettings.DATABASE_URL = self.original_database_url

    def test_camera_overrides_are_validated_and_persisted(self):
        base = _camera_config("camera-a", "Camera A", 0)
        calibrated = with_camera_overrides(
            base,
            {
                "confidence": 0.7,
                "fall_confirmation_seconds": 1.2,
                "crowd_count_threshold": 6
            }
        )

        self.assertEqual(calibrated.confidence, 0.7)
        self.assertEqual(calibrated.fall_confirmation_seconds, 1.2)
        self.assertEqual(calibrated.crowd_count_threshold, 6)

        repository = CalibrationRepository(
            database=self.database,
            clock=lambda: 123.0
        )
        saved = repository.save(
            "camera-a",
            {"confidence": 0.7},
            {
                "user_id": 1,
                "username": "admin"
            }
        )

        self.assertEqual(saved["thresholds"], {"confidence": 0.7})
        self.assertEqual(saved["updated_at"], 123.0)
        self.assertTrue(repository.delete("camera-a"))
        self.assertIsNone(repository.get("camera-a"))

    def test_unknown_calibration_field_is_rejected(self):
        base = _camera_config("camera-a", "Camera A", 0)

        with self.assertRaises(ValueError):
            with_camera_overrides(base, {"unsupported": 1})


if __name__ == "__main__":
    unittest.main()
