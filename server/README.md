# server: the PC brain (build steps 1-3: MQTT link, telemetry store, API, localization, vision)

Design: [docs/backend-blueprint.md](../docs/backend-blueprint.md). Every API, topic and table: [docs/backend-api.md](../docs/backend-api.md). MQTT contract:
[contracts/asyncapi.yaml](../contracts/asyncapi.yaml). The server talks to the robot (or the fake robot), stores its
telemetry, shows it on a REST API, and (with vision on) measures the desk: ash targets in cm from the robot.
No mission yet (step 4).

## Setup (once)

```
python -m pip install -e shared                          # ashvision: pixel maths shared with ml/tools
python -m pip install -r server/requirements.txt
python -m pip install -r server/requirements-vision.txt  # only for vision: ultralytics (brings torch)
```

You also need an MQTT broker on this PC: **Mosquitto**. Install it from https://mosquitto.org/download/
(Windows installer, needs an admin click). It runs as the "Mosquitto Broker" service on port 1883.
`winget` and Chocolatey failed on this PC (2026-12-18), so use the installer.

## Run (each in its own terminal, from `server/`)

| What | Command | You should see |
|---|---|---|
| server | `python -m ashserver` | `connected to broker localhost:1883`, API on http://127.0.0.1:8000 |
| fake robot | `python tools/fake_robot.py` | one `telemetry {...}` line every 2 s |
| check | open http://127.0.0.1:8000/api/status (or `/docs` for every endpoint) | `fake-1`, online, state IDLE, newest telemetry |

Failure tests by hand:
- stop the server → the fake robot prints `FAILSAFE` within ~3 s (the real robot stops here); start it again → `server heartbeat back`.
- Ctrl-C the fake robot (acts like a power loss) → `/api/status` shows `fake-1` with `online: false` (the broker's last will).

Settings are `ASH_*` environment variables (see [ashserver/config.py](ashserver/config.py)), e.g.
`$env:ASH_API_TOKEN = 'something-long'` before starting, then send `Authorization: Bearer something-long`.
Keep `ASH_HTTP_HOST` at 127.0.0.1 until the token is set. The database is `server/data/ashserver.db` (git-ignored).

## Run on the network: for the ESP32 sensor node and the web monitor

By default the server listens only on `localhost`. For the sensor board (firmware/iot-ash) and your phone it must listen on the network.
`run-lan.ps1` does it with the right settings (the shared package on the Python path, `ASH_HTTP_HOST=0.0.0.0`, the token):

```text
cd server
.\run-lan.ps1 -Token "choose-a-long-secret"
```

**Live updates need the `websockets` package** (it is in `requirements.txt`). Without it the web page shows "Connecting" for ever and only refreshes every 5 seconds;
the script warns about it. Install it once, in your own terminal: `pip install websockets`, then start the script again.

It prints the web address (`http://localhost:8000/?token=...`, open it once: the browser remembers the token) and the PC's address for the
board's `MQTT_HOST`. Put the same token in the firmware's `include/config.h` (`API_TOKEN`). You also need Mosquitto running with a
`listener 1883` and `allow_anonymous true` line, and the Windows firewall open for ports 1883 and 8000 on private networks.
Stop the server with Ctrl+C. Build the web app once first: `cd web; npm run build`.

## Web app

Build it once (`cd web`, `npm ci`, `npm run build`, see [web/README.md](../web/README.md)); then the server
serves the Dashboard at http://127.0.0.1:8000/ next to the API. Without a build the server runs API only.

## Tests

```
cd server
python -m unittest discover -s tests -t .
```

No broker, camera or robot needed: contract vs YAML, message decoding, the mission rules, a full simulated job, API and /ws.

## Modules

| File | Job |
|---|---|
| `ashserver/contracts.py` | topic names + payload models, mirrors `contracts/asyncapi.yaml` (a test checks they match) |
| `ashserver/mqtt_link.py` | connect / reconnect, decode robot messages into the store, server heartbeat + last will |
| `ashserver/store/` | SQLite: `robots`, `telemetry`, `cleaning_jobs`, `job_events`, `alerts`; aborts jobs a crash left open |
| `ashserver/api/routes.py` | status, telemetry, jobs, alerts, Clean now / Stop, sim map / reset, token check |
| `ashserver/api/ws.py` | `/ws`: the live event stream for the web app |
| `ashserver/events.py` | `Hub`: every part reports what it did (`flow`, `state`, ...); each browser gets a copy |
| `ashserver/mission/machine.py` | PURE mission state machine: `step(mission, event) → (mission, effects)` |
| `ashserver/mission/rules.py` | safety numbers (15 cm steps, 10 s ack, 30 s pause, 2 failures) + `next_command` |
| `ashserver/mission/runner.py` | the only owner of mission state and sender of commands: queue → machine → effects |
| `ashserver/sim/` | simulation (`ASH_SIM=1`): `World` (pose, swept spots), `SimRobot` (own MQTT client), `SimVision` |
| `ashserver/preflight.py` | `python -m ashserver.preflight`: the before-you-start checklist (packages, model, calibration, broker, webcam) |
| `ashserver/main.py`, `__main__.py` | wiring and start-up (selector event loop on Windows, needed by the MQTT client) |
| `tools/fake_robot.py` | plays the robot per the contract (telemetry only), prints `FAILSAFE` like the firmware's heartbeat check |
| `ashserver/vision/camera.py` | webcam reader thread (newest frame only) + start checks: calibration size, 15+ new fps, not black, not frozen |
| `ashserver/vision/detect.py` | YOLO run 5 → ash outlines (torch loads only when vision is on) |
| `ashserver/vision/coverage.py` | `cover_points` (brush-sized grid over a patch outline) and `plan_target` (nearest reachable spot): the robot cleans a whole patch, rim included, not just its centre |
| `ashserver/vision/service.py` | `VisionService.measure()` → `Observation`: still?, marker seen?, ash targets in cm (nearest first) |
| `ashserver/vision/__init__.py`, `__main__.py` | `Vision` (what the server holds, or why it is off) and the CLI |
| `ashserver/vision/localize.py` | marker pose (ArUco ID 7, solvePnP), pixel → desk point from the robot (mm), `steer` → turn / distance |
| `tools/calibrate.py` | lens calibration from chessboard photos → `calibration/<name>.json` + coverage picture |
| `tools/check_markers.py` | marker pose accuracy from ArUco photos: desk-plane fit, tilt error, the desk error it causes |
| `tests/synthetic.py` | test camera: draws the board / marker at a known pose, so tests check exact numbers |

## Lens calibration (Phase 5, once per webcam and resolution)

1. Print `localization/print/chessboard_A4.pdf` at 100 %, check the 100 mm line, tape it flat on cardboard.
2. Take ~20 webcam photos with the live demo, purpose **Chessboard** (`cd ml/tools`, `python -m live_demo ash-webcam`,
   F3; [ml/tools/README.md](../ml/tools/README.md)). It locks the camera to exactly 1080p, the resolution the server uses. Keep the whole board in every photo:
   near and far, in the centre and in every corner of the picture, tilted left, right, forward and back.
   Photos from a phone calibrate the phone, not the webcam.
3. `python tools/calibrate.py "../Dataset Cigarattes Ash/Layouting Chessboard/<session>" --name c615-1080p`
4. Good result: error under 1 px, and no "no board corners in picture zone" warning. Otherwise it tells you
   which photos are worst and which zones need more photos; check `calibration/c615-1080p_coverage.png`.

## Marker check (Phase 5, after the calibration)

1. Live demo, purpose **ArUco** (F4): put the printed marker (`localization/print/aruco_id7_A4.pdf`, 80 mm) flat on the
   desk in many places and angles, with the webcam at about its real spot. ~30+ photos.
2. `python -m tools.check_markers "<folder with the photos>"` (from `server/`).
3. Good result: "goal 30 mm: OK". Photos taken while the webcam moved show up as "left out".

No tape measure needed: the marker always lies on the same desk, so every pose should fit one plane; the tilt
error against that plane is what moves a desk point (about d · tan(tilt) at d mm from the robot).
Result on the C615 (2026-12-19): 135 photos at 51-100 cm, 2.6 mm rms off the plane, tilt 95% under 1.74°,
so 95% of desk points 50 cm from the robot are within 15 mm.

## Vision (build step 3)

1. Close the live demo and any app that uses the webcam (OBS too), plug in the C615.
2. `python -m ashserver.vision --probe`: lists the cameras by name, asks which one, and tests it. Want
   `OK, 1920x1080 at 30 fps [video mode MJPG]`. The server picks the camera **by name**, `C615` by default
   (`ASH_CAMERA_NAME`), so the index does not matter; for another webcam, set the line the probe prints.
3. `python -m ashserver.vision`: measures once and prints each ash
   patch as `forward / left cm` from the marker. Put the paper marker and some ash on the desk, then check one with a ruler
   (the marker check predicts about 1.5 cm). `--photo X.jpg` does the same on a saved 1920x1080 photo.
4. In the server: `$env:ASH_VISION = '1'` before `python -m ashserver`. `/api/status` shows `vision.ok` or the reason.

Settings (`ASH_*`, see config.py): `CAMERA_NAME` (`C615`; empty = use `CAMERA_INDEX`), `WEIGHTS` (default `ml/ash-webcam/model/model-ash-detector.pt`, run 5), `CALIBRATION`, `CONF` 0.25, `IMGSZ` 1280,
`ROOF_HEIGHT_MM` (0 while the marker lies on the desk; the roof height once it is on the robot),
`MARKER_OFFSET_FORWARD_MM` / `_LEFT_MM` (marker centre from the robot's turning centre).

## Mission and simulation (build step 4)

The mission (`ashserver/mission/`) runs inside the server: `POST /api/jobs` starts a job, `POST /api/stop` stops it.
It needs vision on and a robot online. Until the robot exists, the simulation plays the robot:

**Before you start: run the checklist** (from `server/`, on any PC):

```
python -m ashserver.preflight
```

It checks, in order: Python packages, the model file, the lens calibration, Mosquitto, and the webcam (found by
name, MJPEG, 15+ fps). Each line says OK, or FIX with the exact command. Fix the FIX lines and run it again.
When all five are OK it prints the start steps:

1. Terminal 1: `set ASH_SIM=1 && python -m ashserver` in cmd, or `$env:ASH_SIM = '1'; python -m ashserver` in PowerShell. This turns vision on and starts a virtual robot `sim-1`
   that connects to the broker like the firmware will. Wait for "vision on" and "connected to broker".
2. The paper marker flat on the desk where the robot "starts", some ash in view, hands out of the picture.
3. Terminal 2: `python -m tools.watch --clean`: it presses Clean now and prints each step as a sentence
   (measurements, the real `cmd/goto` messages and acks, the sweep, then "desk clean").
4. Ctrl-C in terminal 1 stops the server. `POST /api/sim/reset` (http://127.0.0.1:8000/docs) puts the robot
   back on the marker for the next try.

On another PC (the laptop): clone or pull the repo and run the Setup above. The model comes with it
(`ml/ash-webcam/model/model-ash-detector.pt`, [why that folder](../ml/ash-webcam/model/README.md)).

Two sim-only rules, clearly not real: the paper marker is only the robot's **start** (after that its position
comes from the simulation), and swept ash counts as **cleaned virtually** (your real ash stays on the desk).
The mission itself has no simulation code: it sees the same Observations and MQTT messages as with the robot.

Tested on synthetic photos: focal length within 0.5 %, error 0.19 px. Marker pose within 3.4 mm at 0.9 m,
desk point within 2 mm.
