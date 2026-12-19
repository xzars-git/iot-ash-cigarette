-- Tables arrive with the build step that writes them (detections and desk_cells still to come):
-- docs/backend-blueprint.md, section 7. CREATE ... IF NOT EXISTS: safe to run at every start.

CREATE TABLE IF NOT EXISTS robots (
    id        TEXT PRIMARY KEY,           -- from the topic path ashbot/{id}/...
    online    INTEGER NOT NULL DEFAULT 0, -- 0/1, from ashbot/{id}/online (and the robot's last will)
    state     TEXT,                       -- last ashbot/{id}/state
    ip        TEXT,
    fw        TEXT,
    last_seen REAL                        -- server clock, unix seconds
);

CREATE TABLE IF NOT EXISTS telemetry (
    robot_id  TEXT NOT NULL REFERENCES robots(id),
    ts        REAL NOT NULL,              -- server receive time: the robot has no synced clock
    battery_v REAL,
    temp_c    REAL,
    humidity  REAL,
    gas_raw   INTEGER
);
CREATE INDEX IF NOT EXISTS telemetry_robot_ts ON telemetry (robot_id, ts);

-- Build step 4: the mission writes these.
CREATE TABLE IF NOT EXISTS cleaning_jobs (
    id       INTEGER PRIMARY KEY,
    robot_id TEXT NOT NULL,
    trigger  TEXT NOT NULL,               -- manual (Clean now); auto and phone come later
    started  REAL NOT NULL,
    ended    REAL,                        -- NULL while running
    result   TEXT,                        -- done / aborted / stopped
    reason   TEXT
);

CREATE TABLE IF NOT EXISTS job_events (
    job_id     INTEGER NOT NULL REFERENCES cleaning_jobs(id),
    ts         REAL NOT NULL,
    from_state TEXT NOT NULL,
    to_state   TEXT NOT NULL,
    reason     TEXT
);
CREATE INDEX IF NOT EXISTS job_events_job ON job_events (job_id, ts);

CREATE TABLE IF NOT EXISTS alerts (
    id   INTEGER PRIMARY KEY,
    ts   REAL NOT NULL,
    text TEXT NOT NULL
);
