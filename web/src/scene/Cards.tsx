/**
 * The explanation card over the 3D view: a breadcrumb (Desk › Server › Mission; click or Esc to go back), numbered
 * plain sentences on what the zoomed part does, and its live numbers. Every card reads the same LiveState, so it is
 * as live as the scene.
 *
 * Data flow: LiveState + focus ──▶ FocusCard ──▶ one card body per focus
 */
import type { ReactNode } from "react";
import { clock } from "../state/format";
import type { LiveState } from "../state/live";
import { FOCUS_NAME, PARENT, type Focus } from "./layout";
import { MissionRing } from "./MissionRing";
import { PARTS } from "./parts";

interface Props {
  state: LiveState;
  focus: Focus;
  onFocus: (focus: Focus) => void;
}

export function FocusCard({ state, focus, onFocus }: Props) {
  const trail: Focus[] = [];
  for (let at: Focus | null = focus; at; at = PARENT[at]) trail.unshift(at);
  return (
    <aside className="focus-card" aria-live="polite">
      <nav className="crumbs" aria-label="Zoom level">
        {trail.map((step, index) => index < trail.length - 1 ? (
          <span key={step}><button onClick={() => onFocus(step)}>{FOCUS_NAME[step]}</button> › </span>
        ) : <strong key={step}>{FOCUS_NAME[step]}</strong>)}
        {focus !== "world" && <span className="muted small"> · Esc to zoom out</span>}
      </nav>
      {BODIES[focus](state)}
    </aside>
  );
}

function Steps({ lines }: { lines: string[] }) {
  return <ol className="steps">{lines.map((line) => <li key={line}>{line}</li>)}</ol>;
}

function Facts({ rows }: { rows: [string, ReactNode][] }) {
  return (
    <dl className="facts">
      {rows.map(([name, value], index) => <div key={index}><dt>{name}</dt><dd>{value}</dd></div>)}
    </dl>
  );
}

const BODIES: Record<Focus, (state: LiveState) => ReactNode> = {
  world: () => (
    <Steps lines={[
      "The webcam over the desk sees the ash and the paper marker.",
      "The server (your PC) turns the picture into cm and decides the next step.",
      "Commands go through the MQTT broker to the robot; the robot answers the same way.",
      "This page gets every step live. Click any part to look inside.",
    ]} />
  ),
  webcam: (state) => (
    <>
      <Steps lines={[
        "A Logitech C615 looks straight down at the desk.",
        "The paper marker is the desk's (0, 0): every ash spot is measured in cm from it.",
        "The server only measures a still picture, so a hand in view never moves the robot.",
      ]} />
      <Facts rows={[
        ["Ash patches in view", state.observation?.patches ?? "—"],
        ["Nearest", state.observation?.targets[0] ? `${state.observation.targets[0].dist_cm.toFixed(1)} cm` : "—"],
        ["Last problem", state.observation?.reason || "none"],
      ]} />
    </>
  ),
  server: (state) => (
    <>
      <Steps lines={[
        "Vision: YOLO finds the ash, the marker turns pixels into cm.",
        "Mission: a state machine that decides the next step. Only it sends commands.",
        "MQTT link: carries commands to the broker and the robot's answers back.",
        "Store: SQLite keeps every job, step and alert.",
        "API + /ws: Clean now and Stop come in here; this page's live feed goes out.",
      ]} />
      <Facts rows={state.packets.slice(-4).reverse().map((p) => [`${p.source} → ${p.target}`, p.label])} />
    </>
  ),
  mission: (state) => (
    <>
      <MissionRing phase={state.mission?.phase ?? "IDLE"} />
      <Steps lines={[
        "Steps are at most 15 cm, then it measures again.",
        "It stops with the ash just past the dustpan (12 cm ahead of the wheels' centre), then sweeps.",
        "No answer from the robot in 10 s: stop, and the job ends.",
        "At most 40 steps per job.",
      ]} />
      <ul className="list">
        {state.transitions.slice(0, 4).map((t) => (
          <li key={t.at}><span className="badge">{t.from} → {t.to}</span><span className="muted">{t.reason}</span></li>
        ))}
      </ul>
    </>
  ),
  store: (state) => (
    <>
      <Steps lines={["Every step is written to SQLite, so a job can be read back after the fact."]} />
      <Facts rows={[
        ["cleaning_jobs", `${state.jobs.length} rows`],
        ["job_events (newest)", state.transitions[0] ? `${state.transitions[0].from} → ${state.transitions[0].to}` : "—"],
        ["alerts", `${state.alerts.length} rows`],
        ["telemetry", `${state.telemetry.length} rows (last 10 min)`],
      ]} />
    </>
  ),
  broker: (state) => (
    <>
      <Steps lines={[
        "Mosquitto passes messages; it never decides anything.",
        "It runs on your PC; the robot reaches it over Wi-Fi, through the router drawn here.",
        "▼ server → robot: commands. ▲ robot → server: acks, state, telemetry.",
      ]} />
      <ul className="list topics">
        {state.messages.slice(0, 6).map((m) => (
          <li key={m.at}>
            <time>{m.direction === "down" ? "▼" : "▲"}</time>
            <span><code>{m.topic}</code> <span className="muted">{m.payload}</span></span>
          </li>
        ))}
      </ul>
    </>
  ),
  robot: (state) => {
    const last = state.telemetry.at(-1);
    return (
      <>
        <Steps lines={[
          "It only does what a command says: turn, drive, sweep, stop. No heartbeat from the server for 3 s: it stops.",
          "Built from the shopping list, at real size (13.5 cm round). The numbers on the model match this list:",
        ]} />
        <ol className="parts">
          {PARTS.map((part) => <li key={part.node}><strong>{part.name}</strong> <span className="muted">{part.job}</span></li>)}
        </ol>
        <Facts rows={[
          ["State", state.robotState ?? "—"],
          ["Position", state.pose ? `${state.pose.x.toFixed(1)}, ${state.pose.y.toFixed(1)} cm · ${state.pose.heading.toFixed(0)}°` : "—"],
          ["Battery", last?.battery_v != null ? `${last.battery_v.toFixed(2)} V at ${clock(last.ts)}` : "—"],
        ]} />
      </>
    );
  },
};
