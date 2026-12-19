/**
 * The Records page: is every part healthy, what the desk looked like at the last measurement, the sensors over the
 * last ten minutes, and the job and alert history. Read-only: the buttons live on the Live page.
 * It only lays out components; the data comes from useLive (via App) and the rules live in state/live.ts.
 */
import { Desk } from "../components/Desk";
import { Health } from "../components/Health";
import { Alerts, Jobs } from "../components/Lists";
import { Sensors } from "../components/Sensors";
import type { LiveState } from "../state/live";

export function Records({ state }: { state: LiveState }) {
  return (
    <div className="records">
      <Health state={state} />
      <div className="grid">
        <Jobs jobs={state.jobs} />
        <Alerts alerts={state.alerts} />
        <div className="stack">
          <Desk state={state} />
          <Sensors rows={state.telemetry} />
        </div>
      </div>
    </div>
  );
}
