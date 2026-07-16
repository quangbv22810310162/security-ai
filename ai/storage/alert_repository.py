from sqlalchemy import insert

from storage.database import Database


class AlertRepository:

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
            connection.execute(statement)
