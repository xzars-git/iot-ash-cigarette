import { describe, expect, it } from "vitest";
import type { NodeHealth, Robot } from "../api/types";
import { GAS_ALARM_ABOVE, ledState, ledSummary, nodeSentence, pickNode } from "./node";

const health = (fields: Partial<NodeHealth> = {}): NodeHealth => ({ ts: 500, uptime_s: 3600, gas_ok: true, camera_ok: true, wifi_dbm: -52, ...fields });
const robot = (fields: Partial<Robot> = {}): Robot => ({ id: "n1", online: true, state: null, ip: null, fw: null, last_seen: 1, telemetry: null, health: null, ...fields });
const snapshot = (fields = {}) => ({ online: true, health: health(), gasReading: 200, readingAgeS: 5, ...fields });

describe("pickNode", () => {
  it("takes the first robot that has sent a status report, because only a sensor node sends one", () => {
    expect(pickNode([robot({ id: "sim-1" }), robot({ id: "n1", health: health() })])?.id).toBe("n1");
    expect(pickNode([robot({ id: "sim-1" })])).toBeNull();
    expect(pickNode([])).toBeNull();
  });
});

describe("ledState", () => {
  it("is ok when every part works and there is no gas", () => {
    expect(ledState(snapshot())).toEqual({ kind: "ok" });
  });

  it("is a gas alarm when a fresh reading is above the limit", () => {
    expect(ledState(snapshot({ gasReading: GAS_ALARM_ABOVE + 1 }))).toEqual({ kind: "alarm" });
  });

  it("ignores a high reading that is old: the board sends nothing between alarms, so it may be stale", () => {
    expect(ledState(snapshot({ gasReading: 900, readingAgeS: 3600 }))).toEqual({ kind: "ok" });
    expect(ledState(snapshot({ gasReading: 900, readingAgeS: null }))).toEqual({ kind: "ok" });
  });

  it("lists the parts that do not work", () => {
    expect(ledState(snapshot({ health: health({ camera_ok: false }) }))).toEqual({ kind: "fault", parts: ["camera"] });
    expect(ledState(snapshot({ health: health({ camera_ok: false, gas_ok: false }) }))).toEqual({ kind: "fault", parts: ["camera", "gas sensor"] });
  });

  it("puts the gas alarm over a fault, and offline over everything", () => {
    expect(ledState(snapshot({ gasReading: 900, health: health({ camera_ok: false }) }))).toEqual({ kind: "alarm" });
    expect(ledState(snapshot({ online: false, gasReading: 900 }))).toEqual({ kind: "offline" });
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
