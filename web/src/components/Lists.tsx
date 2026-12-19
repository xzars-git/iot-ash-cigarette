/**
 * The three lists of the dashboard: recent jobs (with result and duration), alerts, and the story log (what the
 * system just did, in plain words, newest first).
 */
import type { Alert, Job } from "../api/types";
import { clock, duration } from "../state/format";
import type { StoryLine } from "../state/live";

const RESULT_TONE: Record<string, string> = { done: "ok", aborted: "bad", stopped: "accent" };

export function Jobs({ jobs }: { jobs: Job[] }) {
  return (
    <section className="card" aria-labelledby="jobs-title">
      <h2 id="jobs-title">Recent jobs</h2>
      {jobs.length === 0 ? <p className="empty">No cleaning jobs yet.</p> : (
        <ul className="list">
          {jobs.map((job) => (
            <li key={job.id}>
              <time>{clock(job.started)}</time>
              <span className={`badge ${RESULT_TONE[job.result ?? ""] ?? "accent"}`}>{job.result ?? "running"}</span>
              <span>
                Job {job.id}
                {job.ended ? `, ${duration(job.ended - job.started)}` : ""}
                {job.reason ? <span className="muted"> · {job.reason}</span> : null}
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

export function Alerts({ alerts }: { alerts: Alert[] }) {
  return (
    <section className="card" aria-labelledby="alerts-title">
      <h2 id="alerts-title">Alerts</h2>
      {alerts.length === 0 ? <p className="empty">Nothing went wrong.</p> : (
        <ul className="list">
          {alerts.map((alert) => (
            <li key={alert.id}><time>{clock(alert.ts)}</time><span>{alert.text}</span></li>
          ))}
        </ul>
      )}
    </section>
  );
}

export function StoryLog({ story }: { story: StoryLine[] }) {
  return (
    <section className="card span-2" aria-labelledby="story-title">
      <h2 id="story-title">What just happened</h2>
      {story.length === 0 ? <p className="empty">Live steps appear here when a job runs.</p> : (
        <ul className="list" aria-live="polite">
          {story.map((line, index) => (
            <li key={`${line.ts}-${index}`}><time>{clock(line.ts)}</time><span>{line.text}</span></li>
          ))}
        </ul>
      )}
    </section>
  );
}
