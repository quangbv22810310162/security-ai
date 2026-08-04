import sys
import types
import unittest
from pathlib import Path
from types import SimpleNamespace

import httpx
from sqlalchemy import insert, update


AI_ROOT = Path(__file__).resolve().parents[1] / "ai"
sys.path.insert(0, str(AI_ROOT))

from settings.app_settings import AppSettings
from storage.database import Database


class APIRBACIntegrationTests(unittest.IsolatedAsyncioTestCase):

    @classmethod
    def setUpClass(cls):
        cls.original_settings = {
            "DATABASE_URL": AppSettings.DATABASE_URL,
            "AUTH_ENABLED": AppSettings.AUTH_ENABLED,
            "AUTH_PASSWORD": AppSettings.AUTH_PASSWORD,
            "AUTH_PUBLIC_REGISTRATION": AppSettings.AUTH_PUBLIC_REGISTRATION,
            "AUTH_DEFAULT_CAMERA_ACCESS": AppSettings.AUTH_DEFAULT_CAMERA_ACCESS,
            "AUTH_SECRET": AppSettings.AUTH_SECRET,
            "METRICS_TOKEN": AppSettings.METRICS_TOKEN,
            "NOTIFICATION_ENABLED": AppSettings.NOTIFICATION_ENABLED
        }
        AppSettings.DATABASE_URL = "sqlite:///:memory:"
        AppSettings.AUTH_ENABLED = True
        AppSettings.AUTH_PASSWORD = "integration-admin-password"
        AppSettings.AUTH_PUBLIC_REGISTRATION = True
        AppSettings.AUTH_DEFAULT_CAMERA_ACCESS = ["camera-a"]
        AppSettings.AUTH_SECRET = "integration-secret-with-at-least-32-characters"
        AppSettings.METRICS_TOKEN = (
            "integration-metrics-token-with-at-least-32-characters"
        )
        AppSettings.NOTIFICATION_ENABLED = True
        Database.engines = {}
        Database.initialized_urls = set()
        cls.original_modules = {}
        cls._install_lightweight_stubs()

        from api import main

        cls.main = main

    @classmethod
    def tearDownClass(cls):
        sys.modules.pop("api.main", None)

        for name, module in cls.original_modules.items():
            if module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = module

        for engine in Database.engines.values():
            engine.dispose()

        Database.engines = {}
        Database.initialized_urls = set()

        for name, value in cls.original_settings.items():
            setattr(AppSettings, name, value)

    async def test_invalid_auth_payload_does_not_echo_password(self):
        transport = httpx.ASGITransport(app=self.main.app)
        submitted_password = "sensitive-value-" * 20

        async with httpx.AsyncClient(
            transport=transport,
            base_url="https://test"
        ) as client:
            response = await client.post(
                "/auth/login",
                json={
                    "username": "admin",
                    "password": submitted_password,
                    "unexpected": "field"
                }
            )

        self.assertEqual(response.status_code, 422, response.text)
        self.assertNotIn(submitted_password, response.text)
        self.assertNotIn("unexpected\":\"field", response.text)

    async def test_sensitive_routes_enforce_role_and_camera_acl(self):
        transport = httpx.ASGITransport(app=self.main.app)

        async with (
            httpx.AsyncClient(
                transport=transport,
                base_url="https://test"
            ) as anonymous,
            httpx.AsyncClient(
                transport=transport,
                base_url="https://test"
            ) as admin,
            httpx.AsyncClient(
                transport=transport,
                base_url="https://test"
            ) as operator,
            httpx.AsyncClient(
                transport=transport,
                base_url="https://test"
            ) as viewer
        ):
            response = await anonymous.get("/cameras")
            self.assertEqual(response.status_code, 401)
            response = await anonymous.get(
                "/cameras/camera-a/frame.jpg"
            )
            self.assertEqual(response.status_code, 401)

            response = await anonymous.get("/ready")
            self.assertEqual(response.status_code, 200, response.text)
            self.assertTrue(response.json()["ready"])

            original_firebase_configuration = (
                self.main.firebase_auth_service.configuration
            )
            self.main.firebase_auth_service.configuration = lambda: {
                "enabled": True,
                "available": True,
                "client": {
                    "apiKey": "public-api-key",
                    "authDomain": "security-ai.firebaseapp.com",
                    "projectId": "security-ai",
                    "appId": "1:web:test",
                    "messagingSenderId": "123456"
                },
                "sdk_version": "12.15.0"
            }
            try:
                response = await anonymous.get("/service-worker.js")
                self.assertEqual(response.status_code, 200, response.text)
                self.assertIn("firebase-messaging-compat.js", response.text)
                self.assertIn("onBackgroundMessage", response.text)
                self.assertIn("public-api-key", response.text)
            finally:
                self.main.firebase_auth_service.configuration = (
                    original_firebase_configuration
                )

            AppSettings.METRICS_TOKEN = "integration-metrics-token"
            response = await anonymous.get("/metrics")
            self.assertEqual(response.status_code, 401, response.text)
            response = await anonymous.get(
                "/metrics",
                headers={
                    "Authorization": "Bearer integration-metrics-token"
                }
            )
            self.assertEqual(response.status_code, 200, response.text)
            self.assertIn("security_ai_camera_up", response.text)
            AppSettings.METRICS_TOKEN = ""

            response = await admin.post(
                "/auth/login",
                json={
                    "username": "admin",
                    "password": "integration-admin-password"
                }
            )
            self.assertEqual(response.status_code, 200, response.text)

            response = await admin.post(
                "/admin/users",
                json={
                    "username": "operator-one",
                    "temporary_password": "operator-password",
                    "role": "operator",
                    "camera_ids": ["camera-a"]
                }
            )
            self.assertEqual(response.status_code, 201, response.text)
            operator_id = response.json()["user"]["user_id"]
            self._clear_temporary_password_requirement(operator_id)

            response = await operator.post(
                "/auth/login",
                json={
                    "username": "operator-one",
                    "password": "operator-password"
                }
            )
            self.assertEqual(response.status_code, 200, response.text)

            response = await viewer.post(
                "/auth/register",
                json={
                    "username": "viewer-one",
                    "password": "viewer-password",
                    "registration_code": ""
                }
            )
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()["role"], "viewer")

            alert_id = self._insert_alert("camera-a")
            zone_payload = {
                "zones": [
                    {
                        "name": "Front yard",
                        "type": "restricted",
                        "points": [
                            {"x": 0.1, "y": 0.1},
                            {"x": 0.8, "y": 0.1},
                            {"x": 0.8, "y": 0.8}
                        ]
                    },
                    {
                        "name": "Rest area",
                        "type": "safe_lying",
                        "points": [
                            {"x": 0.2, "y": 0.6},
                            {"x": 0.8, "y": 0.6},
                            {"x": 0.8, "y": 0.9},
                            {"x": 0.2, "y": 0.9}
                        ]
                    },
                    {
                        "name": "Fence",
                        "type": "climb",
                        "points": [
                            {"x": 0.0, "y": 0.0},
                            {"x": 0.1, "y": 0.0},
                            {"x": 0.1, "y": 1.0},
                            {"x": 0.0, "y": 1.0}
                        ]
                    }
                ]
            }

            cases = [
                (viewer, "get", "/admin/users", None, 403),
                (viewer, "get", "/admin/operations", None, 403),
                (viewer, "get", "/admin/data-retention", None, 403),
                (
                    viewer,
                    "put",
                    "/cameras/camera-a/zones",
                    zone_payload,
                    403
                ),
                (viewer, "get", "/cameras/camera-b/health", None, 403),
                (
                    viewer,
                    "get",
                    "/cameras/camera-b/frame.jpg",
                    None,
                    403
                ),
                (
                    viewer,
                    "get",
                    "/cameras/camera-a/frame.jpg",
                    None,
                    200
                ),
                (
                    viewer,
                    "patch",
                    f"/alerts/{alert_id}/review",
                    {"review_status": "acknowledged", "note": ""},
                    403
                ),
                (
                    operator,
                    "post",
                    "/cameras/camera-a/restart",
                    None,
                    403
                ),
                (operator, "get", "/cameras/camera-b/state", None, 403),
                (
                    operator,
                    "put",
                    "/cameras/camera-a/zones",
                    zone_payload,
                    200
                ),
                (
                    operator,
                    "patch",
                    f"/alerts/{alert_id}/review",
                    {"review_status": "acknowledged", "note": "checked"},
                    200
                ),
                (
                    viewer,
                    "get",
                    "/analytics/ai-quality?camera_id=camera-a",
                    None,
                    200
                ),
                (
                    viewer,
                    "get",
                    "/cameras/camera-a/calibration",
                    None,
                    200
                ),
                (
                    operator,
                    "put",
                    "/cameras/camera-a/calibration",
                    {"thresholds": {"confidence": 0.7}},
                    403
                ),
                (
                    admin,
                    "put",
                    "/cameras/camera-a/calibration",
                    {"thresholds": {"confidence": 0.7}},
                    200
                ),
                (
                    operator,
                    "post",
                    "/alerts/missed",
                    {
                        "camera_id": "camera-a",
                        "event_type": "person_fall_detected",
                        "occurred_at": 10.0,
                        "note": "Camera không phát hiện"
                    },
                    200
                ),
                (
                    admin,
                    "post",
                    "/cameras/camera-b/restart",
                    None,
                    200
                ),
                (admin, "get", "/admin/audit-logs", None, 200),
                (admin, "get", "/admin/operations", None, 200),
                (admin, "get", "/admin/data-retention", None, 200)
            ]

            for client, method, path, payload, expected in cases:
                with self.subTest(method=method, path=path, expected=expected):
                    response = await client.request(
                        method,
                        path,
                        json=payload
                    )
                    self.assertEqual(
                        response.status_code,
                        expected,
                        response.text
                    )

            response = await viewer.get("/cameras/camera-a/zones")
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(len(response.json()["zones"]), 3)
            self.assertEqual(
                {
                    zone["type"]
                    for zone in response.json()["zones"]
                },
                {"restricted", "safe_lying", "climb"}
            )

            response = await viewer.put(
                "/notifications/subscriptions",
                json={
                    "camera_id": "camera-a",
                    "channel": "telegram",
                    "destination": "123456789",
                    "minimum_risk": "high",
                    "is_active": False
                }
            )
            self.assertEqual(response.status_code, 200, response.text)

            self.main.notification_service.providers["push"] = (
                SimpleNamespace(configured=True, send=lambda *args: None)
            )
            response = await anonymous.get("/push/config")
            self.assertEqual(response.status_code, 401, response.text)
            response = await viewer.post(
                "/push/subscriptions",
                json={
                    "camera_id": "camera-b",
                    "device_id": "device0000000001",
                    "registration_target": "token-" + ("x" * 40),
                    "device_name": "Integration browser",
                    "platform": "web",
                    "minimum_risk": "high"
                }
            )
            self.assertEqual(response.status_code, 403, response.text)
            response = await viewer.post(
                "/push/subscriptions",
                json={
                    "camera_id": "camera-a",
                    "device_id": "device0000000001",
                    "registration_target": "token-" + ("x" * 40),
                    "device_name": "Integration browser",
                    "platform": "web",
                    "minimum_risk": "high"
                }
            )
            self.assertEqual(response.status_code, 200, response.text)
            self.assertNotIn(
                "registration_target",
                response.json()["subscription"]
            )
            response = await viewer.get(
                "/push/subscriptions?camera_id=camera-a"
            )
            self.assertEqual(response.status_code, 200, response.text)
            self.assertNotIn(
                "registration_target",
                response.json()["subscriptions"][0]
            )

    def _clear_temporary_password_requirement(self, user_id):
        database = Database()

        with database.engine.begin() as connection:
            connection.execute(
                update(database.users)
                .where(database.users.c.id == user_id)
                .values(must_change_password=False)
            )

    def _insert_alert(self, camera_id):
        database = Database()

        with database.engine.begin() as connection:
            result = connection.execute(
                insert(database.alerts).values(
                    camera_id=camera_id,
                    tracker_id=1,
                    object_type="person",
                    risk_level="high",
                    score=0.8,
                    reason="test",
                    timestamp=1.0,
                    status="created"
                )
            )

        return result.inserted_primary_key[0]

    @classmethod
    def _install_lightweight_stubs(cls):
        cls._stub_module(
            "api.camera_registry",
            CameraRegistry=_FakeCameraRegistry
        )
        cls._stub_module(
            "auth.firebase_auth_service",
            FirebaseAuthenticationError=_FakeFirebaseAuthenticationError,
            FirebaseAuthService=_FakeFirebaseAuthService
        )

        dummy_modules = {
            "reports.incident_report_service": "IncidentReportService",
            "reports.report_exporter": "ReportExporter",
            "assistant.assistant_context": "AssistantContext",
            "assistant.investigation_assistant": "InvestigationAssistant",
            "assistant.conversation_memory": "ConversationMemory",
            "assistant.session_summary_service": "SessionSummaryService",
            "assistant.incident_investigator": "IncidentInvestigator",
            "assistant.risk_explainer": "RiskExplainer",
            "assistant.timeline_narrator": "TimelineNarrator",
            "assistant.daily_report_service": "DailyReportService",
            "assistant.daily_report_exporter": "DailyReportExporter"
        }

        for module_name, class_name in dummy_modules.items():
            cls._stub_module(module_name, **{class_name: _DummyService})

        cls._stub_module(
            "assistant.llm.llm_mode",
            LLMMode=SimpleNamespace(MEDIUM="medium", LONG="long")
        )

    @classmethod
    def _stub_module(cls, name, **attributes):
        cls.original_modules[name] = sys.modules.get(name)
        module = types.ModuleType(name)

        for attribute_name, value in attributes.items():
            setattr(module, attribute_name, value)

        sys.modules[name] = module


class _FakeCameraRegistry:

    def __init__(self, event_bus=None, **kwargs):
        self.configs = [
            SimpleNamespace(camera_id="camera-a"),
            SimpleNamespace(camera_id="camera-b")
        ]
        self.streams = {
            "camera-a": _FakeStream("camera-a", "Front gate"),
            "camera-b": _FakeStream("camera-b", "Warehouse")
        }
        self.default_camera_id = "camera-a"

    @property
    def default_stream(self):
        return self.streams[self.default_camera_id]

    def start(self, event_loop=None):
        return None

    def stop(self):
        return None

    def get(self, camera_id):
        return self.streams.get(camera_id)

    def calibration(self, camera_id):
        return {
            "camera_id": camera_id,
            "thresholds": {"confidence": 0.5},
            "overrides": {},
            "updated_by_username": None,
            "updated_at": None
        }

    def update_calibration(self, camera_id, thresholds, identity):
        return {
            "camera_id": camera_id,
            "thresholds": thresholds,
            "overrides": thresholds,
            "updated_by_username": identity["username"],
            "updated_at": 1.0
        }

    def reset_calibration(self, camera_id):
        return self.calibration(camera_id)

    def health(self):
        cameras = [
            {
                "camera_id": camera_id,
                **stream.health()
            }
            for camera_id, stream in self.streams.items()
        ]
        return {
            "status": "running",
            "camera_count": len(cameras),
            "running_count": len(cameras),
            "offline_count": 0,
            "default_camera_id": self.default_camera_id,
            "cameras": cameras
        }


class _FakeStream:

    def __init__(self, camera_id, camera_name):
        self.camera_id = camera_id
        self.camera_name = camera_name
        self.worker = None

    def health(self):
        return {
            "status": "running",
            "running": True,
            "camera": {
                "name": self.camera_name,
                "source": "synthetic",
                "connected": True
            }
        }

    def stop(self):
        return None

    def start(self, event_loop=None):
        return None

    def generate_frames(self):
        return iter(())

    @staticmethod
    def current_frame():
        return b"\xff\xd8mobile-compatible-frame\xff\xd9"


class _FakeFirebaseAuthenticationError(Exception):

    status_code = 401


class _FakeFirebaseAuthService:

    def __init__(self, settings):
        self.available = True

    def configuration(self):
        return {
            "enabled": False,
            "available": self.available,
            "client": {},
            "sdk_version": "12.15.0"
        }

    def verify_id_token(self, token):
        raise _FakeFirebaseAuthenticationError()


class _DummyService:

    def __init__(self, *args, **kwargs):
        self.llm_client = self

    def generate(self, *args, **kwargs):
        return "test"
