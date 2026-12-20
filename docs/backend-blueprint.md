# Backend blueprint

Status: designed 2026-12-18; build steps 1-4 built by 2026-12-19 (see section 11), plus a simulation mode.
What exists today, field by field: [backend-api.md](backend-api.md). It refines the "Server: modular monolith" part of
[architecture.md](architecture.md) and follows the flow in [ash-sweeper-plan.md](ash-sweeper-plan.md).

The backend is the PC "brain". It sees the desk with the webcam, finds ash (YOLO run 5), locates the robot
(ArUco on its roof), decides where it drives, and keeps the history the dashboard shows.

## 1. The rule that shapes everything: one owner per piece of state

| State | Owner | Everyone else |
|---|---|---|
| Physical safety (edges, lifted, link lost) | **Robot firmware** | can ask the robot to stop, never has to keep it safe |
| Robot motion state (TURNING, DRIVING...) | **Robot firmware**, published as `state` | reads it |
| The mission (which ash, which step, why it stopped) | **Orchestrator** (`mission/`) | sends it events, never commands the robot itself |
| The webcam | **Vision thread** (`vision/`) | asks for a measurement, never opens the camera |
| History (telemetry, jobs, detections) | **Store** (`store/`) | writes through its functions, reads via the API |

Two results of this rule:
- **Only the orchestrator publishes robot commands.** The dashboard's "Clean now" and the phone's photo go
  through the REST API into the orchestrator, so the safety rules (3 dirty in a row, cool-down, still scene)
  apply to every way a job can start. This changes the plan's "dashboard = MQTT client" idea:
  the dashboard talks to the server, not to the broker. Flutter or React does not matter to the backend.
- **The robot never waits for the PC to stay safe**, and the PC never assumes a command was carried out
  until the robot acknowledges it.

## 2. Two shapes, one chosen

| | A. One process, vision in a worker thread (**chosen**) | B. Two processes: vision worker + API server, joined by MQTT |
|---|---|---|
| Parts to run | Mosquitto + 1 Python process | Mosquitto + 2 Python processes |
| Mission state | one owner, in memory | split: vision decides "dirty", server decides "go" |
| Contracts | MQTT to the robot only | MQTT to the robot **and** an internal vision topic |
| Crash of the model | takes the server down (restart: seconds) | server stays up, mission still blocked without vision |
| Where it hurts | a slow model call could stall the event loop if it ran on it | two startups, two logs, a race between them |

A wins: B adds a second contract and a second process but no robot can clean without vision anyway, so the
extra uptime buys nothing. The stall risk in A is handled by the threading model (section 5).
Upgrade path: if the model ever measurably slows the API, move `vision/` into a process behind the same
`measure()` call. Callers do not change. This also drops the plan's `ashbot/vision/ash` topic: vision results
stay inside the server.

## 3. Modules

```
server/
├── ashserver/
│   ├── main.py            FastAPI app + lifespan: start MQTT, vision thread, mission runner; stop them
│   ├── config.py          settings from .env (broker, camera, weights path, safety numbers)
│   ├── contracts.py       topic names + payload models (pydantic), mirrors contracts/asyncapi.yaml
│   ├── mqtt_link.py       connect, subscribe, decode messages → mission events; publish commands
│   ├── vision/
│   │   ├── camera.py      grabber thread: keeps only the newest frame
│   │   ├── detect.py      YOLO run 5 → ash patches (pixels, confidence)
│   │   ├── localize.py    lens calibration + ArUco solvePnP → robot pose, pixel → robot frame (cm)
│   │   └── service.py     measure() → Observation (robot pose, ash targets, scene still?, marker seen?)
│   ├── events.py          Hub: every part reports what it did; each /ws browser gets a copy
│   ├── mission/
│   │   ├── machine.py     PURE transition function: (state, event) → (state, effects). No I/O.
│   │   ├── rules.py       safety numbers and the steering decision (next_command)
│   │   └── runner.py      async loop: event queue → machine → carry out effects (publish, measure, store)
│   ├── sim/               simulation (ASH_SIM=1): World, SimRobot (own MQTT client), SimVision
│   ├── store/
│   │   ├── schema.sql     tables (section 7)
│   │   └── db.py          small functions: add_telemetry, start_job, add_event, map_cells...
│   └── api/
│       ├── routes.py      REST (section 8)
│       └── ws.py          /ws: streams the Hub's events
├── tools/fake_robot.py    plays the robot over MQTT (telemetry + heartbeat failsafe)
├── tools/watch.py         prints the /ws events as sentences (the story log in a terminal)
└── tests/
```

Why the orchestrator is a pure function: every safety rule becomes a plain test (feed events, check the
commands that come out) with no broker, camera or robot. The runner is the only place with I/O, and it stays
thin. This is the "functional core, imperative shell" split.

Reused from `ml/tools/`: the detect code paths of `live_demo/model.py` (predict, outlines) and the
"scene settled" check from `capture.py`. Move shared pieces into an importable package when the server needs
them; do not copy them.

## 4. Data flow of one cleaning job

```
webcam ─▶ camera thread ─▶ newest frame
                              │  every 10 s while IDLE
                              ▼
                   measure() → dirty?  ── 3 in a row ──▶ WAITING_COOL (5 min, ash must be cold)
                                                              │ still dirty, scene still, no hand
                                                              ▼
 dashboard "Clean now" ─REST─▶ mission ◀─ events ─ mqtt_link ◀─ robot: state, ack, edge, telemetry
 phone photo          ─REST─▶    │
                                 ├─ LOCATING: measure() → robot pose + targets → nearest target
                                 ├─ DRIVING:  publish goto step (≤15 cm) → wait ack → measure() → correct → repeat
                                 │            until the ash is 12 cm ahead (just past the dustpan lip)
                                 ├─ CONFIRMING: fetch robot camera JPEG → model → ash here?
                                 │            no → mark "false alarm", save image for training
                                 ├─ SWEEPING: publish sweep → wait ack → re-measure the patch (a goto of at most rules.NUDGE_CM goes straight to SWEEPING on its ack: no new measurement)
                                 └─ next target, or DONE → IDLE
 every transition ─▶ store (job_events) ─▶ WebSocket ─▶ dashboard
```

PAUSED (wait, then resume) when: the marker is lost, the scene is moving (a hand), or the robot is busy.
ABORTED (stop command, alert) when: the robot goes offline, reports an edge or a lift, a step times out,
or the same target fails twice.

## 5. Threading and async model

| Runs on | What | Why there |
|---|---|---|
| asyncio event loop | FastAPI, MQTT client (`aiomqtt`), mission runner, WebSocket pushes | all I/O-bound and short |
| camera thread | `cv2.VideoCapture` read loop, keeps the newest frame only | a blocking read must never stop the loop |
| one-worker executor | `measure()`: YOLO + ArUco on the newest frame | the model runs one call at a time; the loop just `await`s it |
| `asyncio.to_thread` | SQLite writes and heavy reads | `sqlite3` blocks; the volume is tiny, so no extra library |

Rules: nothing on the loop takes more than a few milliseconds; the mission runner is one task and the only
writer of mission state, so no locks are needed around it. SQLite runs in WAL mode so API reads do not wait
on writes.

Camera note: on the laptop the Qt camera picker fixed a black, 5 fps picture (wrong index, raw mode).
The server opens the camera by name with MJPEG requested; `camera.py` must log the mode it got and refuse
to start below 15 fps, so the same bug cannot hide.

## 6. MQTT contract

One prefix, robot id in the path. This replaces both drafts (`ash/...` in architecture.md and
`ashbot/...` in the plan). `{id}` comes from the robot's MAC, so a second robot would need no change.
The truth is `contracts/asyncapi.yaml`; `contracts.py` mirrors it, and a test fails if they disagree.

| Topic | From → to | QoS | Retained | Payload |
|---|---|---|---|---|
| `ashbot/{id}/cmd/goto` | server → robot | 1 | no | `{"cmd_id": 41, "turn_deg": -27, "dist_cm": 12}` |
| `ashbot/{id}/cmd/sweep` | server → robot | 1 | no | `{"cmd_id": 42}` |
| `ashbot/{id}/cmd/stop` | server → robot | 1 | no | `{"cmd_id": 43, "reason": "marker lost"}` |
| `ashbot/{id}/ack` | robot → server | 1 | no | `{"cmd_id": 41, "result": "done" \| "edge" \| "blocked" \| "timeout"}` |
| `ashbot/{id}/state` | robot → server | 1 | yes | `{"state": "DRIVING", "ts": 1797560131}` |
| `ashbot/{id}/event` | robot → server | 1 | no | `{"type": "edge" \| "lifted" \| "tipped", "sensor": "front_left"}` |
| `ashbot/{id}/telemetry` | robot → server | 0 | no | `{"battery_v": 3.82, "temp_c": 29.1, "humidity": 61, "gas_raw": 412}` |
| `ashbot/{id}/online` | robot (last will) | 1 | yes | `{"online": true, "ip": "192.168.1.40", "fw": "0.1.0"}` / `{"online": false}` |
| `ashbot/server/heartbeat` | server → robots | 0 | no | `{"ts": ...}` every 1 s |
| `ashbot/server/online` | server (last will) | 1 | yes | `{"online": true}` / `{"online": false}` |

Rules:
- Every command has a `cmd_id`; the robot ignores an id it has already done (QoS 1 can deliver twice).
  `cmd_id` is the server's clock in milliseconds, so it stays unique after a server restart.
- The robot stops if no server heartbeat arrives for 3 s, and caps one goto at 15 cm in firmware too.
  The server's limit is a convenience; the firmware's limit is the safety.
- The robot's camera picture is not on MQTT (too big): the server fetches `http://{ip}/capture` (Phase 3).
- Mosquitto: one user per client, an ACL so the robot can only publish under its own `ashbot/{id}/`,
  listener on the LAN only. No bare `#` subscriptions.

## 7. Database (SQLite, one file)

| Table | Key columns | Written when |
|---|---|---|
| `robots` | id, name, fw, last_seen, ip | `online` message |
| `telemetry` | robot_id, ts, battery_v, temp_c, humidity, gas_raw | every telemetry message |
| `detections` | id, ts, source (webcam / phone / robot_cam), patches, max_conf, image_path | every measure that saw ash |
| `ash_patches` | id, detection_id, x_cm, y_cm, area_cm2, conf | with each detection (desk frame) |
| `cleaning_jobs` | id, robot_id, trigger (auto / manual / phone), started, ended, result, targets, cleaned | job start / end |
| `job_events` | job_id, ts, from_state, to_state, reason | every mission transition |
| `desk_cells` | col, row, status (dirty / clean / no_go), updated | after each measure (5 × 5 cm grid) |
| `alerts` | id, ts, level, text, seen | aborts, offline robot, low battery |

Insights (time-of-day pattern, desk heatmap, response time, success rate, energy per clean, air quality,
false-alarm rate) are SQL queries or views over these tables, not a separate service.
Retention: telemetry older than 90 days is averaged per hour; nothing else grows fast.

## 8. REST and WebSocket API

| Method | Path | Does |
|---|---|---|
| GET | `/api/status` | robot online/state, mission state, battery, last detection |
| POST | `/api/jobs` | "Clean now" → event to the mission (safety rules still apply) |
| POST | `/api/stop` | stop at once: always allowed, sends `cmd/stop` |
| GET | `/api/jobs`, `/api/jobs/{id}` | history, with its events |
| GET | `/api/telemetry?since=` | sensor series for charts |
| GET | `/api/map` | desk grid cells |
| GET | `/api/alerts`, POST `/api/alerts/{id}/seen` | alerts |
| POST | `/api/triggers/photo` | phone photo upload → model → "ash seen" event |
| GET | `/api/frame.jpg` | newest annotated webcam frame (for the dashboard) |
| WS | `/ws` | pushes `{"type": "state" \| "telemetry" \| "map" \| "alert" \| "job", ...}` |

LAN only, one API token in `.env` for the dashboard and the phone.
Built (2026-12-19): status, telemetry, jobs (list), alerts (list), Clean now, Stop, `/ws`, plus the simulation's
`/api/map` and `/api/sim/reset`. Still to build: `/api/jobs/{id}`, alerts seen, the photo trigger, `/api/frame.jpg`.

### Simulation (ASH_SIM=1)
Until the robot exists, `sim/` plays it without touching the mission: `SimRobot` is a separate MQTT client on the
exact contract (acks, state, telemetry, heartbeat failsafe), and `SimVision` wraps the real measurement with two
sim-only rules: the paper marker is the robot's start pose (the paper never moves, so real targets are desk points),
and swept ash counts as cleaned virtually. Swapping in the real robot means turning the flag off; nothing else changes.

## 9. Failure modes

| Failure | Who notices | What happens |
|---|---|---|
| PC or server crashes mid-drive | robot: no heartbeat 3 s | robot stops; on restart the server marks the open job `aborted` (built: `Store` start) |
| Broker down | both sides | robot stops (heartbeat); server retries with backoff, API shows "broker offline" |
| Robot offline (battery, Wi-Fi) | broker publishes its last will | job aborted, alert |
| Marker not seen | `measure()` | PAUSED, robot stays still; after 30 s → ABORTED + alert |
| Hand or moving object in view | scene-still check | PAUSED, re-measured every 1 s (each measure checks 0.5 s of stillness) |
| Goto not acked in 10 s | mission | `cmd/stop`, ABORTED |
| Edge / lift event | robot stops itself, then tells the server | ABORTED, alert, cell marked no-go |
| Same target fails twice | mission | built as: 2 failed steps in a row → ABORTED (skipping needs target identity) |
| Model crash / camera unplugged | vision thread | mission refuses to start jobs; `/api/status` says why |
| Duplicate MQTT delivery | robot / server | `cmd_id` dedupe; acks for unknown ids are ignored |
| SQLite locked | store | WAL + one writer at a time; a failed write is logged, the mission does not stop for it |
| Stop sent while the broker blips | runner | the stop is kept and resent every 1 s until the broker takes it (built) |
| Camera read or model call hangs | runner | a measurement over 10 s counts as unusable: PAUSED, then ABORTED after 30 s (built) |

Known limits, accepted for now (review 2026-12-19):
- The ack timeout and `cmd_id` use the wall clock: a clock jump on the PC (NTP) could delay a timeout or repeat an
  id. Fix when it matters: `time.monotonic()` for timeouts and a counter for ids.
- uvicorn logs the `/ws` path with `?token=`: fine on a LAN, move the token to the first message if the API leaves it.
- On shutdown a running measurement thread may outlive the store and log one error. No stop is sent on shutdown:
  the robot's 3 s heartbeat failsafe stops it, and the next start marks the job aborted.

## 10. Testing

| Level | What | Needs |
|---|---|---|
| Unit | `mission/machine.py` and `rules.py`: every row of section 9 as a test | nothing |
| Unit | `localize.py`: known marker pose on a rendered image → position within 1 cm | OpenCV only |
| Component | `vision/service.py` on saved webcam photos (with and without the marker) | dataset photos |
| Contract | `contracts.py` vs `contracts/asyncapi.yaml` | the YAML |
| Integration | server + Mosquitto + `fake_robot.py`: a full job, plus robot drop, edge, lost ack | local broker |
| Hardware | the plan's phase checks (Phase 5: < 3 cm, Phase 6: 10/10 edge stops) | the robot |

## 11. Build order (follows the plan's phases)

1. **Skeleton + telemetry (Phase 2).** `contracts`, `mqtt_link`, `store`, `/api/status`, `/api/telemetry`,
   `fake_robot.py`. Done when fake telemetry lands in SQLite and shows on the API. **Done 2026-12-18**
   ([server/README.md](../server/README.md)).
2. **Localization (Phase 5).** Calibration tool, then `localize.py` as a CLI. Done when the marker on a box is
   found within 3 cm. **Code done 2026-12-18** (`tools/calibrate.py`, `vision/localize.py`, tested on synthetic
   frames); still needs the real calibration photos and the hand-moved marker check.
3. **Vision service.** `camera.py` + `detect.py` + `service.py`. Done when `measure()` returns targets in cm
   from a live frame. **Code done 2026-12-19**: tested on synthetic frames (target within 1 cm) and real photos
   (run 5 finds ash; the marker gives the robot); the live-webcam run waits for the C615 to be plugged in.
   Shared pixel maths moved to `shared/ashvision` (installed with `pip install -e shared`).
4. **Mission core.** `machine.py` + `rules.py` with all unit tests, then the runner against `fake_robot.py`.
   **Code done 2026-12-19**: pure machine (19 tests: every mission row of section 9), runner, jobs / events / alerts
   tables, `/ws` event hub. Tested end to end with the simulation (`sim/`, `ASH_SIM=1`): a virtual robot on the
   real contract finishes a job. Not yet: the automatic trigger (dirty streak, cool-down), CONFIRMING (robot camera),
   "same target fails twice → skip" (it aborts after 2 failed steps in a row instead: skipping needs desk-frame
   target identity). The goto contract now allows `dist_cm = 0` (turn in place before a sweep).
5. **Real robot (Phases 6-8).** Swap the fake robot for firmware that speaks the same contract.
6. **Sensors (Phase 9)** and **API/WebSocket for the dashboard (Phase 10).**

## 12. Open questions (need a decision before their phase)

- ~~**Deep sleep vs MQTT wake.**~~ **Decided 2026-12-18: light sleep with Wi-Fi power save.** In deep sleep
  Wi-Fi is off, so the robot could not hear MQTT. Automatic light sleep + Wi-Fi power save keeps the robot
  connected to Wi-Fi and MQTT and wakes it within a beacon interval (< 1 s), so the contract in section 6
  needs no change. The MQTT keepalive keeps the connection alive. Checks in Phase 9:
  - measure the idle current with the INA219 and work out the battery life;
  - check that the Battery Shield V3 does not switch its 5 V off at such a small load;
  - power down the camera, the DRV8833 (sleep pin) and the MQ-135 heater while idle.
  Fallback if the battery life is too short: timed deep sleep every ~5 min, and the server keeps the pending job
  as a retained `ashbot/{id}/job` message (cleared once the robot acks). The delay fits the 5 min cool-down.
- **"Never with a hand or burning cigarette in view."** The model only knows ash. v1 uses the scene-still
  check (a hand moves); a real hand/cigarette class needs labelled data. Decide before Phase 8.
- **Close-up confirm model.** Run 5 learned the webcam view; the robot camera sees ash from ~8 cm, which is a
  new domain. Expect to collect and label robot-camera photos in Phase 7.
