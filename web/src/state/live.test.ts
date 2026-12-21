import { describe, expect, it } from "vitest";
import type { LiveEvent, Status } from "../api/types";
import { initialState, PACKET_SIZE, reduce, STORY_SIZE, TELEMETRY_SIZE } from "./live";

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
      server_time: 1, broker: { connected: true, error: "" }, vision: { ok: true, reason: "" }, patrol: null, sim: true,
      mission: { phase: "IDLE", reason: "", job_id: null, robot_id: null, steps: 0 },
      robots: [{ id: "sim-1", online: true, state: "IDLE", ip: null, fw: null, last_seen: 1, telemetry: null, health: null }],
    } satisfies Status;
    const state = reduce(initialState, { kind: "status", status });
    expect(state.mission?.phase).toBe("IDLE");
    expect(state.robotState).toBe("IDLE");
    expect(state.sim).toBe(true);
  });
});

describe("what the 3D view needs", () => {
  const goto: LiveEvent = { type: "flow", ts: 5, source: "mqtt", target: "robot", label: "cmd/goto", robot: "sim-1",
    payload: { cmd_id: 1, turn_deg: -19, dist_cm: 15 } };

  it("turns each flow into a packet stamped with the browser's arrival time, keeping the newest few", () => {
    let state = initialState;
    for (let i = 0; i < PACKET_SIZE + 3; i++) state = reduce(state, { kind: "event", event: goto, at: 1000 + i });
    expect(state.packets).toHaveLength(PACKET_SIZE);
    expect(state.packets.at(-1)).toMatchObject({ source: "mqtt", target: "robot", label: "cmd/goto", born: 1000 + PACKET_SIZE + 2 });
    expect(new Set(state.packets.map((p) => p.id)).size).toBe(PACKET_SIZE); // unique keys for React
  });

  it("marks both ends of a flow as just active", () => {
    const state = reduce(initialState, { kind: "event", event: goto, at: 42 });
    expect(state.active).toMatchObject({ mqtt: 42, robot: 42, broker: 42 }); // robot messages pass the broker
  });

  it("logs the MQTT messages for the broker view and the mission changes for the state ring", () => {
    let state = reduce(initialState, { kind: "event", event: goto, at: 1 });
    state = reduce(state, { kind: "event", at: 2, event: { type: "state", ts: 6, previous: "LOCATING", phase: "DRIVING",
      reason: "turn -19°, drive 15 cm", job_id: 1, robot_id: "sim-1", steps: 1 } });
    expect(state.messages[0]).toMatchObject({ topic: "ashbot/sim-1/cmd/goto", direction: "down" });
    expect(state.transitions[0]).toMatchObject({ from: "LOCATING", to: "DRIVING" });
  });

  it("asks for a token after a 401 and stops asking once the server answers", () => {
    let state = reduce(initialState, { kind: "unauthorized" });
    expect(state.authRequired).toBe(true);
    expect(reduce(state, { kind: "unauthorized" })).toBe(state); // same object: no needless redraw
    state = reduce(state, { kind: "status", status: { server_time: 1, broker: { connected: true, error: "" },
      vision: { ok: true, reason: "" }, mission: { phase: "IDLE", reason: "", job_id: null, robot_id: null, steps: 0 },
      sim: false, patrol: null, robots: [] } as Status });
    expect(state.authRequired).toBe(false);
  });
});

describe("a sensor node's news arrives live, not at the next poll", () => {
  const known = { id: "n1", online: true, state: null, ip: null, fw: null, last_seen: 1, telemetry: null, health: null };
  const statusWith = (robots: object[]) =>
    reduce(initialState, { kind: "status", status: { server_time: 1, robots } as unknown as Status });
  const news = (label: string, robot: string, payload: Record<string, unknown>, ts = 50): LiveEvent =>
    ({ type: "flow", ts, source: "robot", target: "mqtt", label, robot, payload });

  it("shows a status report the moment it arrives", () => {
    const state = reduce(statusWith([known]), event(news("health", "n1", { uptime_s: 90, gas_gone: 0, gas_ok: false, camera_ok: true, gas_alarm: false, wifi_dbm: -50 })));
    expect(state.status?.robots[0].health).toMatchObject({ ts: 50, gas_ok: false, camera_ok: true, gas_alarm: false, wifi_dbm: -50 });
    expect(state.status?.robots[0].last_seen).toBe(50);
  });

  it("adds a node the status has not listed yet, so a board that just connected shows at once", () => {
    const state = reduce(statusWith([]), event(news("health", "new-node", { uptime_s: 1, gas_ok: true, camera_ok: true, gas_alarm: false, wifi_dbm: null })));
    expect(state.status?.robots.map((r) => r.id)).toEqual(["new-node"]);
    expect(state.status?.robots[0]).toMatchObject({ online: true, health: { ts: 50, gas_ok: true } });
  });

  it("marks the node offline when the broker announces its last will", () => {
    const state = reduce(statusWith([known]), event(news("online", "n1", { online: false })));
    expect(state.status?.robots[0].online).toBe(false);
  });

  it("changes nothing without a status yet, or for another kind of message", () => {
    expect(reduce(initialState, event(news("health", "n1", { uptime_s: 1 }))).status).toBeNull();
    expect(reduce(statusWith([known]), event(news("alarm", "n1", { kind: "gas" }))).status?.robots[0]).toEqual(known);
  });
});
