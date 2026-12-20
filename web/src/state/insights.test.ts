import { describe, expect, it } from "vitest";
import type { AirHour, Insights } from "../api/types";
import { airNote, barHeights, defaultSource, insightsHeadline, peakIndex, percent, perDayNote } from "./insights";

const hours = (gas: Record<number, number>, n = 10): AirHour[] =>
  Array.from({ length: 24 }, (_, hour) => (hour in gas ? { hour, gas: gas[hour], n } : { hour, gas: null, n: 0 }));

const data = (fields: Partial<Insights> = {}): Insights => ({
  source: "real", days: 30,
  jobs: { total: 12, done: 10, stopped: 1, aborted: 1, success_rate: 10 / 12 },
  ash: { found: 35, cleaned: 31, left: 4, clean_rate: 31 / 35 },
  speed: { s_per_sweep: 7.4, avg_job_s: 62 },
  by_trigger: { manual: 9, phone: 3 }, failures: [],
  per_day: [], battery: { avg_drop_v: null, jobs: 0 }, air: hours({}), ...fields,
});

describe("percent", () => {
  it("rounds a ratio, and shows a dash when there is no data", () => {
    expect(percent(10 / 12)).toBe("83%");
    expect(percent(0)).toBe("0%");
    expect(percent(null)).toBe("–");
  });
});

describe("insightsHeadline", () => {
  it("adds the history up in one sentence", () => {
    expect(insightsHeadline(data())).toBe("12 jobs in 30 days: 83% finished, 31 of 35 ash patches cleaned.");
    expect(insightsHeadline(data({ days: 7, jobs: { total: 1, done: 1, stopped: 0, aborted: 0, success_rate: 1 } })))
      .toContain("1 job in 7 days: 100% finished");
  });

  it("says plainly when nothing has finished or no ash was ever found", () => {
    const none = data({ jobs: { total: 0, done: 0, stopped: 0, aborted: 0, success_rate: null } });
    expect(insightsHeadline(none)).toBe("No finished jobs in the last 30 days.");
    expect(insightsHeadline(data({ ash: { found: 0, cleaned: 0, left: 0, clean_rate: null } })))
      .toBe("12 jobs in 30 days: 83% finished. No ash was found.");
  });
});

describe("barHeights", () => {
  it("scales the tallest bar to 1 and keeps empty bars at 0", () => {
    expect(barHeights([0, 2, 4])).toEqual([0, 0.5, 1]);
    expect(barHeights([0, 0])).toEqual([0, 0]); // nothing to scale by: no division by zero
    expect(barHeights([])).toEqual([]);
  });
});

describe("peakIndex", () => {
  it("finds the tallest bar, the first on a tie, and none when nothing is above zero", () => {
    expect(peakIndex([1, 5, 5, 2])).toBe(1);
    expect(peakIndex([0, 0])).toBeUndefined();
    expect(peakIndex([])).toBeUndefined();
  });
});

describe("airNote", () => {
  it("names the dirtiest hour and how far it is above the average", () => {
    expect(airNote(hours({ 8: 400, 14: 400, 22: 800, 23: 400 }))).toBe(
      "The air is dirtiest around 22:00: a raw sensor value of 800, 1.6× the average of 500.");
  });

  it("says when the air is steady, or when there are too few readings to say anything", () => {
    expect(airNote(hours({ 8: 400, 14: 410, 22: 405, 23: 400 }))).toBe("The air is steady through the day.");
    expect(airNote(hours({ 8: 400, 14: 900 }))).toBe("Not enough air readings yet: the sensor must report in at least 4 different hours.");
  });
});

describe("perDayNote", () => {
  const days = (cleaned: number[]) => cleaned.map((value, index) => ({ day: `2026-12-${String(index + 1).padStart(2, "0")}`, jobs: value ? 1 : 0, cleaned: value }));

  it("names the busiest day", () => {
    expect(perDayNote(days([0, 4, 9, 0]))).toBe("Busiest day: 2026-12-03, 9 ash patches cleaned.");
  });

  it("says when nothing was cleaned", () => {
    expect(perDayNote(days([0, 0]))).toBe("No ash was cleaned in this time.");
  });
});

describe("defaultSource", () => {
  it("shows the simulation's history while the server runs a simulation, the real robot's otherwise", () => {
    expect(defaultSource(true)).toBe("sim");
    expect(defaultSource(false)).toBe("real");
  });
});
