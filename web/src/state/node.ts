/**
 * The Sensor node page's logic, as pure functions (tested in node.test.ts): which robot is the sensor node, and what the board's
 * RGB LED is showing right now, worked out from what the server knows (status report, newest gas reading). The page draws a
 * virtual copy of that LED, so the board's colour language can be shown, and checked, without looking at the hardware.
 *
 * The LED language (firmware/iot-ash/README.md): all fine = white, yellow, blue, purple one after the other; a broken part =
 * its colour blinking fast (camera white, gas sensor yellow, Wi-Fi blue, server purple); gas alarm = red blinking fast.
 *
 * Data flow: /api/status robots[] (health, online) + the newest reading ──▶ ledState ──▶ ledSummary / components/NodeLed.tsx
 */
import type { Robot } from "../api/types";
import { clock } from "./format";

/** The gas alarm limit in the firmware (include/settings.h GAS_ON_ABOVE). A copy: the board does not send its settings, so if you
 * change the number there, change it here. */
export const GAS_ALARM_ABOVE = 400;
/** A reading older than this says nothing about the present: between alarms the board reports only once an hour. */
const FRESH_READING_S = 30;

export type Part = "camera" | "gas sensor";
export type LedState = { kind: "ok" } | { kind: "alarm" } | { kind: "fault"; parts: Part[] } | { kind: "offline" };

/** What the page knows about the node right now. */
export interface NodeSnapshot {
  online: boolean;
  health: Robot["health"]; // the newest status report, or null before the first
  gasReading: number | null; // the newest gas reading, in ADC counts
  readingAgeS: number | null; // how old that reading is, in seconds
}

/** The sensor node: the first robot that has sent a status report (only a sensor node does). */
export function pickNode(robots: Robot[]): Robot | null {
  return robots.find((robot) => robot.health !== null) ?? null;
}

/** What the board's LED shows. Offline beats everything (a silent board shows nothing); a gas alarm beats a fault. Before the first
 * status report nothing is known to be wrong, so the state is ok. */
export function ledState({ online, health, gasReading, readingAgeS }: NodeSnapshot): LedState {
  if (!online) return { kind: "offline" };
  const fresh = readingAgeS !== null && readingAgeS <= FRESH_READING_S;
  if (fresh && gasReading !== null && gasReading > GAS_ALARM_ABOVE) return { kind: "alarm" };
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
