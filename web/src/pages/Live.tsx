/**
 * The Live page, the app's home: the webcam with the virtual robot drawn on the real desk takes most of the
 * screen, with the system's health and the sensors in one line right under it (a figure and its caption). The rail beside it reads top to bottom
 * like a drawing's title block: what is happening and the one action, the robot in three numbers, then the steps.
 * One screen tall on a desktop; on a phone the action stays at the bottom. Loaded lazily by App.tsx (three.js).
 *
 * Data flow: App (useLive state) ──▶ Live ──▶ ar/ArView + components (MissionControl, DeskCheck, Readout, StoryLog,
 * Readiness, Sensors)
 */
import { ArView } from "../ar/ArView";
import { DeskCheck } from "../components/DeskCheck";
import { StoryLog } from "../components/Lists";
import { MissionControl } from "../components/MissionControl";
import { Readiness } from "../components/Readiness";
import { Readout } from "../components/Readout";
import { Sensors } from "../components/Sensors";
import type { LiveState } from "../state/live";

export default function Live({ state, refresh }: { state: LiveState; refresh: () => void }) {
  return (
    <div className="live">
      <section className="stage" aria-label="Live webcam with the virtual robot">
        <ArView state={state} />
        <footer className="strip">
          <Readiness state={state} />
          <Sensors rows={state.telemetry} />
        </footer>
      </section>
      <aside className="rail" aria-label="Mission and robot">
        <MissionControl state={state} onCommand={refresh} />
        <DeskCheck state={state} onCommand={refresh} />
        <Readout state={state} />
        <StoryLog story={state.story} />
      </aside>
    </div>
  );
}
