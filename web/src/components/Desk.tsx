/**
 * The desk card: what the webcam saw at the last measurement (ash patches, the nearest target from the robot),
 * and in simulation how much of the ash the virtual robot has swept.
 */
import type { LiveState } from "../state/live";

export function Desk({ state }: { state: LiveState }) {
  const seen = state.observation;
  const nearest = seen?.targets[0];
  const cleaned = state.ash.filter((point) => point.cleaned).length;
  // a usable measurement's targets are the ash still to clean (in simulation, swept ash is already left out)
  const dirty = seen ? seen.targets.length > 0 : null;

  return (
    <section className="card" aria-labelledby="desk-title">
      <h2 id="desk-title">Desk</h2>
      <div className="big">{dirty === null ? "Not measured" : dirty ? "Ash found" : "Clean"}</div>
      {seen?.reason ? (
        <p className="muted small">Last measurement: {seen.reason}</p>
      ) : seen ? (
        <p className="muted small">
          {seen.patches} ash patch{seen.patches === 1 ? "" : "es"} in view
          {nearest ? ` · nearest ${nearest.dist_cm.toFixed(1)} cm at ${nearest.turn_deg.toFixed(0)}°` : ""}
        </p>
      ) : (
        <p className="muted small">Press Clean now: the server measures before it moves.</p>
      )}
      {state.sim && state.ash.length > 0 && (
        <p className="small">
          <span className="badge accent">simulation</span> {cleaned} of {state.ash.length} swept (virtually)
        </p>
      )}
    </section>
  );
}
