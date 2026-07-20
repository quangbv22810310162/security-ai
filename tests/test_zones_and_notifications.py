import sys
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch


AI_ROOT = Path(__file__).resolve().parents[1] / "ai"
sys.path.insert(0, str(AI_ROOT))

from behavior.analyzers.zone_analyzer import ZoneAnalyzer
from notifications.notification_repository import NotificationRepository
from notifications.notification_service import NotificationService
from notifications.providers import (
    NotificationProviderError,
    TelegramProvider,
    TwilioSmsProvider,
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
            "points": [
                {"x": 0.1, "y": 0.1},
                {"x": 0.9, "y": 0.1},
                {"x": 0.5, "y": 0.9}
            ]
        }

        store.replace("camera-a", [zone], identity)

        self.assertEqual(len(store.get("camera-a")), 1)
        self.assertEqual(store.get("camera-b"), [])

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
        self.assertFalse(outside["in_restricted_zone"])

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
            "sms",
            "+84901234567",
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

        self.assertEqual([item["channel"] for item in medium], ["sms"])
        self.assertEqual(len(high), 2)
        self.assertEqual(
            len(repository.list_for_user(1, "camera-a")),
            1
        )

    def test_notification_destination_validation(self):
        service = NotificationService()

        channel, destination, risk = service.validate_subscription(
            "sms",
            "+84901234567",
            "high",
            False
        )

        self.assertEqual(channel, "sms")
        self.assertEqual(destination, "+84901234567")
        self.assertEqual(risk, "high")

        with self.assertRaises(ValueError):
            service.validate_subscription(
                "sms",
                "0901234567",
                "high",
                False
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

        twilio_response = Mock(ok=True, status_code=201)
        post.return_value = twilio_response
        TwilioSmsProvider("AC123", "secret", "+10000000000").send(
            "+84901234567",
            "test"
        )
        self.assertIn("api.twilio.com", post.call_args.args[0])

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


if __name__ == "__main__":
    unittest.main()
