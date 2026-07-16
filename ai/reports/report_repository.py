import json

from storage.database import Database


class ReportRepository:

    def __init__(self):
        self.database = Database()

    def save(self, report_data):
        cursor = self.database.connection.cursor()

        cursor.execute(
            """
            INSERT INTO incident_reports (
                created_at,
                overall_risk,
                summary,
                recommendation,
                report_json
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                report_data["generated_at"],
                report_data["overall_risk"],
                report_data["summary"],
                report_data["recommendation"],
                json.dumps(report_data, ensure_ascii=False)
            )
        )

        self.database.connection.commit()
        return cursor.lastrowid

    def get_latest(self, limit=20):
        cursor = self.database.connection.cursor()

        cursor.execute(
            """
            SELECT
                id,
                created_at,
                overall_risk,
                summary,
                recommendation
            FROM incident_reports
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,)
        )

        return cursor.fetchall()

    def get_by_id(self, report_id):
        cursor = self.database.connection.cursor()

        cursor.execute(
            """
            SELECT
                id,
                created_at,
                overall_risk,
                summary,
                recommendation,
                report_json
            FROM incident_reports
            WHERE id = ?
            """,
            (report_id,)
        )

        return cursor.fetchone()

    def count_by_risk(self):
        cursor = self.database.connection.cursor()

        cursor.execute(
            """
            SELECT
                overall_risk,
                COUNT(*)
            FROM incident_reports
            GROUP BY overall_risk
            """
        )

        return cursor.fetchall()
    
    def get_all_latest(self, limit=50):
     cursor = self.database.connection.cursor()

     cursor.execute(
        """
        SELECT
            id,
            created_at,
            overall_risk,
            summary,
            recommendation
        FROM incident_reports
        ORDER BY id DESC
        LIMIT ?
        """,
        (limit,)
    )

     return cursor.fetchall()