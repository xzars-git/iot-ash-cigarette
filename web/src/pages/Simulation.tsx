/**
 * The Simulation page ("control room"): the live 3D world with its explanation card, beside the panels that matter
 * while a job runs (mission + buttons, robot, camera, desk map, sensors, story log). Clicking a 3D part zooms in;
 * the breadcrumb or Esc zooms out. Loaded lazily by App.tsx, so the Dashboard never downloads three.js.
 *
 * Data flow: App (useLive state) ──▶ Simulation ──▶ scene/World (3D) + scene/Cards (focus card) + panels
 */
import { useEffect, useState } from "react";
import { Desk } from "../components/Desk";
import { StoryLog } from "../components/Lists";
import { MissionControl } from "../components/MissionControl";
import { Sensors } from "../components/Sensors";
import { CameraPanel, DeskMap, RobotPanel } from "../components/SimPanels";
import { FocusCard } from "../scene/Cards";
import { PARENT, type Focus } from "../scene/layout";
import { World } from "../scene/World";
import type { LiveState } from "../state/live";

export default function Simulation({ state, refresh }: { state: LiveState; refresh: () => void }) {
  const [focus, setFocus] = useState<Focus>("world");

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setFocus((current) => PARENT[current] ?? "world");
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  return (
    <div className="grid">
      <section className="card span-2 viewport" aria-label="3D view of the desk, robot and server">
        <div className="canvas-box"><World state={state} focus={focus} onFocus={setFocus} /></div>
        <FocusCard state={state} focus={focus} onFocus={setFocus} />
      </section>
      <div className="stack">
        <MissionControl state={state} onCommand={refresh} />
        <RobotPanel state={state} />
      </div>
      <CameraPanel />
      <DeskMap state={state} />
      <div className="stack">
        <Desk state={state} />
        <Sensors rows={state.telemetry} />
      </div>
      <StoryLog story={state.story} />
    </div>
  );
}
