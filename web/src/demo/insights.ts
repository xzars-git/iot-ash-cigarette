/**
 * Made-up Insights numbers for ?demo (no server, so no history to count). The shapes match GET /api/insights; the
 * values are a plausible month of use with an evening peak in the air, so the page can be shown and tested offline.
 * The Insights page says "Demo" whenever it shows these.
 */
import type { Insights, InsightsSource } from "../api/types";

const DAY_MS = 86_400_000;
const DAYS = 30;

/** A month of sample history for `source`. Deterministic: the same call always gives the same numbers. */
export function demoInsights(source: InsightsSource): Insights {
  const cleanedByDay = (index: number) => (index % 4 === 0 ? 0 : (index * 5) % 7);   // some empty days, some busy ones
  const per_day = Array.from({ length: DAYS }, (_, index) => ({
    day: new Date(Date.now() - (DAYS - 1 - index) * DAY_MS).toISOString().slice(0, 10),
    jobs: cleanedByDay(index) === 0 ? 0 : 1 + (index % 3),
    cleaned: cleanedByDay(index),
  }));
  const cleaned = per_day.reduce((sum, day) => sum + day.cleaned, 0);
  const jobs = per_day.reduce((sum, day) => sum + day.jobs, 0);
  const air = Array.from({ length: 24 }, (_, hour) => ({ hour, gas: 380 + (hour >= 19 && hour <= 23 ? 40 * (hour - 17) : 12 * (hour % 5)), n: 1800 }));
  const aborted = Math.max(1, Math.round(jobs * 0.08));
  return {
    source, days: DAYS,
    jobs: { total: jobs, done: jobs - aborted - 1, stopped: 1, aborted, success_rate: (jobs - aborted - 1) / jobs },
    ash: { found: cleaned + 4, cleaned, left: 4, clean_rate: cleaned / (cleaned + 4) },
    speed: { s_per_sweep: 9.6, avg_job_s: 71 },
    by_trigger: { manual: Math.round(jobs * 0.6), phone: jobs - Math.round(jobs * 0.6) },
    failures: [{ reason: "robot found a desk edge", count: Math.max(1, aborted - 1) }, { reason: "no ack in 10 s", count: 1 }],
    per_day, battery: { avg_drop_v: 0.06, jobs: Math.max(1, jobs - 2) }, air,
  };
}
