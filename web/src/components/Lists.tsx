/**
 * The three lists: the job index on Records (each job's "before" picture and what it cleaned), the alerts, and
 * the steps on Live (what the system just did, in plain words, newest first). Rows on hairlines, no boxes:
 * the page is one drawing sheet (DESIGN.md).
 */
import type { Alert, Job } from "../api/types";
import { clock } from "../state/format";
import type { StoryLine } from "../state/live";
import { jobOutcome } from "../state/outcome";
import { JobPhoto } from "./JobPhoto";

export function Jobs({ jobs }: { jobs: Job[] }) {
  if (jobs.length === 0) {
    return <p className="empty">No jobs yet. Pour some ash on the desk and press Clean now on Live.</p>;
  }
  return (
    <ol className="jobs" aria-label="Cleaning jobs, newest first">
      {jobs.map((job) => {
        const outcome = jobOutcome(job);
        return (
          <li key={job.id}>
            <JobPhoto job={job} />
            <div>
              <h3 className={`outcome ${outcome.tone}`}>{outcome.headline}</h3>
              <p>{outcome.detail || "Running now."}</p>
            </div>
            <p className="when">
              <span>Job {job.id}</span>
              <time className="num">{clock(job.started)}</time>
            </p>
          </li>
        );
      })}
    </ol>
  );
}

export function Alerts({ alerts }: { alerts: Alert[] }) {
  if (alerts.length === 0) return <p className="empty">Nothing has gone wrong.</p>;
  return (
    <ul className="lines">
      {alerts.map((alert) => (
        <li key={alert.id}><time className="num">{clock(alert.ts)}</time><span>{alert.text}</span></li>
      ))}
    </ul>
  );
}

export function StoryLog({ story }: { story: StoryLine[] }) {
  return (
    <section className="story" aria-labelledby="story-title">
      <h2 id="story-title" className="caption">Steps</h2>
      {story.length === 0 ? <p className="empty">Each step of a job shows up here as it happens.</p> : (
        <ul className="lines" aria-live="polite">
          {story.map((line, index) => (
            <li key={`${line.ts}-${index}`}><time className="num">{clock(line.ts)}</time><span>{line.text}</span></li>
          ))}
        </ul>
      )}
    </section>
  );
}
