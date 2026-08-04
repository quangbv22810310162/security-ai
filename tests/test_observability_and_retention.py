import os
import sys
import unittest
from pathlib import Path

from sqlalchemy import func, insert, select


AI_ROOT = Path(__file__).resolve().parents[1] / "ai"
sys.path.insert(0, str(AI_ROOT))

from notifications.notification_repository import NotificationRepository
from observability.ai_quality_service import AIQualityService
from observability.operations_service import OperationsService
from observability.prometheus_metrics import PrometheusMetrics
from privacy.data_retention_service import DataRetentionService
from settings.app_settings import AppSettings
from storage.alert_reader import AlertReader
from storage.database import Database


class ObservabilityAndRetentionTests(unittest.TestCase):

    def setUp(self):
        self.setting_names = [
            "DATABASE_URL",
            "AI_QUALITY_WINDOW_DAYS",
            "AI_QUALITY_MIN_LABELED_ALERTS",
            "AI_QUALITY_TARGET_PRECISION",
            "AI_QUALITY_TARGET_RECALL",
            "AI_QUALITY_TARGET_REVIEW_COVERAGE",
            "SNAPSHOT_RETENTION_DAYS",
            "ALERT_RETENTION_DAYS",
            "REPORT_RETENTION_DAYS",
            "AUDIT_RETENTION_DAYS",
            "NOTIFICATION_RETENTION_DAYS"
        ]
        self.original_settings = {
            name: getattr(AppSettings, name)
            for name in self.setting_names
        }
        AppSettings.DATABASE_URL = "sqlite:///:memory:"
        AppSettings.AI_QUALITY_WINDOW_DAYS = 30
        AppSettings.AI_QUALITY_MIN_LABELED_ALERTS = 1
        AppSettings.AI_QUALITY_TARGET_PRECISION = 0.6
        AppSettings.AI_QUALITY_TARGET_RECALL = 0.6
        AppSettings.AI_QUALITY_TARGET_REVIEW_COVERAGE = 0.8
        AppSettings.SNAPSHOT_RETENTION_DAYS = 30
        AppSettings.ALERT_RETENTION_DAYS = 30
        AppSettings.REPORT_RETENTION_DAYS = 30
        AppSettings.AUDIT_RETENTION_DAYS = 30
        AppSettings.NOTIFICATION_RETENTION_DAYS = 30
        Database.engines = {}
        Database.initialized_urls = set()
        self.database = Database()
        self.now = 20_000_000.0

    def tearDown(self):
        for engine in Database.engines.values():
            engine.dispose()

        Database.engines = {}
        Database.initialized_urls = set()

        for name, value in self.original_settings.items():
            setattr(AppSettings, name, value)

    def test_ai_quality_uses_human_review_as_explicit_proxy(self):
        statuses = [
            "resolved",
            "resolved",
            "acknowledged",
            "false_positive",
            "new"
        ]

        with self.database.engine.begin() as connection:
            connection.execute(
                insert(self.database.alerts),
                [
                    self._alert("camera-a", status, self.now - 60)
                    for status in statuses
                ]
            )

        result = AIQualityService(
            alert_reader=AlertReader(),
            clock=lambda: self.now
        ).build("camera-a", 30)

        summary = result["summary"]
        self.assertEqual(summary["alerts"], 5)
        self.assertEqual(summary["reviewed"], 4)
        self.assertEqual(summary["labeled"], 3)
        self.assertEqual(summary["confirmed"], 2)
        self.assertEqual(summary["false_positive"], 1)
        self.assertEqual(summary["precision_proxy"], 0.6667)
        self.assertEqual(summary["review_coverage"], 0.8)
        self.assertEqual(summary["false_positive_rate"], 0.3333)
        self.assertEqual(result["status"], "healthy")
        self.assertEqual(summary["recall_proxy"], 1.0)
        self.assertEqual(summary["f1_proxy"], 0.8)
        self.assertEqual(summary["missed"], 0)
        self.assertIn("proxy từ nhãn vận hành", result["note"])

    def test_prometheus_metrics_have_bounded_labels_and_camera_signals(self):
        metrics = PrometheusMetrics(clock=lambda: 100.0)
        metrics.observe_request("GET", "/cameras/{camera_id}", 200, 0.25)
        output = metrics.render(
            {
                "cameras": [
                    {
                        "camera_id": "front-gate",
                        "status": "running",
                        "processing_fps": 8.5,
                        "frames_processed": 42,
                        "camera": {
                            "connected": True,
                            "reconnect_attempts": 2,
                            "last_frame_age_seconds": 0.4
                        }
                    }
                ]
            },
            [
                {
                    "camera_id": "front-gate",
                    "risk_level": "high",
                    "review_status": "resolved",
                    "count": 3
                }
            ],
            [],
            {
                "by_camera": [
                    {
                        "camera_id": "front-gate",
                        "review_coverage": 0.8,
                        "precision_proxy": 0.9,
                        "false_positive_rate": 0.1
                    }
                ]
            }
        )

        self.assertIn(
            'security_ai_http_requests_total{method="GET",route="/cameras/{camera_id}",status_code="200"} 1',
            output
        )
        self.assertIn(
            'security_ai_camera_up{camera_id="front-gate"} 1',
            output
        )
        self.assertIn(
            'security_ai_precision_proxy_ratio{camera_id="front-gate"} 0.9',
            output
        )

    def test_quality_reports_precision_recall_f1_by_behavior(self):
        rows = [
            self._alert(
                "camera-a",
                "true_positive",
                self.now - 60,
                "person_fall_detected"
            ),
            self._alert(
                "camera-a",
                "false_positive",
                self.now - 50,
                "person_fall_detected"
            ),
            self._alert(
                "camera-a",
                "missed",
                self.now - 40,
                "person_fall_detected"
            )
        ]

        with self.database.engine.begin() as connection:
            connection.execute(insert(self.database.alerts), rows)

        result = AIQualityService(
            alert_reader=AlertReader(),
            clock=lambda: self.now
        ).build("camera-a", 30)
        summary = result["summary"]

        self.assertEqual(summary["precision_proxy"], 0.5)
        self.assertEqual(summary["recall_proxy"], 0.5)
        self.assertEqual(summary["f1_proxy"], 0.5)
        self.assertEqual(summary["missed"], 1)
        self.assertEqual(
            result["by_event_type"][0]["event_type"],
            "person_fall_detected"
        )

    def test_readiness_checks_database_without_failing_for_offline_camera(self):
        service = OperationsService(
            database=self.database,
            notification_repository=NotificationRepository(),
            clock=lambda: self.now
        )
        result = service.readiness(
            {
                "camera_count": 1,
                "running_count": 0,
                "offline_count": 1
            }
        )

        self.assertTrue(result["ready"])
        self.assertTrue(result["checks"]["database"]["healthy"])
        self.assertEqual(
            result["checks"]["camera_workers"]["offline"],
            1
        )

    def test_retention_preview_and_cleanup_remove_only_expired_data(self):
        old_timestamp = self.now - (31 * 86400)
        recent_timestamp = self.now - (2 * 86400)

        with self.database.engine.begin() as connection:
            connection.execute(
                insert(self.database.alerts),
                [
                    self._alert("camera-a", "new", old_timestamp),
                    self._alert("camera-a", "new", recent_timestamp)
                ]
            )
            connection.execute(
                insert(self.database.incident_reports),
                [
                    self._report(old_timestamp),
                    self._report(recent_timestamp)
                ]
            )
            connection.execute(
                insert(self.database.audit_logs),
                [
                    self._audit(old_timestamp),
                    self._audit(recent_timestamp)
                ]
            )
            connection.execute(
                insert(self.database.notification_deliveries),
                [
                    self._delivery(old_timestamp),
                    self._delivery(recent_timestamp)
                ]
            )

        snapshot_root = Path(__file__).resolve().parent / "retention-work"
        snapshot_root.mkdir(exist_ok=True)

        try:
            old_file = snapshot_root / "camera-a" / "old.jpg"
            recent_file = snapshot_root / "camera-a" / "recent.jpg"
            old_file.parent.mkdir(parents=True)
            old_file.write_bytes(b"old")
            recent_file.write_bytes(b"recent")
            os.utime(old_file, (old_timestamp, old_timestamp))
            os.utime(recent_file, (recent_timestamp, recent_timestamp))
            service = DataRetentionService(
                database=self.database,
                snapshot_root=snapshot_root,
                incident_root=snapshot_root / "incidents",
                clock=lambda: self.now
            )

            preview = service.preview()
            result = service.cleanup()

            self.assertEqual(preview["totals"]["eligible_records"], 4)
            self.assertEqual(preview["totals"]["eligible_files"], 1)
            self.assertEqual(result["deleted_files"]["snapshots"], 1)
            self.assertFalse(old_file.exists())
            self.assertTrue(recent_file.exists())
        finally:
            recent_file.unlink(missing_ok=True)
            old_file.unlink(missing_ok=True)

            if old_file.parent.exists():
                old_file.parent.rmdir()

            snapshot_root.rmdir()

        for table in [
            self.database.alerts,
            self.database.incident_reports,
            self.database.audit_logs,
            self.database.notification_deliveries
        ]:
            with self.database.engine.connect() as connection:
                count = connection.execute(
                    select(func.count()).select_from(table)
                ).scalar_one()

            self.assertEqual(count, 1)

    @staticmethod
    def _alert(
        camera_id,
        review_status,
        timestamp,
        event_type="unknown"
    ):
        return {
            "camera_id": camera_id,
            "tracker_id": 1,
            "object_type": "person",
            "event_type": event_type,
            "risk_level": "high",
            "score": 0.9,
            "reason": "test",
            "timestamp": timestamp,
            "status": "created",
            "review_status": review_status
        }

    @staticmethod
    def _report(timestamp):
        return {
            "camera_id": "camera-a",
            "created_at": timestamp,
            "overall_risk": "HIGH",
            "summary": "test",
            "recommendation": "review",
            "report_json": "{}"
        }

    @staticmethod
    def _audit(timestamp):
        return {
            "actor_user_id": 1,
            "actor_username": "admin",
            "action": "test",
            "target_type": "system",
            "details_json": "{}",
            "created_at": timestamp
        }

    @staticmethod
    def _delivery(timestamp):
        return {
            "user_id": 1,
            "camera_id": "camera-a",
            "channel": "telegram",
            "destination": "123456",
            "message": "test",
            "status": "sent",
            "attempt_count": 1,
            "created_at": timestamp
        }


if __name__ == "__main__":
    unittest.main()
