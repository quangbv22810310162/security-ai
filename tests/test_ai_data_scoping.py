import sys
import unittest
from pathlib import Path

from sqlalchemy import insert


AI_ROOT = Path(__file__).resolve().parents[1] / "ai"
sys.path.insert(0, str(AI_ROOT))

from reports.report_repository import ReportRepository
from audit.audit_repository import AuditRepository
from settings.app_settings import AppSettings
from storage.alert_reader import AlertReader
from storage.alert_repository import AlertRepository
from storage.database import Database


class AIDataScopingTests(unittest.TestCase):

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
    def test_reports_are_filtered_by_camera(self):
        repository = ReportRepository()
        repository.save(self._report("camera-a", "HIGH"))
        repository.save(self._report("camera-b", "LOW"))

        camera_a_rows = repository.get_latest(20, "camera-a")

        self.assertEqual(len(camera_a_rows), 1)
        self.assertEqual(camera_a_rows[0][2], "HIGH")
        self.assertEqual(
            repository.count_by_risk("camera-b"),
            [("LOW", 1)]
        )

    def test_alerts_are_filtered_by_camera(self):
        with self.database.engine.begin() as connection:
            connection.execute(
                insert(self.database.alerts),
                [
                    self._alert("camera-a", "HIGH"),
                    self._alert("camera-b", "LOW")
                ]
            )

        rows = AlertReader().get_latest(20, "camera-b")

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][3], "LOW")
        self.assertEqual(rows[0][8], "camera-b")

    def test_operator_can_review_alert_without_changing_ai_status(self):
        with self.database.engine.begin() as connection:
            result = connection.execute(
                insert(self.database.alerts).values(
                    **self._alert("camera-a", "HIGH")
                )
            )
            alert_id = result.inserted_primary_key[0]

        repository = AlertRepository()
        updated = repository.update_review(
            alert_id,
            "resolved",
            {
                "user_id": 7,
                "username": "operator-one"
            },
            "Checked the monitored area"
        )

        self.assertEqual(updated["status"], "created")
        self.assertEqual(updated["review_status"], "resolved")
        self.assertEqual(
            updated["reviewed_by_username"],
            "operator-one"
        )
        self.assertEqual(
            updated["review_note"],
            "Checked the monitored area"
        )

    def test_invalid_review_status_is_rejected(self):
        repository = AlertRepository()

        with self.assertRaises(ValueError):
            repository.update_review(
                1,
                "deleted",
                {"user_id": 1, "username": "admin"}
            )

    def test_audit_log_preserves_actor_target_and_details(self):
        repository = AuditRepository()
        repository.record(
            {"user_id": 1, "username": "admin"},
            "alert.reviewed",
            "alert",
            10,
            camera_id="camera-a",
            details={"review_status": "resolved"}
        )

        logs = repository.get_latest()

        self.assertEqual(len(logs), 1)
        self.assertEqual(logs[0]["actor_username"], "admin")
        self.assertEqual(logs[0]["target_id"], "10")
        self.assertEqual(logs[0]["camera_id"], "camera-a")
        self.assertEqual(
            logs[0]["details"]["review_status"],
            "resolved"
        )

    @staticmethod
    def _report(camera_id, risk):
        return {
            "camera_id": camera_id,
            "generated_at": 1.0,
            "overall_risk": risk,
            "summary": f"{camera_id} summary",
            "recommendation": "review",
            "objects": [],
            "events": [],
            "risks": [],
            "alerts": [],
            "decisions": [],
            "timeline": []
        }

    @staticmethod
    def _alert(camera_id, risk):
        return {
            "camera_id": camera_id,
            "tracker_id": 1,
            "object_type": "person",
            "risk_level": risk,
            "score": 0.8,
            "reason": "test",
            "timestamp": 1.0,
            "status": "created"
        }


if __name__ == "__main__":
    unittest.main()
