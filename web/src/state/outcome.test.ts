import { describe, expect, it } from "vitest";
import type { Job } from "../api/types";
import { jobOutcome } from "./outcome";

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
