import requests


class NotificationProviderError(Exception):

    def __init__(
        self,
        message,
        retryable=False,
        invalid_destination=False
    ):
        super().__init__(message)
        self.retryable = retryable
        self.invalid_destination = invalid_destination


class TelegramProvider:

    channel = "telegram"

    def __init__(self, token, timeout=10):
        self.token = token
        self.timeout = timeout

    @property
    def configured(self):
        return bool(self.token)

    def send(self, destination, message):
        self._require_configuration()
        try:
            response = requests.post(
                f"https://api.telegram.org/bot{self.token}/sendMessage",
                json={
                    "chat_id": destination,
                    "text": message,
                    "disable_web_page_preview": True
                },
                timeout=self.timeout
            )
        except requests.RequestException as error:
            raise NotificationProviderError(
                "Không thể kết nối Telegram.",
                retryable=True
            ) from error
        data = self._response_json(response)

        if not response.ok or not data.get("ok"):
            raise NotificationProviderError(
                (
                    "Không thể gửi tin nhắn Telegram "
                    f"(mã HTTP {response.status_code})."
                ),
                retryable=(response.status_code == 429 or response.status_code >= 500)
            )

    def _require_configuration(self):
        if not self.configured:
            raise NotificationProviderError("Chưa cấu hình bot Telegram.")

    @staticmethod
    def _response_json(response):
        try:
            return response.json()
        except ValueError:
            return {}


class ZaloOaProvider:

    channel = "zalo"

    def __init__(self, access_token, timeout=10):
        self.access_token = access_token
        self.timeout = timeout

    @property
    def configured(self):
        return bool(self.access_token)

    def send(self, destination, message):
        if not self.configured:
            raise NotificationProviderError("Chưa cấu hình Zalo OA.")

        try:
            response = requests.post(
                "https://openapi.zalo.me/v3.0/oa/message/cs",
                headers={
                    "access_token": self.access_token,
                    "Content-Type": "application/json"
                },
                json={
                    "recipient": {"user_id": destination},
                    "message": {"text": message}
                },
                timeout=self.timeout
            )
        except requests.RequestException as error:
            raise NotificationProviderError(
                "Không thể kết nối Zalo OA.",
                retryable=True
            ) from error

        try:
            data = response.json()
        except ValueError:
            data = {}

        if not response.ok or data.get("error", 0) != 0:
            raise NotificationProviderError(
                (
                    "Không thể gửi tin nhắn Zalo OA "
                    f"(mã HTTP {response.status_code})."
                ),
                retryable=(response.status_code == 429 or response.status_code >= 500)
            )


class FirebasePushProvider:

    channel = "push"

    def __init__(self, project_id, vapid_public_key, public_base_url=""):
        self.project_id = str(project_id or "").strip()
        self.vapid_public_key = str(vapid_public_key or "").strip()
        self.public_base_url = str(public_base_url or "").strip().rstrip("/")

    @property
    def configured(self):
        return bool(self.project_id and self.vapid_public_key)

    def send(self, destination, message):
        if not self.configured:
            raise NotificationProviderError(
                "Chưa cấu hình thông báo Firebase cho web."
            )

        try:
            import firebase_admin
            from firebase_admin import messaging

            try:
                app = firebase_admin.get_app()
            except ValueError:
                app = firebase_admin.initialize_app(
                    options={"projectId": self.project_id}
                )

            lines = str(message or "").splitlines()
            title = lines[0] if lines else "AI AN NINH"
            body = "\n".join(lines[1:]) or "Có cảnh báo an ninh mới."
            target_url = (
                f"{self.public_base_url}/dashboard"
                if self.public_base_url
                else "/dashboard"
            )
            push_message = messaging.Message(
                token=destination,
                data={
                    "title": title[:120],
                    "body": body[:3000],
                    "url": target_url,
                    "icon": "/app-icon.svg"
                },
                webpush=messaging.WebpushConfig(
                    headers={
                        "Urgency": "high",
                        "TTL": "300"
                    }
                )
            )
            messaging.send(push_message, app=app)
        except NotificationProviderError:
            raise
        except Exception as error:
            error_name = error.__class__.__name__
            invalid_destination = error_name in {
                "InvalidArgumentError",
                "NotFoundError",
                "SenderIdMismatchError",
                "UnregisteredError"
            }
            retryable = error_name in {
                "InternalError",
                "QuotaExceededError",
                "ResourceExhaustedError",
                "ServerUnavailableError",
                "UnavailableError"
            }
            raise NotificationProviderError(
                f"Gửi thông báo Firebase thất bại (mã lỗi: {error_name}).",
                retryable=retryable,
                invalid_destination=invalid_destination
            ) from error
