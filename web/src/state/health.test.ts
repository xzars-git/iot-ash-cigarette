import { describe, expect, it } from "vitest";
import type { NodeHealth } from "../api/types";
import { healthLine, healthOk } from "./health";

const at = (ts: number) => `t${ts}`; // stands in for the clock, which depends on the time zone
const health = (fields: Partial<NodeHealth> = {}): NodeHealth => ({ ts: 500, uptime_s: 18000, gas_ok: true, camera_ok: true, gas_alarm: false, wifi_dbm: -52, ...fields });

describe("healthLine", () => {
  it("says when the node reported and how each part is", () => {
    expect(healthLine("a1b2c3", health(), at)).toBe("a1b2c3 reported at t500 · gas sensor ok · camera ok · Wi-Fi -52 dBm · up 5 h 00 min");
  });

  it("says plainly which part is not working", () => {
    const line = healthLine("a1b2c3", health({ camera_ok: false, gas_ok: false }), at);
    expect(line).toContain("gas sensor NOT working");
    expect(line).toContain("camera NOT working");
  });

  it("says so while the gas alarm is on", () => {
    expect(healthLine("a1b2c3", health({ gas_alarm: true }), at)).toContain("GAS ALARM");
    expect(healthLine("a1b2c3", health(), at)).not.toContain("GAS ALARM");
  });

  it("leaves out a Wi-Fi strength the node did not send", () => {
    expect(healthLine("a1b2c3", health({ wifi_dbm: null }), at)).not.toContain("Wi-Fi");
  });
});

describe("healthOk", () => {
  it("is true only when every part works", () => {
    expect(healthOk(health())).toBe(true);
    expect(healthOk(health({ camera_ok: false }))).toBe(false);
    expect(healthOk(health({ gas_ok: false }))).toBe(false);
  });
});
