/**
 * The robot block of the Live rail: its state, the last command it got, battery and position. Values are set in
 * the mono face, like dimensions on a drawing (DESIGN.md).
 *
 * Data flow: LiveState (robotState, messages, telemetry, pose) ──props──▶ RobotCard
 */
import type { LiveState } from "../state/live";

export function RobotCard({ state }: { state: LiveState }) {
  const command = state.messages.find((message) => message.direction === "down");
  const battery = state.telemetry.at(-1)?.battery_v;
  const pose = state.pose;
  return (
    <section className="card" aria-labelledby="robot-title">
      <h2 id="robot-title">Robot {state.sim && <span className="tag">simulated</span>}</h2>
      <dl className="facts">
        <div><dt>State</dt><dd>{state.robotState?.toLowerCase() ?? "offline"}</dd></div>
        <div><dt>Battery</dt><dd className="num">{battery ? `${battery.toFixed(2)} V` : "—"}</dd></div>
        <div><dt>Position</dt><dd className="num">{pose ? `${pose.x.toFixed(1)}, ${pose.y.toFixed(1)} cm` : "—"}</dd></div>
        <div><dt>Heading</dt><dd className="num">{pose ? `${pose.heading.toFixed(0)}°` : "—"}</dd></div>
        <div><dt>Last command</dt><dd className="num wrap">{command ? command.topic.split("/").slice(2).join("/") : "—"}</dd></div>
      </dl>
    </section>
  );
}
