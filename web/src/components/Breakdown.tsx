/**
 * Three short lists under the charts on Insights: how the jobs ended, what started them, and why they failed. Rows on
 * hairlines like the other lists (components/Lists.tsx): a label on the left, a count on the right.
 *
 * Data flow: pages/Insights.tsx (the Insights numbers) ──props──▶ Breakdown
 */
import type { Insights } from "../api/types";

const TRIGGER_NAMES: Record<string, string> = { manual: "Clean now button", phone: "Phone, after a photo", auto: "Patrol, by itself" };

export function Breakdown({ data }: { data: Insights }) {
  const { jobs, by_trigger, failures } = data;
  return (
    <div className="breakdown">
      <List title="How jobs ended" rows={[["Desk clean", jobs.done], ["Stopped by you", jobs.stopped], ["Did not finish", jobs.aborted]]} />
      <List title="What started them" rows={Object.entries(by_trigger).map(([name, count]): [string, number] => [TRIGGER_NAMES[name] ?? name, count])} />
      <List title="Why jobs did not finish" rows={failures.map(({ reason, count }): [string, number] => [reason, count])} none="No job failed." />
    </div>
  );
}

function List({ title, rows, none }: { title: string; rows: [string, number][]; none?: string }) {
  return (
    <section>
      <h3 className="caption">{title}</h3>
      {rows.length === 0 ? <p className="empty">{none}</p> : (
        <ul className="facts-list">
          {rows.map(([label, count]) => <li key={label}><span>{label}</span><span className="num">{count}</span></li>)}
        </ul>
      )}
    </section>
  );
}
