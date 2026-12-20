/**
 * The Live page's one line about the patrol: that the robot may start moving on its own, when it will look next, and what
 * the last check did. A machine that acts by itself has to say so where the owner looks. Pure, tested in patrol.test.ts.
 *
 * Data flow: /api/status "patrol" ──▶ PatrolInfo ──patrolNote──▶ a sentence in components/MissionControl.tsx
 */
import type { PatrolInfo } from "../api/types";
import { clock } from "./format";

const LAST = { clean: "ash found, cleaning started", alert: "ash found, alert raised" };

/** The sentence under the status: "Patrol is on: the desk is checked every 15 min (next check 14:30:12) and the robot
 * cleans by itself. Last check 14:15:12: desk clean." `time` formats a unix time (the browser's clock by default). */
export function patrolNote(patrol: PatrolInfo, time: (ts: number) => string = clock): string {
  const next = patrol.next_ts === null ? "" : ` (next check ${time(patrol.next_ts)})`;
  const result = patrol.clean ? "the robot cleans by itself" : "you get an alert";
  const { last } = patrol;
  const lastLine = last === null ? "" : ` Last check ${time(last.ts)}: ${last.action === "skip" ? last.why : LAST[last.action]}.`;
  return `Patrol is on: the desk is checked every ${patrol.minutes} min${next} and ${result}.${lastLine}`;
}
