import threading

from sqlalchemy import (
    Boolean,
    Column,
    Float,
    ForeignKey,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    UniqueConstraint,
    create_engine,
    inspect,
    text
)
from sqlalchemy.pool import StaticPool

from settings.app_settings import AppSettings


metadata = MetaData()

alerts_table = Table(
    "alerts",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("camera_id", String(64), nullable=False, default="camera-01"),
    Column("tracker_id", Integer),
    Column("object_type", String(64)),
    Column("event_type", String(64), nullable=False, default="unknown"),
    Column("risk_level", String(32)),
    Column("score", Float),
    Column("reason", Text),
    Column("timestamp", Float),
    Column("status", String(32), nullable=False, default="created"),
    Column(
        "review_status",
        String(32),
        nullable=False,
        default="new"
    ),
    Column("reviewed_by_user_id", Integer),
    Column("reviewed_by_username", String(64)),
    Column("reviewed_at", Float),
    Column("review_note", Text),
    Column("clip_path", Text),
    Column("clip_started_at", Float),
    Column("clip_ended_at", Float)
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

users_table = Table(
    "users",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("username", String(64), nullable=False, unique=True),
    Column("display_name", String(80), nullable=False),
    Column("password_hash", Text, nullable=False),
    Column("email", String(320), unique=True),
    Column("phone_number", String(32), unique=True),
    Column("firebase_uid", String(128), unique=True),
    Column("auth_provider", String(32), nullable=False, default="password"),
    Column("role", String(32), nullable=False, default="viewer"),
    Column("is_active", Boolean, nullable=False, default=True),
    Column(
        "must_change_password",
        Boolean,
        nullable=False,
        default=False
    ),
    Column(
        "session_version",
        Integer,
        nullable=False,
        default=0
    ),
    Column("created_at", Float, nullable=False)
)

user_camera_access_table = Table(
    "user_camera_access",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column(
        "user_id",
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False
    ),
    Column("camera_id", String(64), nullable=False),
    UniqueConstraint("user_id", "camera_id")
)

audit_logs_table = Table(
    "audit_logs",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("actor_user_id", Integer, nullable=False),
    Column("actor_username", String(64), nullable=False),
    Column("action", String(64), nullable=False),
    Column("target_type", String(64), nullable=False),
    Column("target_id", String(128)),
    Column("camera_id", String(64)),
    Column("details_json", Text, nullable=False, default="{}"),
    Column("created_at", Float, nullable=False)
)

camera_zones_table = Table(
    "camera_zones",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("camera_id", String(64), nullable=False),
    Column("name", String(64), nullable=False),
    Column(
        "zone_type",
        String(32),
        nullable=False,
        default="restricted"
    ),
    Column("points_json", Text, nullable=False),
    Column("is_active", Boolean, nullable=False, default=True),
    Column("created_by_user_id", Integer),
    Column("created_by_username", String(64)),
    Column("updated_at", Float, nullable=False)
)

camera_calibrations_table = Table(
    "camera_calibrations",
    metadata,
    Column("camera_id", String(64), primary_key=True),
    Column("thresholds_json", Text, nullable=False, default="{}"),
    Column("updated_by_user_id", Integer),
    Column("updated_by_username", String(64)),
    Column("updated_at", Float, nullable=False)
)

notification_subscriptions_table = Table(
    "notification_subscriptions",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column(
        "user_id",
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False
    ),
    Column("camera_id", String(64), nullable=False),
    Column("channel", String(32), nullable=False),
    Column("destination", String(128), nullable=False),
    Column("minimum_risk", String(32), nullable=False, default="high"),
    Column("is_active", Boolean, nullable=False, default=False),
    Column("created_at", Float, nullable=False),
    Column("updated_at", Float, nullable=False),
    UniqueConstraint("user_id", "camera_id", "channel")
)

push_subscriptions_table = Table(
    "push_subscriptions",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column(
        "user_id",
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False
    ),
    Column("camera_id", String(64), nullable=False),
    Column("device_id", String(64), nullable=False),
    Column("registration_target", Text, nullable=False),
    Column("token_hash", String(64), nullable=False),
    Column("device_name", String(128), nullable=False, default="Web browser"),
    Column("platform", String(32), nullable=False, default="web"),
    Column("minimum_risk", String(32), nullable=False, default="high"),
    Column("is_active", Boolean, nullable=False, default=True),
    Column("last_error", Text),
    Column("created_at", Float, nullable=False),
    Column("updated_at", Float, nullable=False),
    Column("last_seen_at", Float, nullable=False),
    Column("invalidated_at", Float),
    UniqueConstraint("user_id", "camera_id", "device_id"),
    UniqueConstraint("user_id", "camera_id", "token_hash")
)

notification_deliveries_table = Table(
    "notification_deliveries",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("alert_id", Integer),
    Column("subscription_id", Integer),
    Column("user_id", Integer, nullable=False),
    Column("camera_id", String(64), nullable=False),
    Column("channel", String(32), nullable=False),
    Column("destination", Text, nullable=False),
    Column("message", Text, nullable=False),
    Column("status", String(32), nullable=False, default="pending"),
    Column("error", Text),
    Column("attempt_count", Integer, nullable=False, default=0),
    Column("next_attempt_at", Float),
    Column("last_attempt_at", Float),
    Column("created_at", Float, nullable=False),
    Column("sent_at", Float)
)


class Database:
    engines = {}
    initialized_urls = set()
    initialization_lock = threading.Lock()

    def __init__(self):
        self.url = AppSettings.DATABASE_URL

        with self.initialization_lock:
            if self.url not in self.engines:
                engine_options = {"pool_pre_ping": True}

                if self.url.startswith("sqlite"):
                    engine_options["connect_args"] = {
                        "check_same_thread": False
                    }

                if self.url == "sqlite:///:memory:":
                    engine_options["poolclass"] = StaticPool

                self.engines[self.url] = create_engine(
                    self.url,
                    **engine_options
                )

            self.engine = self.engines[self.url]

            if self.url not in self.initialized_urls:
                metadata.create_all(self.engine)
                self._migrate_existing_tables()
                self.initialized_urls.add(self.url)

        self.alerts = alerts_table
        self.incident_reports = incident_reports_table
        self.users = users_table
        self.user_camera_access = user_camera_access_table
        self.audit_logs = audit_logs_table
        self.camera_zones = camera_zones_table
        self.camera_calibrations = camera_calibrations_table
        self.notification_subscriptions = (
            notification_subscriptions_table
        )
        self.push_subscriptions = push_subscriptions_table
        self.notification_deliveries = notification_deliveries_table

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

                additions = {
                    "event_type": (
                        "VARCHAR(64) DEFAULT 'unknown'"
                    ),
                    "review_status": (
                        "VARCHAR(32) DEFAULT 'new'"
                    ),
                    "reviewed_by_user_id": "INTEGER",
                    "reviewed_by_username": "VARCHAR(64)",
                    "reviewed_at": "FLOAT",
                    "review_note": "TEXT",
                    "clip_path": "TEXT",
                    "clip_started_at": "FLOAT",
                    "clip_ended_at": "FLOAT"
                }

                for column_name, column_type in additions.items():
                    if column_name in alert_columns:
                        continue

                    connection.execute(
                        text(
                            "ALTER TABLE alerts ADD COLUMN "
                            f"{column_name} {column_type}"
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

        inspector = inspect(self.engine)

        if inspector.has_table("users"):
            user_columns = {
                column["name"]
                for column in inspector.get_columns("users")
            }
            additions = {
                "display_name": "VARCHAR(80)",
                "email": "VARCHAR(320)",
                "phone_number": "VARCHAR(32)",
                "firebase_uid": "VARCHAR(128)",
                "auth_provider": (
                    "VARCHAR(32) DEFAULT 'password'"
                ),
                "must_change_password": "BOOLEAN DEFAULT false",
                "session_version": "INTEGER DEFAULT 0"
            }

            with self.engine.begin() as connection:
                for column_name, column_type in additions.items():
                    if column_name in user_columns:
                        continue

                    connection.execute(
                        text(
                            "ALTER TABLE users ADD COLUMN "
                            f"{column_name} {column_type}"
                        )
                    )

                connection.execute(
                    text(
                        "UPDATE users SET display_name = username "
                        "WHERE display_name IS NULL "
                        "OR TRIM(display_name) = ''"
                    )
                )
                connection.execute(
                    text(
                        "CREATE UNIQUE INDEX IF NOT EXISTS "
                        "ux_users_display_name_lower "
                        "ON users (LOWER(display_name))"
                    )
                )

        inspector = inspect(self.engine)

        if inspector.has_table("camera_zones"):
            zone_columns = {
                column["name"]
                for column in inspector.get_columns("camera_zones")
            }

            if "zone_type" not in zone_columns:
                with self.engine.begin() as connection:
                    connection.execute(
                        text(
                            "ALTER TABLE camera_zones ADD COLUMN "
                            "zone_type VARCHAR(32) DEFAULT 'restricted'"
                        )
                    )

        inspector = inspect(self.engine)

        if inspector.has_table("notification_deliveries"):
            delivery_columns = {
                column["name"]
                for column in inspector.get_columns(
                    "notification_deliveries"
                )
            }
            additions = {
                "message": "TEXT DEFAULT ''",
                "attempt_count": "INTEGER DEFAULT 0",
                "next_attempt_at": "FLOAT",
                "last_attempt_at": "FLOAT"
            }
            message_was_added = "message" not in delivery_columns

            with self.engine.begin() as connection:
                for column_name, column_type in additions.items():
                    if column_name in delivery_columns:
                        continue

                    connection.execute(
                        text(
                            "ALTER TABLE notification_deliveries "
                            f"ADD COLUMN {column_name} {column_type}"
                        )
                    )

                if message_was_added:
                    connection.execute(
                        text(
                            "UPDATE notification_deliveries "
                            "SET status = 'failed', "
                            "error = 'Legacy delivery has no message body' "
                            "WHERE status IN "
                            "('pending', 'retrying', 'sending')"
                        )
                    )

            destination_column = next(
                (
                    column
                    for column in inspector.get_columns(
                        "notification_deliveries"
                    )
                    if column["name"] == "destination"
                ),
                None
            )

            if (
                destination_column is not None
                and self.engine.dialect.name == "postgresql"
                and not isinstance(destination_column["type"], Text)
            ):
                with self.engine.begin() as connection:
                    connection.execute(
                        text(
                            "ALTER TABLE notification_deliveries "
                            "ALTER COLUMN destination TYPE TEXT"
                        )
                    )

    def close(self):
        return None
