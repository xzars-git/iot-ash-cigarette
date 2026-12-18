# server: the PC brain (build step 1: MQTT link + telemetry store + API)

Design: [docs/backend-blueprint.md](../docs/backend-blueprint.md). MQTT contract:
[contracts/asyncapi.yaml](../contracts/asyncapi.yaml). This step is build-order step 1: the server talks to the
robot (or the fake robot), stores its telemetry and shows it on a REST API. No vision or mission yet.

## Setup (once)

```
python -m pip install -r server/requirements.txt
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

## Tests

```
cd server
python -m unittest discover -s tests -t .
```

No broker needed: contract vs YAML, topic parsing, message decoding into the store, API with a temp database.

## Modules

| File | Job |
|---|---|
| `ashserver/contracts.py` | topic names + payload models, mirrors `contracts/asyncapi.yaml` (a test checks they match) |
| `ashserver/mqtt_link.py` | connect / reconnect, decode robot messages into the store, server heartbeat + last will |
| `ashserver/store/` | SQLite: `robots`, `telemetry` (the rest of the schema arrives with its build step) |
| `ashserver/api/routes.py` | `GET /api/status`, `GET /api/telemetry?robot=&since=`, token check |
| `ashserver/main.py`, `__main__.py` | wiring and start-up (selector event loop on Windows, needed by the MQTT client) |
| `tools/fake_robot.py` | plays the robot per the contract, prints `FAILSAFE` like the firmware's heartbeat check |
