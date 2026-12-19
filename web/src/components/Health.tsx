/**
 * The health row: is each part of the system working, and if not, why (in the server's own words).
 * Reads LiveState only; the four parts match the backend: server (/ws), broker (MQTT), vision, robot.
 */
import type { LiveState } from "../state/live";

interface Part {
  name: string;
  ok: boolean;
  text: string;
}

function parts(state: LiveState): Part[] {
  const status = state.status;
  const robot = status?.robots.find((r) => r.online) ?? status?.robots[0];
  return [
    { name: "Server", ok: state.connected, text: state.connected ? "live" : "reconnecting…" },
    { name: "Broker", ok: !!status?.broker.connected, text: status?.broker.connected ? "MQTT connected" : status?.broker.error || "not connected" },
    { name: "Vision", ok: !!status?.vision.ok, text: status?.vision.ok ? "webcam + model running" : status?.vision.reason || "unknown" },
    { name: state.sim ? "Robot (simulated)" : "Robot", ok: !!robot?.online,
      text: robot ? `${robot.id}: ${robot.online ? state.robotState ?? "online" : "offline"}` : "no robot has connected yet" },
  ];
}

export function Health({ state }: { state: LiveState }) {
  return (
    <section className="health" aria-label="System health">
      {parts(state).map((part) => (
        <div className="card" key={part.name}>
          <span className={`dot ${part.ok ? "ok" : "bad"}`} aria-hidden="true" />
          <div>
            <strong>{part.name}</strong>
            <span className="small muted">{part.text}</span>
          </div>
        </div>
      ))}
    </section>
  );
}
