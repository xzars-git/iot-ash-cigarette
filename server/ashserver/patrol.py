"""Patrol: every N minutes the server checks the desk by itself, and either cleans it or raises an alert.

Where it sits
-------------
    Patrol.run (a task from main.py) ──every patrol_minutes──▶ check_once
        measure (the same one the mission uses: webcam + model, wakes a sleeping camera) ──▶ plan(...)
            "clean" ──▶ Runner.clean_now(robot, "auto")   (the mission and its safety rules take over, as for any job)
            "alert" ──▶ Store.add_alert + hub "alert"     (the owner decides)
            "skip"  ──▶ nothing

Why it is careful: a robot that starts moving while nobody watches is the one thing here that can surprise a person.
So a patrol never starts a job when the owner's last word was a stop, or the last job did not finish (it raises an alert
instead, and the next job a person starts and that finishes clears the way), and it measures again at the end of the
check, because a person may have pressed Clean now meanwhile. Off by default (Settings.patrol_minutes = 0).
"""
import asyncio
import logging
import time

log = logging.getLogger(__name__)


def plan(seen, last_result, clean):
    """What a patrol does with one measurement → (action, why): "clean", "alert" or "skip".
    `last_result` is how the newest job ended (None, "done", "stopped", "aborted"); `clean` is Settings.patrol_clean."""
    if seen.reason:
        return "skip", seen.reason   # marker lost, hand in view, scene moving: nothing can be said about the desk
    if not seen.targets:
        return "skip", "desk clean"
    if not clean:
        return "alert", "ash on the desk"
    if last_result in ("stopped", "aborted"):
        return "alert", f"ash on the desk, not cleaned by itself because the last job {last_result}"
    return "clean", ""


class Patrol:
    """settings: Settings; state: the app state (store, runner, link, vision, hub, checking); measure: async () → Observation."""

    def __init__(self, settings, state, measure):
        self.settings, self.state, self.measure = settings, state, measure
        self.next_ts = None   # when the next check is due (unix seconds), for the status line
        self.last = None      # {"ts", "action", "why"} of the newest check that looked at the desk
        self.alerted_after = None   # the newest job's id when the last alert went out: the same ash is not news again

    def info(self):
        """What /api/status shows, or None when patrol is off."""
        if self.settings.patrol_minutes <= 0:
            return None
        return {"minutes": self.settings.patrol_minutes, "clean": self.settings.patrol_clean,
                "next_ts": self.next_ts, "last": self.last}

    async def run(self):
        """Check every patrol_minutes, forever (the first check comes one interval after start). Cancel to stop."""
        interval = self.settings.patrol_minutes * 60
        while True:
            self.next_ts = time.time() + interval
            await asyncio.sleep(interval)
            self.next_ts = None   # the check runs now: the status line must not show a time that has passed
            try:
                await self.check_once()
            except Exception:
                log.exception("patrol check failed, carrying on")   # one bad check must not end the patrol

    def _free(self):
        """True when nothing else uses the robot, the camera or the model."""
        state = self.state
        return (state.runner.mission.phase == "IDLE" and not state.vision.reason and state.link.connected
                and not state.checking)

    async def check_once(self):
        """One patrol check → "busy" (not free, nothing was done), "skip", "alert" or "clean"."""
        state = self.state
        robot = await asyncio.to_thread(state.store.online_robot_id)
        if robot is None or not self._free():
            return "busy"
        seen = await self.measure()
        if not self._free():   # a person pressed Clean now, or a photo came in, while the camera looked
            return "busy"
        jobs = await asyncio.to_thread(state.store.jobs, 1)
        newest = jobs[0] if jobs else None
        action, why = plan(seen, newest["result"] if newest else None, self.settings.patrol_clean)
        if action == "clean":
            state.runner.clean_now(robot, "auto")
        if action == "alert":
            await self._alert(why, newest["id"] if newest else 0)
        else:
            self.alerted_after = None   # clean desk or a job started: new ash will be news again
        self.last = {"ts": time.time(), "action": action, "why": why}
        return action

    async def _alert(self, why, after_job):
        """Raise the alert, once per stretch of the same ash: ash that stays while nothing else happens (no job, no clean
        desk in between) would otherwise be reported every check, all night."""
        if self.alerted_after == after_job:
            return
        self.alerted_after = after_job
        text = f"Patrol: {why}"
        await asyncio.to_thread(self.state.store.add_alert, time.time(), text)
        self.state.hub.publish("alert", text=text)
