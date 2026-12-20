/**
 * The head of the Live rail: what the robot is doing, in one word and one sentence, and the one thing you can do
 * about it. Between jobs the word is the last job's result ("Cleaned all 3 ash spots"), since that is what you want
 * to know first. The button follows the state: Clean now while idle, Stop during a job, never both, so the right
 * action is always the obvious one. Both go to the server's REST API (never straight to the robot), so the
 * mission's safety rules apply; a refusal shows the server's reason ("vision is off: ...") under the button.
 * In simulation, Reset demo puts the virtual robot back on the marker and the swept ash back on the desk.
 * When the patrol is on, one line says the robot may start by itself, and when the next check is (state/patrol.ts).
 */
import { useState } from "react";
import { ApiError, cleanNow, resetSim, stopNow } from "../api/client";
import type { LiveState } from "../state/live";
import { jobOutcome } from "../state/outcome";
import { patrolNote } from "../state/patrol";

const PHASE_TEXT: Record<string, string> = {
  IDLE: "Ready", LOCATING: "Measuring", DRIVING: "Driving", SWEEPING: "Sweeping", PAUSED: "Paused",
};

const capitalise = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);

const STEPS = ["LOCATING", "DRIVING", "SWEEPING"]; // one job repeats these until the desk is clean

export function MissionControl({ state, onCommand }: { state: LiveState; onCommand: () => void }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const mission = state.mission;
  const idle = !mission || mission.phase === "IDLE";
  const last = idle && state.jobs[0]?.result ? jobOutcome(state.jobs[0]) : null; // jobs: newest first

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
    <section className="mission" aria-labelledby="mission-title" aria-live="polite">
      <h2 id="mission-title" className={last ? `phase outcome ${last.tone}` : "phase"}>
        {!state.connected ? "Offline" : last ? last.headline : PHASE_TEXT[mission?.phase ?? "IDLE"] ?? mission?.phase}
      </h2>
      <p className="reason">
        {!state.connected ? "The server is not answering. Start it with python -m ashserver; this page reconnects."
          : last ? `Last job: ${last.detail}.`
          : idle ? "Pour some ash on the desk, then press Clean now."
          : `${capitalise(mission?.reason ?? "")}. Job ${mission?.job_id}, step ${mission?.steps}.`}
      </p>
      <ol className="phases" aria-label="Job steps">
        {STEPS.map((step) => (
          <li key={step} className={mission?.phase === step ? "now" : undefined}>{PHASE_TEXT[step]}</li>
        ))}
      </ol>
      <div className={idle ? "actions" : "actions running"}>
        {idle ? (
          <button className="button primary" disabled={busy || !state.connected} onClick={() => send(cleanNow)}>
            Clean now
          </button>
        ) : (
          <button className="button danger" disabled={busy} onClick={() => send(stopNow)}>Stop</button>
        )}
      </div>
      {state.status?.patrol && <p className="patrol-note">{patrolNote(state.status.patrol)}</p>}
      {state.sim && idle && state.connected && (
        <button className="link" disabled={busy} onClick={() => send(resetSim)}>
          Reset demo: robot back on the marker, ash back on the desk
        </button>
      )}
      {error && <p className="error" role="alert">{error}</p>}
    </section>
  );
}
