import threading

from sqlalchemy import (
    Column,
    Float,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    create_engine,
    inspect,
    text
)

from settings.app_settings import AppSettings


metadata = MetaData()

alerts_table = Table(
    "alerts",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("camera_id", String(64), nullable=False, default="camera-01"),
    Column("tracker_id", Integer),
    Column("object_type", String(64)),
    Column("risk_level", String(32)),
    Column("score", Float),
    Column("reason", Text),
    Column("timestamp", Float),
    Column("status", String(32), nullable=False, default="created")
)

incident_reports_table = Table(
    "incident_reports",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("camera_id", String(64), nullable=False, default="camera-01"),
    Column("created_at", Float),
    Column("overall_risk", String(32)),
    Column("summary", Text),
    Column("recommendation", Text),
    Column("report_json", Text)
)


class Database:
    engines = {}
    initialized_urls = set()
    initialization_lock = threading.Lock()

    def __init__(self):
        self.url = AppSettings.DATABASE_URL

        with self.initialization_lock:
            if self.url not in self.engines:
                connect_args = (
                    {"check_same_thread": False}
                    if self.url.startswith("sqlite")
                    else {}
                )
                self.engines[self.url] = create_engine(
                    self.url,
                    connect_args=connect_args,
                    pool_pre_ping=True
                )

            self.engine = self.engines[self.url]

            if self.url not in self.initialized_urls:
                metadata.create_all(self.engine)
                self._migrate_existing_tables()
                self.initialized_urls.add(self.url)

        self.alerts = alerts_table
        self.incident_reports = incident_reports_table

    def _migrate_existing_tables(self):
        inspector = inspect(self.engine)

        if inspector.has_table("alerts"):
            alert_columns = {
                column["name"]
                for column in inspector.get_columns("alerts")
            }

            with self.engine.begin() as connection:
                if "camera_id" not in alert_columns:
                    connection.execute(
                        text(
                            "ALTER TABLE alerts ADD COLUMN "
                            "camera_id VARCHAR(64) DEFAULT 'camera-01'"
                        )
                    )

                if "status" not in alert_columns:
                    connection.execute(
                        text(
                            "ALTER TABLE alerts ADD COLUMN "
                            "status VARCHAR(32) DEFAULT 'created'"
                        )
                    )

        inspector = inspect(self.engine)

        if inspector.has_table("incident_reports"):
            report_columns = {
                column["name"]
                for column in inspector.get_columns(
                    "incident_reports"
                )
            }

            if "camera_id" not in report_columns:
                with self.engine.begin() as connection:
                    connection.execute(
                        text(
                            "ALTER TABLE incident_reports ADD COLUMN "
                            "camera_id VARCHAR(64) DEFAULT 'camera-01'"
                        )
                    )

    def close(self):
        return None
