import json
import time

from sqlalchemy import delete, insert, select

from storage.database import Database


class CalibrationRepository:

    def __init__(self, database=None, clock=None):
        self.database = database or Database()
        self.clock = clock or time.time

    def get(self, camera_id):
        table = self.database.camera_calibrations
        statement = select(table).where(table.c.camera_id == camera_id)

        with self.database.engine.connect() as connection:
            row = connection.execute(statement).mappings().first()

        if row is None:
            return None

        result = dict(row)
        result["thresholds"] = json.loads(
            result.pop("thresholds_json") or "{}"
        )
        return result

    def save(self, camera_id, thresholds, identity):
        table = self.database.camera_calibrations
        values = {
            "camera_id": camera_id,
            "thresholds_json": json.dumps(
                thresholds,
                ensure_ascii=False,
                sort_keys=True
            ),
            "updated_by_user_id": identity["user_id"],
            "updated_by_username": identity["username"],
            "updated_at": self.clock()
        }

        with self.database.engine.begin() as connection:
            connection.execute(
                delete(table).where(table.c.camera_id == camera_id)
            )
            connection.execute(insert(table).values(**values))

        return self.get(camera_id)

    def delete(self, camera_id):
        table = self.database.camera_calibrations

        with self.database.engine.begin() as connection:
            result = connection.execute(
                delete(table).where(table.c.camera_id == camera_id)
            )

        return result.rowcount > 0
