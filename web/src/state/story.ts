/**
 * One /ws event → one sentence for the story log ("Server → robot: cmd/goto turn -19°, 15 cm"), or null for events
 * that would drown it (telemetry every 2 s, the robot pose 10 times a second). Same wording as server/tools/watch.py.
 */
import type { LiveEvent } from "../api/types";

const PART: Record<string, string> = {
  webcam: "Webcam", vision: "Vision", mission: "Mission", mqtt: "Server", store: "Store", api: "API",
  broker: "Broker", robot: "Robot", browser: "Browser",
};

function describePayload(label: string, payload: Record<string, unknown> = {}): string {
  if (label === "cmd/goto") return `turn ${Number(payload.turn_deg).toFixed(0)}°, drive ${payload.dist_cm} cm`;
  if (label === "ack") return String(payload.result);
  if (label === "state") return String(payload.state);
  if (label === "cmd/stop") return String(payload.reason ?? "");
  return "";
}

export function storyOf(event: LiveEvent): string | null {
  switch (event.type) {
    case "flow": {
      if (event.label === "telemetry" || (event.source === "mission" && event.target === "mqtt")) return null; // the mqtt → robot line says it
      const detail = describePayload(event.label, event.payload);
      return `${PART[event.source] ?? event.source} → ${PART[event.target] ?? event.target}: ${event.label}${detail ? ` ${detail}` : ""}`;
    }
    case "state":
      return `Mission ${event.previous} → ${event.phase}: ${event.reason}`;
    case "observation": {
      if (event.reason) return `Camera: ${event.reason}`;
      const nearest = event.targets[0];
      return `Camera: ${event.patches} ash patch${event.patches === 1 ? "" : "es"}` +
        (nearest ? `, nearest ${nearest.dist_cm.toFixed(1)} cm at ${nearest.turn_deg.toFixed(0)}°` : ", none to clean");
    }
    case "job":
      return event.result ? `Job ${event.id} ${event.result}: ${event.reason}` : `Job ${event.id} started`;
    case "alert":
      return `Alert: ${event.text}`;
    default:
      return null; // hello, world, pose: shown by the panels, not as sentences
  }
}
