"""MQTT link: the server's only connection to the broker. Decodes robot messages into the store and sends
the server heartbeat the robot's failsafe waits for.

Where it sits
-------------
    robot ──▶ Mosquitto ──▶ run() ──apply_message()──▶ Store (robots, telemetry)
                         ◀── heartbeat every Settings.heartbeat_s, ashbot/server/online (retained + last will)

Why apply_message is a plain function: it holds every decode rule (topic check, JSON, payload model) and
can be tested with no broker. run() only connects, reconnects and hands messages to it.
Messages are a trust boundary: anything malformed is logged and dropped, never raised into the loop.
Design: docs/backend-blueprint.md, sections 5, 6 and 9.
"""
import asyncio
import json
import logging
import time
from dataclasses import dataclass

import aiomqtt
from pydantic import ValidationError

from . import contracts

log = logging.getLogger(__name__)
RECONNECT_S = (1, 2, 5, 10)   # backoff steps; stays at the last one while the broker is down


@dataclass
class LinkStatus:
    """Read by /api/status. Written only by run()."""
    connected: bool = False
    last_error: str = ""


def apply_message(store, topic, payload, now):
    """Decode one robot → server message and write what it says to the store.
    → the topic suffix it handled ("telemetry", ...), or None when the message was dropped."""
    parsed = contracts.parse_topic(topic)
    if topic == contracts.SERVER_ONLINE:
        return None   # our own retained message: ashbot/+/online matches it, nothing to store
    if parsed is None:
        log.warning("dropped message on unknown topic %s", topic)
        return None
    robot_id, suffix = parsed
    try:
        message = contracts.ROBOT_TO_SERVER[suffix].model_validate(json.loads(payload))
    except (json.JSONDecodeError, UnicodeDecodeError, ValidationError) as error:
        log.warning("dropped bad %s from %s: %s", suffix, robot_id, error)
        return None
    if suffix == "telemetry":
        store.add_telemetry(robot_id, now, message.model_dump())
    elif suffix == "online":
        store.update_robot(robot_id, now, **message.model_dump(exclude_none=True))
    elif suffix == "state":
        store.update_robot(robot_id, now, state=message.state)
    else:
        # event / ack go to the mission runner (build step 4); until then they only mark the robot seen
        store.update_robot(robot_id, now)
        log.info("%s from %s: %s", suffix, robot_id, message.model_dump())
    return suffix


async def run(settings, store, status):
    """Stay connected forever: subscribe to robot topics, apply each message, send heartbeats.
    Reconnects with backoff when the broker goes away. Cancel the task to stop."""
    attempt = 0
    while True:
        try:
            await _session(settings, store, status)
        except aiomqtt.MqttError as error:
            status.connected, status.last_error = False, str(error)
            wait = RECONNECT_S[min(attempt, len(RECONNECT_S) - 1)]
            log.warning("broker %s:%s unreachable (%s), retry in %s s",
                        settings.broker_host, settings.broker_port, error, wait)
            attempt += 1
            await asyncio.sleep(wait)
        else:
            attempt = 0


async def _session(settings, store, status):
    offline = contracts.ServerOnline(online=False).model_dump_json()
    will = aiomqtt.Will(contracts.SERVER_ONLINE, offline, qos=1, retain=True)
    async with aiomqtt.Client(settings.broker_host, settings.broker_port, identifier="ashserver",
                              will=will) as client:
        await client.publish(contracts.SERVER_ONLINE, contracts.ServerOnline(online=True).model_dump_json(),
                             qos=1, retain=True)
        for suffix in contracts.ROBOT_TO_SERVER:
            await client.subscribe(contracts.robot_topic("+", suffix), qos=1)
        status.connected, status.last_error = True, ""
        log.info("connected to broker %s:%s", settings.broker_host, settings.broker_port)
        beat = asyncio.create_task(_heartbeat(client, settings.heartbeat_s))
        try:
            async for message in client.messages:
                # the store blocks (sqlite3), so it runs in a worker thread, never on the loop
                await asyncio.to_thread(apply_message, store, message.topic.value, message.payload, time.time())
        finally:
            beat.cancel()


async def _heartbeat(client, every_s):
    while True:
        beat = contracts.Heartbeat(ts=int(time.time() * 1000))
        await client.publish(contracts.SERVER_HEARTBEAT, beat.model_dump_json(), qos=0)
        await asyncio.sleep(every_s)
