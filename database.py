from datetime import datetime, timezone
import sqlite3
import os


# 数据库文件路径
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
DB_PATH = os.path.join(DATA_DIR, "iot_data.db")


def get_connection():
    """获取数据库连接"""
    os.makedirs(DATA_DIR, exist_ok=True)

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    return conn


def init_db():
    """初始化数据库"""

    conn = get_connection()

    try:
        with conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS sensor_data (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    temperature REAL NOT NULL,
                    humidity REAL NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)

            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_sensor_created_at
                ON sensor_data(created_at)
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS alert_settings (
                    id INTEGER PRIMARY KEY,
                    min_temperature REAL NOT NULL,
                    max_temperature REAL NOT NULL,
                    min_humidity REAL NOT NULL,
                    max_humidity REAL NOT NULL
                )
            """)

            conn.execute("""
                INSERT OR IGNORE INTO alert_settings
                (id, min_temperature, max_temperature,
                min_humidity, max_humidity)
                VALUES (1, 15, 28, 30, 70)
            """)
    finally:
        conn.close()

    print("Database initialized successfully.")


def save_sensor_data(temperature, humidity):
    """保存一条温湿度记录"""

    timestamp = datetime.now(timezone.utc).isoformat(
        timespec="seconds"
    )

    conn = get_connection()

    try:
        with conn:
            conn.execute("""
                INSERT INTO sensor_data
                (temperature, humidity, created_at)
                VALUES (?, ?, ?)
            """, (temperature, humidity, timestamp))
    finally:
        conn.close()


def get_history(limit=1000):
    """获取最近的历史数据"""

    conn = get_connection()

    try:
        rows = conn.execute("""
            SELECT id, temperature, humidity, created_at
            FROM sensor_data
            ORDER BY created_at DESC, id DESC
            LIMIT ?
        """, (limit,)).fetchall()

        return [dict(row) for row in reversed(rows)]
    finally:
        conn.close()


def get_statistics():
    """获取温湿度统计数据"""

    conn = get_connection()

    try:
        row = conn.execute("""
            SELECT
                MAX(temperature) AS max_temperature,
                MIN(temperature) AS min_temperature,
                AVG(temperature) AS avg_temperature,

                MAX(humidity) AS max_humidity,
                MIN(humidity) AS min_humidity,
                AVG(humidity) AS avg_humidity

            FROM sensor_data
        """).fetchone()

        return dict(row)
    finally:
        conn.close()


def get_history_by_range(hours=24):
    """查询最近指定小时数的历史数据"""

    conn = get_connection()

    try:
        rows = conn.execute("""
            SELECT temperature, humidity, created_at
            FROM sensor_data
            WHERE datetime(created_at) >= datetime('now', ?)
            ORDER BY datetime(created_at) ASC, id ASC
        """, (f"-{hours} hours",)).fetchall()

        return [dict(row) for row in rows]
    finally:
        conn.close()


def get_latest_record():
    """获取最新的一条温湿度记录"""

    conn = get_connection()

    try:
        row = conn.execute("""
            SELECT temperature, humidity, created_at
            FROM sensor_data
            ORDER BY created_at DESC, id DESC
            LIMIT 1
        """).fetchone()

        return dict(row) if row is not None else None
    finally:
        conn.close()


def get_alert_settings():

    conn = get_connection()

    try:
        row = conn.execute("""
            SELECT *
            FROM alert_settings
            WHERE id = 1
        """).fetchone()

        return dict(row)
    finally:
        conn.close()


def update_alert_settings(
    min_temperature,
    max_temperature,
    min_humidity,
    max_humidity
):

    conn = get_connection()

    try:
        with conn:
            conn.execute("""
                UPDATE alert_settings

                SET min_temperature = ?,
                    max_temperature = ?,
                    min_humidity = ?,
                    max_humidity = ?

                WHERE id = 1
            """, (
                min_temperature,
                max_temperature,
                min_humidity,
                max_humidity
            ))
    finally:
        conn.close()
