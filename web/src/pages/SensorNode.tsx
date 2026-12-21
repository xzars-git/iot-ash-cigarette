/**
 * The Sensor node page: everything about the gas-sensor board in one place. The hero is the board's own light: a lens that is a copy of
 * its RGB LED, a sentence for what it shows, the newest gas reading as a big number, and the parts with their LED colours. Below: the
 * last 24 hours as a strip chart with a rule at every gas alarm, the node's alerts as a timeline, and the 5 second replays.
 *
 * One variable, `--lamp`, carries the concept: the hero sets it from the node's state (the board's colour language: all fine = white,
 * yellow, blue, purple in turn; a broken part = its colour; gas alarm = red), and everything that shows state reads it.
 *
 * In ?demo there is no board: a made-up node is shown, and buttons flip it between states so the page and the LED language can be
 * demonstrated. A sample replay is drawn in the browser.
 *
 * Data flow: LiveState (status robots[].health, alerts, live readings) + api/useNodeReadings + api/useClips ──▶ state/node.ts ──▶ this page
 */
import { useEffect, useMemo, useState } from "react";
import type { Robot, TelemetryRow } from "../api/types";
import { useClips } from "../api/useClips";
import { useNodeReadings } from "../api/useNodeReadings";
import { GasReplays } from "../components/GasReplays";
import { lampClass, NodeLed } from "../components/NodeLed";
import { NodeAlerts } from "../components/NodeAlerts";
import { NodeParts } from "../components/NodeParts";
import { StripChart } from "../components/StripChart";
import { DEMO_CLIP, DEMO_SCENARIOS, demoFrames, demoNode, type DemoScenario } from "../demo/node";
import { isDemo } from "../demo/player";
import { ago } from "../state/format";
import { healthLine } from "../state/health";
import type { LiveState } from "../state/live";
import { gasDetailLine, gasFaultText } from "../state/gas";
import { alertKind, downsample, ledState, ledSummary, mergeReadings, nodeSentence, pickNode } from "../state/node";
import "./node.css";

const MAX_POINTS = 240; // a day is 2880 readings: more than a chart this wide can show

export default function SensorNode({ state }: { state: LiveState }) {
  const demo = isDemo();
  const [scenario, setScenario] = useState<DemoScenario>("ok");
  const [, setSecond] = useState(0);
  useEffect(() => { // a clock that ticks every second, so "3 s ago" keeps counting between messages
    const timer = window.setInterval(() => setSecond((n) => n + 1), 1000);
    return () => window.clearInterval(timer);
  }, []);
  const fake = useMemo(() => (demo ? demoNode(scenario, Date.now() / 1000) : null), [demo, scenario]);
  const realNode = pickNode(state.status?.robots ?? []);
  const node = fake?.node ?? realNode;
  const readings = useNodeReadings(demo ? null : realNode?.id ?? null, state.alerts[0]?.id);
  const clips = useClips(state.alerts[0]?.id);
  // the stored 24 hours, then the readings that arrived live since (the /ws events), so a new reading shows the moment it is sent
  const rows = fake ? fake.readings : mergeReadings(readings, state.telemetry.filter((row) => row.robot_id === realNode?.id));
  const alerts = fake?.alerts ?? state.alerts.filter((alert) => node && alert.text.includes(node.id));
  const shownClips = demo ? [DEMO_CLIP(Date.now() / 1000)] : clips.filter((clip) => clip.robot_id === node?.id);

  return (
    <div className="node-page">
      <header className="records-head">
        <h2>Sensor node</h2>
        <p>{node ? nodeSentence(node) : "No sensor node has reported yet."}</p>
      </header>
      {demo && <DemoSwitch scenario={scenario} onPick={setScenario} />}
      {node === null ? (
        <p className="empty">A sensor node (firmware/iot-ash) appears here once it sends its first status report. See firmware/iot-ash/README.md.</p>
      ) : (
        <>
          <Hero node={node} latest={rows.at(-1)} />
          <Readings rows={rows} alarmTimes={alerts.filter((alert) => alertKind(alert.text) === "gas").map((alert) => alert.ts)} />
          <div className="node-cols">
            <section aria-labelledby="node-alerts-title">
              <h3 id="node-alerts-title" className="records-sub">Alerts from this node</h3>
              <NodeAlerts alerts={alerts} />
            </section>
            <section aria-labelledby="node-replays-title">
              <h3 id="node-replays-title" className="records-sub">Gas replays</h3>
              <GasReplays clips={shownClips} load={demo ? demoFrames : undefined} />
            </section>
          </div>
        </>
      )}
    </div>
  );
}

/** The board's light, what it means, the newest reading and the parts. The class sets `--lamp` for everything inside. */
function Hero({ node, latest }: { node: Robot; latest: TelemetryRow | undefined }) {
  const led = ledState({ online: node.online, health: node.health });
  const gasFault = gasFaultText(node.health);
  return (
    <section className={`node-hero ${lampClass(led)}`} aria-label="Board status">
      <NodeLed state={led} />
      <div className="hero-body">
        <p className={`hero-state ${led.kind === "ok" ? "good" : "bad"}`}>{ledSummary(led)}</p>
        {latest && (
          <p className="gas-now">
            <i className="lamp-dot" aria-hidden="true" />
            <span className="num tick" key={latest.gas_raw ?? "none"}>{latest.gas_raw ?? "–"}</span>
            <span className="unit">gas counts</span>
            <span className="muted">{ago(Date.now() / 1000 - latest.ts)}</span>
          </p>
        )}
        {latest && <p className="gas-detail num">{gasDetailLine(latest)}</p>}
        {gasFault && <p className="gas-fault">{gasFault}</p>}
        <NodeParts node={node} />
        {node.health && <p className="hero-meta num">{healthLine(node.id, node.health)}</p>}
      </div>
    </section>
  );
}

/** The last 24 hours as a strip chart, with a rule where each gas alarm went off, and a sentence about the highest reading. */
function Readings({ rows, alarmTimes }: { rows: TelemetryRow[]; alarmTimes: number[] }) {
  const points = useMemo(() => downsample(rows, MAX_POINTS), [rows]);
  const peak = points.reduce((best, point) => (point.gas > best.gas ? point : best), points[0] ?? { ts: 0, gas: 0 });
  return (
    <section aria-labelledby="node-readings-title">
      <h3 id="node-readings-title" className="records-sub">Gas readings, last 24 hours</h3>
      {rows.length === 0 ? <p className="empty">No readings yet. The node sends one every 30 seconds.</p> : (
        <>
          <StripChart points={points} alarmTimes={alarmTimes} label="Gas sensor readings over the last 24 hours" />
          <p className="note">{rows.length} readings, the highest {peak.gas}.{alarmTimes.length > 0 ? ` An ember rule marks each gas alarm (${alarmTimes.length}).` : ""}</p>
        </>
      )}
    </section>
  );
}

/** The demo's state buttons. */
function DemoSwitch({ scenario, onPick }: { scenario: DemoScenario; onPick: (next: DemoScenario) => void }) {
  return (
    <div className="source" role="group" aria-label="Demo: pick a state of the made-up node">
      {DEMO_SCENARIOS.map(({ value, label }) => (
        <button key={value} aria-pressed={scenario === value} onClick={() => onPick(value)}>{label}</button>
      ))}
    </div>
  );
}
