"""Watch the server's live events (/ws) as plain sentences: the story log before the web app exists.

Where it sits:  ashserver /ws ──▶ watch.py ──story()──▶ one line per step in the terminal

Usage (from server/, while `python -m ashserver` runs):
    python -m tools.watch            just watch
    python -m tools.watch --clean    press "Clean now" first (POST /api/jobs), then watch
Options: --url http://127.0.0.1:8000, --token <ASH_API_TOKEN>. Ctrl-C to quit.
"""
import argparse
import asyncio
import json
import time

import httpx


def story(event):
    """One /ws event → a sentence, or None for events too frequent to print (pose: ~10 a second)."""
    kind = event["type"]
    if kind == "flow":
        payload = event.get("payload")
        return f"{event['source']} → {event['target']}: {event['label']}" + (f" {json.dumps(payload)}" if payload else "")
    if kind == "state":
        return f"MISSION {event['previous']} → {event['phase']}: {event['reason']}"
    if kind == "observation":
        targets = ", ".join(f"{t['dist_cm']:.1f} cm at {t['turn_deg']:+.0f}°" for t in event["targets"])
        return f"SEEN {event['patches']} ash patches, targets [{targets}]" + (f" ({event['reason']})" if event["reason"] else "")
    if kind == "job":
        return f"JOB {event['id']} " + (f"{event['result']}: {event['reason']}" if event["result"] else "started")
    if kind == "alert":
        return f"ALERT {event['text']}"
    if kind == "world":
        return f"WORLD robot at ({event['x']}, {event['y']}) cm heading {event['heading']}°, " \
               f"{sum(a['cleaned'] for a in event['ash'])}/{len(event['ash'])} ash cleaned"
    if kind == "hello":
        return f"connected: mission {event['mission']['phase']}, simulation {'on' if event['sim'] else 'off'}"
    return None


async def watch(url, token, clean):
    """Connect to /ws, optionally press Clean now, then print every event as a sentence."""
    import websockets   # here, not at the top: story() and its test need no WebSocket library
    ws_url = url.replace("http", "ws", 1) + "/ws" + (f"?token={token}" if token else "")
    async with websockets.connect(ws_url) as socket:
        print(story(json.loads(await socket.recv())))
        if clean:
            headers = {"Authorization": f"Bearer {token}"} if token else {}
            reply = httpx.post(f"{url}/api/jobs", headers=headers)
            print("Clean now:", "accepted" if reply.status_code == 202 else reply.json().get("detail"))
        async for raw in socket:
            line = story(json.loads(raw))
            if line:
                print(time.strftime("%H:%M:%S"), line, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--token", default="")
    parser.add_argument("--clean", action="store_true", help='press "Clean now" first')
    args = parser.parse_args()
    try:
        asyncio.run(watch(args.url, args.token, args.clean))
    except KeyboardInterrupt:
        pass
    except OSError:   # connection refused: the usual first-run mistake, so say it in words, not a traceback
        raise SystemExit(f"No server at {args.url}. Start it first in another terminal (from server/):
"
                         "  PowerShell:  $env:ASH_SIM = '1'; python -m ashserver
"
                         "  cmd:         set ASH_SIM=1 && python -m ashserver
"
                         'then wait for "vision on" and "connected to broker", and run this again.')
