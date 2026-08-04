import time
from pathlib import Path

from sqlalchemy import delete, func, select

from settings.app_settings import AppSettings
from storage.database import Database


class DataRetentionService:

    def __init__(
        self,
        database=None,
        snapshot_root=None,
        incident_root=None,
        clock=None
    ):
        self.database = database or Database()
        self.snapshot_root = Path(
            snapshot_root
            or (AppSettings.AI_ROOT / "snapshots")
        )
        self.incident_root = Path(
            incident_root
            or (AppSettings.AI_ROOT / "incidents")
        )
        self.clock = clock or time.time

    def preview(self):
        now = self.clock()
        database_policies = self._database_policies()
        result = {
            "generated_at": now,
            "database": {},
            "files": {}
        }

        with self.database.engine.connect() as connection:
            for name, policy in database_policies.items():
                cutoff = self._cutoff(now, policy["days"])
                count = 0

                if cutoff is not None:
                    statement = select(func.count()).select_from(
                        policy["table"]
                    ).where(policy["column"] < cutoff)
                    count = int(
                        connection.execute(statement).scalar_one()
                    )

                result["database"][name] = {
                    "retention_days": policy["days"],
                    "eligible_records": count
                }

        snapshot_files = self._eligible_snapshot_files(now)
        incident_files = self._eligible_incident_files(now)
        result["files"]["snapshots"] = {
            "retention_days": AppSettings.SNAPSHOT_RETENTION_DAYS,
            "eligible_files": len(snapshot_files),
            "eligible_bytes": sum(
                path.stat().st_size
                for path in snapshot_files
                if path.exists()
            )
        }
        result["files"]["incident_clips"] = {
            "retention_days": AppSettings.INCIDENT_CLIP_RETENTION_DAYS,
            "eligible_files": len(incident_files),
            "eligible_bytes": sum(
                path.stat().st_size
                for path in incident_files
                if path.exists()
            )
        }
        result["totals"] = {
            "eligible_records": sum(
                item["eligible_records"]
                for item in result["database"].values()
            ),
            "eligible_files": len(snapshot_files) + len(incident_files)
        }
        return result

    def cleanup(self):
        preview = self.preview()
        now = self.clock()
        deleted_records = {}

        with self.database.engine.begin() as connection:
            for name, policy in self._database_policies().items():
                cutoff = self._cutoff(now, policy["days"])

                if cutoff is None:
                    deleted_records[name] = 0
                    continue

                statement = delete(policy["table"]).where(
                    policy["column"] < cutoff
                )
                deleted_records[name] = connection.execute(
                    statement
                ).rowcount

        deleted_files = 0
        deleted_bytes = 0

        for path in self._eligible_snapshot_files(now):
            size = path.stat().st_size if path.exists() else 0

            try:
                path.unlink(missing_ok=True)
            except OSError:
                continue

            deleted_files += 1
            deleted_bytes += size

        self._remove_empty_snapshot_directories()
        deleted_incident_files = 0
        deleted_incident_bytes = 0

        for path in self._eligible_incident_files(now):
            size = path.stat().st_size if path.exists() else 0

            try:
                path.unlink(missing_ok=True)
            except OSError:
                continue

            deleted_incident_files += 1
            deleted_incident_bytes += size

        self._remove_empty_directories(self.incident_root)
        return {
            "completed_at": self.clock(),
            "preview": preview,
            "deleted_records": deleted_records,
            "deleted_files": {
                "snapshots": deleted_files,
                "incident_clips": deleted_incident_files,
                "bytes": deleted_bytes + deleted_incident_bytes
            }
        }

    def _database_policies(self):
        return {
            "notification_deliveries": {
                "table": self.database.notification_deliveries,
                "column": self.database.notification_deliveries.c.created_at,
                "days": AppSettings.NOTIFICATION_RETENTION_DAYS
            },
            "alerts": {
                "table": self.database.alerts,
                "column": self.database.alerts.c.timestamp,
                "days": AppSettings.ALERT_RETENTION_DAYS
            },
            "incident_reports": {
                "table": self.database.incident_reports,
                "column": self.database.incident_reports.c.created_at,
                "days": AppSettings.REPORT_RETENTION_DAYS
            },
            "audit_logs": {
                "table": self.database.audit_logs,
                "column": self.database.audit_logs.c.created_at,
                "days": AppSettings.AUDIT_RETENTION_DAYS
            }
        }

    def _eligible_snapshot_files(self, now):
        cutoff = self._cutoff(now, AppSettings.SNAPSHOT_RETENTION_DAYS)

        if cutoff is None or not self.snapshot_root.exists():
            return []

        root = self.snapshot_root.resolve()
        files = []

        for path in self.snapshot_root.rglob("*"):
            if not path.is_file() or path.suffix.lower() not in {
                ".jpg",
                ".jpeg",
                ".png"
            }:
                continue

            resolved = path.resolve()

            if not resolved.is_relative_to(root):
                continue

            if path.stat().st_mtime < cutoff:
                files.append(path)

        return files

    def _eligible_incident_files(self, now):
        cutoff = self._cutoff(
            now,
            AppSettings.INCIDENT_CLIP_RETENTION_DAYS
        )
        return self._eligible_files(
            self.incident_root,
            cutoff,
            {".mp4"}
        )

    @staticmethod
    def _eligible_files(root, cutoff, suffixes):
        if cutoff is None or not root.exists():
            return []

        resolved_root = root.resolve()
        files = []

        for path in root.rglob("*"):
            if not path.is_file() or path.suffix.lower() not in suffixes:
                continue

            resolved = path.resolve()

            if not resolved.is_relative_to(resolved_root):
                continue

            if path.stat().st_mtime < cutoff:
                files.append(path)

        return files

    def _remove_empty_snapshot_directories(self):
        self._remove_empty_directories(self.snapshot_root)

    @staticmethod
    def _remove_empty_directories(root):
        if not root.exists():
            return

        directories = sorted(
            (
                path
                for path in root.rglob("*")
                if path.is_dir()
            ),
            key=lambda path: len(path.parts),
            reverse=True
        )

        for directory in directories:
            try:
                directory.rmdir()
            except OSError:
                continue

    @staticmethod
    def _cutoff(now, days):
        if int(days) <= 0:
            return None

        return now - (int(days) * 86400)
