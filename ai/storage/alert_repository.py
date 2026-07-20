import time

from sqlalchemy import insert, select, update

from storage.database import Database


class AlertRepository:

    valid_review_statuses = {
        "new",
        "acknowledged",
        "resolved",
        "false_positive"
    }

    def __init__(self):
        self.database = Database()

    def save(self, alert, camera_id="camera-01"):
        statement = insert(self.database.alerts).values(
            camera_id=camera_id,
            tracker_id=alert.tracker_id,
            object_type=alert.object_type,
            risk_level=alert.risk_level,
            score=alert.score,
            reason=alert.reason,
            timestamp=alert.timestamp,
            status=alert.status.value
        )

        with self.database.engine.begin() as connection:
            result = connection.execute(statement)

        return result.inserted_primary_key[0]

    def get_by_id(self, alert_id):
        table = self.database.alerts
        statement = select(table).where(table.c.id == alert_id)

        with self.database.engine.connect() as connection:
            row = connection.execute(statement).mappings().first()

        return dict(row) if row is not None else None

    def update_review(
        self,
        alert_id,
        review_status,
        identity,
        note=""
    ):
        if review_status not in self.valid_review_statuses:
            raise ValueError("Invalid alert review status.")

        note = str(note or "").strip()
        table = self.database.alerts
        statement = (
            update(table)
            .where(table.c.id == alert_id)
            .values(
                review_status=review_status,
                reviewed_by_user_id=identity["user_id"],
                reviewed_by_username=identity["username"],
                reviewed_at=time.time(),
                review_note=note or None
            )
        )

        with self.database.engine.begin() as connection:
            result = connection.execute(statement)

        if result.rowcount == 0:
            return None

        return self.get_by_id(alert_id)
