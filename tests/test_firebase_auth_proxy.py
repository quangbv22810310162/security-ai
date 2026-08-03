import sys
import unittest
from pathlib import Path


AI_ROOT = Path(__file__).resolve().parents[1] / "ai"
sys.path.insert(0, str(AI_ROOT))

from auth.firebase_auth_proxy import response_header, without_cookies


class FirebaseAuthProxyTests(unittest.TestCase):

    def test_redirect_location_is_rewritten_to_application_origin(self):
        value = response_header(
            "Location",
            "https://project.firebaseapp.com/__/auth/handler?state=1",
            "https://project.firebaseapp.com",
            "http://localhost:8001"
        )

        self.assertEqual(
            value,
            "http://localhost:8001/__/auth/handler?state=1"
        )

    def test_cookie_domain_is_removed(self):
        value = response_header(
            "Set-Cookie",
            "session=value; Path=/; Domain=project.firebaseapp.com; Secure",
            "https://project.firebaseapp.com",
            "http://localhost:8001"
        )

        self.assertNotIn("Domain=", value)
        self.assertIn("Path=/", value)

    def test_application_session_cookie_is_not_forwarded(self):
        value = without_cookies(
            "security_ai_session=secret-session; firebase-helper=allowed",
            {"security_ai_session"}
        )

        self.assertNotIn("secret-session", value)
        self.assertEqual(value, "firebase-helper=allowed")

    def test_google_authentication_separates_login_and_registration(self):
        dashboard_path = (
            Path(__file__).resolve().parents[1]
            / "ai"
            / "api"
            / "static"
            / "dashboard.html"
        )
        dashboard = dashboard_path.read_text(encoding="utf-8")

        self.assertIn("signInWithPopup", dashboard)
        self.assertIn('runGoogleAuthentication("login")', dashboard)
        self.assertIn(
            'runGoogleAuthentication("register", displayName)',
            dashboard
        )
        self.assertIn("display_name: displayName", dashboard)
        self.assertNotIn("Đăng nhập / đăng ký bằng Google", dashboard)


if __name__ == "__main__":
    unittest.main()
