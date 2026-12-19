/**
 * Is every part of the system working: one line under the live picture, each part a dot and its name, and a part
 * that is not working says why in the server's own words. The four parts match the backend: server (/ws), broker
 * (MQTT), vision (webcam + model), robot.
 *
 * Data flow: LiveState (connected, status, robotState) ──parts()──▶ Readiness
 */
import type { LiveState } from "../state/live";

interface Part {
  name: string;
  ok: boolean;
  text: string; // shown when the part is not working
}

function parts(state: LiveState): Part[] {
  const status = state.status;
  const robot = status?.robots.find((r) => r.online) ?? status?.robots[0];
  return [
    { name: "Server", ok: state.connected, text: "reconnecting" },
    { name: "Broker", ok: !!status?.broker.connected, text: status?.broker.error || "not connected" },
    { name: "Vision", ok: !!status?.vision.ok, text: status?.vision.reason || "not running" },
    { name: robot ? robot.id : "Robot", ok: !!robot?.online, text: robot ? "offline" : "none has connected yet" },
  ];
}

export function Readiness({ state }: { state: LiveState }) {
  return (
    <ul className="readiness" aria-label="System health">
      {parts(state).map((part) => (
        <li key={part.name} className={part.ok ? "ok" : "bad"}>
          {part.name}{part.ok ? "" : <span>: {part.text}</span>}
        </li>
      ))}
    </ul>
  );
}
