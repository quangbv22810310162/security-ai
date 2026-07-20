import re
import threading
import time
from datetime import datetime

from notifications.notification_repository import NotificationRepository
from notifications.providers import (
    NotificationProviderError,
    TelegramProvider,
    TwilioSmsProvider,
    ZaloOaProvider
)
from settings.app_settings import AppSettings


class NotificationService:

    valid_channels = {"telegram", "sms", "zalo"}
    valid_risks = {"medium", "high", "critical"}

    def __init__(self, repository=None, settings=AppSettings):
        self.repository = repository or NotificationRepository()
        timeout = settings.NOTIFICATION_REQUEST_TIMEOUT_SECONDS
        self.enabled = settings.NOTIFICATION_ENABLED
        self.public_base_url = settings.PUBLIC_BASE_URL
        self.max_attempts = max(1, settings.NOTIFICATION_MAX_ATTEMPTS)
        self.retry_base_seconds = max(
            0.1,
            settings.NOTIFICATION_RETRY_BASE_SECONDS
        )
        self.retry_max_seconds = max(
            self.retry_base_seconds,
            settings.NOTIFICATION_RETRY_MAX_SECONDS
        )
        self.poll_seconds = max(0.1, settings.NOTIFICATION_POLL_SECONDS)
        self.stale_delivery_seconds = max(30, timeout * 3)
        self.providers = {
            "telegram": TelegramProvider(
                settings.TELEGRAM_BOT_TOKEN,
                timeout
            ),
            "sms": TwilioSmsProvider(
                settings.TWILIO_ACCOUNT_SID,
                settings.TWILIO_AUTH_TOKEN,
                settings.TWILIO_FROM_NUMBER,
                timeout
            ),
            "zalo": ZaloOaProvider(
                settings.ZALO_OA_ACCESS_TOKEN,
                timeout
            )
        }
        self.stop_event = threading.Event()
        self.worker = None

    def start(self):
        if self.worker is not None and self.worker.is_alive():
            return

        self.stop_event.clear()
        self.worker = threading.Thread(
            target=self._run,
            name="security-ai-notifications",
            daemon=True
        )
        self.worker.start()

    def stop(self, timeout=10):
        self.stop_event.set()

        if self.worker is not None:
            self.worker.join(timeout=timeout)

    def channel_status(self):
        return {
            channel: {
                "configured": provider.configured,
                "enabled": self.enabled
            }
            for channel, provider in self.providers.items()
        }

    def health(self):
        return {
            "enabled": self.enabled,
            "worker_running": bool(
                self.worker is not None
                and self.worker.is_alive()
            ),
            "channels": self.channel_status()
        }

    def validate_subscription(
        self,
        channel,
        destination,
        minimum_risk,
        is_active
    ):
        channel = str(channel or "").strip().lower()
        destination = str(destination or "").strip()
        minimum_risk = str(minimum_risk or "").strip().lower()

        if channel not in self.valid_channels:
            raise ValueError("Kênh cảnh báo không hợp lệ.")

        if minimum_risk not in self.valid_risks:
            raise ValueError("Mức rủi ro tối thiểu không hợp lệ.")

        patterns = {
            "telegram": r"^(?:-?\d+|@[A-Za-z0-9_]{5,})$",
            "sms": r"^\+[1-9]\d{7,14}$",
            "zalo": r"^\d{5,64}$"
        }

        if not re.fullmatch(patterns[channel], destination):
            raise ValueError(self._destination_error(channel))

        if is_active and not self.enabled:
            raise ValueError("Hệ thống gửi cảnh báo đang bị tắt.")

        if is_active and not self.providers[channel].configured:
            raise ValueError(
                f"Máy chủ chưa cấu hình kênh {channel.upper()}."
            )

        return channel, destination, minimum_risk

    def save_subscription(
        self,
        user_id,
        camera_id,
        channel,
        destination,
        minimum_risk,
        is_active
    ):
        channel, destination, minimum_risk = self.validate_subscription(
            channel,
            destination,
            minimum_risk,
            is_active
        )
        return self.repository.upsert(
            user_id,
            camera_id,
            channel,
            destination,
            minimum_risk,
            bool(is_active)
        )

    def enqueue_alert(
        self,
        alert_id,
        camera_id,
        camera_name,
        alert,
        snapshot_path=None
    ):
        if not self.enabled or alert.status.value not in {"created", "updated"}:
            return

        subscriptions = self.repository.subscriptions_for_alert(
            camera_id,
            alert.risk_level
        )

        if not subscriptions:
            return

        message = self._alert_message(
            camera_id,
            camera_name,
            alert,
            bool(snapshot_path)
        )

        for subscription in subscriptions:
            self.repository.create_delivery(
                alert_id,
                subscription,
                message
            )

    def send_test(self, channel, destination, camera_name):
        channel = str(channel or "").strip().lower()

        if channel not in self.valid_channels:
            raise ValueError("Kênh cảnh báo không hợp lệ.")

        provider = self.providers[channel]

        if not self.enabled or not provider.configured:
            raise ValueError(
                f"Máy chủ chưa cấu hình kênh {channel.upper()}."
            )

        provider.send(
            destination,
            (
                "SECURITY AI - Tin nhắn kiểm tra\n"
                f"Camera: {camera_name}\n"
                "Kênh cảnh báo đã kết nối thành công."
            )
        )

    def _run(self):
        while not self.stop_event.is_set():
            now = time.time()
            self.repository.recover_stuck_deliveries(
                now - self.stale_delivery_seconds,
                now
            )
            deliveries = self.repository.due_deliveries(50, now)

            if not deliveries:
                self.stop_event.wait(self.poll_seconds)
                continue

            for delivery in deliveries:
                if self.stop_event.is_set():
                    break

                claimed = self.repository.claim_delivery(
                    delivery["id"]
                )

                if claimed is not None:
                    self._deliver(claimed)

    def _deliver(self, delivery):
        attempt_count = int(delivery.get("attempt_count") or 0) + 1

        try:
            provider = self.providers[delivery["channel"]]
            provider.send(delivery["destination"], delivery["message"])
            self.repository.mark_sent(delivery["id"], attempt_count)
        except Exception as error:
            retryable = getattr(error, "retryable", True)

            if retryable and attempt_count < self.max_attempts:
                delay = min(
                    self.retry_base_seconds * (2 ** (attempt_count - 1)),
                    self.retry_max_seconds
                )
                self.repository.schedule_retry(
                    delivery["id"],
                    attempt_count,
                    time.time() + delay,
                    error
                )
                return

            self.repository.mark_failed(
                delivery["id"],
                attempt_count,
                error
            )

    def _alert_message(self, camera_id, camera_name, alert, has_snapshot):
        risk = alert.risk_level.upper()
        timestamp = datetime.fromtimestamp(alert.timestamp).strftime(
            "%d/%m/%Y %H:%M:%S"
        )
        lines = [
            f"SECURITY AI - CẢNH BÁO {risk}",
            f"Camera: {camera_name} ({camera_id})",
            f"Đối tượng: {alert.object_type} #{alert.tracker_id}",
            f"Lý do: {alert.reason}",
            f"Thời gian: {timestamp}"
        ]

        if has_snapshot and self.public_base_url:
            lines.append(
                f"Ảnh sự cố: {self.public_base_url}/cameras/{camera_id}/snapshots/latest"
            )

        return "\n".join(lines)

    @staticmethod
    def _destination_error(channel):
        return {
            "telegram": "Telegram Chat ID không hợp lệ.",
            "sms": "Số SMS phải ở định dạng quốc tế, ví dụ +84901234567.",
            "zalo": "Zalo UID không hợp lệ."
        }[channel]


__all__ = ["NotificationProviderError", "NotificationService"]
