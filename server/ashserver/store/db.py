"""SQLite store: the one owner of history (robots, telemetry, jobs, alerts). Everyone else calls these functions.

Where it sits
-------------
    mqtt_link ──(asyncio.to_thread)──▶ Store.add_telemetry / update_robot ──▶ data/ashserver.db
    mission runner ──(asyncio.to_thread)──▶ Store.start_job / add_job_event / end_job / add_alert
    api/routes ──(asyncio.to_thread)──▶ Store.robots / telemetry / jobs / alerts ──▶ JSON for the web app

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
            # blueprint section 9: a crash mid-job leaves it open; the robot already stopped (no heartbeat)
            self.conn.execute("UPDATE cleaning_jobs SET ended = started, result = 'aborted', "
                              "reason = 'server restarted mid-job' WHERE ended IS NULL")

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

    # ---- mission (build step 4) ----
    def _write(self, sql, params):
        with self.lock, self.conn:
            return self.conn.execute(sql, params).lastrowid

    def _read(self, sql, params=()):
        with self.lock:
            return [dict(r) for r in self.conn.execute(sql, params)]

    def start_job(self, robot_id, now, trigger="manual"):
        """A new running job → its id."""
        return self._write("INSERT INTO cleaning_jobs (robot_id, trigger, started) VALUES (?, ?, ?)",
                           (robot_id, trigger, now))

    def end_job(self, job_id, now, result, reason):
        """Close a job: result is done / aborted / stopped."""
        self._write("UPDATE cleaning_jobs SET ended = ?, result = ?, reason = ? WHERE id = ?",
                    (now, result, reason, job_id))

    def add_job_event(self, job_id, now, from_state, to_state, reason):
        """One mission phase change of a job (the job's timeline)."""
        self._write("INSERT INTO job_events (job_id, ts, from_state, to_state, reason) VALUES (?, ?, ?, ?, ?)",
                    (job_id, now, from_state, to_state, reason))

    def job_events(self, job_id):
        """One job's timeline, in the order it happened."""
        return self._read("SELECT * FROM job_events WHERE job_id = ? ORDER BY rowid", (job_id,))

    def jobs(self, limit=20):
        """The newest jobs first."""
        return self._read("SELECT * FROM cleaning_jobs ORDER BY id DESC LIMIT ?", (limit,))

    def add_alert(self, now, text):
        """Something a person should know about (an aborted job, a robot gone)."""
        self._write("INSERT INTO alerts (ts, text) VALUES (?, ?)", (now, text))

    def alerts(self, limit=20):
        """The newest alerts first."""
        return self._read("SELECT * FROM alerts ORDER BY id DESC LIMIT ?", (limit,))
