import base64
import hashlib
import hmac
import json
import threading
import time

from settings.app_settings import AppSettings


class AuthService:

    def __init__(self):
        self.enabled = AppSettings.AUTH_ENABLED
        self.username = AppSettings.AUTH_USERNAME
        self.password = AppSettings.AUTH_PASSWORD
        self.secret = AppSettings.AUTH_SECRET.encode("utf-8")
        self.session_seconds = AppSettings.AUTH_SESSION_SECONDS
        self.cookie_name = AppSettings.AUTH_COOKIE_NAME
        self.cookie_secure = AppSettings.AUTH_COOKIE_SECURE

        self.failed_attempts = {}
        self.attempt_lock = threading.Lock()

    def authenticate(self, username, password, client_id):
        if not self.enabled:
            return self._identity("anonymous")

        if self._is_rate_limited(client_id):
            return None

        username_matches = hmac.compare_digest(
            str(username),
            self.username
        )
        password_matches = hmac.compare_digest(
            str(password),
            self.password
        )

        if not username_matches or not password_matches:
            self._record_failure(client_id)
            return None

        with self.attempt_lock:
            self.failed_attempts.pop(client_id, None)

        return self._identity(self.username)

    def create_token(self, identity):
        now = int(time.time())
        header = {
            "alg": "HS256",
            "typ": "JWT"
        }
        payload = {
            "sub": identity["username"],
            "role": identity["role"],
            "iat": now,
            "exp": now + self.session_seconds
        }

        header_part = self._encode_json(header)
        payload_part = self._encode_json(payload)
        signing_input = f"{header_part}.{payload_part}".encode(
            "ascii"
        )
        signature = hmac.new(
            self.secret,
            signing_input,
            hashlib.sha256
        ).digest()

        return (
            f"{header_part}.{payload_part}."
            f"{self._base64url_encode(signature)}"
        )

    def verify_token(self, token):
        if not self.enabled:
            return self._identity("anonymous")

        if not token:
            return None

        try:
            header_part, payload_part, signature_part = (
                token.split(".")
            )
            signing_input = (
                f"{header_part}.{payload_part}".encode("ascii")
            )
            expected_signature = hmac.new(
                self.secret,
                signing_input,
                hashlib.sha256
            ).digest()
            supplied_signature = self._base64url_decode(
                signature_part
            )

            if not hmac.compare_digest(
                expected_signature,
                supplied_signature
            ):
                return None

            payload = json.loads(
                self._base64url_decode(payload_part)
            )

            if int(payload.get("exp", 0)) <= int(time.time()):
                return None

            if payload.get("sub") != self.username:
                return None

            return {
                "username": payload["sub"],
                "role": payload.get("role", "viewer")
            }
        except (ValueError, TypeError, json.JSONDecodeError):
            return None

    def configuration(self):
        warnings = []

        if self.enabled and len(self.secret) < 32:
            warnings.append(
                "AUTH_SECRET should contain at least 32 characters."
            )

        if self.enabled and self.password in {
            "",
            "change-this-password"
        }:
            warnings.append(
                "AUTH_PASSWORD must be changed before deployment."
            )

        return {
            "enabled": self.enabled,
            "cookie_secure": self.cookie_secure,
            "warnings": warnings
        }

    def _is_rate_limited(self, client_id):
        now = time.time()
        cutoff = now - AppSettings.AUTH_RATE_LIMIT_WINDOW_SECONDS

        with self.attempt_lock:
            attempts = [
                timestamp
                for timestamp in self.failed_attempts.get(
                    client_id,
                    []
                )
                if timestamp >= cutoff
            ]
            self.failed_attempts[client_id] = attempts
            return (
                len(attempts)
                >= AppSettings.AUTH_RATE_LIMIT_ATTEMPTS
            )

    def _record_failure(self, client_id):
        with self.attempt_lock:
            self.failed_attempts.setdefault(
                client_id,
                []
            ).append(time.time())

    @staticmethod
    def _identity(username):
        return {
            "username": username,
            "role": "admin"
        }

    @staticmethod
    def _encode_json(value):
        encoded = json.dumps(
            value,
            separators=(",", ":"),
            sort_keys=True
        ).encode("utf-8")
        return AuthService._base64url_encode(encoded)

    @staticmethod
    def _base64url_encode(value):
        return base64.urlsafe_b64encode(value).rstrip(b"=").decode(
            "ascii"
        )

    @staticmethod
    def _base64url_decode(value):
        if isinstance(value, str):
            value = value.encode("ascii")

        padding = b"=" * (-len(value) % 4)
        return base64.urlsafe_b64decode(value + padding)
