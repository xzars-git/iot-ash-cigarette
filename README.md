# Ash Sweeper Bot

A palm-sized robot that keeps my desk free of cigarette ash.
A webcam above the desk spots ash, an AI model on my PC decides where to clean,
and a small 2WD robot (ESP32-S3) drives there and sweeps the ash into a dustpan.

> **Safety:** the robot sweeps **cold ash only**, never a burning cigarette.
> It runs on 18650 lithium cells, and embers near lithium cells are a fire risk.

**Skills this project shows:** IoT (ESP32-S3, MQTT, FreeRTOS), computer vision (YOLO segmentation,
ArUco pose), robotics basics, a data pipeline, and desktop/mobile tooling (PySide6, Flutter).

## Status

| Part | State |
|---|---|
| Plan, architecture, shopping list | Done ([plan](docs/ash-sweeper-plan.md), [architecture](docs/architecture.md)) |
| Hardware | Ordered 2026-12-16 (30 parts, [shopping list](docs/shopping-list.md)) |
| Dataset | 480 photos collected, 291 kept after burst dedupe |
| Annotator app | Done: desktop labeling tool with an Adobe-style pen ([ml/tools](ml/tools/)) |
| Labeling | In progress |
| Training, firmware, server, app | Not started |

## How it works

```
 Webcam (every 30 s) ─┐
                      ├─▶ PC: YOLO finds ash ─▶ ArUco gives robot pose ─▶ plan turn + distance
 Phone photo ─────────┘                                                         │
                                                                     MQTT  ash/cmd/goto
                                                                                ▼
                          ESP32-S3 robot: turn (gyro) ─▶ drive ─▶ sweep (servo) ─▶ report state
                          safety in firmware: edge sensors and lost link stop the motors
```

- **The PC is the brain**, because only the webcam sees the whole desk.
- **The robot only executes** and keeps itself safe, even when the PC link drops.
- **MQTT** carries commands and telemetry (`ash/cmd/goto`, `ash/state`, `ash/telemetry`, `ash/event/edge`).

Full reasoning, with sources for every choice: [docs/architecture.md](docs/architecture.md).

## Repository map

```
iot-ash-cigarette/
├── README.md                 you are here
├── CLAUDE.md                 coding and documentation rules for every change
├── docs/                     everything you read (code lives elsewhere)
│   ├── ash-sweeper-plan.md   the full plan: phases, dataset, MQTT topics, deliverables
│   ├── architecture.md       3-level architecture with sources
│   ├── backend-blueprint.md  server design: modules, MQTT contract, database, failure modes, build order
│   ├── backend-api.md        what the server exposes and stores today (REST, /ws, MQTT, tables)
│   ├── web-app-plan.md       the web app: Dashboard + 3D Simulation "control room"
│   ├── progress-log.md       plan vs actual for every finished piece of work
│   ├── shopping-list.md      every part with the reason it was chosen
│   ├── ash-sweeper-visuals.html  visual overview of the robot and the flow (open in a browser)
│   └── aruco-explainer.html  how ArUco markers give the robot's position (open in a browser)
├── references/               offline datasheets (ESP32-S3, DRV8833, MPU6050, sensors) and pinouts
├── contracts/asyncapi.yaml   the MQTT contract between server and robot (source of truth)
├── server/                   PC server: FastAPI + MQTT + SQLite, vision, mission, simulation (server/README.md)
├── shared/                   ashvision: pixel maths shared by the server and the ML tools
├── web/                      the web app: Dashboard (3D Simulation next), served by the server (web/README.md)
└── ml/                       one folder per AI model + shared tools
    ├── ash-webcam/           model 1: find ash on the whole desk (webcam)
    ├── ash-robotcam/         model 2: confirm the spot is clean (robot camera)
    └── tools/                dedupe script, annotator app, tests
```

Planned folder: `firmware/` (PlatformIO, the robot).

## Quick start (ML tools)

Requirements: Python 3.10+.

```bash
cd ml/tools
python -m pip install -r requirements.txt     # PySide6, the only dependency
python dedupe.py ash-webcam                   # build the photo manifest (skip burst copies)
python -m annotator                           # open the labeling app
python -m unittest discover -s tests -t .     # run the tests
```

Raw photos are **not** in git (they are too large). They live in `Dataset Cigarattes Ash/`
next to this repo; `ml/<model>/model.json` points to them. Labels and the manifest are in git.

More detail: [ml/README.md](ml/README.md) (models and pipeline) and
[ml/tools/README.md](ml/tools/README.md) (setup, annotator architecture, shortcuts).

## Roadmap

| # | Phase | Done when |
|---|---|---|
| 0-1 | Wokwi basics, then the real ESP32-S3 | Blink, button, TCRT5000 read, cells measured |
| 2-3 | ESP32 to MQTT, camera stream | PC receives sensor data and the robot camera image |
| 4 | Ash detection | Model detects ash on a locked test set (precision / recall reported) |
| 5 | Localization | ArUco position error under 3 cm |
| 6-7 | Robot drive, broom | Reaches a target ±3 cm, stops at the table edge, sweeps ash |
| 8 | Full loop | Ash detected → robot cleans → status sent, no human input |
| 9-10 | Room sensors, web app | Sensor data on MQTT; web Dashboard + 3D Simulation with "Clean now" ([plan](docs/web-app-plan.md)) |
| 11 | Portfolio | Demo video, model card, wiring diagram |

Details for every phase: [docs/ash-sweeper-plan.md](docs/ash-sweeper-plan.md#2-phases).

## Contributing rules

Every change follows [CLAUDE.md](CLAUDE.md): separate UI, logic, data and AI code; files under
300 lines; docstrings on every module and public function; comments explain *why*; never block the UI thread.
