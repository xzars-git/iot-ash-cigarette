import { describe, expect, it } from "vitest";
import type { LiveEvent, Status } from "../api/types";
import { initialState, reduce, STORY_SIZE, TELEMETRY_SIZE } from "./live";

const event = (e: LiveEvent) => ({ kind: "event" as const, event: e });

const telemetry = (ts: number): LiveEvent => ({
  type: "flow", ts, source: "robot", target: "mqtt", label: "telemetry", robot: "sim-1",
  payload: { battery_v: 4.0, temp_c: 29, humidity: 60, gas_raw: 400 },
});

describe("live state", () => {
  it("adds robot telemetry to the series and keeps only the newest points", () => {
    let state = initialState;
    for (let ts = 0; ts < TELEMETRY_SIZE + 5; ts++) state = reduce(state, event(telemetry(ts)));
    expect(state.telemetry).toHaveLength(TELEMETRY_SIZE);
    expect(state.telemetry.at(-1)).toMatchObject({ ts: TELEMETRY_SIZE + 4, robot_id: "sim-1", battery_v: 4.0 });
    expect(state.story).toEqual([]); // telemetry every 2 s would drown the story log
  });

  it("follows a job from start to end in the jobs list", () => {
    let state = reduce(initialState, event({ type: "job", ts: 10, id: 1, robot: "sim-1", result: null, reason: "" }));
    expect(state.jobs[0]).toMatchObject({ id: 1, result: null, started: 10 });
    state = reduce(state, event({ type: "job", ts: 24, id: 1, robot: "sim-1", result: "done", reason: "desk clean" }));
    expect(state.jobs).toHaveLength(1);
    expect(state.jobs[0]).toMatchObject({ result: "done", ended: 24, reason: "desk clean" });
  });

  it("tells the story newest first, in plain words, and keeps it short", () => {
    let state = initialState;
    for (let step = 0; step < STORY_SIZE + 3; step++) {
      state = reduce(state, event({ type: "state", ts: step, previous: "LOCATING", phase: "DRIVING",
        reason: `turn -19°, drive ${step} cm`, job_id: 1, robot_id: "sim-1", steps: step }));
    }
    expect(state.story).toHaveLength(STORY_SIZE);
    expect(state.story[0].text).toBe(`Mission LOCATING → DRIVING: turn -19°, drive ${STORY_SIZE + 2} cm`);
    expect(state.mission?.phase).toBe("DRIVING");
  });

  it("takes the mission and the robot from a status reply", () => {
    const status = {
      server_time: 1, broker: { connected: true, error: "" }, vision: { ok: true, reason: "" }, sim: true,
      mission: { phase: "IDLE", reason: "", job_id: null, robot_id: null, steps: 0 },
      robots: [{ id: "sim-1", online: true, state: "IDLE", ip: null, fw: null, last_seen: 1, telemetry: null }],
    } satisfies Status;
    const state = reduce(initialState, { kind: "status", status });
    expect(state.mission?.phase).toBe("IDLE");
    expect(state.robotState).toBe("IDLE");
    expect(state.sim).toBe(true);
  });
});
