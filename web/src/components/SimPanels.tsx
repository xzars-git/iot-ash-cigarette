/**
 * The Simulation page's own side panels: the live camera picture, the robot card, and the desk map (a top view of
 * what the 3D desk shows: ash, swept spots and the robot, on the 5 cm grid). The other panels are the Dashboard's.
 *
 * Data flow: LiveState ──props──▶ these cards; the camera picture is polled from GET /api/frame.jpg (not /ws: too big)
 */
import { useEffect, useState } from "react";
import { ApiError, getFrame } from "../api/client";
import { isDemo } from "../demo/player";
import type { LiveState } from "../state/live";

const FRAME_MS = 1000; // a new picture a second is plenty to check what the webcam sees

export function CameraPanel() {
  const [picture, setPicture] = useState("");
  const [problem, setProblem] = useState(isDemo() ? "Demo mode: there is no webcam here." : "");

  useEffect(() => {
    if (isDemo()) return;
    let url = "";
    let stopped = false;
    const load = async () => {
      try {
        const next = URL.createObjectURL(await getFrame());
        if (stopped) return URL.revokeObjectURL(next);
        URL.revokeObjectURL(url); // free the previous picture: one a second would pile up otherwise
        url = next;
        setPicture(next);
        setProblem("");
      } catch (failure) {
        setProblem(failure instanceof ApiError ? failure.message : "The server did not answer.");
      }
    };
    void load();
    const timer = window.setInterval(load, FRAME_MS);
    return () => {
      stopped = true;
      window.clearInterval(timer);
      URL.revokeObjectURL(url);
    };
  }, []);

  return (
    <section className="card" aria-labelledby="camera-title">
      <h2 id="camera-title">Live camera</h2>
      {problem ? <p className="empty">{problem}</p> : picture ? (
        <img className="frame" src={picture} alt="The webcam's newest picture, the ash outlined" />
      ) : <p className="empty">Loading…</p>}
    </section>
  );
}

export function RobotPanel({ state }: { state: LiveState }) {
  const command = state.messages.find((message) => message.direction === "down");
  const battery = state.telemetry.at(-1)?.battery_v;
  return (
    <section className="card" aria-labelledby="robot-title">
      <h2 id="robot-title">Robot {state.sim && <span className="badge accent">simulated</span>}</h2>
      <div className="big">{state.robotState ?? "Offline"}</div>
      <p className="muted small wrap">
        {command ? `Last command: ${command.topic.split("/").slice(2).join("/")} ${command.payload}` : "No command yet."}
      </p>
      <p className="small">
        Battery {battery ? `${battery.toFixed(2)} V` : "—"}
        {state.pose ? ` · at ${state.pose.x.toFixed(1)}, ${state.pose.y.toFixed(1)} cm, ${state.pose.heading.toFixed(0)}°` : ""}
      </p>
    </section>
  );
}

/** Top view in desk cm: x to the right, desk y (left of the marker) up, like the 3D camera's default view. */
export function DeskMap({ state }: { state: LiveState }) {
  const pose = state.pose;
  return (
    <section className="card" aria-labelledby="map-title">
      <h2 id="map-title">Desk map <span className="muted small">5 cm cells</span></h2>
      <svg className="map" viewBox="-50 -35 100 70" role="img" aria-label="Top view of the desk with ash and robot">
        <defs>
          <pattern id="cells" width="5" height="5" patternUnits="userSpaceOnUse" x="-50" y="-35">
            <path d="M 5 0 L 0 0 0 5" className="map-cell" />
          </pattern>
        </defs>
        <rect x="-50" y="-35" width="100" height="70" fill="url(#cells)" className="map-desk" />
        <rect x="-4.5" y="-4.5" width="9" height="9" className="map-marker" />
        {pose?.swept.map(([x, y], index) => <circle key={index} cx={x} cy={-y} r={5} className="map-swept" />)}
        {state.ash.map((point, index) => (
          <circle key={index} cx={point.x} cy={-point.y} r={2.2} className={point.cleaned ? "map-ash cleaned" : "map-ash"} />
        ))}
        {pose && (
          <g transform={`translate(${pose.x} ${-pose.y}) rotate(${-pose.heading})`}>
            <path d="M 7 0 L -6 -5 L -6 5 Z" className="map-robot" />
          </g>
        )}
      </svg>
    </section>
  );
}
