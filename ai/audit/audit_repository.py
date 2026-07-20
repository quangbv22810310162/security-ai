import json
import time

from sqlalchemy import desc, insert, select

from storage.database import Database


class AuditRepository:

    def __init__(self):
        self.database = Database()

    def record(
        self,
        identity,
        action,
        target_type,
        target_id=None,
        camera_id=None,
        details=None
    ):
        statement = insert(self.database.audit_logs).values(
            actor_user_id=identity["user_id"],
            actor_username=identity["username"],
            action=action,
            target_type=target_type,
            target_id=(
                str(target_id)
                if target_id is not None
                else None
            ),
            camera_id=camera_id,
            details_json=json.dumps(
                details or {},
                ensure_ascii=False,
                separators=(",", ":")
            ),
            created_at=time.time()
        )

        with self.database.engine.begin() as connection:
            result = connection.execute(statement)

        return result.inserted_primary_key[0]

    def get_latest(self, limit=50):
        table = self.database.audit_logs
        statement = select(
            table.c.id,
            table.c.actor_user_id,
            table.c.actor_username,
            table.c.action,
            table.c.target_type,
            table.c.target_id,
            table.c.camera_id,
            table.c.details_json,
            table.c.created_at
        ).order_by(desc(table.c.id)).limit(limit)

        with self.database.engine.connect() as connection:
            rows = connection.execute(statement).fetchall()

        return [
            {
                "id": row[0],
                "actor_user_id": row[1],
                "actor_username": row[2],
                "action": row[3],
                "target_type": row[4],
                "target_id": row[5],
                "camera_id": row[6],
                "details": json.loads(row[7] or "{}"),
                "created_at": row[8]
            }
            for row in rows
        ]
