import { describe, expect, it } from "vitest";
import type { CheckResult, Job } from "../api/types";
import { checkAction, checkSummary, jobOutcome, jobsSummary } from "./outcome";

const job = (fields: Partial<Job>): Job => ({
  id: 1, robot_id: "sim-1", trigger: "manual", started: 100, ended: 172, result: "done", reason: "desk clean",
  ash_found: 3, ash_left: 0, sweeps: 3, has_photo: true, ...fields,
});

describe("jobOutcome", () => {
  it("says how much a finished job cleaned, how long it took and how many sweeps", () => {
    expect(jobOutcome(job({}))).toEqual({ headline: "Cleaned all 3 ash spots", detail: "in 1 min 12 s · 3 sweeps", tone: "ok" });
    expect(jobOutcome(job({ ash_found: 1, sweeps: 1 })).headline).toBe("Cleaned the ash spot");
  });

  it("says when there was nothing to clean", () => {
    expect(jobOutcome(job({ ash_found: 0, sweeps: 0 })).headline).toBe("The desk was already clean");
  });

  it("keeps the tally when a job is stopped or gives up", () => {
    expect(jobOutcome(job({ result: "stopped", ash_left: 2 }))).toEqual(
      { headline: "Stopped by you", detail: "1 of 3 ash spots cleaned · in 1 min 12 s", tone: "accent" });
    expect(jobOutcome(job({ result: "aborted", reason: "robot offline", ash_found: null, ash_left: null })).detail)
      .toBe("robot offline · no good measurement");
  });

  it("says a running job is cleaning", () => {
    expect(jobOutcome(job({ result: null, ended: null })).headline).toBe("Cleaning…");
  });
});

describe("jobsSummary", () => {
  it("adds up the finished jobs: how many, and how much of the ash they cleaned", () => {
    const jobs = [job({ id: 3, result: null, ended: null }), job({ id: 2, ash_left: 1 }), job({ id: 1, ash_found: null, ash_left: null })];
    expect(jobsSummary(jobs)).toBe("3 jobs · 2 of 3 ash spots cleaned");
    expect(jobsSummary([job({ ash_found: 0, ash_left: 0 })])).toBe("1 job · the desk was already clean");
    expect(jobsSummary([])).toBe("");
  });
});

describe("checkSummary", () => {
  const seen = (fields: Partial<CheckResult>): CheckResult => ({ ash: true, patches: 3, best_conf: 0.912, photo: "", ...fields });

  it("says how many ash spots the photo shows and how sure the model is", () => {
    expect(checkSummary(seen({}))).toEqual({ headline: "Found 3 ash spots", detail: "Most sure: 91%. Check the outlines, then clean." });
    expect(checkSummary(seen({ patches: 1 })).headline).toBe("Found 1 ash spot");
  });

  it("says plainly when there is nothing to clean", () => {
    expect(checkSummary(seen({ ash: false, patches: 0, best_conf: null }))).toEqual(
      { headline: "No ash found", detail: "Nothing to clean on this photo." });
  });
});

describe("checkAction", () => {
  const seen = (ash: boolean): CheckResult => ({ ash, patches: ash ? 2 : 0, best_conf: ash ? 0.9 : null, photo: "" });

  it("offers the photo first, and Start cleaning only after a photo that shows ash", () => {
    expect(checkAction(true, null)).toBe("take");
    expect(checkAction(true, seen(false))).toBe("take");
    expect(checkAction(true, seen(true))).toBe("start");
  });

  it("offers nothing while a job runs", () => {
    expect(checkAction(false, null)).toBe("none");
    expect(checkAction(false, seen(true))).toBe("none");
  });
});
