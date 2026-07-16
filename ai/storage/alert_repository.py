from storage.database import Database


class AlertRepository:

    def __init__(self):
        self.database = Database()

    def save(self, alert):
        cursor = self.database.connection.cursor()

        cursor.execute(
            """
            INSERT INTO alerts (
                tracker_id,
                object_type,
                risk_level,
                score,
                reason,
                timestamp
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                alert.tracker_id,
                alert.object_type,
                alert.risk_level,
                alert.score,
                alert.reason,
                alert.timestamp
            )
        )

        self.database.connection.commit()