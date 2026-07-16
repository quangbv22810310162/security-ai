from storage.database import Database


class AlertReader:

    def __init__(self):
        self.database = Database()

    def get_latest(self, limit=20):
        cursor = self.database.connection.cursor()

        cursor.execute(
            """
            SELECT
                id,
                tracker_id,
                object_type,
                risk_level,
                score,
                reason,
                timestamp
            FROM alerts
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,)
        )

        return cursor.fetchall()

    def count_all(self):
        cursor = self.database.connection.cursor()

        cursor.execute("SELECT COUNT(*) FROM alerts")

        return cursor.fetchone()[0]