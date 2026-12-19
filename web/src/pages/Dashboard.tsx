/**
 * The Dashboard page: the health row, then the mission, desk, sensors, story log, jobs and alerts cards.
 * It only lays out components; the data comes from useLive (via App) and the rules live in state/live.ts.
 */
import { Desk } from "../components/Desk";
import { Health } from "../components/Health";
import { Alerts, Jobs, StoryLog } from "../components/Lists";
import { MissionControl } from "../components/MissionControl";
import { Sensors } from "../components/Sensors";
import type { LiveState } from "../state/live";

export function Dashboard({ state, refresh }: { state: LiveState; refresh: () => void }) {
  return (
    <>
      <Health state={state} />
      <div className="grid">
        <MissionControl state={state} onCommand={refresh} />
        <Desk state={state} />
        <Sensors rows={state.telemetry} />
        <StoryLog story={state.story} />
        <div className="stack">
          <Jobs jobs={state.jobs} />
          <Alerts alerts={state.alerts} />
        </div>
      </div>
    </>
  );
}
