/**
 * The Records page: every cleaning job, newest first, with its "before" picture and what it cleaned, under one
 * sentence that adds them up; then the alerts (a sensor node's alarms and faults too; its status and replays are on the Sensor node page). Read-only: the action lives on Live, and the live state of each
 * part is on Live too (its health line), so nothing here repeats it.
 * It only lays out components; the data comes from useLive (via App), the wording from state/outcome.ts.
 */
import { Alerts, Jobs } from "../components/Lists";
import type { LiveState } from "../state/live";
import { jobsSummary } from "../state/outcome";

export function Records({ state }: { state: LiveState }) {
  return (
    <div className="records">
      <header className="records-head">
        <h2>Cleaning jobs</h2>
        <p>{jobsSummary(state.jobs)}</p>
      </header>
      <Jobs jobs={state.jobs} />
      <section aria-labelledby="alerts-title">
        <h2 id="alerts-title" className="records-sub">Alerts</h2>
        <Alerts alerts={state.alerts} />
      </section>
    </div>
  );
}
