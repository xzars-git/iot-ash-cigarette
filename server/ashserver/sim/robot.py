"""The virtual robot: speaks the real MQTT contract as its own client, so the server cannot tell it from the
firmware. Simulation only (ASH_SIM=1), started by main.py next to the server.

Where it sits
-------------
    mission ──Link.send──▶ Mosquitto ──cmd/goto, cmd/sweep, cmd/stop──▶ run() ──▶ SimRobot.command
                                     ◀── online (retained + last will), state, ack, telemetry ──┘
    SimRobot moves sim.world.World at robot speed, ~10 frames a second, and reports each frame to the hub
    ("pose"), so the 3D view moves smoothly while the server only hears what the firmware would say.

It keeps the firmware's rules: an already-done cmd_id is ignored (QoS 1 can deliver twice), and it stops
when the server heartbeat is silent for FAILSAFE_S.
"""
import asyncio
import logging
import random
import time

import aiomqtt
from pydantic import ValidationError

from .. import contracts

log = logging.getLogger(__name__)
FAILSAFE_S = 3.0   # same number as the firmware (docs/backend-blueprint.md, section 6)
TELEMETRY_S = 2.0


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


class Failsafe(Exception):
    """The server heartbeat went silent: stop like the firmware would."""


class SimRobot:
    """Executes commands on the World. publish: async (suffix, payload model), set by the transport.
    Speeds are a small robot's (~5 cm/s, ~60°/s), so a step takes as long as on the real one."""

    def __init__(self, world, hub, robot_id="sim-1", speed_cm_s=5.0, turn_deg_s=60.0, sweep_s=3.0, frame_s=0.1,
                 failsafe_s=FAILSAFE_S):
        self.world, self.hub, self.robot_id = world, hub, robot_id
        self.speed_cm_s, self.turn_deg_s, self.sweep_s, self.frame_s = speed_cm_s, turn_deg_s, sweep_s, frame_s
        self.failsafe_s, self.last_beat = failsafe_s, time.monotonic()
        self.publish = None
        self.state, self.done_ids, self.motion = "IDLE", set(), None

    def heartbeat(self):
        self.last_beat = time.monotonic()

    async def command(self, suffix, message):
        """One decoded server → robot command."""
        if suffix == "cmd/stop":
            self.stop_moving()
            await self.set_state("IDLE")
            return
        if message.cmd_id in self.done_ids:
            return
        self.done_ids.add(message.cmd_id)
        self.stop_moving()
        self.motion = asyncio.create_task(self._run(suffix, message))

    async def set_state(self, state):
        self.state = state
        await self.publish("state", contracts.State(state=state, ts=int(time.time())))
        self._report()

    async def _run(self, suffix, message):
        try:
            try:
                if suffix == "cmd/goto":
                    await self.set_state("TURNING")
                    await self._move(abs(message.turn_deg) / self.turn_deg_s, turn=message.turn_deg)
                    await self.set_state("DRIVING")
                    await self._move(message.dist_cm / self.speed_cm_s, drive=message.dist_cm)
                else:
                    await self.set_state("SWEEPING")
                    await self._move(self.sweep_s)
                    self.world.sweep()
                await self.publish("ack", contracts.Ack(cmd_id=message.cmd_id, result="done"))
                await self.set_state("IDLE")
            except Failsafe:
                log.warning("sim robot: no server heartbeat for %.0f s, stopped", self.failsafe_s)
                await self.set_state("IDLE")
        except aiomqtt.MqttError as error:   # also from the failsafe's own report: the broker may be the cause
            log.warning("sim robot lost the broker mid-command: %s", error)

    async def _move(self, duration_s, turn=0.0, drive=0.0):
        """Turn or drive over duration_s in frames, like the motors would; checks the failsafe every frame."""
        frames = max(1, round(duration_s / self.frame_s))
        for _ in range(frames):
            if time.monotonic() - self.last_beat > self.failsafe_s:
                raise Failsafe
            await asyncio.sleep(duration_s / frames)
            self.world.heading = (self.world.heading + turn / frames + 180) % 360 - 180
            self.world.x, self.world.y = self.world.ahead(drive / frames)
            self._report()

    def _report(self):
        self.hub.publish("pose", robot=self.robot_id, state=self.state, **self.world.snapshot())

    def stop_moving(self):
        if self.motion is not None and not self.motion.done():
            self.motion.cancel()


async def run(settings, robot):
    """Keep the virtual robot connected to the broker (like the firmware's Wi-Fi + MQTT loop). Cancel to stop."""
    while True:
        try:
            await _session(settings, robot)
        except aiomqtt.MqttError as error:
            log.warning("sim robot: broker unreachable (%s), retry in 2 s", error)
            await asyncio.sleep(2)


async def _session(settings, robot):
    topic = lambda suffix: contracts.robot_topic(robot.robot_id, suffix)   # noqa: E731
    will = aiomqtt.Will(topic("online"), contracts.Online(online=False).model_dump_json(), qos=1, retain=True)
    async with aiomqtt.Client(settings.broker_host, settings.broker_port, identifier=f"robot-{robot.robot_id}",
                              will=will) as client:
        async def publish(suffix, message):
            # the contract: online and state are retained; telemetry is QoS 0 (a lost reading does not matter)
            await client.publish(topic(suffix), message.model_dump_json(), qos=0 if suffix == "telemetry" else 1,
                                 retain=suffix in ("online", "state"))

        robot.publish = publish
        await publish("online", contracts.Online(online=True, ip="127.0.0.1", fw="sim-0.1"))
        await robot.set_state("IDLE")
        await client.subscribe(topic("cmd/#"), qos=1)
        await client.subscribe(contracts.SERVER_HEARTBEAT)
        telemetry = asyncio.create_task(_telemetry(publish))
        try:
            async for message in client.messages:
                await _deliver(robot, message.topic.value, message.payload)
        finally:
            telemetry.cancel()
            robot.stop_moving()   # like the firmware losing MQTT: stop, and nothing left to report through
            robot.publish = None


async def _deliver(robot, topic, payload):
    if topic == contracts.SERVER_HEARTBEAT:
        robot.heartbeat()
        return
    suffix = topic.split("/", 2)[2]
    try:
        message = contracts.SERVER_TO_ROBOT[suffix].model_validate_json(payload)
    except (KeyError, ValidationError) as error:
        log.warning("sim robot dropped %s: %s", topic, error)
        return
    await robot.command(suffix, message)


async def _telemetry(publish):
    sensors = FakeSensors()
    while True:
        await publish("telemetry", sensors.read())
        await asyncio.sleep(TELEMETRY_S)
