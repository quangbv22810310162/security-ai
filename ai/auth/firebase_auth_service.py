class FirebaseAuthenticationError(Exception):

    def __init__(self, message, status_code=401):
        super().__init__(message)
        self.status_code = status_code


class FirebaseAuthService:

    def __init__(self, settings):
        self.client_config = {
            "apiKey": settings.FIREBASE_API_KEY,
            "authDomain": settings.FIREBASE_AUTH_DOMAIN,
            "projectId": settings.FIREBASE_PROJECT_ID,
            "appId": settings.FIREBASE_APP_ID,
            "messagingSenderId": (
                settings.FIREBASE_MESSAGING_SENDER_ID
            )
        }
        self.sdk_version = settings.FIREBASE_WEB_SDK_VERSION
        self.enabled = all(
            self.client_config.get(key)
            for key in ("apiKey", "authDomain", "projectId", "appId")
        )
        self.available = False
        self.last_error = None
        self.firebase_auth = None
        self.firebase_app = None

        if self.enabled:
            self._initialize()

    def verify_id_token(self, id_token):
        if not self.enabled:
            raise FirebaseAuthenticationError(
                "Firebase authentication is not configured.",
                status_code=503
            )

        if not self.available:
            raise FirebaseAuthenticationError(
                self.last_error or "Bộ quản trị Firebase chưa sẵn sàng.",
                status_code=503
            )

        try:
            return self.firebase_auth.verify_id_token(
                id_token,
                app=self.firebase_app,
                check_revoked=True
            )
        except Exception as error:
            raise FirebaseAuthenticationError(
                "Danh tính Firebase không hợp lệ.",
                status_code=401
            )

    def configuration(self):
        return {
            "enabled": self.enabled,
            "available": self.available,
            "client": self.client_config if self.enabled else {},
            "sdk_version": self.sdk_version,
            "error": (
                "Bộ quản trị Firebase chưa sẵn sàng."
                if self.enabled and not self.available
                else None
            )
        }

    def _initialize(self):
        try:
            import firebase_admin
            from firebase_admin import auth

            try:
                app = firebase_admin.get_app()
            except ValueError:
                app = firebase_admin.initialize_app(
                    options={
                        "projectId": self.client_config["projectId"]
                    }
                )

            self.firebase_app = app
            self.firebase_auth = auth
            self.available = True
        except Exception as error:
            self.last_error = error.__class__.__name__
