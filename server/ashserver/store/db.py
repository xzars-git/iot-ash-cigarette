"""SQLite store: the one owner of history (robots, telemetry, jobs, alerts). Everyone else calls these functions.

Where it sits
-------------
    mqtt_link ──(asyncio.to_thread)──▶ Store.add_telemetry / update_robot ──▶ data/ashserver.db
    mission runner ──(asyncio.to_thread)──▶ Store.start_job / set_job_photo / add_job_event / end_job / add_alert
    api/routes ──(asyncio.to_thread)──▶ Store.robots / telemetry / jobs / alerts ──▶ JSON for the web app

Why plain sqlite3 behind a lock: the volume is tiny (one telemetry row every few seconds at most), so one
connection shared by the event loop's worker threads is enough; WAL mode lets reads run while a write is
in progress. The calls block, so async code must run them with asyncio.to_thread, never on the loop.
"""
import json
import sqlite3
import threading
from pathlib import Path

from ..clips import KEEP_CLIPS

SCHEMA = Path(__file__).with_name("schema.sql")
ROBOT_FIELDS = ("online", "state", "ip", "fw")
# a column added to robots after the first release: an older database gets it in Store.__init__ (keep in step with schema.sql)
ROBOT_HEALTH_COLUMN = "health"
TELEMETRY_FIELDS = ("battery_v", "temp_c", "humidity", "gas_raw", "gas_adc", "gas_base", "gas_ppm")
# telemetry columns added after the first release (an older database gets them in Store.__init__; keep in step with schema.sql)
TELEMETRY_ADDED_COLUMNS = {"gas_adc": "INTEGER", "gas_base": "INTEGER", "gas_ppm": "REAL"}
# columns added to cleaning_jobs after the first release: CREATE TABLE IF NOT EXISTS skips a table that exists, so
# an older database (the laptop's) gets them here. Keep in step with schema.sql.
JOB_RESULT_COLUMNS = {"ash_found": "INTEGER", "ash_left": "INTEGER", "sweeps": "INTEGER NOT NULL DEFAULT 0",
                      "photo": "BLOB"}
# which robots an insight counts: the simulated one is "sim-1" (sim/robot.py), a real one has any other id. A fixed
# table, never user text, because it goes into the SQL.
SOURCES = {"all": "1 = 1", "real": "robot_id NOT LIKE 'sim-%'", "sim": "robot_id LIKE 'sim-%'"}
# every job column except the photo (kept out of lists: it is ~50 kB; it has its own route)
JOB_LIST = ("id, robot_id, trigger, started, ended, result, reason, ash_found, ash_left, sweeps, "
            "photo IS NOT NULL AS has_photo")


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
            have = {row["name"] for row in self.conn.execute("PRAGMA table_info(cleaning_jobs)")}
            for column, kind in JOB_RESULT_COLUMNS.items():
                if column not in have:
                    self.conn.execute(f"ALTER TABLE cleaning_jobs ADD COLUMN {column} {kind}")
            have = {row["name"] for row in self.conn.execute("PRAGMA table_info(telemetry)")}
            for column, kind in TELEMETRY_ADDED_COLUMNS.items():
                if column not in have:
                    self.conn.execute(f"ALTER TABLE telemetry ADD COLUMN {column} {kind}")
            if ROBOT_HEALTH_COLUMN not in {row["name"] for row in self.conn.execute("PRAGMA table_info(robots)")}:
                self.conn.execute(f"ALTER TABLE robots ADD COLUMN {ROBOT_HEALTH_COLUMN} TEXT")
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

    def robot_online(self, robot_id):
        """True or False as the last message said, or None when this robot has never been heard of."""
        rows = self._read("SELECT online FROM robots WHERE id = ?", (robot_id,))
        return bool(rows[0]["online"]) if rows else None

    def set_health(self, robot_id, now, status):
        """A sensor node's newest status (the Health fields), kept with the time it arrived; also marks the robot seen."""
        self.update_robot(robot_id, now)
        with self.lock, self.conn:
            self.conn.execute("UPDATE robots SET health = ? WHERE id = ?", (json.dumps({"ts": now, **status}), robot_id))

    def add_telemetry(self, robot_id, now, values):
        """One telemetry row (values: dict with the TELEMETRY_FIELDS); also marks the robot seen."""
        self.update_robot(robot_id, now)
        row = [values.get(f) for f in TELEMETRY_FIELDS]
        with self.lock, self.conn:
            self.conn.execute(f"INSERT INTO telemetry (robot_id, ts, {', '.join(TELEMETRY_FIELDS)}) "
                              f"VALUES (?, ?{', ?' * len(TELEMETRY_FIELDS)})", (robot_id, now, *row))

    def robots(self):
        """Every robot with its newest telemetry row (or None) → list of dicts."""
        with self.lock:
            robots = [dict(r) for r in self.conn.execute("SELECT * FROM robots ORDER BY id")]
            for robot in robots:
                latest = self.conn.execute("SELECT * FROM telemetry WHERE robot_id = ? ORDER BY ts DESC LIMIT 1",
                                           (robot["id"],)).fetchone()
                robot["online"] = bool(robot["online"])
                robot["health"] = json.loads(robot["health"]) if robot["health"] else None
                robot["telemetry"] = dict(latest) if latest else None
        return robots

    def online_robot_id(self):
        """The first robot that is online (one robot for now), or None. The robot a command goes to."""
        rows = self._read("SELECT id FROM robots WHERE online = 1 ORDER BY id LIMIT 1")
        return rows[0]["id"] if rows else None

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

    def end_job(self, job_id, now, result, reason, ash_found=None, ash_left=None, sweeps=0):
        """Close a job: result is done / aborted / stopped, with what it found, what it left, and its sweeps."""
        self._write("UPDATE cleaning_jobs SET ended = ?, result = ?, reason = ?, ash_found = ?, ash_left = ?, "
                    "sweeps = ? WHERE id = ?", (now, result, reason, ash_found, ash_left, sweeps, job_id))

    def set_job_photo(self, job_id, jpeg):
        """The job's "before" picture (JPEG bytes)."""
        self._write("UPDATE cleaning_jobs SET photo = ? WHERE id = ?", (jpeg, job_id))

    def job_photo(self, job_id):
        """The job's picture as JPEG bytes, or None (no such job, or no picture was taken)."""
        rows = self._read("SELECT photo FROM cleaning_jobs WHERE id = ?", (job_id,))
        return rows[0]["photo"] if rows else None

    def add_job_event(self, job_id, now, from_state, to_state, reason):
        """One mission phase change of a job (the job's timeline)."""
        self._write("INSERT INTO job_events (job_id, ts, from_state, to_state, reason) VALUES (?, ?, ?, ?, ?)",
                    (job_id, now, from_state, to_state, reason))

    def job_events(self, job_id):
        """One job's timeline, in the order it happened."""
        return self._read("SELECT * FROM job_events WHERE job_id = ? ORDER BY rowid", (job_id,))

    def jobs(self, limit=20):
        """The newest jobs first, with has_photo (bool) instead of the picture."""
        rows = self._read(f"SELECT {JOB_LIST} FROM cleaning_jobs ORDER BY id DESC LIMIT ?", (limit,))
        return [{**row, "has_photo": bool(row["has_photo"])} for row in rows]

    # ---- insights (the reads behind store/insights.py) ----
    def finished_jobs(self, source, since):
        """Jobs that ended, started at or after `since`, oldest first, for `source` (all / real / sim), without the photo."""
        return self._read("SELECT id, robot_id, trigger, started, ended, result, reason, ash_found, ash_left, sweeps "
                          f"FROM cleaning_jobs WHERE ended IS NOT NULL AND started >= ? AND {SOURCES[source]} ORDER BY id",
                          (since,))

    def battery_drops(self, jobs):
        """Volts lost during each job (first reading minus last reading inside the job), for the jobs with two readings
        at different times. Two indexed lookups a job: the telemetry table is too big to read through."""
        sql = ("SELECT ts, battery_v FROM telemetry WHERE robot_id = ? AND ts BETWEEN ? AND ? AND battery_v IS NOT NULL "
               "ORDER BY ts {} LIMIT 1")
        drops = []
        for job in jobs:
            params = (job["robot_id"], job["started"], job["ended"])
            first, last = self._read(sql.format("ASC"), params), self._read(sql.format("DESC"), params)
            if first and last and last[0]["ts"] > first[0]["ts"]:
                drops.append(first[0]["battery_v"] - last[0]["battery_v"])
        return drops

    def air_by_hour(self, source, since, tz):
        """24 entries {hour, gas, n}: the average gas reading (raw) of each hour of the day in the viewer's zone (tz =
        seconds east of UTC); gas is None for an hour with no readings. Averaged in SQL: there can be 40 000 rows a day."""
        rows = self._read("SELECT CAST(((ts + ?) % 86400) / 3600 AS INTEGER) AS hour, AVG(gas_raw) AS gas, COUNT(gas_raw) AS n "
                          f"FROM telemetry WHERE ts >= ? AND gas_raw IS NOT NULL AND {SOURCES[source]} GROUP BY hour",
                          (tz, since))
        found = {row["hour"]: row for row in rows}
        return [{"hour": hour, "gas": found[hour]["gas"] if hour in found else None, "n": found[hour]["n"] if hour in found else 0}
                for hour in range(24)]

    # ---- gas clips (ashserver/clips.py) ----
    def add_clip(self, robot_id, ts, fps, frames, trigger_frame, gas_raw, data, keep=KEEP_CLIPS):
        """Store one clip → its id, and delete the clips older than the newest `keep` (the data is a few MB each)."""
        clip_id = self._write("INSERT INTO clips (robot_id, ts, fps, frames, trigger_frame, gas_raw, data) "
                              "VALUES (?, ?, ?, ?, ?, ?, ?)", (robot_id, ts, fps, frames, trigger_frame, gas_raw, data))
        self._write("DELETE FROM clips WHERE id NOT IN (SELECT id FROM clips ORDER BY id DESC LIMIT ?)", (keep,))
        return clip_id

    def clips(self, limit=20):
        """The newest clips first, without their data: id, robot_id, ts, fps, frames, trigger_frame, gas_raw, size."""
        return self._read("SELECT id, robot_id, ts, fps, frames, trigger_frame, gas_raw, length(data) AS size "
                          "FROM clips ORDER BY id DESC LIMIT ?", (limit,))

    def clip_data(self, clip_id):
        """The clip's bytes (the wire format), or None when there is no such clip."""
        rows = self._read("SELECT data FROM clips WHERE id = ?", (clip_id,))
        return rows[0]["data"] if rows else None

    def add_alert(self, now, text):
        """Something a person should know about (an aborted job, a robot gone)."""
        self._write("INSERT INTO alerts (ts, text) VALUES (?, ?)", (now, text))

    def alerts(self, limit=20):
        """The newest alerts first."""
        return self._read("SELECT * FROM alerts ORDER BY id DESC LIMIT ?", (limit,))
