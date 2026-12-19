/**
 * The Live page, the app's home: the webcam with the virtual robot drawn on the real desk takes most of the
 * screen; a rail beside it holds the mission (phase, Clean now, Stop), the robot and the step-by-step story; the
 * sensors run along the bottom. One screen tall on a desktop; on a phone the two buttons stay at the bottom.
 * Loaded lazily by App.tsx (it carries three.js).
 *
 * Data flow: App (useLive state) ──▶ Live ──▶ ar/ArView + components (MissionControl, RobotCard, StoryLog, Sensors)
 */
import { ArView } from "../ar/ArView";
import { StoryLog } from "../components/Lists";
import { MissionControl } from "../components/MissionControl";
import { RobotCard } from "../components/RobotCard";
import { Sensors } from "../components/Sensors";
import type { LiveState } from "../state/live";

export default function Live({ state, refresh }: { state: LiveState; refresh: () => void }) {
  return (
    <div className="live">
      <section className="stage" aria-label="Live webcam with the virtual robot">
        <ArView state={state} />
      </section>
      <aside className="rail" aria-label="Mission and robot">
        <MissionControl state={state} onCommand={refresh} />
        <RobotCard state={state} />
        <StoryLog story={state.story} />
      </aside>
      <section className="strip" aria-label="Sensors">
        <Sensors rows={state.telemetry} />
      </section>
    </div>
  );
}
