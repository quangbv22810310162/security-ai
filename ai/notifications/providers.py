import requests


class NotificationProviderError(Exception):

    def __init__(self, message, retryable=False):
        super().__init__(message)
        self.retryable = retryable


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
                data.get("description") or f"Telegram HTTP {response.status_code}",
                retryable=(response.status_code == 429 or response.status_code >= 500)
            )

    def _require_configuration(self):
        if not self.configured:
            raise NotificationProviderError("Telegram bot is not configured.")

    @staticmethod
    def _response_json(response):
        try:
            return response.json()
        except ValueError:
            return {}


class TwilioSmsProvider:

    channel = "sms"

    def __init__(self, account_sid, auth_token, from_number, timeout=10):
        self.account_sid = account_sid
        self.auth_token = auth_token
        self.from_number = from_number
        self.timeout = timeout

    @property
    def configured(self):
        return bool(
            self.account_sid
            and self.auth_token
            and self.from_number
        )

    def send(self, destination, message):
        if not self.configured:
            raise NotificationProviderError("Twilio SMS is not configured.")

        try:
            response = requests.post(
                (
                    "https://api.twilio.com/2010-04-01/Accounts/"
                    f"{self.account_sid}/Messages.json"
                ),
                data={
                    "To": destination,
                    "From": self.from_number,
                    "Body": message
                },
                auth=(self.account_sid, self.auth_token),
                timeout=self.timeout
            )
        except requests.RequestException as error:
            raise NotificationProviderError(
                "Không thể kết nối Twilio.",
                retryable=True
            ) from error

        if not response.ok:
            try:
                detail = response.json().get("message")
            except ValueError:
                detail = None

            raise NotificationProviderError(
                detail or f"Twilio HTTP {response.status_code}",
                retryable=(response.status_code == 429 or response.status_code >= 500)
            )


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
            raise NotificationProviderError("Zalo OA is not configured.")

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
                data.get("message") or f"Zalo HTTP {response.status_code}",
                retryable=(response.status_code == 429 or response.status_code >= 500)
            )
