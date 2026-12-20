import { describe, expect, it } from "vitest";
import type { PatrolInfo } from "../api/types";
import { patrolNote } from "./patrol";

const at = (ts: number) => `t${ts}`; // stands in for the clock, which depends on the time zone
const patrol = (fields: Partial<PatrolInfo> = {}): PatrolInfo => ({ minutes: 15, clean: true, next_ts: 100, last: null, ...fields });

describe("patrolNote", () => {
  it("says the robot will move by itself, and when the next check is", () => {
    expect(patrolNote(patrol(), at)).toBe("Patrol is on: the desk is checked every 15 min (next check t100) and the robot cleans by itself.");
  });

  it("says an alert is all that happens when cleaning by itself is off", () => {
    expect(patrolNote(patrol({ clean: false }), at)).toContain("and you get an alert.");
  });

  it("leaves out the next check before the first one is scheduled", () => {
    expect(patrolNote(patrol({ next_ts: null }), at)).toBe("Patrol is on: the desk is checked every 15 min and the robot cleans by itself.");
  });

  it("adds what the last check did", () => {
    expect(patrolNote(patrol({ last: { ts: 50, action: "clean", why: "" } }), at)).toMatch(/ Last check t50: ash found, cleaning started\.$/);
    expect(patrolNote(patrol({ last: { ts: 50, action: "alert", why: "x" } }), at)).toMatch(/ Last check t50: ash found, alert raised\.$/);
    expect(patrolNote(patrol({ last: { ts: 50, action: "skip", why: "desk clean" } }), at)).toMatch(/ Last check t50: desk clean\.$/);
  });
});
