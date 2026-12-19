# Web app (Dashboard; Simulation in Phase C)

The browser side of Ash Sweeper: React + TypeScript, built with Vite. It talks only to the server (REST + `/ws`),
never to the MQTT broker, so the mission's safety rules apply to every button. Plan and decisions:
[docs/web-app-plan.md](../docs/web-app-plan.md). Server APIs: [docs/backend-api.md](../docs/backend-api.md).

## Setup and run

Needs Node.js 20+.

```
cd web
npm install          # once
npm run build        # → web/dist; the server serves it at http://127.0.0.1:8000/
npm test             # Vitest: the reducer, the story wording, the time formats
npm run dev          # while changing the UI: http://localhost:5173, /api and /ws forwarded to the server on 8000
```

The server must run for live data (`python -m ashserver`, see [server/README.md](../server/README.md)). With
`ASH_API_TOKEN` set, open the app once as `http://<host>:8000/?token=<token>`; this browser remembers it.

## How it is built

```
server ──REST──▶ api/client.ts ─┐
       ──/ws───▶ api/useLive.ts ┴─▶ state/live.ts reduce() ──LiveState──▶ pages/Dashboard.tsx ──▶ components/*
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
| `src/pages/Dashboard.tsx`, `src/App.tsx` | layout and the top bar |

Why a pure reducer: the rules (what a telemetry message changes, how a job row is tracked, what the story keeps)
are tested without a server or a browser, and the components only draw.
