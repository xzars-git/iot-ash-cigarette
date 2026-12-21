import { describe, expect, it } from "vitest";
import type { NodeHealth, Robot, TelemetryRow } from "../api/types";
import { alertKind, downsample, ledState, ledSummary, mergeReadings, nodeSentence, pickNode } from "./node";

const health = (fields: Partial<NodeHealth> = {}): NodeHealth =>
  ({ ts: 500, uptime_s: 3600, gas_ok: true, camera_ok: true, gas_alarm: false, wifi_dbm: -52, ...fields });
const robot = (fields: Partial<Robot> = {}): Robot => ({ id: "n1", online: true, state: null, ip: null, fw: null, last_seen: 1, telemetry: null, health: null, ...fields });
const snapshot = (fields = {}) => ({ online: true, health: health(), ...fields });

describe("pickNode", () => {
  it("takes the first robot that has sent a status report, because only a sensor node sends one", () => {
    expect(pickNode([robot({ id: "sim-1" }), robot({ id: "n1", health: health() })])?.id).toBe("n1");
    expect(pickNode([robot({ id: "sim-1" })])).toBeNull();
    expect(pickNode([])).toBeNull();
  });
});

describe("ledState", () => {
  it("is ok when every part works and there is no gas alarm", () => {
    expect(ledState(snapshot())).toEqual({ kind: "ok" });
  });

  it("is a gas alarm when the board says so: the board decides, so a changed threshold needs no change here", () => {
    expect(ledState(snapshot({ health: health({ gas_alarm: true }) }))).toEqual({ kind: "alarm" });
  });

  it("lists the parts that do not work", () => {
    expect(ledState(snapshot({ health: health({ camera_ok: false }) }))).toEqual({ kind: "fault", parts: ["camera"] });
    expect(ledState(snapshot({ health: health({ camera_ok: false, gas_ok: false }) }))).toEqual({ kind: "fault", parts: ["camera", "gas sensor"] });
  });

  it("puts the gas alarm over a fault, and offline over everything", () => {
    expect(ledState(snapshot({ health: health({ gas_alarm: true, camera_ok: false }) }))).toEqual({ kind: "alarm" });
    expect(ledState(snapshot({ online: false, health: health({ gas_alarm: true }) }))).toEqual({ kind: "offline" });
  });

  it("is ok before the first status report, as nothing is known to be wrong", () => {
    expect(ledState(snapshot({ health: null }))).toEqual({ kind: "ok" });
  });
});

describe("ledSummary", () => {
  it("says what the board's LED shows", () => {
    expect(ledSummary({ kind: "ok" })).toBe("All parts work. The board's LED cycles white, yellow, blue, purple, one colour a second.");
    expect(ledSummary({ kind: "alarm" })).toBe("Gas alarm. The board's LED blinks red.");
    expect(ledSummary({ kind: "fault", parts: ["camera"] })).toBe("The camera is not working. The board's LED blinks white.");
    expect(ledSummary({ kind: "fault", parts: ["camera", "gas sensor"] })).toBe(
      "The camera and the gas sensor are not working. The board's LED blinks white and yellow in turn.");
    expect(ledSummary({ kind: "offline" })).toContain("Offline");
  });
});

describe("nodeSentence", () => {
  const at = (ts: number) => `t${ts}`;

  it("says whether the node is online and when it last reported", () => {
    expect(nodeSentence(robot({ health: health() }), at)).toBe("n1 is online. Last status report at t500.");
    expect(nodeSentence(robot({ online: false, health: health() }), at)).toBe("n1 is offline. Last status report at t500.");
    expect(nodeSentence(robot(), at)).toBe("n1 is online. No status report yet.");
  });
});

describe("mergeReadings", () => {
  const row = (ts: number, gas: number): TelemetryRow => ({ robot_id: "n1", ts, battery_v: null, temp_c: null, humidity: null, gas_raw: gas });

  it("adds the readings that arrived live after the loaded history", () => {
    expect(mergeReadings([row(100, 1), row(130, 2)], [row(160, 3), row(190, 4)]).map((r) => r.gas_raw)).toEqual([1, 2, 3, 4]);
  });

  it("does not repeat a reading that is in both: the live copy is a few milliseconds later than the stored one", () => {
    expect(mergeReadings([row(100, 1), row(130, 2)], [row(130.02, 2), row(160, 3)]).map((r) => r.gas_raw)).toEqual([1, 2, 3]);
  });

  it("uses the live readings alone when there is no history, and the history alone when nothing is live", () => {
    expect(mergeReadings([], [row(5, 9)])).toEqual([row(5, 9)]);
    expect(mergeReadings([row(5, 9)], [])).toEqual([row(5, 9)]);
  });
});

describe("downsample", () => {
  const row = (ts: number, gas: number | null): TelemetryRow => ({ robot_id: "n1", ts, battery_v: null, temp_c: null, humidity: null, gas_raw: gas });

  it("keeps a short series as it is", () => {
    expect(downsample([row(1, 10), row(2, 20)], 5)).toEqual([{ ts: 1, gas: 10 }, { ts: 2, gas: 20 }]);
    expect(downsample([], 5)).toEqual([]);
  });

  it("turns a long series into at most the asked number of points, keeping each bucket's highest reading and last time", () => {
    const rows = [1, 5, 2, 2, 9, 3].map((gas, index) => row(index * 10, gas));
    expect(downsample(rows, 3)).toEqual([{ ts: 10, gas: 5 }, { ts: 30, gas: 2 }, { ts: 50, gas: 9 }]);
  });

  it("never averages a spike away, however many readings share its bucket", () => {
    const rows = Array.from({ length: 2880 }, (_, index) => row(index * 30, index === 1500 ? 700 : 150));
    const points = downsample(rows, 120);
    expect(points.length).toBeLessThanOrEqual(120);
    expect(Math.max(...points.map((p) => p.gas))).toBe(700);
  });

  it("counts a reading that was not sent as zero", () => {
    expect(downsample([row(1, null)], 5)).toEqual([{ ts: 1, gas: 0 }]);
  });
});

describe("alertKind", () => {
  it("sorts an alert by what happened, so the page can colour it", () => {
    expect(alertKind("Gas detected by n1 (reading 520)")).toBe("gas");
    expect(alertKind("n1 went offline: its power, its Wi-Fi or its link to the server was lost")).toBe("offline");
    expect(alertKind("n1: the camera is not working")).toBe("fault");
    expect(alertKind("n1: the gas sensor gives no believable reading")).toBe("fault");
    expect(alertKind("n1: the Wi-Fi was down for 90 s")).toBe("fault");
    expect(alertKind("n1: the link to the server was down for 12 s")).toBe("fault");
    expect(alertKind("Replay #3 of the gas alarm from n1 is on Records")).toBe("replay");
    expect(alertKind("job 4 aborted: robot found a desk edge")).toBe("other");
  });
});
