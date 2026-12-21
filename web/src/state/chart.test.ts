import { describe, expect, it } from "vitest";
import { nearestIndex, niceMax, trace } from "./chart";

const points = [{ ts: 100, gas: 0 }, { ts: 200, gas: 50 }, { ts: 300, gas: 100 }];

describe("niceMax", () => {
  it("rounds the top of the chart up to a round number with some room above the highest reading", () => {
    expect(niceMax(0)).toBe(100);
    expect(niceMax(60)).toBe(100);
    expect(niceMax(95)).toBe(200); // 10 % of room above 95 does not fit under 100
    expect(niceMax(230)).toBe(500);
    expect(niceMax(900)).toBe(1000);
  });

  it("never goes above what the sensor can read", () => {
    expect(niceMax(4000)).toBe(4095);
    expect(niceMax(9999)).toBe(4095);
  });
});

describe("trace", () => {
  it("lays readings on a box: time left to right, gas bottom to top", () => {
    const t = trace(points, 1000, 200, 0);
    expect(t.max).toBe(200); // 100 + 10 % room → 200
    expect(t.xs).toEqual([0, 500, 1000]);
    expect(t.ys).toEqual([200, 150, 100]);
    expect(t.line).toBe("M0 200L500 150L1000 100");
    expect(t.area).toBe("M0 200L500 150L1000 100L1000 200L0 200Z");
  });

  it("keeps the padding above and below, so a peak is not cut at the box edge", () => {
    const t = trace(points, 1000, 200, 10);
    expect(Math.min(...t.ys)).toBeGreaterThanOrEqual(10);
    expect(Math.max(...t.ys)).toBeLessThanOrEqual(190);
  });

  it("copes with nothing, and with a single reading", () => {
    expect(trace([], 1000, 200).line).toBe("");
    const one = trace([{ ts: 5, gas: 40 }], 1000, 200, 0);
    expect(one.xs).toEqual([0]);
    expect(one.line).toBe("M0 120"); // 40 of a top of 100, on a box 200 high
  });
});

describe("nearestIndex", () => {
  it("finds the reading nearest to a place across the chart, 0 for the left edge and 1 for the right", () => {
    expect(nearestIndex(points, 0)).toBe(0);
    expect(nearestIndex(points, 0.45)).toBe(1);
    expect(nearestIndex(points, 1)).toBe(2);
  });

  it("clamps a pointer that is outside the chart, and says -1 when there are no readings", () => {
    expect(nearestIndex(points, -3)).toBe(0);
    expect(nearestIndex(points, 9)).toBe(2);
    expect(nearestIndex([], 0.5)).toBe(-1);
  });
});
