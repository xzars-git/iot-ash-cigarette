/**
 * Plays the demo (script.ts) in a loop: a healthy status, telemetry every 2 s, and a job every ~20 s, each event
 * dispatched at its scripted time. Only used when the app is opened with ?demo (see useLive).
 */
import type { Status } from "../api/types";
import type { Action } from "../state/live";
import { demoJob } from "./script";

const PAUSE_BETWEEN_JOBS_MS = 6000;
const TELEMETRY_MS = 2000;

export const isDemo = () => new URLSearchParams(window.location.search).has("demo");

function demoStatus(): Status {
  return {
    server_time: Date.now() / 1000, sim: true, broker: { connected: true, error: "" }, vision: { ok: true, reason: "" },
    mission: { phase: "IDLE", reason: "", job_id: null, robot_id: "sim-1", steps: 0 },
    patrol: { minutes: 15, clean: true, next_ts: null, last: null },
    robots: [{ id: "sim-1", online: true, state: "IDLE", ip: "127.0.0.1", fw: "sim-0.1", last_seen: Date.now() / 1000, telemetry: null, health: null }],
  };
}

/** Starts the loop; returns a function that stops it. */
export function playDemo(dispatch: (action: Action) => void): () => void {
  const timers = new Set<number>();
  const later = (ms: number, run: () => void) => {
    const id = window.setTimeout(() => { timers.delete(id); run(); }, ms);
    timers.add(id);
  };
  let battery = 4.1;
  const telemetry = window.setInterval(() => {
    battery -= Math.random() * 0.002;
    dispatch({ kind: "event", at: performance.now(), event: { type: "flow", ts: Date.now() / 1000, source: "robot",
      target: "mqtt", label: "telemetry", robot: "sim-1", payload: { battery_v: +battery.toFixed(3),
        temp_c: +(29 + Math.random() * 0.4).toFixed(1), humidity: +(60 + Math.random() * 2).toFixed(1), gas_raw: 380 + Math.floor(Math.random() * 50) } } });
  }, TELEMETRY_MS);

  const runJob = (jobId: number) => {
    // the robot goes back to the marker and the ash reappears: the same desk, cleaned again
    dispatch({ kind: "event", at: performance.now(), event: { type: "world", ts: Date.now() / 1000, x: 0, y: 0, heading: 0,
      swept: [], ash: [{ x: -16.1, y: -17.26, conf: 0.81, cleaned: false }] } });
    const items = demoJob(jobId);
    const start = Date.now() / 1000;
    for (const item of items) {
      later(item.atMs, () => {
        const event = "ts" in item.event ? { ...item.event, ts: start + item.atMs / 1000 } : item.event;
        dispatch({ kind: "event", event, at: performance.now() });
      });
    }
    later(items.at(-1)!.atMs + PAUSE_BETWEEN_JOBS_MS, () => runJob(jobId + 1));
  };

  dispatch({ kind: "connection", connected: true });
  dispatch({ kind: "status", status: demoStatus() });
  dispatch({ kind: "event", event: { type: "hello", mission: demoStatus().mission, sim: true } });
  later(1500, () => runJob(1));
  return () => {
    window.clearInterval(telemetry);
    timers.forEach((id) => window.clearTimeout(id));
  };
}
