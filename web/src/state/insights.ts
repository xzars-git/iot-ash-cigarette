/**
 * The Insights page's words and bar heights: the server's numbers (api/types.ts Insights) turned into the sentences a
 * person reads and the 0..1 heights a chart draws. Pure, tested in insights.test.ts.
 *
 * Data flow: GET /api/insights ──▶ Insights ──this module──▶ sentences + bar heights ──▶ pages/Insights.tsx
 */
import type { AirHour, Insights, InsightsSource } from "../api/types";

const MIN_AIR_HOURS = 4;     // fewer hours with readings and "dirtiest hour" would be a guess
const STEADY_BELOW = 1.1;    // the peak is under 10 % above the average: not worth a sentence about

/** A ratio as "83%", or a dash when there was nothing to divide by. */
export const percent = (ratio: number | null) => (ratio === null ? "–" : `${Math.round(ratio * 100)}%`);

/** The simulation's history while the server runs a simulation, the real robot's otherwise. */
export const defaultSource = (sim: boolean): InsightsSource => (sim ? "sim" : "real");

const plural = (count: number, word: string) => `${count} ${word}${count === 1 ? "" : "s"}`;

/** The whole history in one sentence: "12 jobs in 30 days: 83% finished, 31 of 35 ash patches cleaned." */
export function insightsHeadline(data: Insights): string {
  const { jobs, ash, days } = data;
  if (jobs.total === 0) return `No finished jobs in the last ${days} days.`;
  const start = `${plural(jobs.total, "job")} in ${days} days: ${percent(jobs.success_rate)} finished`;
  return ash.found === 0 ? `${start}. No ash was found.` : `${start}, ${ash.cleaned} of ${ash.found} ash patches cleaned.`;
}

/** Bar heights from 0 to 1, the tallest bar being 1. All zeros stay zeros (no division by zero). */
export function barHeights(values: number[]): number[] {
  const tallest = Math.max(0, ...values);
  return values.map((value) => (tallest === 0 ? 0 : value / tallest));
}

/** The index of the largest value (the first one on a tie), or undefined when nothing is above zero. The charts colour
 * this bar and the sentence under the chart names it, so both come from this one rule. */
export function peakIndex(values: number[]): number | undefined {
  const top = Math.max(0, ...values);
  return top > 0 ? values.indexOf(top) : undefined;
}

/** The busiest day of the per-day series, as a sentence. */
export function perDayNote(perDay: Insights["per_day"]): string {
  const peak = peakIndex(perDay.map((day) => day.cleaned));
  if (peak === undefined) return "No ash was cleaned in this time.";
  const { day, cleaned } = perDay[peak];
  return `Busiest day: ${day}, ${cleaned} ash ${cleaned === 1 ? "patch" : "patches"} cleaned.`;
}

/** The hour with the highest gas reading, how far it is above the day's average, or why there is nothing to say. The
 * value is the sensor's raw number, not a concentration: only its change across the day means anything. */
export function airNote(air: AirHour[]): string {
  const withData = air.filter((hour): hour is AirHour & { gas: number } => hour.gas !== null);
  if (withData.length < MIN_AIR_HOURS) {
    return `Not enough air readings yet: the sensor must report in at least ${MIN_AIR_HOURS} different hours.`;
  }
  const readings = withData.reduce((sum, hour) => sum + hour.n, 0);
  const average = withData.reduce((sum, hour) => sum + hour.gas * hour.n, 0) / readings;
  const peak = air[peakIndex(air.map((hour) => hour.gas ?? 0))!]; // there is data (checked above), so some hour is above zero
  const gas = peak.gas!;
  if (gas / average < STEADY_BELOW) return "The air is steady through the day.";
  const at = `${String(peak.hour).padStart(2, "0")}:00`;
  return `The air is dirtiest around ${at}: a raw sensor value of ${Math.round(gas)}, ${(gas / average).toFixed(1)}× the average of ${Math.round(average)}.`;
}
