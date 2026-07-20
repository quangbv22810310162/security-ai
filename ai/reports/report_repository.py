import json

from sqlalchemy import desc, func, insert, select

from storage.database import Database


class ReportRepository:

    def __init__(self):
        self.database = Database()

    def save(self, report_data):
        table = self.database.incident_reports
        statement = insert(table).values(
            camera_id=report_data.get("camera_id") or "camera-01",
            created_at=report_data["generated_at"],
            overall_risk=report_data["overall_risk"],
            summary=report_data["summary"],
            recommendation=report_data["recommendation"],
            report_json=json.dumps(
                report_data,
                ensure_ascii=False
            )
        )

        with self.database.engine.begin() as connection:
            result = connection.execute(statement)
            return result.inserted_primary_key[0]

    def get_latest(self, limit=20, camera_id=None):
        table = self.database.incident_reports
        statement = select(
            table.c.id,
            table.c.created_at,
            table.c.overall_risk,
            table.c.summary,
            table.c.recommendation
        )

        if camera_id:
            statement = statement.where(
                table.c.camera_id == camera_id
            )

        statement = statement.order_by(desc(table.c.id)).limit(limit)
        return self._fetch_all(statement)

    def get_by_id(self, report_id):
        table = self.database.incident_reports
        statement = select(
            table.c.id,
            table.c.created_at,
            table.c.overall_risk,
            table.c.summary,
            table.c.recommendation,
            table.c.report_json
        ).where(table.c.id == report_id)

        with self.database.engine.connect() as connection:
            return connection.execute(statement).fetchone()

    def get_camera_id(self, report_id):
        table = self.database.incident_reports
        statement = select(table.c.camera_id).where(
            table.c.id == report_id
        )

        with self.database.engine.connect() as connection:
            return connection.execute(statement).scalar_one_or_none()

    def count_by_risk(self, camera_id=None):
        table = self.database.incident_reports
        statement = select(
            table.c.overall_risk,
            func.count()
        ).group_by(table.c.overall_risk)

        if camera_id:
            statement = statement.where(
                table.c.camera_id == camera_id
            )

        return self._fetch_all(statement)

    def get_all_latest(self, limit=50, camera_id=None):
        return self.get_latest(limit, camera_id)

    def search_by_risk(self, risk, limit=10, camera_id=None):
        table = self.database.incident_reports
        statement = select(
            table.c.id,
            table.c.created_at,
            table.c.overall_risk,
            table.c.summary,
            table.c.recommendation
        ).where(table.c.overall_risk == risk)

        if camera_id:
            statement = statement.where(
                table.c.camera_id == camera_id
            )

        statement = statement.order_by(desc(table.c.id)).limit(limit)
        return self._fetch_all(statement)

    def _fetch_all(self, statement):
        with self.database.engine.connect() as connection:
            return connection.execute(statement).fetchall()
