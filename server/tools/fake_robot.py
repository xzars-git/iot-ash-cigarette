"""Fake robot: speaks the MQTT contract like the firmware will, so the server can be built before the robot.

Where it sits
-------------
    fake_robot.py ──online (retained + last will), state, telemetry──▶ Mosquitto ──▶ ashserver
                 ◀── ashbot/server/heartbeat: prints "FAILSAFE" when none came for 3 s, like the firmware stops

Usage (from server/):  python tools/fake_robot.py [--id fake-1] [--every 2] [--host localhost]
Ctrl-C kills the process at once, like pulling the battery: no clean MQTT disconnect, so the broker
publishes the last will (online = false). That is the "robot lost power" test.
"""
import argparse
import asyncio
import json
import os
import random
import signal
import sys
import time
from pathlib import Path

import aiomqtt

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # run as a script from server/
from ashserver import contracts  # noqa: E402

FAILSAFE_S = 3.0   # same number the firmware will use (docs/backend-blueprint.md, section 6)


class FakeSensors:
    """Plausible slow-moving readings: the battery drains, temperature and humidity wander."""

    def __init__(self):
        self.battery_v, self.temp_c, self.humidity = 4.10, 29.0, 60.0

    def read(self):
        self.battery_v = max(3.3, self.battery_v - random.uniform(0.0, 0.002))
        self.temp_c += random.uniform(-0.1, 0.1)
        self.humidity = min(95.0, max(30.0, self.humidity + random.uniform(-0.5, 0.5)))
        return contracts.Telemetry(battery_v=round(self.battery_v, 3), temp_c=round(self.temp_c, 1),
                                   humidity=round(self.humidity, 1), gas_raw=random.randint(380, 430))


async def main(args):
    """Connect with a last will, announce online + IDLE, then publish telemetry and watch heartbeats."""
    topic = lambda suffix: contracts.robot_topic(args.id, suffix)   # noqa: E731
    will = aiomqtt.Will(topic("online"), contracts.Online(online=False).model_dump_json(), qos=1, retain=True)
    async with aiomqtt.Client(args.host, args.port, identifier=f"robot-{args.id}", will=will) as client:
        online = contracts.Online(online=True, ip="127.0.0.1", fw="fake-0.1")
        await client.publish(topic("online"), online.model_dump_json(), qos=1, retain=True)
        await client.publish(topic("state"), contracts.State(state="IDLE", ts=int(time.time())).model_dump_json(),
                             qos=1, retain=True)
        await client.subscribe(contracts.SERVER_HEARTBEAT)
        print(f"fake robot {args.id} online at {args.host}:{args.port}")
        last_beat = [time.monotonic()]
        await asyncio.gather(send_telemetry(client, topic("telemetry"), args.every),
                             watch_heartbeat(client, last_beat))


async def send_telemetry(client, topic, every_s):
    sensors = FakeSensors()
    while True:
        reading = sensors.read()
        await client.publish(topic, reading.model_dump_json(), qos=0)
        print("telemetry", json.dumps(reading.model_dump()))
        await asyncio.sleep(every_s)


async def watch_heartbeat(client, last_beat):
    async def failsafe():
        stopped = False
        while True:
            silent = time.monotonic() - last_beat[0]
            if silent > FAILSAFE_S and not stopped:
                print(f"FAILSAFE: no server heartbeat for {silent:.1f} s, a real robot would stop now")
            stopped = silent > FAILSAFE_S
            await asyncio.sleep(0.5)

    watcher = asyncio.create_task(failsafe())
    try:
        async for _ in client.messages:
            if time.monotonic() - last_beat[0] > FAILSAFE_S:
                print("server heartbeat back")
            last_beat[0] = time.monotonic()
    finally:
        watcher.cancel()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--id", default="fake-1", help="robot id: lowercase letters, digits, dashes")
    parser.add_argument("--every", type=float, default=2.0, help="seconds between telemetry messages")
    parser.add_argument("--host", default="localhost")
    parser.add_argument("--port", type=int, default=1883)
    args = parser.parse_args()
    if not contracts.ROBOT_ID.match(args.id):
        parser.error("--id must match " + contracts.ROBOT_ID.pattern)
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

    def power_loss(*_):
        # a normal exit would send MQTT DISCONNECT, and a clean disconnect cancels the last will
        print("power loss: the broker now publishes the last will (online = false)", flush=True)
        os._exit(1)

    signal.signal(signal.SIGINT, power_loss)
    asyncio.run(main(args))
