import time
from pathlib import Path

from sqlalchemy import text

from notifications.notification_repository import NotificationRepository
from settings.app_settings import AppSettings
from storage.database import Database


class OperationsService:

    def __init__(
        self,
        database=None,
        notification_repository=None,
        clock=None
    ):
        self.database = database or Database()
        self.notification_repository = (
            notification_repository or NotificationRepository()
        )
        self.clock = clock or time.time
        self.started_at = self.clock()

    def readiness(self, camera_health):
        database = self._database_health()
        camera_count = int(camera_health.get("camera_count") or 0)
        ready = database["healthy"] and camera_count > 0

        return {
            "status": "ready" if ready else "not_ready",
            "ready": ready,
            "checks": {
                "database": database,
                "camera_workers": {
                    "healthy": camera_count > 0,
                    "configured": camera_count,
                    "running": int(
                        camera_health.get("running_count") or 0
                    ),
                    "offline": int(
                        camera_health.get("offline_count") or 0
                    )
                }
            }
        }

    def build(self, camera_health, notification_health, ai_quality):
        return {
            "generated_at": self.clock(),
            "uptime_seconds": round(
                max(0, self.clock() - self.started_at),
                2
            ),
            "environment": AppSettings.ENVIRONMENT,
            "database": self._database_health(),
            "cameras": camera_health,
            "notifications": {
                **notification_health,
                "deliveries": (
                    self.notification_repository.status_summary()
                )
            },
            "ai_quality": ai_quality,
            "model": self._model_info(),
            "retention_days": {
                "recordings": AppSettings.RECORDING_RETENTION_DAYS,
                "snapshots": AppSettings.SNAPSHOT_RETENTION_DAYS,
                "alerts": AppSettings.ALERT_RETENTION_DAYS,
                "reports": AppSettings.REPORT_RETENTION_DAYS,
                "audit_logs": AppSettings.AUDIT_RETENTION_DAYS,
                "notifications": AppSettings.NOTIFICATION_RETENTION_DAYS
            }
        }

    def _database_health(self):
        started_at = time.perf_counter()

        try:
            with self.database.engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            healthy = True
            error = None
        except Exception as exception:
            healthy = False
            error = str(exception)[:300]

        return {
            "healthy": healthy,
            "latency_ms": round(
                (time.perf_counter() - started_at) * 1000,
                2
            ),
            "backend": self.database.url.split(":", 1)[0],
            "error": error
        }

    @staticmethod
    def _model_info():
        path = Path(AppSettings.MODEL_PATH)
        exists = path.is_file()

        return {
            "name": path.name,
            "version": AppSettings.MODEL_VERSION,
            "sha256": AppSettings.MODEL_SHA256 or None,
            "exists": exists,
            "size_mb": (
                round(path.stat().st_size / (1024 * 1024), 2)
                if exists
                else None
            ),
            "image_size": AppSettings.IMAGE_SIZE,
            "confidence": AppSettings.CONFIDENCE,
            "iou": AppSettings.IOU
        }
