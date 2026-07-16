import sqlite3
from pathlib import Path


class Database:

    def __init__(self):
        base_dir = Path(__file__).resolve().parents[2]
        db_path = base_dir / "security_ai.db"

        self.connection = sqlite3.connect(
            db_path,
            check_same_thread=False
        )

        self.create_tables()

    def create_tables(self):
        cursor = self.connection.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tracker_id INTEGER,
                object_type TEXT,
                risk_level TEXT,
                score REAL,
                reason TEXT,
                timestamp REAL
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS incident_reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at REAL,
                overall_risk TEXT,
                summary TEXT,
                recommendation TEXT,
                report_json TEXT
            )
        """)

        self.connection.commit()

    def close(self):
        self.connection.close()