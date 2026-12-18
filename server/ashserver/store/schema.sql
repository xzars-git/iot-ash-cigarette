-- Build step 1 tables. The rest of the schema (detections, jobs, map, alerts) arrives with the step that
-- writes it: docs/backend-blueprint.md, section 7. CREATE ... IF NOT EXISTS: safe to run at every start.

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
