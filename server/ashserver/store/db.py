"""SQLite store: the one owner of history (robots, telemetry). Everyone else calls these functions.

Where it sits
-------------
    mqtt_link ──(asyncio.to_thread)──▶ Store.add_telemetry / update_robot ──▶ data/ashserver.db
    api/routes ──(asyncio.to_thread)──▶ Store.robots / telemetry          ──▶ JSON for the dashboard

Why plain sqlite3 behind a lock: the volume is tiny (one telemetry row every few seconds at most), so one
connection shared by the event loop's worker threads is enough; WAL mode lets reads run while a write is
in progress. The calls block, so async code must run them with asyncio.to_thread, never on the loop.
"""
import sqlite3
import threading
from pathlib import Path

SCHEMA = Path(__file__).with_name("schema.sql")
ROBOT_FIELDS = ("online", "state", "ip", "fw")
TELEMETRY_FIELDS = ("battery_v", "temp_c", "humidity", "gas_raw")


class Store:
    """Open (and create if needed) the database at path; ":memory:" for tests."""

    def __init__(self, path):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.lock = threading.Lock()
        with self.lock, self.conn:
            self.conn.execute("PRAGMA journal_mode=WAL")
            self.conn.executescript(SCHEMA.read_text(encoding="utf-8"))

    def close(self):
        with self.lock:
            self.conn.close()

    def update_robot(self, robot_id, now, **fields):
        """Create the robot row if new, set last_seen and any of online / state / ip / fw that are given."""
        fields = {k: v for k, v in fields.items() if k in ROBOT_FIELDS}
        columns = ["id", "last_seen", *fields]
        updates = ", ".join(f"{c} = excluded.{c}" for c in columns[1:])
        sql = (f"INSERT INTO robots ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))}) "
               f"ON CONFLICT(id) DO UPDATE SET {updates}")
        with self.lock, self.conn:
            self.conn.execute(sql, (robot_id, now, *fields.values()))

    def add_telemetry(self, robot_id, now, values):
        """One telemetry row (values: dict with battery_v, temp_c, humidity, gas_raw); also marks the robot seen."""
        self.update_robot(robot_id, now)
        row = [values.get(f) for f in TELEMETRY_FIELDS]
        with self.lock, self.conn:
            self.conn.execute(f"INSERT INTO telemetry (robot_id, ts, {', '.join(TELEMETRY_FIELDS)}) "
                              "VALUES (?, ?, ?, ?, ?, ?)", (robot_id, now, *row))

    def robots(self):
        """Every robot with its newest telemetry row (or None) → list of dicts."""
        with self.lock:
            robots = [dict(r) for r in self.conn.execute("SELECT * FROM robots ORDER BY id")]
            for robot in robots:
                latest = self.conn.execute("SELECT * FROM telemetry WHERE robot_id = ? ORDER BY ts DESC LIMIT 1",
                                           (robot["id"],)).fetchone()
                robot["online"] = bool(robot["online"])
                robot["telemetry"] = dict(latest) if latest else None
        return robots

    def telemetry(self, robot_id, since=0.0, limit=1000):
        """Telemetry rows of one robot newer than since (unix seconds), oldest first, at most limit."""
        with self.lock:
            rows = self.conn.execute("SELECT * FROM telemetry WHERE robot_id = ? AND ts > ? ORDER BY ts LIMIT ?",
                                     (robot_id, since, limit))
            return [dict(r) for r in rows]
