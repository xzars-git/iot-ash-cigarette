/**
 * Demo mode (open the app with ?demo): a scripted cleaning job, shaped on the first real live job (2026-12-19:
 * ash 23.6 cm away at -133°, a 15 cm step, a 3.7 cm step, a sweep, "desk clean"), as the same /ws events the server
 * sends. It runs through the same reducer, so the page cannot tell it from a live job.
 * Why: to show the Simulation anywhere (no webcam, broker or server) and to test the 3D view on a PC without them.
 *
 * Data flow: demoJob() ──timed events──▶ useLive (demo branch) ──dispatch──▶ state/live.ts
 */
import type { LiveEvent, Phase } from "../api/types";

export interface DemoItem {
  atMs: number; // from the start of the job
  event: LiveEvent;
}

const ROBOT = "sim-1";
const ASH = { x: 23.6 * Math.cos((-133 * Math.PI) / 180), y: 23.6 * Math.sin((-133 * Math.PI) / 180) };
const TURN_DEG_S = 60;
const DRIVE_CM_S = 5;
const FRAME_MS = 100;
// server/ashserver/mission/rules.py, from the turning centre: the ash is swept just past the dustpan lip
const SWEEP_AT_CM = 12;
const REACH_CM = 12.5;

/** Builds the timeline step by step; `t` only moves forward, so items come out sorted. */
class Timeline {
  items: DemoItem[] = [];
  t = 0;
  pose = { x: 0, y: 0, heading: 0 };
  swept: [number, number][] = [];
  phase: Phase = "IDLE";

  constructor(readonly job: number) {}

  add(event: LiveEvent, waitMs = 0) {
    this.items.push({ atMs: this.t, event });
    this.t += waitMs;
  }

  flow(source: string, target: string, label: string, payload?: Record<string, unknown>, waitMs = 60) {
    this.add({ type: "flow", ts: this.t / 1000, source, target, label, robot: ROBOT, payload }, waitMs);
  }

  phaseTo(phase: Phase, reason: string, steps: number) {
    this.add({ type: "state", ts: this.t / 1000, previous: this.phase, phase, reason, job_id: this.job, robot_id: ROBOT, steps });
    this.phase = phase;
  }

  /** A command leaves the mission for the MQTT link, then the robot (the real runner + mqtt_link do the same two). */
  command(label: string, payload: Record<string, unknown>) {
    this.flow("mission", "mqtt", label, payload, 30);
    this.flow("mqtt", "robot", label, payload);
  }

  robotState(state: string) {
    this.flow("robot", "mqtt", "state", { state });
  }

  /** The measurement: what the webcam sees from the virtual robot's pose (the real server's SimVision maths). */
  measure() {
    this.flow("mission", "vision", "measure", undefined, 900);
    const cleaned = this.swept.some(([x, y]) => Math.hypot(ASH.x - x, ASH.y - y) <= 5);
    const h = (this.pose.heading * Math.PI) / 180;
    const dx = ASH.x - this.pose.x, dy = ASH.y - this.pose.y;
    const forward = dx * Math.cos(h) + dy * Math.sin(h), left = -dx * Math.sin(h) + dy * Math.cos(h);
    const targets = cleaned ? [] : [{ forward_cm: forward, left_cm: left, turn_deg: (Math.atan2(left, forward) * 180) / Math.PI,
      dist_cm: Math.hypot(forward, left), conf: 0.81, cover: [[forward, left] as [number, number]] }];
    this.add({ type: "world", ts: this.t / 1000, ...this.pose, swept: [...this.swept],
      ash: [{ x: ASH.x, y: ASH.y, conf: 0.81, cleaned }] });
    this.add({ type: "observation", ts: this.t / 1000, still: true, marker_seen: true, reason: "", patches: 1, targets });
    this.flow("vision", "mission", `${targets.length} targets`, undefined, 120);
    return targets[0];
  }

  /** Turn or drive at robot speed, one pose event per frame, like sim/robot.py. */
  move(seconds: number, turnDeg: number, driveCm: number, state: string) {
    const frames = Math.max(1, Math.round((seconds * 1000) / FRAME_MS));
    for (let i = 0; i < frames; i++) {
      this.pose.heading += turnDeg / frames;
      const h = (this.pose.heading * Math.PI) / 180;
      this.pose.x += (driveCm / frames) * Math.cos(h);
      this.pose.y += (driveCm / frames) * Math.sin(h);
      this.add({ type: "pose", ts: this.t / 1000, robot: ROBOT, state, ...this.pose, swept: [...this.swept] }, FRAME_MS);
    }
  }
}

/** One full job, as the real mission would run it (rules.py: 15 cm steps, the ash brought SWEEP_AT_CM ahead). */
export function demoJob(job: number): DemoItem[] {
  const line = new Timeline(job);
  line.add({ type: "job", ts: 0, id: job, robot: ROBOT, result: null, reason: "" });
  line.phaseTo("LOCATING", "clean now", 0);
  for (let step = 1; step <= 6; step++) {
    const target = line.measure();
    if (!target) break;
    const cmd_id = 1797684762998 + step;
    if (target.dist_cm <= REACH_CM) {
      line.command("cmd/sweep", { cmd_id });
      line.phaseTo("SWEEPING", "ash reached: sweep", step);
      line.robotState("SWEEPING");
      line.move(3, 0, 0, "SWEEPING");
      line.swept.push([line.pose.x + SWEEP_AT_CM * Math.cos((line.pose.heading * Math.PI) / 180),
        line.pose.y + SWEEP_AT_CM * Math.sin((line.pose.heading * Math.PI) / 180)]);
    } else {
      const turn = Math.round(target.turn_deg * 10) / 10, drive = Math.round(Math.min(15, target.dist_cm - SWEEP_AT_CM) * 10) / 10;
      line.command("cmd/goto", { cmd_id, turn_deg: turn, dist_cm: drive });
      line.phaseTo("DRIVING", `turn ${turn.toFixed(0)}°, drive ${drive.toFixed(1)} cm`, step);
      line.robotState("TURNING");
      line.move(Math.abs(turn) / TURN_DEG_S, turn, 0, "TURNING");
      line.robotState("DRIVING");
      line.move(drive / DRIVE_CM_S, 0, drive, "DRIVING");
    }
    line.flow("robot", "mqtt", "ack", { cmd_id, result: "done" });
    line.phaseTo("LOCATING", "step done", step);
    line.robotState("IDLE");
  }
  line.add({ type: "job", ts: line.t / 1000, id: job, robot: ROBOT, result: "done", reason: "desk clean",
    ash_found: 1, ash_left: 0, sweeps: line.swept.length, has_photo: false }); // demo: one ash spot, no webcam, so no picture
  line.phaseTo("IDLE", "desk clean", 0);
  return line.items;
}
