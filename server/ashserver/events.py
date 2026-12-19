"""Live event hub: every part of the server says what it just did, and each open /ws browser gets a copy.

Where it sits
-------------
    mqtt_link (robot messages, commands sent) ─┐
    mission runner (phase changes, jobs)      ─┼─▶ Hub.publish ─▶ one queue per browser ─▶ api/ws.py ─▶ /ws
    vision (each measurement)                 ─┘

Event shapes are listed in docs/backend-api.md ("/ws"). The "flow" events name the system parts in NODES,
so the web app can fly a packet from one part to the other in its 3D view.
Why drop the oldest item when a queue is full: a slow or paused browser tab must never make the mission wait,
and for a live view the newest events matter more than a complete history (that lives in SQLite).
Call publish only from the event loop thread (asyncio queues are not thread-safe).
"""
import asyncio
import contextlib
import time

# The system parts as the web app draws them (mirrored in web/src/api/nodes.ts).
NODES = ("webcam", "vision", "mission", "mqtt", "store", "api", "broker", "robot", "browser")
QUEUE_SIZE = 200


class Hub:
    """Fan-out of events to any number of listeners."""

    def __init__(self):
        self.listeners = set()

    def publish(self, kind, **data):
        """Send {"type": kind, "ts": now, **data} to every listener; never waits."""
        item = {"type": kind, "ts": time.time(), **data}
        for queue in self.listeners:
            if queue.full():
                queue.get_nowait()   # drop the oldest, keep the newest
            queue.put_nowait(item)

    def flow(self, source, target, label, **data):
        """A message moving between two parts of the system (both from NODES), e.g. mission → robot "goto".
        An unknown name raises: the web app would silently draw no packet for it."""
        unknown = {source, target} - set(NODES)
        if unknown:
            raise ValueError(f"not a system part: {unknown}")
        self.publish("flow", source=source, target=target, label=label, **data)

    @contextlib.contextmanager
    def listen(self):
        """A queue that receives every event while the with block is open."""
        queue = asyncio.Queue(QUEUE_SIZE)
        self.listeners.add(queue)
        try:
            yield queue
        finally:
            self.listeners.discard(queue)
