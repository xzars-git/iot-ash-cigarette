"""Mission state machine: PURE step(mission, event) → (mission, effects). No I/O, no clock, no globals.

Where it sits
-------------
    API "Clean now" / "Stop", vision Observations, robot acks and events, a 1 s tick
        ──▶ runner.py puts them on one queue ──▶ step() ──▶ effects ──▶ runner carries them out:
            Measure → vision, Send → MQTT, BeginJob / EndJob → store, every phase change → job_events + /ws

Phases: IDLE → LOCATING → DRIVING or SWEEPING → (ack) → LOCATING → ... → desk clean → IDLE.
A goto of at most rules.NUDGE_CM goes straight to SWEEPING on its ack (the ash is then at the dustpan): no new measurement.
PAUSED is LOCATING while the measurement is unusable (marker lost, hand in view); it gives up after 30 s.
Why pure: each safety rule in docs/backend-blueprint.md section 9 is then a plain test (tests/test_mission.py),
and the runner, the only part with I/O, stays thin. It is also the only part that ever sends a command.
"""
from dataclasses import dataclass, replace

from .. import contracts
from . import rules

ACTIVE = ("LOCATING", "DRIVING", "SWEEPING", "PAUSED")


@dataclass(frozen=True)
class Mission:
    """The whole mission state. reason says why the last change happened (shown in the story log)."""
    phase: str = "IDLE"
    cmd_id: int | None = None          # the command waiting for its ack
    sent_at: float = 0.0
    paused_since: float | None = None
    steps: int = 0
    failures: int = 0                  # failed steps in a row
    sweep_next: bool = False           # the goto in flight leaves the ash at the dustpan: sweep when it is done, no new measurement
    reason: str = ""


# ---- events (in) ----
@dataclass(frozen=True)
class CleanNow:
    ts: float
    trigger: str = "manual"            # what asked for the job: "manual" (the button) or "phone" (after a photo check)


@dataclass(frozen=True)
class StopPressed:
    ts: float


@dataclass(frozen=True)
class Measured:
    observation: object                # vision.service.Observation (or the sim's), read by attribute only


@dataclass(frozen=True)
class Acked:
    ack: contracts.Ack
    ts: float


@dataclass(frozen=True)
class RobotProblem:
    what: str                          # "offline", or an Event type: "edge", "lifted", "tipped"
    ts: float


@dataclass(frozen=True)
class Tick:
    ts: float


# ---- effects (out) ----
@dataclass(frozen=True)
class Measure:
    delay_s: float = 0.0


@dataclass(frozen=True)
class Send:
    suffix: str                        # topic after ashbot/{id}/, e.g. "cmd/goto"
    message: contracts.Payload


@dataclass(frozen=True)
class BeginJob:
    trigger: str = "manual"            # stored with the job


@dataclass(frozen=True)
class EndJob:
    result: str                        # "done", "aborted" or "stopped"
    reason: str


def step(mission, event):
    """One event → (new mission, effects to carry out, in order)."""
    return HANDLERS[type(event)](mission, event)


def _clean_now(mission, event):
    if mission.phase != "IDLE":
        return mission, []
    return Mission(phase="LOCATING", reason="clean now"), [BeginJob(event.trigger), Measure()]


def _stop_pressed(mission, event):
    stop = _stop(event.ts, "stop pressed")   # always sent, even when idle: the button must never be ignored
    if mission.phase == "IDLE":
        return mission, [stop]
    return _end("stopped", "stop pressed", stop)


def _measured(mission, event):
    seen = event.observation
    if mission.phase not in ("LOCATING", "PAUSED"):
        return mission, []                   # a late result after a stop: nothing waits for it
    if seen.reason:
        since = mission.paused_since if mission.paused_since is not None else seen.ts
        if seen.ts - since > rules.PAUSE_LIMIT_S:
            return _end("aborted", f"paused too long: {seen.reason}")
        return replace(mission, phase="PAUSED", paused_since=since, reason=seen.reason), [Measure(rules.RETRY_S)]
    if not seen.targets:
        return _end("done", "desk clean")
    if mission.steps >= rules.MAX_STEPS:
        return _end("aborted", f"{rules.MAX_STEPS} steps without finishing")
    return _command(mission, seen.targets[0], seen.ts)


def _command(mission, target, ts):
    """Send the next step towards the nearest target and wait for its ack."""
    cmd_id = int(ts * 1000)
    command = rules.next_command(target)
    if command[0] == "sweep":
        phase, send, reason = "SWEEPING", Send("cmd/sweep", contracts.Sweep(cmd_id=cmd_id)), "ash reached: sweep"
    else:
        _, turn_deg, dist_cm = command
        goto = contracts.Goto(cmd_id=cmd_id, turn_deg=turn_deg, dist_cm=dist_cm)
        phase, send, reason = "DRIVING", Send("cmd/goto", goto), f"turn {turn_deg:+.0f}°, drive {dist_cm:.1f} cm"
    nudge = command[0] == "goto" and 0 < rules.NUDGE_CM and command[2] <= rules.NUDGE_CM
    return replace(mission, phase=phase, cmd_id=cmd_id, sent_at=ts, paused_since=None, steps=mission.steps + 1,
                   sweep_next=nudge, reason=reason), [send]


def _acked(mission, event):
    ack = event.ack
    if mission.cmd_id is None or ack.cmd_id != mission.cmd_id:
        return mission, []                   # a duplicate (QoS 1) or an ack for a command already given up on
    if ack.result == "edge":
        return _end("aborted", "robot found a desk edge")
    failures = 0 if ack.result == "done" else mission.failures + 1
    if failures >= rules.MAX_FAILURES:
        return _end("aborted", f"{failures} failed steps in a row ({ack.result})")
    if ack.result == "done" and mission.sweep_next and mission.steps < rules.MAX_STEPS:   # at the cap: measure, and end the job
        return _sweep_now(mission, event.ts)
    reason = "step done" if ack.result == "done" else f"step {ack.result}, trying again"
    return replace(mission, phase="LOCATING", cmd_id=None, failures=failures, sweep_next=False, reason=reason), [Measure()]


def _sweep_now(mission, ts):
    """The nudge is done and the ash is at the dustpan: sweep without measuring again. The id is always above the goto's, so a
    repeated copy of the goto's ack can never pass for the sweep's."""
    cmd_id = max(int(ts * 1000), mission.cmd_id + 1)
    return replace(mission, phase="SWEEPING", cmd_id=cmd_id, sent_at=ts, failures=0, steps=mission.steps + 1,
                   sweep_next=False, reason="ash in place: sweep"), [Send("cmd/sweep", contracts.Sweep(cmd_id=cmd_id))]


def _robot_problem(mission, event):
    if mission.phase == "IDLE":
        return mission, []
    # the robot stops itself on an edge or a lift; the stop is a second line, harmless if it already stopped
    return _end("aborted", f"robot {event.what}", _stop(event.ts, f"robot {event.what}"))


def _tick(mission, event):
    if mission.cmd_id is None or event.ts - mission.sent_at <= rules.ACK_TIMEOUT_S:
        return mission, []
    reason = f"no ack in {rules.ACK_TIMEOUT_S:.0f} s"
    return _end("aborted", reason, _stop(event.ts, reason))


def _stop(ts, reason):
    return Send("cmd/stop", contracts.Stop(cmd_id=int(ts * 1000), reason=reason))


def _end(result, reason, *first):
    """Back to IDLE; the job ends after any effects that must go out first (a stop)."""
    return Mission(reason=reason), [*first, EndJob(result, reason)]


HANDLERS = {CleanNow: _clean_now, StopPressed: _stop_pressed, Measured: _measured, Acked: _acked,
            RobotProblem: _robot_problem, Tick: _tick}
