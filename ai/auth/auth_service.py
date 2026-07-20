import base64
import hashlib
import hmac
import json
import re
import secrets
import threading
import time

from auth.password_hasher import PasswordHasher
from auth.user_repository import UserRepository
from settings.app_settings import AppSettings


USERNAME_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_.-]{2,31}$")
VALID_ROLES = {"admin", "operator", "viewer"}


class RegistrationError(Exception):

    def __init__(self, message, status_code=400):
        super().__init__(message)
        self.status_code = status_code


class AuthService:

    def __init__(self):
        self.enabled = AppSettings.AUTH_ENABLED
        self.secret = AppSettings.AUTH_SECRET.encode("utf-8")
        self.session_seconds = AppSettings.AUTH_SESSION_SECONDS
        self.cookie_name = AppSettings.AUTH_COOKIE_NAME
        self.cookie_secure = AppSettings.AUTH_COOKIE_SECURE
        self.registration_code = AppSettings.AUTH_REGISTRATION_CODE
        self.public_registration = (
            AppSettings.AUTH_PUBLIC_REGISTRATION
        )
        self.default_camera_access = list(
            AppSettings.AUTH_DEFAULT_CAMERA_ACCESS
        )

        self.password_hasher = PasswordHasher()
        self.user_repository = UserRepository()
        self.dummy_password_hash = self.password_hasher.hash(
            "security-ai-dummy-password"
        )

        self.failed_attempts = {}
        self.attempt_lock = threading.Lock()
        self.registration_lock = threading.Lock()
        self._bootstrap_configured_admin()

    def authenticate(self, username, password, client_id):
        if not self.enabled:
            return self._anonymous_identity()

        normalized_username = self._normalize_username(username)
        attempt_key = self._attempt_key(
            client_id,
            normalized_username
        )

        if self._is_rate_limited(attempt_key):
            return None

        user = self.user_repository.get_by_username(
            normalized_username
        )
        encoded_hash = (
            user["password_hash"]
            if user is not None
            else self.dummy_password_hash
        )
        password_matches = self.password_hasher.verify(
            password,
            encoded_hash
        )

        if (
            user is None
            or not user["is_active"]
            or not password_matches
        ):
            self._record_failure(attempt_key)
            return None

        self._clear_failures(attempt_key)
        return self._identity_from_user(user)

    def register(
        self,
        username,
        password,
        registration_code="",
        client_id="unknown"
    ):
        if not self.enabled:
            raise RegistrationError(
                "Authentication is disabled.",
                status_code=409
            )

        attempt_key = self._attempt_key(client_id, "registration")

        if self._is_rate_limited(attempt_key):
            raise RegistrationError(
                "Too many attempts. Try again later.",
                status_code=429
            )

        normalized_username = self._validate_username(username)
        self._validate_password(password)

        with self.registration_lock:
            setup_required = self.user_repository.count() == 0

            if not setup_required and not self.public_registration:
                    self._validate_registration_code(
                        registration_code,
                        attempt_key
                )

            role = "admin" if setup_required else "viewer"
            user = self.user_repository.create(
                normalized_username,
                self.password_hasher.hash(password),
                role
            )

            if user is None:
                raise RegistrationError(
                    "Username already exists.",
                    status_code=409
                )

            if role != "admin":
                self.user_repository.set_camera_access(
                    user["id"],
                    self.default_camera_access
                )

        self._clear_failures(attempt_key)
        return self._identity_from_user(user)

    def authenticate_firebase(self, claims):
        firebase_uid = str(claims.get("uid", "")).strip()

        if not firebase_uid:
            raise RegistrationError(
                "Firebase token does not contain a uid.",
                status_code=401
            )

        firebase_claims = claims.get("firebase") or {}
        provider = str(
            firebase_claims.get("sign_in_provider", "firebase")
        )
        email = (
            str(claims.get("email")).strip().lower()
            if claims.get("email") and claims.get("email_verified")
            else None
        )
        phone_number = (
            str(claims.get("phone_number")).strip()
            if claims.get("phone_number")
            else None
        )
        user = self.user_repository.get_by_firebase_uid(firebase_uid)

        if user is None:
            username = self._firebase_username(
                email,
                phone_number,
                firebase_uid
            )
            user = self.user_repository.create(
                username=username,
                password_hash=self.password_hasher.hash(
                    secrets.token_urlsafe(32)
                ),
                role="viewer",
                email=email,
                phone_number=phone_number,
                firebase_uid=firebase_uid,
                auth_provider=provider
            )

            if user is None:
                raise RegistrationError(
                    "Email or phone number is already linked.",
                    status_code=409
                )

            self.user_repository.set_camera_access(
                user["id"],
                self.default_camera_access
            )
        else:
            self.user_repository.update_firebase_profile(
                user["id"],
                email or user.get("email"),
                phone_number or user.get("phone_number"),
                provider
            )
            user = self.user_repository.get_by_id(user["id"])

        if not user["is_active"]:
            raise RegistrationError(
                "User account is disabled.",
                status_code=403
            )

        return self._identity_from_user(user)

    def change_password(
        self,
        identity,
        current_password,
        new_password
    ):
        user = self.user_repository.get_by_id(identity["user_id"])

        if user is None or not user["is_active"]:
            raise RegistrationError(
                "Tài khoản người dùng chưa sẵn sàng.",
                status_code=403
            )

        if user["auth_provider"] != "password":
            raise RegistrationError(
                "Password is managed by the external provider.",
                status_code=409
            )

        if not self.password_hasher.verify(
            current_password,
            user["password_hash"]
        ):
            raise RegistrationError(
                "Current password is invalid.",
                status_code=401
            )

        self._validate_password(new_password)
        self.user_repository.update_password(
            user["id"],
            self.password_hasher.hash(new_password),
            must_change_password=False
        )
        return self._identity_from_user(
            self.user_repository.get_by_id(user["id"])
        )

    def list_users(self):
        return [
            self._public_user(user)
            for user in self.user_repository.list_users()
        ]

    def create_user(self, username, password, role, camera_ids):
        if role not in VALID_ROLES:
            raise RegistrationError("Vai trò người dùng không hợp lệ.")

        normalized_username = self._validate_username(username)
        self._validate_password(password)
        user = self.user_repository.create(
            normalized_username,
            self.password_hasher.hash(password),
            role,
            must_change_password=True
        )

        if user is None:
            raise RegistrationError(
                "Username already exists.",
                status_code=409
            )

        self.user_repository.set_camera_access(
            user["id"],
            camera_ids
        )
        return self._public_user(
            self.user_repository.get_by_id(user["id"])
        )

    def update_user(
        self,
        actor_identity,
        user_id,
        role,
        is_active,
        camera_ids
    ):
        if role not in VALID_ROLES:
            raise RegistrationError("Vai trò người dùng không hợp lệ.")

        user = self.user_repository.get_by_id(user_id)

        if user is None:
            raise RegistrationError(
                "Không tìm thấy người dùng.",
                status_code=404
            )

        if (
            actor_identity["user_id"] == user_id
            and (role != "admin" or not is_active)
        ):
            raise RegistrationError(
                "Administrators cannot remove their own access.",
                status_code=409
            )

        removing_last_admin = (
            user["role"] == "admin"
            and user["is_active"]
            and (role != "admin" or not is_active)
            and self.user_repository.count_active_admins() <= 1
        )

        if removing_last_admin:
            raise RegistrationError(
                "The last active administrator cannot be removed.",
                status_code=409
            )

        self.user_repository.update_user(user_id, role, is_active)
        self.user_repository.set_camera_access(user_id, camera_ids)
        return self._public_user(
            self.user_repository.get_by_id(user_id)
        )

    def reset_user_password(
        self,
        actor_identity,
        user_id,
        temporary_password
    ):
        user = self.user_repository.get_by_id(user_id)

        if user is None:
            raise RegistrationError(
                "Không tìm thấy người dùng.",
                status_code=404
            )

        if user["auth_provider"] != "password":
            raise RegistrationError(
                "Password is managed by the external provider.",
                status_code=409
            )

        if actor_identity["user_id"] == user_id:
            raise RegistrationError(
                "Use the change-password form for your own account.",
                status_code=409
            )

        self._validate_password(temporary_password)
        self.user_repository.update_password(
            user_id,
            self.password_hasher.hash(temporary_password),
            must_change_password=True
        )
        return self._public_user(
            self.user_repository.get_by_id(user_id)
        )

    def can_access_camera(self, identity, camera_id):
        if identity["role"] == "admin":
            return True

        camera_ids = self.user_repository.get_camera_ids(
            identity["user_id"]
        )
        return "*" in camera_ids or camera_id in camera_ids

    def create_token(self, identity):
        if not self.enabled:
            return "authentication-disabled"

        now = int(time.time())
        user = self.user_repository.get_by_id(identity["user_id"])

        if user is None or not user["is_active"]:
            raise RegistrationError(
                "Tài khoản người dùng chưa sẵn sàng.",
                status_code=403
            )

        header = {"alg": "HS256", "typ": "JWT"}
        payload = {
            "sub": identity["username"],
            "ver": int(user.get("session_version") or 0),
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
            return self._anonymous_identity()

        if not token:
            return None

        try:
            header_part, payload_part, signature_part = token.split(".")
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
            header = json.loads(
                self._base64url_decode(header_part)
            )

            if header.get("alg") != "HS256":
                return None

            if int(payload.get("exp", 0)) <= int(time.time()):
                return None

            username = self._normalize_username(payload.get("sub"))
            user = self.user_repository.get_by_username(username)

            if user is None or not user["is_active"]:
                return None

            if int(payload.get("ver", 0)) != int(
                user.get("session_version") or 0
            ):
                return None

            return self._identity_from_user(user)
        except (ValueError, TypeError, json.JSONDecodeError):
            return None

    def configuration(self):
        warnings = []
        setup_required = (
            self.enabled
            and self.user_repository.count() == 0
        )

        if self.enabled and len(self.secret) < 32:
            warnings.append(
                "AUTH_SECRET should contain at least 32 characters."
            )

        if setup_required:
            warnings.append("Create the first administrator account.")

        if self.enabled and AppSettings.AUTH_PASSWORD == "123456":
            warnings.append(
                "The default admin password is for development only."
            )

        return {
            "enabled": self.enabled,
            "cookie_secure": self.cookie_secure,
            "setup_required": setup_required,
            "registration_enabled": (
                setup_required
                or self.public_registration
                or bool(self.registration_code)
            ),
            "registration_code_required": (
                not setup_required
                and not self.public_registration
                and bool(self.registration_code)
            ),
            "public_registration": self.public_registration,
            "roles": sorted(VALID_ROLES),
            "warnings": warnings
        }

    def _bootstrap_configured_admin(self):
        if not self.enabled:
            return

        password = AppSettings.AUTH_PASSWORD

        if password in {"", "change-this-password"}:
            return

        if (
            AppSettings.ENVIRONMENT == "production"
            and password == "123456"
        ):
            raise ValueError(
                "AUTH_PASSWORD=123456 is not allowed in production."
            )

        username = self._validate_username(AppSettings.AUTH_USERNAME)

        if self.user_repository.get_by_username(username) is not None:
            return

        self.user_repository.create(
            username=username,
            password_hash=self.password_hasher.hash(password),
            role="admin",
            must_change_password=(password == "123456")
        )

    def _validate_registration_code(self, code, client_id):
        if not self.registration_code:
            raise RegistrationError(
                "Registration is disabled.",
                status_code=403
            )

        if not hmac.compare_digest(str(code), self.registration_code):
            self._record_failure(client_id)
            raise RegistrationError(
                "Mã đăng ký không hợp lệ.",
                status_code=403
            )

    def _firebase_username(self, email, phone_number, firebase_uid):
        source = (
            email.split("@", 1)[0]
            if email
            else phone_number or f"user-{firebase_uid[:8]}"
        )
        base = re.sub(r"[^a-z0-9_.-]", "-", source.lower())
        base = base.strip(".-_")[:24]

        if len(base) < 3:
            base = f"user-{firebase_uid[:8]}"

        candidate = base
        suffix = 1

        while self.user_repository.get_by_username(candidate) is not None:
            suffix += 1
            candidate = f"{base[:27]}-{suffix}"

        return candidate

    def _identity_from_user(self, user):
        camera_ids = self.user_repository.get_camera_ids(user["id"])

        if user["role"] == "admin":
            camera_ids = ["*"]

        return {
            "user_id": user["id"],
            "username": user["username"],
            "role": user["role"],
            "email": user.get("email"),
            "phone_number": user.get("phone_number"),
            "auth_provider": user.get("auth_provider") or "password",
            "must_change_password": bool(
                user.get("must_change_password")
            ),
            "camera_ids": camera_ids
        }

    def _public_user(self, user):
        identity = self._identity_from_user(user)
        identity.update(
            {
                "is_active": bool(user["is_active"]),
                "created_at": user["created_at"]
            }
        )
        return identity

    @staticmethod
    def _anonymous_identity():
        return {
            "user_id": 0,
            "username": "anonymous",
            "role": "admin",
            "email": None,
            "phone_number": None,
            "auth_provider": "disabled",
            "must_change_password": False,
            "camera_ids": ["*"]
        }

    def _is_rate_limited(self, client_id):
        now = time.time()
        cutoff = now - AppSettings.AUTH_RATE_LIMIT_WINDOW_SECONDS

        with self.attempt_lock:
            attempts = [
                timestamp
                for timestamp in self.failed_attempts.get(client_id, [])
                if timestamp >= cutoff
            ]
            self.failed_attempts[client_id] = attempts
            return (
                len(attempts)
                >= AppSettings.AUTH_RATE_LIMIT_ATTEMPTS
            )

    def _record_failure(self, client_id):
        with self.attempt_lock:
            self.failed_attempts.setdefault(client_id, []).append(
                time.time()
            )

    def _clear_failures(self, client_id):
        with self.attempt_lock:
            self.failed_attempts.pop(client_id, None)

    @staticmethod
    def _attempt_key(client_id, subject):
        return f"{str(client_id or 'unknown')}:{str(subject or '').lower()}"

    @staticmethod
    def _normalize_username(username):
        return str(username or "").strip().lower()

    @classmethod
    def _validate_username(cls, username):
        normalized = cls._normalize_username(username)

        if not USERNAME_PATTERN.fullmatch(normalized):
            raise RegistrationError(
                "Username must contain 3-32 letters, numbers, dots, "
                "underscores or hyphens."
            )

        return normalized

    @staticmethod
    def _validate_password(password):
        password = str(password)

        if len(password) < 10 or len(password) > 128:
            raise RegistrationError(
                "Password must contain 10-128 characters."
            )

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
