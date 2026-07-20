import sys
import unittest
from pathlib import Path


AI_ROOT = Path(__file__).resolve().parents[1] / "ai"
sys.path.insert(0, str(AI_ROOT))

from auth.firebase_auth_proxy import response_header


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


if __name__ == "__main__":
    unittest.main()
