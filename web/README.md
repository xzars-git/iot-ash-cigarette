# Web app (Live AR view, How it works, Records, Deck)

The browser side of Ash Sweeper: React + TypeScript, built with Vite. It talks only to the server (REST + `/ws`),
never to the MQTT broker, so the mission's safety rules apply to every button. Plan and decisions:
[docs/web-app-plan.md](../docs/web-app-plan.md). Server APIs: [docs/backend-api.md](../docs/backend-api.md).
Look and feel (concept, palette, type, layout): [DESIGN.md](DESIGN.md).

Four pages:
- **Live** (home): the webcam picture with the virtual robot drawn on the real desk (AR), the 5 cm grid, a
  dimension line to the ash, a ring at every measurement; its caption line is the health of each part and the
  sensors. Beside it: what is happening, one action that follows the state (Clean now or Stop), the robot in
  three numbers, and the steps.
- **How it works**: the whole system as a 3D world; click a part to zoom in and read what it does, live.
- **Records**: every job with its before picture and what it cleaned, then the alerts.
- **Deck**: the project as an interview presentation, one build decision per slide (what, over what, why,
  the measured result), the robot in 3D on a few slides. Arrow keys move; `#deck/4` opens slide 4.
  Content: `src/deck/slides.ts`.

## Setup and run

Needs Node.js 20+.

```
cd web
npm ci               # once, and after each git pull: installs the exact versions in package-lock.json, never edits it
npm install <pkg>    # only to add or upgrade a package (it rewrites package-lock.json: commit that)
npm run build        # → web/dist; the server serves it at http://127.0.0.1:8000/
npm test             # Vitest: the reducer, the story wording, the time formats
npm run dev          # while changing the UI: http://localhost:5173, /api and /ws forwarded to the server on 8000
```

**Demo mode, no server needed:** open `http://localhost:5173/?demo#simulation` (or `/?demo` on the built app). It
replays the first real live job (ash 23.6 cm away at -133°, three steps and a sweep, 14 s) as the same `/ws`
events, in a loop. Clean now and Stop do nothing useful there: there is no server to send them to.

The server must run for live data (`python -m ashserver`, see [server/README.md](../server/README.md)). With
`ASH_API_TOKEN` set, open the app once as `http://<host>:8000/?token=<token>`; this browser remembers it.

## How it is built

```
server ──REST──▶ api/client.ts ─┐                                          ┌▶ pages/Live.tsx ──▶ ar/* (AR) + components/*
       ──/ws───▶ api/useLive.ts ┴─▶ state/live.ts reduce() ──LiveState──┼▶ pages/System.tsx ──▶ scene/* (3D world)
(?demo: demo/player.ts replays demo/script.ts)  + state/scene.ts        └▶ pages/Records.tsx ──▶ components/*
deck/slides.ts (content) ──▶ pages/Deck.tsx ──▶ deck/DeckModel.tsx (robot.glb, one camera glide)
server ──/api/frame.jpg + /api/camera──▶ ar/useWebcam.ts ──▶ ar/ArView.tsx (picture + 3D in the webcam's perspective)
```

| File | Job |
|---|---|
| `src/api/types.ts` | the server's data shapes (mirror of docs/backend-api.md) |
| `src/api/client.ts` | REST calls, the optional token, `ApiError` with the server's reason |
| `src/api/useLive.ts` | the one connection: `/ws` with reconnect, REST reload at start and on reconnect, status poll every 5 s |
| `src/state/live.ts` | PURE reducer: every REST reply and `/ws` event → the page state (tested) |
| `src/state/story.ts` | one event → one plain sentence for "What just happened" (tested) |
| `src/state/format.ts` | clock times and durations (tested) |
| `src/components/` | Health row, Mission (Clean now / Stop), Desk, Sensors (SVG sparklines), Jobs, Alerts, Story log |
| `src/state/scene.ts` | PURE: events → packets to fly, parts that just worked (glow), MQTT messages, mission transitions (tested) |
| `src/demo/` | `script.ts` builds the demo job by the mission's own rules (tested); `player.ts` plays it on timers |
| `src/scene/layout.ts` | where every part sits, desk cm → world units, packet routes, camera spot per zoom level (tested) |
| `src/scene/World.tsx` | the three.js canvas (React Three Fiber) and the camera glide |
| `src/scene/Props.tsx`, `Packets.tsx` | desk + webcam + PC blocks + broker + screen; flying packets |
| `src/scene/Robot.tsx` | the robot: `public/models/robot.glb` (built in Blender by `models/robot/`), wheels rolling by their real travel, broom swing, numbered x-ray callouts |
| `src/scene/parts.ts` | the robot's parts list (shopping-list name + job) for the callouts and the Robot card; `model.test.ts` checks the model has every part |
| `src/scene/Cards.tsx`, `MissionRing.tsx` | the zoom card: breadcrumb, numbered explanation, live numbers; the state machine ring |
| `src/ar/projection.ts` | PURE: the webcam's lens + marker pose → a three.js camera, so 3D lands on the real desk (tested against the OpenCV pinhole) |
| `src/ar/useWebcam.ts` | pictures drawn onto a canvas as they come (≤ 15 a second, 960 px wide); the camera view every 5 s |
| `src/ar/ArView.tsx`, `ArCamera.tsx`, `ArScene.tsx` | the Live view: picture + transparent 3D layer; the webcam camera; grid, ash rings, robot, dimension line |
| `src/components/RobotCard.tsx` | the robot block of the Live rail |
| `src/pages/Live.tsx`, `System.tsx`, `Records.tsx`, `src/App.tsx` | the three pages and the top bar (page kept in the URL hash) |

**How the AR lines up:** the server sends the webcam's lens (from the calibration file) and where the paper marker
sits (found in the newest picture). The browser builds a three.js camera from exactly those numbers, so a point
on the desk lands on the same pixel the server measures. The lens distortion is left out: a few pixels at the
picture's corners. The marker must be in view once; after that the last pose is kept.

The 3D shapes are built in code (boxes, cylinders): no Blender, no model files. three.js is big (~240 kB gzipped),
so the Simulation page is its own chunk, downloaded only when that tab opens.

**Simulation page, how to use it:** click a part to zoom in (Webcam, a server block, Mission, Store, Broker, Robot);
the breadcrumb or Esc zooms out. Packets carry their real labels; a part glows when it just worked.

Why a pure reducer: the rules (what a telemetry message changes, how a job row is tracked, what the story keeps)
are tested without a server or a browser, and the components only draw.
