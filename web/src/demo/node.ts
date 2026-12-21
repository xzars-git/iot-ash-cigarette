/**
 * A made-up sensor node for ?demo (no board, no server): a node in one of five states you can flip between to see what each looks
 * like on the page and on the board's LED, a day of gas readings, the alert each state raises, and a sample replay drawn in the
 * browser. Everything is labelled DEMO where it can be seen. The shapes match the real data (api/types.ts).
 */
import type { Alert, Clip, Robot, TelemetryRow } from "../api/types";

export type DemoScenario = "ok" | "camera" | "sensor" | "alarm" | "offline";

export const DEMO_SCENARIOS: { value: DemoScenario; label: string }[] = [
  { value: "ok", label: "All fine" }, { value: "camera", label: "Camera not working" }, { value: "sensor", label: "Gas sensor not working" },
  { value: "alarm", label: "Gas alarm" }, { value: "offline", label: "Offline" },
];

const ID = "demo-node";
const ALERT_TEXT: Record<DemoScenario, string | null> = {
  ok: null,
  camera: `${ID}: the camera is not working`,
  sensor: `${ID}: the gas sensor gives no believable reading`,
  alarm: `Gas detected by ${ID} (reading 520)`,
  offline: `${ID} went offline: its power, its Wi-Fi or its link to the server was lost`,
};

export const DEMO_CLIP = (now: number): Clip => ({ id: 1, robot_id: ID, ts: now - 300, fps: 10, frames: 50, trigger_frame: 29, gas_raw: 520, size: 0 });

/** The demo node's state for `scenario`, as of `now` (unix seconds): the robot row, a day of readings, and the alerts. */
export function demoNode(scenario: DemoScenario, now: number): { node: Robot; readings: TelemetryRow[]; alerts: Alert[] } {
  const hourly = Array.from({ length: 24 }, (_, hour): TelemetryRow => ({
    robot_id: ID, ts: now - (24 - hour) * 3600, battery_v: null, temp_c: null, humidity: null, gas_raw: 150 + ((hour * 37) % 90),
  }));
  const alarming = Array.from({ length: 15 }, (_, step): TelemetryRow => ({
    robot_id: ID, ts: now - (15 - step) * 2, battery_v: null, temp_c: null, humidity: null, gas_raw: 430 + step * 6,
  }));
  const node: Robot = {
    id: ID, online: scenario !== "offline", state: null, ip: "192.168.1.50", fw: "demo", last_seen: now, telemetry: null,
    health: { ts: now - 1200, uptime_s: 5 * 3600 + 120, gas_ok: scenario !== "sensor", camera_ok: scenario !== "camera", gas_alarm: scenario === "alarm", wifi_dbm: -54, gas_fault: scenario === "sensor" ? "below_min" : null },
  };
  const text = ALERT_TEXT[scenario];
  return { node, readings: scenario === "alarm" ? [...hourly, ...alarming] : hourly, alerts: text ? [{ id: 1, ts: now - 5, text }] : [] };
}

/** 50 pictures (320 x 240) of a made-up scene for the sample replay: someone walks up to the desk and smoke rises. The alarm is at
 * frame 29 (the clip's trigger_frame), so the walk-up is the lead-up a real replay would show. Drawn on one canvas and copied
 * to a bitmap per frame. */
export async function demoFrames(): Promise<ImageBitmap[]> {
  const canvas = document.createElement("canvas");
  canvas.width = 320;
  canvas.height = 240;
  const g = canvas.getContext("2d");
  if (!g) return [];
  const frames: ImageBitmap[] = [];
  for (let i = 0; i < 50; i++) {
    g.fillStyle = "#3d5a45";
    g.fillRect(0, 0, 320, 240);
    g.fillStyle = "#b8956a"; // the desk
    g.fillRect(0, 170, 320, 70);
    const x = Math.min(60 + i * 5, 190); // the person walks in, then stands
    g.fillStyle = "#2b3a52";
    g.fillRect(x - 22, 110, 44, 70); // body
    g.fillStyle = "#e0b894";
    g.beginPath();
    g.arc(x, 92, 18, 0, Math.PI * 2); // head
    g.fill();
    for (let puff = 0; puff < Math.max(0, i - 20); puff++) { // smoke rises after frame 20
      g.fillStyle = `rgba(220,220,220,${Math.max(0.05, 0.5 - puff * 0.03)})`;
      g.beginPath();
      g.arc(x + 24 + puff * 2, 100 - puff * 4, 5 + puff * 0.6, 0, Math.PI * 2);
      g.fill();
    }
    g.fillStyle = "#fff";
    g.font = "14px sans-serif";
    g.fillText(`DEMO  frame ${i}`, 10, 22);
    frames.push(await createImageBitmap(canvas));
  }
  return frames;
}
