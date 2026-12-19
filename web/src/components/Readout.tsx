/**
 * The robot in three measured numbers: how far the nearest ash is, which way the robot faces, and its battery.
 * Set large in the mono face, like the dimensions on a drawing (DESIGN.md); everything else about the robot is in
 * the picture or the steps list.
 *
 * Data flow: LiveState (observation, pose, telemetry, robotState) ──props──▶ Readout
 */
import type { LiveState } from "../state/live";

export function Readout({ state }: { state: LiveState }) {
  const target = state.observation?.targets[0];
  const battery = state.telemetry.at(-1)?.battery_v;
  const values = [
    { label: "to the nearest ash", value: target ? `${target.dist_cm.toFixed(1)}` : "–", unit: "cm" },
    { label: "heading", value: state.pose ? state.pose.heading.toFixed(0) : "–", unit: "°" },
    { label: "battery", value: battery ? battery.toFixed(2) : "–", unit: "V" },
  ];
  return (
    <section className="readout" aria-labelledby="robot-title">
      <h2 id="robot-title" className="caption">
        Robot{state.sim ? " (simulated)" : ""}: {state.robotState?.toLowerCase() ?? "offline"}
      </h2>
      <dl>
        {values.map(({ label, value, unit }) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd className="num">{value}<span>{unit}</span></dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
