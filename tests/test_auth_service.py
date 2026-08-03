import sys
import unittest
from pathlib import Path


AI_ROOT = Path(__file__).resolve().parents[1] / "ai"
sys.path.insert(0, str(AI_ROOT))

from auth.auth_service import AuthService, RegistrationError
from settings.app_settings import AppSettings
from storage.database import Database


class AuthServiceTests(unittest.TestCase):

    def setUp(self):
        self.original_settings = {
            "DATABASE_URL": AppSettings.DATABASE_URL,
            "AUTH_ENABLED": AppSettings.AUTH_ENABLED,
            "AUTH_PASSWORD": AppSettings.AUTH_PASSWORD,
            "AUTH_PUBLIC_REGISTRATION": AppSettings.AUTH_PUBLIC_REGISTRATION,
            "AUTH_DEFAULT_CAMERA_ACCESS": (
                AppSettings.AUTH_DEFAULT_CAMERA_ACCESS
            ),
            "AUTH_RATE_LIMIT_ATTEMPTS": (
                AppSettings.AUTH_RATE_LIMIT_ATTEMPTS
            )
        }
        AppSettings.DATABASE_URL = "sqlite:///:memory:"
        AppSettings.AUTH_ENABLED = True
        AppSettings.AUTH_PASSWORD = ""
        AppSettings.AUTH_PUBLIC_REGISTRATION = True
        AppSettings.AUTH_DEFAULT_CAMERA_ACCESS = ["camera-a"]
        AppSettings.AUTH_RATE_LIMIT_ATTEMPTS = 5
        Database.engines = {}
        Database.initialized_urls = set()
        self.auth = AuthService()

    def tearDown(self):
        for engine in Database.engines.values():
            engine.dispose()

        Database.engines = {}
        Database.initialized_urls = set()

        for name, value in self.original_settings.items():
            setattr(AppSettings, name, value)

    def test_first_registration_is_admin_and_viewer_is_scoped(self):
        admin = self.auth.register(
            "first-admin",
            "strong-password-1"
        )
        viewer = self.auth.register(
            "camera-viewer",
            "strong-password-2"
        )

        self.assertEqual(admin["role"], "admin")
        self.assertEqual(viewer["role"], "viewer")
        self.assertTrue(
            self.auth.can_access_camera(viewer, "camera-a")
        )
        self.assertFalse(
            self.auth.can_access_camera(viewer, "camera-b")
        )

    def test_admin_created_user_must_change_temporary_password(self):
        user = self.auth.create_user(
            "operator-one",
            "temporary-password",
            "operator",
            ["camera-a"]
        )
        authenticated = self.auth.authenticate(
            "operator-one",
            "temporary-password",
            "client-a"
        )

        self.assertTrue(user["must_change_password"])
        self.assertTrue(authenticated["must_change_password"])
        self.assertEqual(authenticated["camera_ids"], ["camera-a"])

    def test_password_reset_rejects_external_provider(self):
        identity = self.auth.authenticate_firebase({
            "uid": "firebase-user",
            "email": "viewer@example.com",
            "email_verified": True,
            "firebase": {"sign_in_provider": "google.com"}
        }, mode="register", display_name="Người xem Google")

        with self.assertRaises(RegistrationError) as context:
            self.auth.reset_user_password(
                {"user_id": 999},
                identity["user_id"],
                "temporary-password"
            )

        self.assertEqual(context.exception.status_code, 409)

    def test_unknown_firebase_identity_must_register_explicitly(self):
        claims = {
            "uid": "new-google-user",
            "email": "new-user@example.com",
            "email_verified": True,
            "firebase": {"sign_in_provider": "google.com"}
        }

        with self.assertRaises(RegistrationError) as context:
            self.auth.authenticate_firebase(claims, mode="login")

        self.assertEqual(context.exception.status_code, 404)
        self.assertEqual(self.auth.user_repository.count(), 0)

    def test_firebase_registration_requires_unique_display_name(self):
        first_claims = {
            "uid": "first-google-user",
            "email": "first@example.com",
            "email_verified": True,
            "firebase": {"sign_in_provider": "google.com"}
        }
        second_claims = {
            "uid": "second-google-user",
            "email": "second@example.com",
            "email_verified": True,
            "firebase": {"sign_in_provider": "google.com"}
        }
        registered = self.auth.authenticate_firebase(
            first_claims,
            mode="register",
            display_name="Quang Bùi"
        )

        self.assertEqual(registered["display_name"], "Quang Bùi")
        self.assertEqual(
            self.auth.authenticate_firebase(
                first_claims,
                mode="login"
            )["user_id"],
            registered["user_id"]
        )

        with self.assertRaises(RegistrationError) as context:
            self.auth.authenticate_firebase(
                second_claims,
                mode="register",
                display_name="quang bùi"
            )

        self.assertEqual(context.exception.status_code, 409)

    def test_existing_firebase_identity_cannot_register_again(self):
        claims = {
            "uid": "existing-google-user",
            "email": "existing@example.com",
            "email_verified": True,
            "firebase": {"sign_in_provider": "google.com"}
        }
        self.auth.authenticate_firebase(
            claims,
            mode="register",
            display_name="Người dùng hiện có"
        )

        with self.assertRaises(RegistrationError) as context:
            self.auth.authenticate_firebase(
                claims,
                mode="register",
                display_name="Tên khác"
            )

        self.assertEqual(context.exception.status_code, 409)

    def test_last_active_admin_cannot_be_disabled(self):
        admin = self.auth.create_user(
            "only-admin",
            "temporary-password",
            "admin",
            []
        )

        with self.assertRaises(RegistrationError) as context:
            self.auth.update_user(
                admin,
                admin["user_id"],
                "admin",
                False,
                []
            )

        self.assertEqual(context.exception.status_code, 409)

    def test_password_change_revokes_existing_session_token(self):
        user = self.auth.create_user(
            "session-user",
            "temporary-password",
            "viewer",
            ["camera-a"]
        )
        token = self.auth.create_token(user)

        self.auth.change_password(
            user,
            "temporary-password",
            "new-secure-password"
        )

        self.assertIsNone(self.auth.verify_token(token))

    def test_failed_username_does_not_lock_other_accounts(self):
        self.auth.create_user(
            "valid-user",
            "valid-user-password",
            "viewer",
            ["camera-a"]
        )
        AppSettings.AUTH_RATE_LIMIT_ATTEMPTS = 1

        self.assertIsNone(
            self.auth.authenticate(
                "unknown-user",
                "wrong-password",
                "shared-client"
            )
        )
        identity = self.auth.authenticate(
            "valid-user",
            "valid-user-password",
            "shared-client"
        )

        self.assertIsNotNone(identity)


if __name__ == "__main__":
    unittest.main()
