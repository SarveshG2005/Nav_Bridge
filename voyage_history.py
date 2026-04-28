"""
voyage_history.py
-----------------
Persists completed voyage records to a local SQLite database and provides
analytics queries over historical data.

Usage:
    from voyage_history import VoyageHistory
    vh = VoyageHistory()                  # creates voyage_history.db if not present
    vh.save_voyage(record)
    df = vh.get_all_voyages()
    stats = vh.get_summary_stats()
"""

import sqlite3
import os
from datetime import datetime
from dataclasses import dataclass, asdict
from typing import Optional, List, Dict, Any

import pandas as pd

DB_PATH = os.path.join(os.path.dirname(__file__), "voyage_history.db")

_CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS voyages (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    recorded_at         TEXT    NOT NULL,
    start_port          TEXT    NOT NULL,
    dest_port           TEXT    NOT NULL,
    start_lat           REAL    NOT NULL,
    start_lon           REAL    NOT NULL,
    dest_lat            REAL    NOT NULL,
    dest_lon            REAL    NOT NULL,
    distance_nm         REAL,
    vessel_type         TEXT,
    cargo_tonnes        REAL,
    avg_speed_knots     REAL,
    voyage_hours        REAL,
    predicted_delay_hrs REAL,
    actual_delay_hrs    REAL,
    avg_weather_score   REAL,
    max_weather_score   REAL,
    fuel_consumed_t     REAL,
    co2_tonnes          REAL,
    fuel_cost_usd       REAL,
    recommendation      TEXT,
    port_stops          TEXT,
    notes               TEXT
)
"""


@dataclass
class VoyageRecord:
    start_port:          str
    dest_port:           str
    start_lat:           float
    start_lon:           float
    dest_lat:            float
    dest_lon:            float
    distance_nm:         float         = 0.0
    vessel_type:         str           = "Container Ship"
    cargo_tonnes:        float         = 0.0
    avg_speed_knots:     float         = 15.0
    voyage_hours:        float         = 0.0
    predicted_delay_hrs: float         = 0.0
    actual_delay_hrs:    float         = 0.0
    avg_weather_score:   float         = 0.0
    max_weather_score:   float         = 0.0
    fuel_consumed_t:     float         = 0.0
    co2_tonnes:          float         = 0.0
    fuel_cost_usd:       float         = 0.0
    recommendation:      str           = ""
    port_stops:          str           = ""   # comma-separated list
    notes:               str           = ""


class VoyageHistory:
    """
    SQLite-backed store for completed voyage records with analytics helpers.
    """

    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(_CREATE_TABLE_SQL)
            conn.commit()

    def save_voyage(self, record: VoyageRecord) -> int:
        """
        Persist a voyage record. Returns the new row id.
        """
        data = asdict(record)
        data["recorded_at"] = datetime.utcnow().isoformat()

        columns = ", ".join(data.keys())
        placeholders = ", ".join("?" * len(data))
        sql = f"INSERT INTO voyages ({columns}) VALUES ({placeholders})"

        with self._connect() as conn:
            cursor = conn.execute(sql, list(data.values()))
            conn.commit()
            return cursor.lastrowid

    def get_all_voyages(self) -> pd.DataFrame:
        """
        Return all voyage records as a DataFrame, newest first.
        """
        with self._connect() as conn:
            df = pd.read_sql_query(
                "SELECT * FROM voyages ORDER BY recorded_at DESC", conn
            )
        return df

    def get_recent_voyages(self, limit: int = 20) -> pd.DataFrame:
        with self._connect() as conn:
            df = pd.read_sql_query(
                f"SELECT * FROM voyages ORDER BY recorded_at DESC LIMIT {limit}", conn
            )
        return df

    def get_route_voyages(self, start_port: str, dest_port: str) -> pd.DataFrame:
        """Return all voyages between two specific ports."""
        with self._connect() as conn:
            df = pd.read_sql_query(
                "SELECT * FROM voyages WHERE start_port=? AND dest_port=? ORDER BY recorded_at DESC",
                conn, params=(start_port, dest_port)
            )
        return df

    def get_summary_stats(self) -> Dict[str, Any]:
        """
        Aggregate statistics across all voyages.

        Returns dict with:
            total_voyages, avg_delay_hrs, avg_weather_score,
            total_fuel_t, total_co2_t, total_cost_usd,
            on_time_pct, avg_speed_knots
        """
        with self._connect() as conn:
            row = conn.execute("""
                SELECT
                    COUNT(*)                        AS total_voyages,
                    AVG(actual_delay_hrs)           AS avg_delay_hrs,
                    AVG(avg_weather_score)          AS avg_weather_score,
                    SUM(fuel_consumed_t)            AS total_fuel_t,
                    SUM(co2_tonnes)                 AS total_co2_t,
                    SUM(fuel_cost_usd)              AS total_cost_usd,
                    AVG(avg_speed_knots)            AS avg_speed_knots,
                    100.0 * SUM(CASE WHEN actual_delay_hrs <= 1.0 THEN 1 ELSE 0 END)
                            / MAX(COUNT(*), 1)      AS on_time_pct
                FROM voyages
            """).fetchone()

        return dict(row) if row else {}

    def get_delay_by_route(self) -> pd.DataFrame:
        """Average delay grouped by route (start → dest)."""
        with self._connect() as conn:
            return pd.read_sql_query("""
                SELECT
                    start_port || ' → ' || dest_port AS route,
                    COUNT(*) AS voyages,
                    ROUND(AVG(actual_delay_hrs), 2) AS avg_delay_hrs,
                    ROUND(AVG(avg_weather_score), 1) AS avg_weather
                FROM voyages
                GROUP BY start_port, dest_port
                ORDER BY avg_delay_hrs DESC
            """, conn)

    def get_monthly_fuel(self) -> pd.DataFrame:
        """Monthly fuel consumption totals for trend charts."""
        with self._connect() as conn:
            return pd.read_sql_query("""
                SELECT
                    SUBSTR(recorded_at, 1, 7)   AS month,
                    ROUND(SUM(fuel_consumed_t), 1) AS fuel_t,
                    ROUND(SUM(co2_tonnes), 1)      AS co2_t,
                    ROUND(SUM(fuel_cost_usd), 0)   AS cost_usd,
                    COUNT(*)                        AS voyages
                FROM voyages
                GROUP BY month
                ORDER BY month
            """, conn)

    def delete_voyage(self, voyage_id: int) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM voyages WHERE id=?", (voyage_id,))
            conn.commit()

    def count(self) -> int:
        with self._connect() as conn:
            return conn.execute("SELECT COUNT(*) FROM voyages").fetchone()[0]
