/**
 * What the 3D Simulation view needs from the live events, on top of live.ts: packets to fly, which system parts were
 * just active (they glow), the broker's recent MQTT messages, and the mission's recent phase changes.
 * PURE: `at` is the browser's arrival time in ms, passed in by useLive, so tests need no clock.
 *
 * Data flow: live.ts reduce() ──▶ applyScene() ──▶ scene/* components read packets / active / messages / transitions
 */
import type { LiveEvent, Phase } from "../api/types";

export const PACKET_SIZE = 12; // a step sends ~6 messages in a second; older packets have landed by then
const LOG_SIZE = 12;

export interface Packet {
  id: number;
  source: string;
  target: string;
  label: string;
  born: number; // ms, browser clock
}

export interface MqttMessage {
  at: number;
  topic: string;
  direction: "down" | "up"; // down = server → robot (commands), up = robot → server
  payload: string;
}

export interface Transition {
  at: number;
  from: Phase;
  to: Phase;
  reason: string;
}

export interface SceneState {
  packets: Packet[];
  active: Record<string, number>; // part → last time it did something (ms)
  messages: MqttMessage[]; // newest first
  transitions: Transition[]; // newest first
}

export const initialScene: SceneState = { packets: [], active: {}, messages: [], transitions: [] };

export function applyScene<S extends SceneState>(state: S, event: LiveEvent, at: number): S {
  switch (event.type) {
    case "flow": {
      const id = (state.packets.at(-1)?.id ?? 0) + 1;
      const packet = { id, source: event.source, target: event.target, label: event.label, born: at };
      const viaBroker = event.source === "robot" || event.target === "robot";
      const active = { ...state.active, [event.source]: at, [event.target]: at, ...(viaBroker ? { broker: at } : {}) };
      const messages = viaBroker ? [mqttMessage(event, at), ...state.messages].slice(0, LOG_SIZE) : state.messages;
      return { ...state, packets: [...state.packets, packet].slice(-PACKET_SIZE), active, messages };
    }
    case "state": {
      const transition = { at, from: event.previous, to: event.phase, reason: event.reason };
      return { ...state, transitions: [transition, ...state.transitions].slice(0, LOG_SIZE),
        active: { ...state.active, mission: at, store: at } }; // every change is also written to job_events
    }
    case "observation":
      return { ...state, active: { ...state.active, webcam: at, vision: at } };
    default:
      return state;
  }
}

function mqttMessage(event: Extract<LiveEvent, { type: "flow" }>, at: number): MqttMessage {
  return { at, topic: `ashbot/${event.robot ?? "?"}/${event.label}`, direction: event.target === "robot" ? "down" : "up",
    payload: JSON.stringify(event.payload ?? {}) };
}
