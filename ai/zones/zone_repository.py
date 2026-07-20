import json
import time

from sqlalchemy import delete, insert, select

from storage.database import Database


class ZoneRepository:

    def __init__(self):
        self.database = Database()

    def list_all(self):
        table = self.database.camera_zones
        statement = (
            select(table)
            .where(table.c.is_active.is_(True))
            .order_by(table.c.camera_id, table.c.id)
        )

        with self.database.engine.connect() as connection:
            rows = connection.execute(statement).mappings().all()

        return [self._serialize(row) for row in rows]

    def list_camera(self, camera_id):
        table = self.database.camera_zones
        statement = (
            select(table)
            .where(
                table.c.camera_id == camera_id,
                table.c.is_active.is_(True)
            )
            .order_by(table.c.id)
        )

        with self.database.engine.connect() as connection:
            rows = connection.execute(statement).mappings().all()

        return [self._serialize(row) for row in rows]

    def replace(self, camera_id, zones, identity):
        table = self.database.camera_zones
        now = time.time()

        with self.database.engine.begin() as connection:
            connection.execute(
                delete(table).where(table.c.camera_id == camera_id)
            )

            for zone in zones:
                connection.execute(
                    insert(table).values(
                        camera_id=camera_id,
                        name=zone["name"],
                        zone_type=zone.get("type", "restricted"),
                        points_json=json.dumps(
                            zone["points"],
                            ensure_ascii=False,
                            separators=(",", ":")
                        ),
                        is_active=True,
                        created_by_user_id=identity.get("user_id"),
                        created_by_username=identity.get("username"),
                        updated_at=now
                    )
                )

        return self.list_camera(camera_id)

    @staticmethod
    def _serialize(row):
        return {
            "id": row["id"],
            "camera_id": row["camera_id"],
            "name": row["name"],
            "type": row.get("zone_type") or "restricted",
            "points": json.loads(row["points_json"]),
            "is_active": bool(row["is_active"]),
            "created_by_username": row["created_by_username"],
            "updated_at": row["updated_at"]
        }
