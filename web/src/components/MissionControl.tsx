/**
 * The mission card: the phase in big letters, why it is there, and the two commands. Clean now and Stop go to the
 * server's REST API (never straight to the robot), so the mission's safety rules apply; a refusal shows the server's
 * reason ("vision is off: ...", "no robot online") under the buttons. In simulation, Reset demo puts the virtual
 * robot back on the marker and the swept ash back on the desk, so the same real ash can be cleaned again.
 */
import { useState } from "react";
import { ApiError, cleanNow, resetSim, stopNow } from "../api/client";
import type { LiveState } from "../state/live";

const PHASE_TEXT: Record<string, string> = {
  IDLE: "Waiting", LOCATING: "Measuring", DRIVING: "Driving", SWEEPING: "Sweeping", PAUSED: "Paused",
};

const STEPS = ["LOCATING", "DRIVING", "SWEEPING"]; // one job repeats these until the desk is clean

export function MissionControl({ state, onCommand }: { state: LiveState; onCommand: () => void }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const mission = state.mission;
  const idle = !mission || mission.phase === "IDLE";

  const send = async (command: () => Promise<unknown>) => {
    setBusy(true);
    setError("");
    try {
      await command();
      onCommand();
    } catch (failure) {
      setError(failure instanceof ApiError ? failure.message : "The server did not answer.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="card" aria-labelledby="mission-title">
      <h2 id="mission-title">Mission</h2>
      <div className="big">{mission ? PHASE_TEXT[mission.phase] ?? mission.phase : "…"}</div>
      <p className="muted small">
        {mission?.reason || "No job yet."}
        {mission?.job_id ? ` · job ${mission.job_id}, step ${mission.steps}` : ""}
      </p>
      <ol className="phases" aria-label="Job steps">
        {STEPS.map((step) => (
          <li key={step} className={mission?.phase === step ? "now" : undefined}>{PHASE_TEXT[step]}</li>
        ))}
      </ol>
      <div className="actions">
        <button className="button primary" disabled={!idle || busy} onClick={() => send(cleanNow)}>Clean now</button>
        <button className="button danger" disabled={busy} onClick={() => send(stopNow)}>Stop</button>
      </div>
      {state.sim && (
        <button className="button reset" disabled={!idle || busy} onClick={() => send(resetSim)}
          title="Robot back on the marker, swept ash back on the desk">
          Reset demo
        </button>
      )}
      {error && <p className="error" role="alert">{error}</p>}
    </section>
  );
}
