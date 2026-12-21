/**
 * The Sensor node page: everything about the gas-sensor board in one place. A virtual copy of the board's LED with a sentence for
 * what it shows; when the node last reported and how each part is; the gas readings of the last 24 hours; the node's alerts (gas
 * alarms, broken parts, going offline); and the 5 second replays the camera recorded at each gas alarm.
 *
 * In ?demo there is no board: a made-up node is shown, and buttons flip it between states (all fine, camera broken, gas sensor
 * broken, gas alarm, offline) so the page and the LED language can be demonstrated. A sample replay is drawn in the browser.
 *
 * Data flow: LiveState (status robots[].health, alerts) + api/useNodeReadings + api/useClips ──▶ state/node.ts ──▶ this page
 */
import { useMemo, useState } from "react";
import { useClips } from "../api/useClips";
import { useNodeReadings } from "../api/useNodeReadings";
import { Bars } from "../components/Bars";
import { GasReplays } from "../components/GasReplays";
import { Alerts } from "../components/Lists";
import { NodeLed } from "../components/NodeLed";
import { DEMO_CLIP, DEMO_SCENARIOS, demoFrames, demoNode, type DemoScenario } from "../demo/node";
import { isDemo } from "../demo/player";
import { clock } from "../state/format";
import { healthLine } from "../state/health";
import type { LiveState } from "../state/live";
import { ledState, ledSummary, nodeSentence, pickNode } from "../state/node";
import { peakIndex } from "../state/insights";
import "./node.css";

export default function SensorNode({ state }: { state: LiveState }) {
  const demo = isDemo();
  const [scenario, setScenario] = useState<DemoScenario>("ok");
  const now = state.status?.server_time ?? Date.now() / 1000;
  const fake = useMemo(() => (demo ? demoNode(scenario, Date.now() / 1000) : null), [demo, scenario]);
  const realNode = pickNode(state.status?.robots ?? []);
  const node = fake?.node ?? realNode;
  const readings = useNodeReadings(demo ? null : realNode?.id ?? null, state.alerts[0]?.id);
  const clips = useClips(state.alerts[0]?.id);
  const rows = fake?.readings ?? readings;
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
          <Status node={node} rows={rows} now={now} />
          <Readings rows={rows} />
          <section aria-labelledby="node-alerts-title">
            <h3 id="node-alerts-title" className="records-sub">Alerts from this node</h3>
            <Alerts alerts={alerts} />
          </section>
          <section aria-labelledby="node-replays-title">
            <h3 id="node-replays-title" className="records-sub">Gas replays</h3>
            <GasReplays clips={shownClips} load={demo ? demoFrames : undefined} />
          </section>
        </>
      )}
    </div>
  );
}

/** The virtual LED, what it means, and the last status report. */
function Status({ node, rows, now }: { node: NonNullable<ReturnType<typeof pickNode>>; rows: { ts: number; gas_raw: number | null }[]; now: number }) {
  const latest = rows.at(-1);
  const state = ledState({ online: node.online, health: node.health, gasReading: latest?.gas_raw ?? null, readingAgeS: latest ? now - latest.ts : null });
  return (
    <section className="node-status" aria-label="Board status">
      <NodeLed state={state} />
      <div>
        <p className={`check-headline ${state.kind === "ok" ? "good" : "bad"}`}>{ledSummary(state)}</p>
        {node.health && <p className="check-note">{healthLine(node.id, node.health)}</p>}
      </div>
    </section>
  );
}

/** The gas readings as bars, the highest one in the ember colour, with a sentence about it. */
function Readings({ rows }: { rows: { ts: number; gas_raw: number | null }[] }) {
  const values = rows.map((row) => row.gas_raw ?? 0);
  const peak = peakIndex(values);
  return (
    <section aria-labelledby="node-readings-title">
      <h3 id="node-readings-title" className="records-sub">Gas readings, last 24 hours</h3>
      {rows.length === 0 ? <p className="empty">No readings yet. A quiet node reports once an hour.</p> : (
        <>
          <Bars values={values} highlight={peak} titles={rows.map((row) => `${clock(row.ts)} · ${row.gas_raw ?? "no reading"}`)}
            firstLabel={clock(rows[0].ts)} lastLabel={clock(rows[rows.length - 1].ts)} label="Gas sensor readings over the last 24 hours" />
          <p className="note">{peak === undefined ? "" : `Highest: ${values[peak]} at ${clock(rows[peak].ts)}. ${rows.length} readings.`}</p>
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
