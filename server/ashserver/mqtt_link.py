"""MQTT link: the server's only connection to the broker. Decodes robot messages into the store, hands them
to listeners (the mission), sends the mission's commands, and sends the heartbeat the robot's failsafe waits for.

Where it sits
-------------
    robot ──▶ Mosquitto ──▶ run() ──apply_message()──▶ Store (robots, telemetry)
                         │                         └─▶ Link.received ──▶ listeners (mission runner), hub "flow"
                         ◀── Link.send (mission commands), heartbeat every Settings.heartbeat_s,
                             ashbot/server/online (retained + last will)

Why apply_message is a plain function: it holds every decode rule (topic check, JSON, payload model) and
can be tested with no broker. run() only connects, reconnects and hands messages to it.
Messages are a trust boundary: anything malformed is logged and dropped, never raised into the loop. A failed
database write is logged too, and the message still goes on to the mission.
Design: docs/backend-blueprint.md, sections 5, 6 and 9.
"""
import asyncio
import json
import logging
import sqlite3
import time
from dataclasses import dataclass, field

import aiomqtt
from pydantic import ValidationError

from . import contracts

log = logging.getLogger(__name__)
RECONNECT_S = (1, 2, 5, 10)   # backoff steps; stays at the last one while the broker is down


def alarm_text(robot_id, alarm):
    """The alert a node's alarm becomes, in plain words, naming the node ("Gas detected by a1b2c3 (reading 520)")."""
    if alarm.kind == "gas":
        reading = f" (reading {alarm.reading})" if alarm.reading is not None else ""
        return f"Gas detected by {robot_id}{reading}"
    reading = f" (reading {alarm.reading})" if alarm.reading is not None else ""
    down = f" for {alarm.seconds} s" if alarm.seconds is not None else ""
    parts = {"camera_fault": "the camera is not working", "sensor_fault": f"the gas sensor gives no believable reading{reading}",
             "wifi_fault": f"the Wi-Fi was down{down}", "server_fault": f"the link to the server was down{down}"}
    return f"{robot_id}: {parts[alarm.kind]}"


@dataclass
class Link:
    """The broker connection as the rest of the server sees it. connected / last_error are read by /api/status
    and written only by run(); listeners are called on the event loop with (robot_id, suffix, message)."""
    hub: object                                   # events.Hub: every message in and out becomes a "flow" event
    connected: bool = False
    last_error: str = ""
    client: aiomqtt.Client | None = None
    listeners: list = field(default_factory=list)

    async def send(self, robot_id, suffix, message):
        """Publish a server → robot command (QoS 1). Raises ConnectionError while the broker is down: the
        mission's ack timeout then stops the job, so a lost command can never leave the robot driving."""
        if self.client is None:
            raise ConnectionError("broker not connected")
        try:
            await self.client.publish(contracts.robot_topic(robot_id, suffix), message.model_dump_json(), qos=1)
        except aiomqtt.MqttError as error:   # the broker dropped before run() noticed: same meaning for the caller
            raise ConnectionError(f"broker connection lost: {error}") from error
        self.hub.flow("mqtt", "robot", suffix, robot=robot_id, payload=message.model_dump())

    def received(self, robot_id, suffix, message, alert=None):
        """A decoded robot message: show it (and the alert it raised, if any, at once), then hand it to each listener."""
        self.hub.flow("robot", "mqtt", suffix, robot=robot_id, payload=message.model_dump())
        if alert:
            self.hub.publish("alert", text=alert)   # the web app shows it at once (the store has it already)
        for listener in self.listeners:
            listener(robot_id, suffix, message)


def apply_message(store, topic, payload, now):
    """Decode one robot → server message and write what it says to the store.
    → (robot_id, topic suffix, payload model, alert text or None), or None when the message was dropped. The alert text
    is what the message raised (a node's alarm, a node going offline): it is already stored, and the caller shows it live."""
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
    alert = None
    try:
        alert = _save(store, robot_id, suffix, message, now)
    except sqlite3.Error as error:
        # A locked or full database must neither end the MQTT task (the server would look connected yet hear nothing,
        # and the heartbeat would stop) nor swallow the message: an ack the mission never sees aborts the job.
        log.error("could not store %s from %s, passing it on: %s", suffix, robot_id, error)
    return robot_id, suffix, message, alert


def _save(store, robot_id, suffix, message, now):
    """Write what one decoded robot message says to the store → the alert text it raised, or None."""
    if suffix == "telemetry":
        store.add_telemetry(robot_id, now, message.model_dump())
    elif suffix == "online":
        was_online = store.robot_online(robot_id)
        store.update_robot(robot_id, now, **message.model_dump(exclude_none=True))
        if was_online and not message.online:   # the broker's last will: power, Wi-Fi or the link to the broker was lost
            return _alert(store, now, f"{robot_id} went offline: its power, its Wi-Fi or its link to the server was lost")
    elif suffix == "state":
        store.update_robot(robot_id, now, state=message.state)
    elif suffix == "alarm":
        store.update_robot(robot_id, now)
        return _alert(store, now, alarm_text(robot_id, message))
    elif suffix == "health":
        store.set_health(robot_id, now, message.model_dump())
    else:
        store.update_robot(robot_id, now)   # event / ack: the mission acts on them; here they only mark the robot seen


def _alert(store, now, text):
    """Store an alert and hand its text back, so the caller can show it live."""
    store.add_alert(now, text)
    return text


async def run(settings, store, link):
    """Stay connected forever: subscribe to robot topics, apply each message, send heartbeats.
    Reconnects with backoff when the broker goes away. Cancel the task to stop."""
    attempt = 0
    while True:
        try:
            await _session(settings, store, link)
        except aiomqtt.MqttError as error:
            link.connected, link.last_error, link.client = False, str(error), None
            wait = RECONNECT_S[min(attempt, len(RECONNECT_S) - 1)]
            log.warning("broker %s:%s unreachable (%s), retry in %s s",
                        settings.broker_host, settings.broker_port, error, wait)
            attempt += 1
            await asyncio.sleep(wait)
        else:
            attempt = 0


async def _session(settings, store, link):
    offline = contracts.ServerOnline(online=False).model_dump_json()
    will = aiomqtt.Will(contracts.SERVER_ONLINE, offline, qos=1, retain=True)
    async with aiomqtt.Client(settings.broker_host, settings.broker_port, identifier="ashserver",
                              will=will) as client:
        await client.publish(contracts.SERVER_ONLINE, contracts.ServerOnline(online=True).model_dump_json(),
                             qos=1, retain=True)
        for suffix in contracts.ROBOT_TO_SERVER:
            await client.subscribe(contracts.robot_topic("+", suffix), qos=1)
        link.connected, link.last_error, link.client = True, "", client
        log.info("connected to broker %s:%s", settings.broker_host, settings.broker_port)
        beat = asyncio.create_task(_heartbeat(client, settings.heartbeat_s))
        try:
            async for message in client.messages:
                # the store blocks (sqlite3), so it runs in a worker thread, never on the loop
                decoded = await asyncio.to_thread(apply_message, store, message.topic.value, message.payload,
                                                  time.time())
                if decoded is not None:
                    link.received(*decoded)
        finally:
            beat.cancel()
            link.client = None


async def _heartbeat(client, every_s):
    while True:
        beat = contracts.Heartbeat(ts=int(time.time() * 1000))
        await client.publish(contracts.SERVER_HEARTBEAT, beat.model_dump_json(), qos=0)
        await asyncio.sleep(every_s)
