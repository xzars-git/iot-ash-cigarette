/**
 * The Live page, the app's home: the webcam with the virtual robot drawn on the real desk takes most of the
 * screen, with the system's health and the sensors in one line right under it (a figure and its caption). The rail beside it reads top to bottom
 * like a drawing's title block: what is happening and the one action, the robot in three numbers, then the steps.
 * One screen tall on a desktop. On a phone the page is one column in a different order (CSS only, the rail becomes
 * display: contents): Check the desk (the photo first), the status, the picture, then the details; a running job
 * hides the photo card and pins the Stop bar to the bottom. Loaded lazily by App.tsx (three.js).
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
  const running = !!state.mission && state.mission.phase !== "IDLE"; // on a phone only a running job shows the fixed Stop bar
  return (
    <div className="live" data-running={running || undefined}>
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
