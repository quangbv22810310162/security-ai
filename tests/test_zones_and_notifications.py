import sys
import time
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock, patch

from sqlalchemy import inspect, text


AI_ROOT = Path(__file__).resolve().parents[1] / "ai"
sys.path.insert(0, str(AI_ROOT))

from behavior.analyzers.zone_analyzer import ZoneAnalyzer
from notifications.notification_repository import NotificationRepository
from notifications.notification_service import NotificationService
from notifications.providers import (
    FirebasePushProvider,
    NotificationProviderError,
    TelegramProvider,
    ZaloOaProvider
)
from settings.app_settings import AppSettings
from storage.database import Database
from zones.zone_repository import ZoneRepository
from zones.zone_store import ZoneStore


class ZonesAndNotificationsTests(unittest.TestCase):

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

    def test_zones_are_isolated_by_camera(self):
        store = ZoneStore(ZoneRepository())
        identity = {"user_id": 1, "username": "operator"}
        zone = {
            "name": "Front gate",
            "type": "safe_lying",
            "points": [
                {"x": 0.1, "y": 0.1},
                {"x": 0.9, "y": 0.1},
                {"x": 0.5, "y": 0.9}
            ]
        }

        store.replace("camera-a", [zone], identity)

        self.assertEqual(len(store.get("camera-a")), 1)
        self.assertEqual(
            store.get("camera-a")[0]["type"],
            "safe_lying"
        )
        self.assertEqual(store.get("camera-b"), [])

    def test_existing_zone_table_migrates_to_restricted_type(self):
        with self.database.engine.begin() as connection:
            connection.execute(text("DROP TABLE camera_zones"))
            connection.execute(
                text(
                    "CREATE TABLE camera_zones ("
                    "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                    "camera_id VARCHAR(64) NOT NULL, "
                    "name VARCHAR(64) NOT NULL, "
                    "points_json TEXT NOT NULL, "
                    "is_active BOOLEAN NOT NULL, "
                    "created_by_user_id INTEGER, "
                    "created_by_username VARCHAR(64), "
                    "updated_at FLOAT NOT NULL)"
                )
            )
            connection.execute(
                text(
                    "INSERT INTO camera_zones ("
                    "camera_id, name, points_json, is_active, updated_at"
                    ") VALUES ("
                    "'camera-a', 'Legacy zone', '[]', 1, 1.0)"
                )
            )

        self.database._migrate_existing_tables()
        columns = {
            column["name"]
            for column in inspect(self.database.engine).get_columns(
                "camera_zones"
            )
        }

        with self.database.engine.connect() as connection:
            zone_type = connection.execute(
                text("SELECT zone_type FROM camera_zones")
            ).scalar_one()

        self.assertIn("zone_type", columns)
        self.assertEqual(zone_type, "restricted")

    def test_zone_analyzer_uses_normalized_polygon(self):
        provider = SimpleNamespace(
            get=lambda camera_id: [
                {
                    "points": [
                        {"x": 0.25, "y": 0.25},
                        {"x": 0.75, "y": 0.25},
                        {"x": 0.75, "y": 0.75},
                        {"x": 0.25, "y": 0.75}
                    ]
                }
            ]
        )
        analyzer = ZoneAnalyzer("camera-a", provider)
        analyzer.set_frame_shape((100, 200, 3))

        inside = analyzer.analyze(
            SimpleNamespace(center=(100, 50)),
            None
        )
        outside = analyzer.analyze(
            SimpleNamespace(center=(10, 10)),
            None
        )

        self.assertTrue(inside["in_restricted_zone"])
        self.assertFalse(inside["in_safe_lying_zone"])
        self.assertFalse(outside["in_restricted_zone"])

    def test_zone_analyzer_separates_restricted_and_safe_lying(self):
        provider = SimpleNamespace(
            get=lambda camera_id: [
                {
                    "type": "restricted",
                    "points": [
                        {"x": 0.0, "y": 0.0},
                        {"x": 0.4, "y": 0.0},
                        {"x": 0.4, "y": 1.0},
                        {"x": 0.0, "y": 1.0}
                    ]
                },
                {
                    "type": "safe_lying",
                    "points": [
                        {"x": 0.6, "y": 0.0},
                        {"x": 1.0, "y": 0.0},
                        {"x": 1.0, "y": 1.0},
                        {"x": 0.6, "y": 1.0}
                    ]
                },
                {
                    "type": "climb",
                    "points": [
                        {"x": 0.45, "y": 0.0},
                        {"x": 0.55, "y": 0.0},
                        {"x": 0.55, "y": 1.0},
                        {"x": 0.45, "y": 1.0}
                    ]
                }
            ]
        )
        analyzer = ZoneAnalyzer("camera-a", provider)
        analyzer.set_frame_shape((100, 200, 3))

        restricted = analyzer.analyze(
            SimpleNamespace(center=(20, 50)),
            None
        )
        safe = analyzer.analyze(
            SimpleNamespace(center=(180, 50)),
            None
        )
        climb = analyzer.analyze(
            SimpleNamespace(center=(100, 50)),
            None
        )

        self.assertTrue(restricted["in_restricted_zone"])
        self.assertFalse(restricted["in_safe_lying_zone"])
        self.assertFalse(safe["in_restricted_zone"])
        self.assertTrue(safe["in_safe_lying_zone"])
        self.assertTrue(climb["in_climb_zone"])

    def test_zone_analyzer_handles_concave_shape_and_boundary(self):
        polygon = [
            {"x": 0.1, "y": 0.1},
            {"x": 0.9, "y": 0.1},
            {"x": 0.9, "y": 0.9},
            {"x": 0.5, "y": 0.5},
            {"x": 0.1, "y": 0.9}
        ]

        self.assertTrue(
            ZoneAnalyzer._point_in_polygon((0.1, 0.5), polygon)
        )
        self.assertFalse(
            ZoneAnalyzer._point_in_polygon((0.5, 0.7), polygon)
        )

    def test_notification_risk_threshold_and_user_scope(self):
        repository = NotificationRepository()
        repository.upsert(
            1,
            "camera-a",
            "telegram",
            "123456789",
            "high",
            True
        )
        repository.upsert(
            2,
            "camera-a",
            "zalo",
            "987654321",
            "medium",
            True
        )

        medium = repository.subscriptions_for_alert(
            "camera-a",
            "medium"
        )
        high = repository.subscriptions_for_alert(
            "camera-a",
            "high"
        )

        self.assertEqual([item["channel"] for item in medium], ["zalo"])
        self.assertEqual(len(high), 2)
        self.assertEqual(
            len(repository.list_for_user(1, "camera-a")),
            1
        )

    def test_notification_destination_validation(self):
        service = NotificationService()

        channel, destination, risk = service.validate_subscription(
            "zalo",
            "987654321",
            "high",
            False
        )

        self.assertEqual(channel, "zalo")
        self.assertEqual(destination, "987654321")
        self.assertEqual(risk, "high")

        with self.assertRaises(ValueError):
            service.validate_subscription(
                "sms",
                "+84901234567",
                "high",
                False
            )

    def test_notification_service_deactivates_removed_sms_channels(self):
        repository = NotificationRepository()
        subscription = repository.upsert(
            1,
            "camera-a",
            "sms",
            "+84901234567",
            "medium",
            True
        )

        NotificationService(repository)

        saved = repository.get_subscription(subscription["id"])
        self.assertFalse(saved["is_active"])
        self.assertEqual(
            repository.subscriptions_for_alert("camera-a", "critical"),
            []
        )

    def test_push_subscriptions_support_multiple_devices_without_token_leak(self):
        repository = NotificationRepository()
        first_token = "first-token-" + ("a" * 40)
        second_token = "second-token-" + ("b" * 40)
        repository.upsert_push(
            1,
            "camera-a",
            "device0000000001",
            first_token,
            "Chrome laptop",
            "web",
            "medium"
        )
        repository.upsert_push(
            1,
            "camera-a",
            "device0000000002",
            second_token,
            "Edge desktop",
            "web",
            "high"
        )
        repository.upsert_push(
            1,
            "camera-b",
            "device0000000001",
            first_token,
            "Chrome laptop",
            "web",
            "medium"
        )

        public_subscriptions = repository.list_push_for_user(1, "camera-a")
        medium = repository.subscriptions_for_alert("camera-a", "medium")
        high = repository.subscriptions_for_alert("camera-a", "high")

        self.assertEqual(len(public_subscriptions), 2)
        self.assertNotIn("registration_target", public_subscriptions[0])
        self.assertNotIn("token_hash", public_subscriptions[0])
        self.assertEqual(len(public_subscriptions[0]["token_suffix"]), 8)
        self.assertEqual(len(medium), 1)
        self.assertEqual(len(high), 2)
        self.assertTrue(all(item["channel"] == "push" for item in high))

    def test_push_token_rotation_updates_existing_device(self):
        repository = NotificationRepository()
        first = repository.upsert_push(
            1,
            "camera-a",
            "device0000000001",
            "old-token-" + ("a" * 40),
            "Chrome laptop",
            "web",
            "high"
        )
        second = repository.upsert_push(
            1,
            "camera-a",
            "device0000000001",
            "new-token-" + ("b" * 40),
            "Chrome laptop",
            "web",
            "critical"
        )
        raw = repository.get_push_subscription(
            1,
            "camera-a",
            "device0000000001"
        )

        self.assertEqual(first["id"], second["id"])
        self.assertEqual(len(repository.list_push_for_user(1, "camera-a")), 1)
        self.assertTrue(raw["registration_target"].startswith("new-token-"))
        self.assertEqual(raw["minimum_risk"], "critical")

    def test_invalid_push_target_is_deactivated_after_delivery(self):
        repository = NotificationRepository()
        repository.upsert_push(
            1,
            "camera-a",
            "device0000000001",
            "invalid-token-" + ("x" * 40),
            "Chrome laptop",
            "web",
            "high"
        )
        service = NotificationService(repository)
        service.providers["push"] = _InvalidPushProvider()
        alert = SimpleNamespace(
            status=SimpleNamespace(value="created"),
            risk_level="high",
            tracker_id=7,
            object_type="person",
            reason="Person entered restricted zone",
            timestamp=time.time()
        )
        service.enqueue_alert(
            101,
            "camera-a",
            "Front gate",
            alert
        )
        delivery = repository.due_deliveries()[0]
        claimed = repository.claim_delivery(delivery["id"])

        service._deliver(claimed)

        subscription = repository.get_push_subscription(
            1,
            "camera-a",
            "device0000000001"
        )
        saved_delivery = repository.get_delivery(delivery["id"])
        self.assertFalse(subscription["is_active"])
        self.assertIsNotNone(subscription["invalidated_at"])
        self.assertEqual(saved_delivery["status"], "failed")

    def test_firebase_push_provider_builds_data_message(self):
        firebase_module = ModuleType("firebase_admin")
        messaging_module = ModuleType("firebase_admin.messaging")
        captured = {}

        class Message:

            def __init__(self, **kwargs):
                self.kwargs = kwargs

        class WebpushConfig:

            def __init__(self, **kwargs):
                self.kwargs = kwargs

        def send(message, app):
            captured["message"] = message
            captured["app"] = app
            return "projects/test/messages/1"

        firebase_module.get_app = lambda: "firebase-app"
        firebase_module.messaging = messaging_module
        messaging_module.Message = Message
        messaging_module.WebpushConfig = WebpushConfig
        messaging_module.send = send

        with patch.dict(
            sys.modules,
            {
                "firebase_admin": firebase_module,
                "firebase_admin.messaging": messaging_module
            }
        ):
            FirebasePushProvider(
                "security-ai",
                "public-vapid-key",
                "https://security.example"
            ).send(
                "registration-token",
                "SECURITY AI - TEST\nCamera: Front gate"
            )

        message = captured["message"].kwargs
        self.assertEqual(message["token"], "registration-token")
        self.assertEqual(message["data"]["title"], "SECURITY AI - TEST")
        self.assertEqual(
            message["data"]["url"],
            "https://security.example/dashboard"
        )

    @patch("notifications.providers.requests.post")
    def test_notification_providers_use_expected_official_endpoints(
        self,
        post
    ):
        telegram_response = Mock(ok=True, status_code=200)
        telegram_response.json.return_value = {"ok": True}
        post.return_value = telegram_response
        TelegramProvider("bot-token").send("123456789", "test")
        self.assertIn("api.telegram.org", post.call_args.args[0])

        zalo_response = Mock(ok=True, status_code=200)
        zalo_response.json.return_value = {"error": 0}
        post.return_value = zalo_response
        ZaloOaProvider("oa-token").send("123456789", "test")
        self.assertEqual(
            post.call_args.args[0],
            "https://openapi.zalo.me/v3.0/oa/message/cs"
        )

    def test_outbox_survives_restart_and_retries_transient_failure(self):
        repository = NotificationRepository()
        subscription = repository.upsert(
            1,
            "camera-a",
            "telegram",
            "123456789",
            "high",
            True
        )
        producer = NotificationService(repository)
        alert = SimpleNamespace(
            status=SimpleNamespace(value="created"),
            risk_level="high",
            tracker_id=7,
            object_type="person",
            reason="Person entered restricted zone",
            timestamp=time.time()
        )

        producer.enqueue_alert(
            99,
            "camera-a",
            "Front gate",
            alert
        )
        pending = repository.latest_deliveries(1, "camera-a")
        self.assertEqual(pending[0]["status"], "pending")
        self.assertIn("Front gate", pending[0]["message"])
        self.assertIn("CẢNH BÁO CAO", pending[0]["message"])
        self.assertIn("Đối tượng: Người #7", pending[0]["message"])
        self.assertIn("Lý do: Người đi vào vùng cấm", pending[0]["message"])
        self.assertNotIn("Person", pending[0]["message"])
        self.assertEqual(pending[0]["subscription_id"], subscription["id"])

        provider = _FlakyProvider()
        consumer = NotificationService(repository)
        consumer.providers["telegram"] = provider
        consumer.retry_base_seconds = 0.01
        consumer.retry_max_seconds = 0.01
        consumer.poll_seconds = 0.01
        consumer.start()

        try:
            deadline = time.time() + 2

            while time.time() < deadline:
                delivery = repository.latest_deliveries(
                    1,
                    "camera-a"
                )[0]

                if delivery["status"] == "sent":
                    break

                time.sleep(0.02)
            else:
                self.fail("Durable notification was not delivered.")
        finally:
            consumer.stop()

        self.assertEqual(provider.calls, 2)
        self.assertEqual(delivery["attempt_count"], 2)


class _FlakyProvider:

    configured = True

    def __init__(self):
        self.calls = 0

    def send(self, destination, message):
        self.calls += 1

        if self.calls == 1:
            raise NotificationProviderError(
                "Temporary network failure",
                retryable=True
            )


class _InvalidPushProvider:

    configured = True

    def send(self, destination, message):
        raise NotificationProviderError(
            "Unregistered token",
            invalid_destination=True
        )


if __name__ == "__main__":
    unittest.main()
