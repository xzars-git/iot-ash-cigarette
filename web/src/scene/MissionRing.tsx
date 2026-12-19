/**
 * The mission's state machine drawn as a ring (SVG): the phases in their usual order, the current one lit.
 * PAUSED sits in the middle: any phase can pause, and a pause either resumes or ends the job.
 */
import type { Phase } from "../api/types";

const RING: Phase[] = ["IDLE", "LOCATING", "DRIVING", "SWEEPING"];
const RADIUS = 62;

export function MissionRing({ phase }: { phase: Phase }) {
  return (
    <svg className="ring" viewBox="-100 -88 200 176" role="img" aria-label={`Mission state: ${phase}`}>
      <circle r={RADIUS} className="ring-path" />
      {RING.map((name, index) => {
        const angle = (index / RING.length) * 2 * Math.PI - Math.PI / 2; // IDLE at the top, clockwise
        return <Node key={name} name={name} x={Math.cos(angle) * RADIUS} y={Math.sin(angle) * RADIUS} lit={name === phase} />;
      })}
      <Node name="PAUSED" x={0} y={0} lit={phase === "PAUSED"} />
    </svg>
  );
}

function Node({ name, x, y, lit }: { name: string; x: number; y: number; lit: boolean }) {
  return (
    <g transform={`translate(${x} ${y})`} className={lit ? "ring-node lit" : "ring-node"}>
      <rect x={-34} y={-11} width={68} height={22} rx={11} />
      <text textAnchor="middle" dy="4">{name}</text>
    </g>
  );
}
