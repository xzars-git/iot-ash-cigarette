/**
 * A paper strip chart of the gas readings: a hairline trace with a light fill, an ember rule at every gas alarm, a dot at the newest
 * reading in the lamp colour, and a crosshair that follows the pointer (or the arrow keys) with a readout above the plot. It is plain SVG
 * for the lines and HTML for the text, so the text never stretches with the box.
 *
 * Reading it: time runs left to right (the oldest reading at the left edge, the newest at the right), the scale on the left says what
 * the top of the box is. The geometry (scale, path, nearest reading) is in state/chart.ts; this file only draws and listens.
 *
 * Data flow: state/node.downsample ──▶ points ──state/chart.trace──▶ paths ──▶ this component
 */
import { useMemo, useRef, useState, type KeyboardEvent, type PointerEvent } from "react";
import { clock } from "../state/format";
import { nearestIndex, trace } from "../state/chart";
import type { GasPoint } from "../state/node";

const W = 1000; // the SVG box, in its own units: it is stretched to the element's width
const H = 220;
const PAD = 8;

export function StripChart({ points, alarmTimes, label }: { points: GasPoint[]; alarmTimes: number[]; label: string }) {
  const plot = useRef<HTMLDivElement>(null);
  const [hover, setHover] = useState<number | null>(null);
  const t = useMemo(() => trace(points, W, H, PAD), [points]);
  if (points.length === 0) return null;

  const start = points[0].ts;
  const span = Math.max(points[points.length - 1].ts - start, 1);
  const shown = Math.min(hover ?? points.length - 1, points.length - 1); // the hovered reading, else the newest
  const marks = alarmTimes.filter((ts) => ts >= start && ts <= start + span).map((ts) => ((ts - start) / span) * W);
  const left = (x: number) => `${(x / W) * 100}%`;
  const top = (y: number) => `${(y / H) * 100}%`;
  const valueY = (value: number) => H - PAD - (value / t.max) * (H - 2 * PAD);

  const onPointer = (event: PointerEvent<HTMLDivElement>) => {
    const box = plot.current?.getBoundingClientRect();
    if (box) setHover(nearestIndex(points, (event.clientX - box.left) / box.width));
  };
  const onKey = (event: KeyboardEvent<HTMLDivElement>) => {
    const step = { ArrowLeft: -1, ArrowRight: 1 }[event.key as "ArrowLeft" | "ArrowRight"];
    if (step) setHover(Math.min(Math.max(shown + step, 0), points.length - 1));
    else if (event.key === "Home") setHover(0);
    else if (event.key === "End" || event.key === "Escape") setHover(null);
    else return;
    event.preventDefault();
  };

  return (
    <figure className="strip">
      <figcaption className="strip-readout" aria-live="off">
        <span className="num">{points[shown].gas}</span>
        <span className="muted"> counts at {clock(points[shown].ts)}{hover === null ? " (newest)" : ""}</span>
      </figcaption>
      <div className="strip-plot" ref={plot} role="group" aria-label={`${label}. Use the left and right arrow keys to read each point.`} tabIndex={0}
        onPointerMove={onPointer} onPointerLeave={() => setHover(null)} onKeyDown={onKey} onBlur={() => setHover(null)}>
        <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" aria-hidden="true">
          {[0, t.max / 2, t.max].map((value) => <line key={value} className="grid" x1={0} x2={W} y1={valueY(value)} y2={valueY(value)} />)}
          <path className="area" d={t.area} />
          {marks.map((x) => <line key={x} className="alarm" x1={x} x2={x} y1={0} y2={H} />)}
          <path className="trace" d={t.line} />
        </svg>
        <span className="y y-top num">{t.max}</span>
        <span className="y y-mid num">{t.max / 2}</span>
        <span className="y y-low num">0</span>
        <i className="cross" style={{ left: left(t.xs[shown]) }} />
        <i className={`dot ${hover === null ? "live" : ""}`} style={{ left: left(t.xs[shown]), top: top(t.ys[shown]) }} />
      </div>
      <div className="strip-axis num"><span>{clock(start)}</span><span>{clock(start + span / 2)}</span><span>now</span></div>
    </figure>
  );
}
