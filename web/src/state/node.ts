/**
 * The Sensor node page's logic, as pure functions (tested in node.test.ts): which robot is the sensor node, what the board's RGB LED
 * is showing right now, and how the stored readings and the live ones join into one series. The page draws a virtual copy of the LED,
 * so the board's colour language can be shown, and checked, without looking at the hardware.
 *
 * The LED language (firmware/iot-ash/README.md): all fine = white, yellow, blue, purple one after the other; a broken part =
 * its colour blinking fast (camera white, gas sensor yellow, Wi-Fi blue, server purple); gas alarm = red blinking fast.
 * The board decides what a gas alarm is (its own threshold) and says so in its status report, so nothing here knows a threshold.
 *
 * Data flow: /api/status robots[] (health, online) ──▶ ledState ──▶ ledSummary / components/NodeLed.tsx
 *            REST history + live /ws readings ──▶ mergeReadings ──▶ the chart and "Gas now"
 */
import type { Robot, TelemetryRow } from "../api/types";
import { clock } from "./format";

export type Part = "camera" | "gas sensor";
export type LedState = { kind: "ok" } | { kind: "alarm" } | { kind: "fault"; parts: Part[] } | { kind: "offline" };

/** What the page knows about the node right now. */
export interface NodeSnapshot {
  online: boolean;
  health: Robot["health"]; // the newest status report, or null before the first
}

/** The sensor node: the first robot that has sent a status report (only a sensor node does). */
export function pickNode(robots: Robot[]): Robot | null {
  return robots.find((robot) => robot.health !== null) ?? null;
}

/** What the board's LED shows. Offline beats everything (a silent board shows nothing); a gas alarm beats a fault. Before the first
 * status report nothing is known to be wrong, so the state is ok. */
export function ledState({ online, health }: NodeSnapshot): LedState {
  if (!online) return { kind: "offline" };
  if (health?.gas_alarm) return { kind: "alarm" };
  const parts: Part[] = [];
  if (health && !health.camera_ok) parts.push("camera");
  if (health && !health.gas_ok) parts.push("gas sensor");
  return parts.length > 0 ? { kind: "fault", parts } : { kind: "ok" };
}

const PART_COLOR: Record<Part, string> = { camera: "white", "gas sensor": "yellow" };

/** One or two sentences: what the state is, and what the board's LED does. */
export function ledSummary(state: LedState): string {
  switch (state.kind) {
    case "ok": return "All parts work. The board's LED cycles white, yellow, blue, purple, one colour a second.";
    case "alarm": return "Gas alarm. The board's LED blinks red.";
    case "offline": return "Offline: the board has not been heard from. Check its power, the Wi-Fi and the link to the server.";
    case "fault": {
      const names = state.parts.join(" and the ");
      const verb = state.parts.length > 1 ? "are" : "is";
      const colours = state.parts.map((part) => PART_COLOR[part]).join(" and ");
      return `The ${names} ${verb} not working. The board's LED blinks ${colours}${state.parts.length > 1 ? " in turn" : ""}.`;
    }
  }
}

/** The page's headline: "n1 is online. Last status report at 14:00:03." `time` formats a unix time (the browser's clock by default). */
export function nodeSentence(node: Robot, time: (ts: number) => string = clock): string {
  const report = node.health ? `Last status report at ${time(node.health.ts)}.` : "No status report yet.";
  return `${node.id} is ${node.online ? "online" : "offline"}. ${report}`;
}

/** The stored readings (REST, oldest first) followed by the live ones that arrived after them (the /ws events since the page opened). The
 * live copy of a reading is stamped a few milliseconds after the stored copy of the same message, so a live row within a second of
 * the last stored one is that same reading, and is dropped. Readings are at least a few seconds apart, so no real one is lost. */
export function mergeReadings(history: TelemetryRow[], live: TelemetryRow[]): TelemetryRow[] {
  const lastStored = history.at(-1)?.ts ?? -Infinity;
  return [...history, ...live.filter((row) => row.ts > lastStored + 1)];
}

/** One point of the gas chart. */
export interface GasPoint {
  ts: number;
  gas: number;
}

/** At most `maxPoints` points from a long series: each bucket of neighbouring readings becomes one point with the HIGHEST reading in it (so
 * a spike is never averaged away) and the LAST time in it. A series that already fits is only converted. A reading the node did not
 * send counts as 0. A day at one reading per 30 s is 2880 readings: too many for a chart a few hundred pixels wide. */
export function downsample(rows: TelemetryRow[], maxPoints: number): GasPoint[] {
  const points = rows.map((row) => ({ ts: row.ts, gas: row.gas_raw ?? 0 }));
  if (points.length <= maxPoints) return points;
  const size = Math.ceil(points.length / maxPoints);
  const reduced: GasPoint[] = [];
  for (let start = 0; start < points.length; start += size) {
    const bucket = points.slice(start, start + size);
    reduced.push({ ts: bucket[bucket.length - 1].ts, gas: Math.max(...bucket.map((point) => point.gas)) });
  }
  return reduced;
}

export type AlertKind = "gas" | "fault" | "offline" | "replay" | "other";

/** What an alert is about, from its words (the server writes them: server/ashserver/mqtt_link.py alarm_text and the clip route), so the
 * page can colour it: the gas alarm red, a broken part yellow, going offline grey, a replay ready ember. */
export function alertKind(text: string): AlertKind {
  if (text.startsWith("Gas detected")) return "gas";
  if (text.startsWith("Replay #")) return "replay";
  if (text.includes("went offline")) return "offline";
  if (/not working|no believable|was down/.test(text)) return "fault";
  return "other";
}
