import { describe, expect, it } from "vitest";
import type { NodeHealth, TelemetryRow } from "../api/types";
import { gasDetailLine, gasFaultText } from "./gas";

const row = (extra: Partial<TelemetryRow>): TelemetryRow => ({ robot_id: "n", ts: 1, battery_v: null, temp_c: null, humidity: null, gas_raw: 41, ...extra });
const health = (extra: Partial<NodeHealth>): NodeHealth => ({ ts: 1, uptime_s: 5, gas_ok: false, camera_ok: true, gas_alarm: false, wifi_dbm: null, ...extra });

describe("gasDetailLine", () => {
  it("shows raw, smoothed, clean air and the rounded ppm", () => {
    expect(gasDetailLine(row({ gas_adc: 39, gas_base: 12, gas_ppm: 530.4 }))).toBe("raw 39 · smoothed 41 · clean air 12 · about 530 ppm (estimate)");
  });
  it("leaves out what the board did not send", () => {
    expect(gasDetailLine(row({}))).toBe("smoothed 41");
  });
  it("keeps a raw reading of 0 (0 is a number, not 'missing')", () => {
    expect(gasDetailLine(row({ gas_adc: 0, gas_raw: null }))).toBe("raw 0");
  });
});

describe("gasFaultText", () => {
  it("is null while the sensor works, or without a status", () => {
    expect(gasFaultText(health({ gas_ok: true }))).toBeNull();
    expect(gasFaultText(null)).toBeNull();
  });
  it("names the reason", () => {
    expect(gasFaultText(health({ gas_fault: "below_min" }))).toContain("too low");
    expect(gasFaultText(health({ gas_fault: "above_max" }))).toContain("too high");
  });
  it("still says something for a board that gives no reason", () => {
    expect(gasFaultText(health({}))).toContain("outside");
  });
});
