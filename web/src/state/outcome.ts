/**
 * A cleaning job's result in plain words: what the user wants to know first ("is my desk clean?"), not the
 * mission's states. Used by the mission card on Live (the last job) and the job list on Records. Pure, tested in
 * outcome.test.ts.
 *
 * Data flow: Job (from /api/jobs or a /ws "job" event) ──jobOutcome──▶ { headline, detail, tone }
 */
import type { CheckResult, Job } from "../api/types";
import { duration } from "./format";

export interface Outcome {
  headline: string; // "Cleaned all 3 ash spots"
  detail: string; // "in 1 min 12 s · 3 sweeps"
  tone: "ok" | "accent" | "bad"; // the badge colour: done / running or stopped / did not finish
}

const spots = (count: number) => `${count} ash ${count === 1 ? "spot" : "spots"}`;

/** What the job did, in one headline and one detail line. */
export function jobOutcome(job: Job): Outcome {
  if (job.result === null || job.ended === null) return { headline: "Cleaning…", detail: "", tone: "accent" };
  const took = `in ${duration(job.ended - job.started)}`;
  const found = job.ash_found;
  const cleaned = found === null ? null : found - (job.ash_left ?? found);
  const tally = found === null ? "no good measurement" : `${cleaned} of ${spots(found)} cleaned`;

  if (job.result === "done") {
    if (!found) return { headline: "The desk was already clean", detail: took, tone: "ok" };
    const sweeps = `${job.sweeps} ${job.sweeps === 1 ? "sweep" : "sweeps"}`;
    const all = found === 1 ? "Cleaned the ash spot" : `Cleaned all ${spots(found)}`; // never "all 1 ash spot"
    const headline = cleaned === found ? all : `Cleaned ${cleaned} of ${spots(found)}`;
    return { headline, detail: `${took} · ${sweeps}`, tone: "ok" };
  }
  if (job.result === "stopped") return { headline: "Stopped by you", detail: `${tally} · ${took}`, tone: "accent" };
  return { headline: "Did not finish", detail: `${job.reason ?? "unknown reason"} · ${tally}`, tone: "bad" };
}

/** The Records headline: how many jobs, and how much ash the finished ones cleaned ("3 jobs · 5 of 6 ash spots
 * cleaned"). A running job counts as a job but not yet as ash: its tally is not final. */
export function jobsSummary(jobs: Job[]): string {
  if (jobs.length === 0) return "";
  const measured = jobs.filter((job) => job.result !== null && job.ash_found !== null);
  const found = measured.reduce((sum, job) => sum + job.ash_found!, 0);
  const left = measured.reduce((sum, job) => sum + (job.ash_left ?? job.ash_found!), 0);
  const count = `${jobs.length} ${jobs.length === 1 ? "job" : "jobs"}`;
  if (measured.length === 0) return count;
  return found === 0 ? `${count} · the desk was already clean` : `${count} · ${found - left} of ${spots(found)} cleaned`;
}

/** The one big button of "Check the desk": the photo comes first, Start cleaning only after a photo that shows ash,
 * and nothing while a job runs (the Stop bar is the only action then). */
export function checkAction(idle: boolean, result: CheckResult | null): "take" | "start" | "none" {
  if (!idle) return "none";
  return result?.ash ? "start" : "take";
}

/** What a photo check found, in one headline and one detail line ("Found 2 ash spots", "Most sure: 91%"). */
export function checkSummary(result: CheckResult): { headline: string; detail: string } {
  if (!result.ash) return { headline: "No ash found", detail: "Nothing to clean on this photo." };
  const best = result.best_conf === null ? "" : `Most sure: ${Math.round(result.best_conf * 100)}%. `;
  return { headline: `Found ${spots(result.patches)}`, detail: `${best}Check the outlines, then clean.` };
}
