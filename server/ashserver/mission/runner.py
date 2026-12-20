"""Mission runner: the imperative shell around machine.step. One asyncio task, one queue, one owner of the
mission state, so no locks. It is the only part of the server that sends commands to the robot.

Where it sits
-------------
    API (clean_now, stop) ─┐
    Link listener (ack, robot event, offline) ─┼─▶ queue ─▶ step() ─▶ effects:
    1 s ticker (ack timeout) ─┘                                       Measure → vision (worker thread) → queue
                                                                      Send    → Link.send → MQTT
                                                                      BeginJob / EndJob → Store, alerts
    every mission change ─▶ Store.add_job_event + hub "state" ─▶ /ws
    each good measurement ─▶ the job's result: ash found (first), ash left (last), the photo (first)

Why measurements run as separate tasks: a measurement takes ~1 s, and a Stop pressed meanwhile must be handled
at once. Its result comes back through the queue as a Measured event, and the machine ignores a result that
arrives after the job ended.
"""
import asyncio
import dataclasses
import logging
import time

from ..vision.service import Observation
from .machine import (Acked, BeginJob, CleanNow, EndJob, Measure, Measured, Mission, RobotProblem, Send,
                      StopPressed, Tick, step)

log = logging.getLogger(__name__)
TICK_S = 1.0
MEASURE_TIMEOUT_S = 10.0   # a normal measurement takes ~1 s; longer means the camera or model is stuck


class Runner:
    """store: Store; hub: events.Hub; link: mqtt_link.Link; measure: async () → Observation (vision or the sim);
    photo: async () → JPEG bytes or None, the webcam picture for the job's result (None: no pictures)."""

    def __init__(self, store, hub, link, measure, photo=None):
        self.store, self.hub, self.link, self.measure, self.photo = store, hub, link, measure, photo
        self.mission = Mission()
        self.robot_id = self.job_id = self.last_observation = None
        self.ash_found = self.ash_left = None   # this job's result so far (see _count)
        self.sweeps, self.has_photo = 0, False
        self.queue = asyncio.Queue()
        self.measuring = set()   # running measurement tasks, kept so they are not garbage-collected mid-run
        self.unsent_stop = None  # a stop the broker did not take: resent every tick until it goes out

    # ---- inputs (called on the event loop) ----
    def clean_now(self, robot_id, trigger="manual"):
        """Start a job with this robot; ignored by the machine while a job runs. trigger travels in the event to the job."""
        if self.mission.phase == "IDLE":
            self.robot_id = robot_id
        self.queue.put_nowait(CleanNow(time.time(), trigger))

    def stop(self, robot_id):
        """Stop at once: always sent, even when idle (to this robot, unless a job runs with another)."""
        if self.mission.phase == "IDLE":
            self.robot_id = robot_id
        self.queue.put_nowait(StopPressed(time.time()))

    def on_robot_message(self, robot_id, suffix, message):
        """Link listener: turn this robot's acks, events and going offline into mission events."""
        if robot_id != self.robot_id:
            return
        now = time.time()
        if suffix == "ack":
            self.queue.put_nowait(Acked(message, now))
        elif suffix == "event":
            self.queue.put_nowait(RobotProblem(message.type, now))
        elif suffix == "online" and not message.online:
            self.queue.put_nowait(RobotProblem("offline", now))

    def snapshot(self):
        """What /api/status shows about the mission."""
        return {"phase": self.mission.phase, "reason": self.mission.reason, "job_id": self.job_id,
                "robot_id": self.robot_id, "steps": self.mission.steps}

    # ---- the loop ----
    async def run(self):
        """Handle events forever. Cancel the task to stop."""
        ticker = asyncio.create_task(self._tick())
        try:
            while True:
                await self.handle(await self.queue.get())
        finally:
            ticker.cancel()
            for task in self.measuring:
                task.cancel()

    async def handle(self, event):
        """One event through the machine; carry out its effects, then record the change."""
        before = self.mission
        self.mission, effects = step(before, event)
        for effect in effects:
            await self._safely(self._carry_out(effect))
        if self.mission is not before:   # handlers return the same object when they ignore an event
            await self._safely(self._record(before))
        if self.mission.phase == "IDLE":
            self.job_id = None

    async def _safely(self, work):
        """Run one effect; log a failure instead of raising. A locked database must not kill the runner, or no
        Stop could ever be sent again (blueprint section 9: "the mission does not stop for a failed write")."""
        try:
            await work
        except Exception:
            log.exception("mission effect failed, carrying on")

    async def _carry_out(self, effect):
        if isinstance(effect, Measure):
            task = asyncio.create_task(self._measure(effect.delay_s))
            self.measuring.add(task)
            task.add_done_callback(self.measuring.discard)
        elif isinstance(effect, Send):
            await self._send(effect)
        elif isinstance(effect, BeginJob):
            self.ash_found = self.ash_left = None
            self.sweeps, self.has_photo = 0, False
            self.job_id = await asyncio.to_thread(self.store.start_job, self.robot_id, time.time(), effect.trigger)
            self.hub.publish("job", id=self.job_id, robot=self.robot_id, result=None, reason="")
        elif isinstance(effect, EndJob):
            await self._end_job(effect)

    async def _send(self, effect):
        self.hub.flow("mission", "mqtt", effect.suffix, payload=effect.message.model_dump())
        try:
            await self.link.send(self.robot_id, effect.suffix, effect.message)
        except ConnectionError as error:
            # a lost goto or sweep needs nothing: no ack comes, so the ack timeout aborts the job and sends a stop.
            # A lost stop has no such second chance (the machine is already IDLE), so it is kept and resent.
            log.warning("could not send %s: %s", effect.suffix, error)
            if effect.suffix == "cmd/stop":
                self.unsent_stop = effect
            return
        if effect.suffix == "cmd/stop":
            self.unsent_stop = None
        elif effect.suffix == "cmd/sweep":
            self.sweeps += 1

    async def _end_job(self, effect):
        for task in self.measuring:
            task.cancel()   # a late result must not walk into the next job
        now = time.time()
        result = {"ash_found": self.ash_found, "ash_left": self.ash_left, "sweeps": self.sweeps}
        await asyncio.to_thread(self.store.end_job, self.job_id, now, effect.result, effect.reason, **result)
        if effect.result != "done":
            text = f"job {self.job_id} {effect.result}: {effect.reason}"
            await asyncio.to_thread(self.store.add_alert, now, text)
            self.hub.publish("alert", text=text)
        self.hub.publish("job", id=self.job_id, robot=self.robot_id, result=effect.result, reason=effect.reason,
                         has_photo=self.has_photo, **result)

    async def _count(self, seen):
        """A good measurement during a job: the first sets ash found and takes the photo, every one sets ash left.
        Bad ones (hand in view, marker lost) say nothing about the desk, so they do not count."""
        if self.job_id is None or seen.reason:
            return
        self.ash_left = len(seen.targets)
        if self.ash_found is None:
            self.ash_found = self.ash_left
            jpeg = await self.photo() if self.photo else None
            if jpeg:
                await asyncio.to_thread(self.store.set_job_photo, self.job_id, jpeg)
                self.has_photo = True

    async def _record(self, before):
        mission = self.mission
        if self.job_id is not None:
            await asyncio.to_thread(self.store.add_job_event, self.job_id, time.time(), before.phase,
                                    mission.phase, mission.reason)
        self.hub.publish("state", previous=before.phase, **self.snapshot())

    async def _measure(self, delay_s):
        await asyncio.sleep(delay_s)
        self.hub.flow("mission", "vision", "measure")
        try:
            seen = await asyncio.wait_for(self.measure(), MEASURE_TIMEOUT_S)
        except asyncio.TimeoutError:   # a stuck camera read: the job pauses, then aborts after the pause limit
            seen = Observation(time.time(), False, False, (), (), f"vision timed out after {MEASURE_TIMEOUT_S:.0f} s")
        except Exception as error:   # a model or camera crash must pause the job, not kill the runner
            log.exception("measurement failed")
            seen = Observation(time.time(), False, False, (), (), f"vision error: {error}")
        self.last_observation = seen
        await self._safely(self._count(seen))   # before Measured: the step that ends the job must see this count
        self.hub.publish("observation", **describe(seen))
        self.hub.flow("vision", "mission", seen.reason or f"{len(seen.targets)} targets")
        self.queue.put_nowait(Measured(seen))

    async def _tick(self):
        while True:
            await asyncio.sleep(TICK_S)
            if self.unsent_stop is not None:
                await self._safely(self._send(self.unsent_stop))
            self.queue.put_nowait(Tick(time.time()))


def describe(seen):
    """An Observation as JSON for /ws: the patch outlines stay on the server, the web app needs the targets."""
    return {"still": seen.still, "marker_seen": seen.marker_seen, "reason": seen.reason,
            "patches": len(seen.patches_px), "targets": [dataclasses.asdict(t) for t in seen.targets]}
