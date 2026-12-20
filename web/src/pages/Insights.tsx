/**
 * The Insights page: the cleaning history turned into answers. One sentence adds it up; four numbers say how it went;
 * two charts show when ash was cleaned and when the air was worst; three short lists say how jobs ended, what started
 * them and why they failed. Read-only: the numbers come from the server (GET /api/insights), the wording from
 * state/insights.ts, so this file only lays them out.
 *
 * Which history: the real robot, the simulation, or both. Simulated jobs run the same code but not the same desk, so they
 * are never mixed in silently: the page starts on the source that matches the server (simulation or real) and says what it shows.
 */
import { useState } from "react";
import { useInsights, INSIGHT_DAYS } from "../api/useInsights";
import type { Insights as InsightsData, InsightsSource } from "../api/types";
import { Bars } from "../components/Bars";
import { Breakdown } from "../components/Breakdown";
import { isDemo } from "../demo/player";
import { duration } from "../state/format";
import type { LiveState } from "../state/live";
import { airNote, defaultSource, insightsHeadline, peakIndex, percent, perDayNote } from "../state/insights";
import "./insights.css";

const SOURCES: { value: InsightsSource; label: string }[] = [
  { value: "real", label: "Real robot" }, { value: "sim", label: "Simulation" }, { value: "all", label: "Both" },
];

export function Insights({ state }: { state: LiveState }) {
  const [picked, setPicked] = useState<InsightsSource | null>(null);
  const source = picked ?? defaultSource(state.sim);
  const newest = state.jobs[0];
  const { data, error } = useInsights(source, `${newest?.id}-${newest?.result}`);

  return (
    <div className="insights">
      <header className="records-head">
        <h2>Insights</h2>
        <p>{data ? insightsHeadline(data) : error || "Loading…"}</p>
      </header>
      <div className="source" role="group" aria-label="Which jobs to count">
        {SOURCES.map(({ value, label }) => (
          <button key={value} aria-pressed={source === value} onClick={() => setPicked(value)}>{label}</button>
        ))}
      </div>
      {isDemo() && <p className="note">Demo: these numbers are made up. No server is connected.</p>}
      {data && data.jobs.total > 0 && <Report data={data} />}
      {data && data.jobs.total === 0 && (
        <p className="empty">Nothing to show for this choice yet. Finished jobs appear here as soon as they end.</p>
      )}
    </div>
  );
}

function Report({ data }: { data: InsightsData }) {
  const { jobs, ash, speed, battery, per_day, air } = data;
  const cleaned = per_day.map((day) => day.cleaned);
  const gas = air.map((hour) => hour.gas ?? 0);
  return (
    <>
      <dl className="stats">
        <Stat label="jobs that finished" value={percent(jobs.success_rate)} note={`${jobs.done} of ${jobs.total}`} />
        <Stat label="ash patches cleaned" value={percent(ash.clean_rate)} note={`${ash.cleaned} of ${ash.found}`} />
        <Stat label="time for one sweep" value={speed.s_per_sweep === null ? "–" : duration(speed.s_per_sweep)}
          note={speed.avg_job_s === null ? "" : `a finished job takes ${duration(speed.avg_job_s)}`} />
        <Stat label="battery used in a job" value={battery.avg_drop_v === null ? "–" : `${battery.avg_drop_v.toFixed(2)} V`}
          note={battery.jobs === 0 ? "no readings during jobs" : `over ${battery.jobs} jobs`} />
      </dl>
      <section aria-labelledby="per-day-title">
        <h3 id="per-day-title" className="records-sub">Ash patches cleaned each day</h3>
        <Bars values={cleaned} highlight={peakIndex(cleaned)}
          titles={per_day.map((day) => `${day.day}: ${day.cleaned} cleaned in ${day.jobs} jobs`)}
          firstLabel={per_day[0].day} lastLabel="today" label={`Ash patches cleaned each day, last ${INSIGHT_DAYS} days`} />
        <p className="note">{perDayNote(per_day)}</p>
      </section>
      <section aria-labelledby="air-title">
        <h3 id="air-title" className="records-sub">Air by hour of the day</h3>
        <Bars values={gas} highlight={peakIndex(gas)}
          titles={air.map((hour) => `${String(hour.hour).padStart(2, "0")}:00 ${hour.gas === null ? "no readings" : `raw ${Math.round(hour.gas)}`}`)}
          firstLabel="00:00" lastLabel="23:00" label="Average gas sensor reading for each hour of the day" />
        <p className="note">{airNote(air)}</p>
      </section>
      <Breakdown data={data} />
    </>
  );
}

function Stat({ label, value, note }: { label: string; value: string; note: string }) {
  return (
    <div>
      <dt>{label}</dt>
      <dd className="num">{value}</dd>
      {note && <dd className="note">{note}</dd>}
    </div>
  );
}
