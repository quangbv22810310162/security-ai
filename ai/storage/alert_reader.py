from sqlalchemy import desc, func, select

from storage.database import Database


class AlertReader:

    def __init__(self):
        self.database = Database()

    def get_latest(self, limit=20, camera_id=None):
        table = self.database.alerts
        statement = select(
            table.c.id,
            table.c.tracker_id,
            table.c.object_type,
            table.c.risk_level,
            table.c.score,
            table.c.reason,
            table.c.timestamp,
            table.c.status,
            table.c.camera_id
        )

        if camera_id:
            statement = statement.where(
                table.c.camera_id == camera_id
            )

        statement = statement.order_by(desc(table.c.id)).limit(limit)

        with self.database.engine.connect() as connection:
            return connection.execute(statement).fetchall()

    def count_all(self, camera_id=None):
        table = self.database.alerts
        statement = select(func.count()).select_from(table)

        if camera_id:
            statement = statement.where(
                table.c.camera_id == camera_id
            )

        with self.database.engine.connect() as connection:
            return connection.execute(statement).scalar_one()
