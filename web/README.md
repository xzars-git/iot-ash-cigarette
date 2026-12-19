# Web app (Dashboard + 3D Simulation)

The browser side of Ash Sweeper: React + TypeScript, built with Vite. It talks only to the server (REST + `/ws`),
never to the MQTT broker, so the mission's safety rules apply to every button. Plan and decisions:
[docs/web-app-plan.md](../docs/web-app-plan.md). Server APIs: [docs/backend-api.md](../docs/backend-api.md).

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
server ──REST──▶ api/client.ts ─┐                                          ┌▶ pages/Dashboard.tsx ──▶ components/*
       ──/ws───▶ api/useLive.ts ┴─▶ state/live.ts reduce() ──LiveState──┤
(?demo: demo/player.ts replays demo/script.ts)  + state/scene.ts        └▶ pages/Simulation.tsx ──▶ scene/* (3D) + panels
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
| `src/scene/Props.tsx`, `Robot.tsx`, `Packets.tsx` | desk + webcam + PC blocks + broker + screen; the robot (x-ray when zoomed); flying packets |
| `src/scene/Cards.tsx`, `MissionRing.tsx` | the zoom card: breadcrumb, numbered explanation, live numbers; the state machine ring |
| `src/components/SimPanels.tsx` | Live camera (polls `/api/frame.jpg`), Robot, Desk map |
| `src/pages/Dashboard.tsx`, `src/pages/Simulation.tsx`, `src/App.tsx` | the two pages and the top bar (page kept in the URL hash) |

The 3D shapes are built in code (boxes, cylinders): no Blender, no model files. three.js is big (~240 kB gzipped),
so the Simulation page is its own chunk, downloaded only when that tab opens.

**Simulation page, how to use it:** click a part to zoom in (Webcam, a server block, Mission, Store, Broker, Robot);
the breadcrumb or Esc zooms out. Packets carry their real labels; a part glows when it just worked.

Why a pure reducer: the rules (what a telemetry message changes, how a job row is tracked, what the story keeps)
are tested without a server or a browser, and the components only draw.
