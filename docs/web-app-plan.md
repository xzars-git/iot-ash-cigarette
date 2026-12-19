# Web app plan: Dashboard + Simulation "control room"

Status (2026-12-19): **Phases A, B and C built** (backend: [backend-api.md](backend-api.md); web:
[web/README.md](../web/README.md)). Phase C passed live on the laptop; then a redesign (owner feedback): the Live page puts the webcam first with the
virtual robot drawn on it (AR), see [web/DESIGN.md](../web/DESIGN.md). Decisions made with the owner on 2026-12-19. Backend design: [backend-blueprint.md](backend-blueprint.md).

## Why
The robot is not built yet. The web app proves the foundation works today, with only the C615 webcam over the desk:
pour ash, and a **3D virtual robot** cleans it, driven by the **real server logic**. It is also the portfolio showcase:
every process, inside and outside the robot, is visible and easy to understand.

## Decisions
- **No login.** LAN only; the API token (`ASH_API_TOKEN`) is the only gate.
- **Two menus in v1: Dashboard and Simulation.** Later: History + Replay, Model Lab, Setup & Health.
- **The Simulation page holds Live View, Desk Map and Sensors & Air too**: one page shows how the system works,
  the robot status, the desk status and the map together.
- **Explored by clicking, not by playback controls.** Click "Server" and the camera zooms in to show what is inside,
  live; click deeper ("Mission") to see its state machine working. Breadcrumb or Esc zooms out.
- **Backend first.** Without the mission there are no real commands to show (done: Phase A).
- **3D shapes are built in code** (boxes, cylinders): no Blender and no downloaded models. A `.glb` robot model can
  replace the code shapes later without changing the page.

## The Simulation page

### One 3D world
The parts of the system sit around the desk, where they really are: the desk (real ash at its measured cm, the
5 cm map on its surface), the virtual robot, the webcam on its stand with its view cone, the PC (server), the MQTT
broker and the browser screen. Glowing packets fly between them with their real payloads (`goto: turn -19°, 12 cm`,
`ack: done`) at the moment the server sends them, from the `/ws` `flow` events.

### Drill-down
| Click | Zooms into | Live inside |
|---|---|---|
| Webcam | its view cone on the desk | fps, the newest frame |
| PC / Server | Camera thread → Detector (YOLO) → Localizer (ArUco) → Vision service → Mission → MQTT link, plus Store and API/WS | each block lights up when it works |
| Server › Mission | the state machine as a ring (IDLE, LOCATING, DRIVING, SWEEPING, PAUSED) | the current phase lit, each change flashing with its reason; the safety rules |
| Server › Store | the SQLite tables | rows appearing (job_events, telemetry) |
| Broker | the topic list `ashbot/sim-1/...` | each message passing through, with its QoS |
| Robot | an x-ray: ESP32-S3, motor driver, 2 motors, brush, edge sensors, battery | motors spin on goto, brush on sweep |

Every block has a numbered card with one plain sentence plus its live numbers.

### Side panels (stacked under the 3D on a phone)
Live camera (ash outlines, marker, current target) · Robot (state, command, battery, position, "simulated" badge) ·
Desk (clean / dirty, patches, cleaned, the map) · Sensors & Air (battery, temperature, humidity, gas) ·
Story log (the last 20 steps in plain words) · Clean now / Stop.

## Phases
| Phase | What | Status |
|---|---|---|
| A | Mission core, runner, `/ws` event hub, Clean now / Stop, simulation mode (`ASH_SIM=1`) | **built**; live job passed 2026-12-19 |
| B | `web/` (Vite + React + TypeScript) served by FastAPI at `/`; Dashboard: health cards, mission, desk, jobs, alerts, Clean now / Stop; inline SVG sparklines | **built** 2026-12-19 ([web/README.md](../web/README.md)) |
| C | Simulation page: React Three Fiber + drei world, robot, packets, drill-down views, the six panels; a pure `events → page state` reducer tested with Vitest; `GET /api/frame.jpg` for the camera panel | **built** 2026-12-19; `?demo` replays a real job without a server |

## Not in v1
History + Replay, Model Lab, Setup & Health pages; the phone photo trigger; the robot camera check (CONFIRMING);
the automatic trigger (dirty 3 times, cool-down); the long-term desk heatmap (`desk_cells`).
