/**
 * The strip chart's geometry, as pure functions (tested in chart.test.ts): the top of the scale, the line and the area under it
 * laid on a box, and which reading a pointer is nearest to. The chart (components/StripChart.tsx) only draws what these return.
 *
 * Data flow: state/node.downsample ──▶ GasPoint[] ──trace──▶ SVG path strings ──▶ components/StripChart.tsx
 */
import type { GasPoint } from "./node";

const SCALE_STEPS = [100, 200, 500, 1000, 2000]; // the tops a chart may have, in ADC counts
const SENSOR_MAX = 4095; // the 12-bit converter's highest reading
const HEADROOM = 1.1; // the highest reading uses at most 1 / 1.1 of the height

/** The top of the scale: the smallest round number with 10 % of room above `highest`; never above what the sensor can read. */
export function niceMax(highest: number): number {
  return SCALE_STEPS.find((step) => step >= highest * HEADROOM) ?? SENSOR_MAX;
}

export interface Trace {
  line: string; // an SVG path through every reading
  area: string; // the same path closed down to the bottom of the box, for a light fill
  max: number; // the value at the top of the box
  xs: number[]; // each reading's place, in the box's units
  ys: number[];
}

const round = (value: number) => Math.round(value * 10) / 10;

/** Lays the readings on a `width` x `height` box, with `pad` above and below: time runs left to right, gas bottom to top. */
export function trace(points: GasPoint[], width: number, height: number, pad = 6): Trace {
  if (points.length === 0) return { line: "", area: "", max: niceMax(0), xs: [], ys: [] };
  const max = niceMax(Math.max(...points.map((point) => point.gas)));
  const start = points[0].ts;
  const span = Math.max(points[points.length - 1].ts - start, 1); // one reading, or all at the same moment: no division by zero
  const xs = points.map((point) => round(((point.ts - start) / span) * width));
  const ys = points.map((point) => round(height - pad - (point.gas / max) * (height - 2 * pad)));
  const line = xs.map((x, index) => `${index === 0 ? "M" : "L"}${x} ${ys[index]}`).join("");
  const area = `${line}L${xs[xs.length - 1]} ${height}L${xs[0]} ${height}Z`;
  return { line, area, max, xs, ys };
}

/** The index of the reading nearest to a place across the chart (0 = the left edge, 1 = the right edge), or -1 without readings.
 * A place outside the chart gives the first or the last reading. */
export function nearestIndex(points: GasPoint[], fraction: number): number {
  if (points.length === 0) return -1;
  const start = points[0].ts;
  const span = Math.max(points[points.length - 1].ts - start, 1);
  const target = Math.min(Math.max(fraction, 0), 1);
  let best = 0;
  points.forEach((point, index) => {
    if (Math.abs((point.ts - start) / span - target) < Math.abs((points[best].ts - start) / span - target)) best = index;
  });
  return best;
}
