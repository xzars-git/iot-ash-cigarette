-- Tables arrive with the build step that writes them (detections and desk_cells still to come):
-- docs/backend-blueprint.md, section 7. CREATE ... IF NOT EXISTS: safe to run at every start.

CREATE TABLE IF NOT EXISTS robots (
    id        TEXT PRIMARY KEY,           -- from the topic path ashbot/{id}/...
    online    INTEGER NOT NULL DEFAULT 0, -- 0/1, from ashbot/{id}/online (and the robot's last will)
    state     TEXT,                       -- last ashbot/{id}/state
    ip        TEXT,
    fw        TEXT,
    last_seen REAL,                       -- server clock, unix seconds
    health    TEXT                        -- a sensor node's newest status, JSON with its ts (ashserver/contracts.py Health)
);

CREATE TABLE IF NOT EXISTS telemetry (
    robot_id  TEXT NOT NULL REFERENCES robots(id),
    ts        REAL NOT NULL,              -- server receive time: the robot has no synced clock
    battery_v REAL,
    temp_c    REAL,
    humidity  REAL,
    gas_raw   INTEGER,
    gas_adc   INTEGER,                    -- the newest single ADC reading (gas_raw is smoothed)
    gas_base  INTEGER,                    -- the clean-air counts
    gas_ppm   REAL                        -- an estimate, see contracts.Telemetry
);
CREATE INDEX IF NOT EXISTS telemetry_robot_ts ON telemetry (robot_id, ts);

-- Build step 4: the mission writes these.
CREATE TABLE IF NOT EXISTS cleaning_jobs (
    id       INTEGER PRIMARY KEY,
    robot_id TEXT NOT NULL,
    trigger  TEXT NOT NULL,               -- manual (Clean now), phone (after a photo check), auto (the patrol)
    started  REAL NOT NULL,
    ended    REAL,                        -- NULL while running
    result   TEXT,                        -- done / aborted / stopped
    reason   TEXT,
    -- the job's result (added later: db.py JOB_RESULT_COLUMNS adds them to an older database)
    ash_found INTEGER,                    -- ash patches at the first good measurement; NULL if none was good
    ash_left  INTEGER,                    -- ... at the last good measurement (0 = desk clean)
    sweeps    INTEGER NOT NULL DEFAULT 0, -- sweep commands sent
    photo     BLOB                        -- the webcam picture at the first good measurement, ash outlined (JPEG)
                                          -- ponytail: kept forever (~50 kB a job); prune old ones if the file grows
);

CREATE TABLE IF NOT EXISTS job_events (
    job_id     INTEGER NOT NULL REFERENCES cleaning_jobs(id),
    ts         REAL NOT NULL,
    from_state TEXT NOT NULL,
    to_state   TEXT NOT NULL,
    reason     TEXT
);
CREATE INDEX IF NOT EXISTS job_events_job ON job_events (job_id, ts);

-- A few seconds of video a sensor node recorded around a gas alarm (ashserver/clips.py has the wire format).
CREATE TABLE IF NOT EXISTS clips (
    id            INTEGER PRIMARY KEY,
    robot_id      TEXT NOT NULL,             -- the node that recorded it
    ts            REAL NOT NULL,             -- when the server received it
    fps           REAL NOT NULL,
    frames        INTEGER NOT NULL,
    trigger_frame INTEGER NOT NULL,          -- the frame where the alarm went off; earlier frames are the lead-up
    gas_raw       INTEGER,                   -- the sensor reading at the alarm
    data          BLOB NOT NULL              -- the frames, as received (about 1 to 3 MB)
);

CREATE TABLE IF NOT EXISTS alerts (
    id   INTEGER PRIMARY KEY,
    ts   REAL NOT NULL,
    text TEXT NOT NULL
);
