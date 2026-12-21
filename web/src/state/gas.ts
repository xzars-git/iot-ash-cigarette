/**
 * The gas sensor's numbers and its fault reason in words, so you can see WHAT the board measured, not only "ok" or "NOT working".
 * The board sends the raw ADC counts, the clean-air baseline it measured and an estimated ppm (server/ashserver/contracts.py Telemetry),
 * and, when the sensor looks broken, why (Health.gas_fault). Pure functions, tested in gas.test.ts.
 *
 * Data flow: TelemetryRow + NodeHealth ──▶ these two functions ──▶ the hero of pages/SensorNode.tsx
 */
import type { NodeHealth, TelemetryRow } from "../api/types";

/** "raw 39 · smoothed 41 · clean air 12 · about 530 ppm (estimate)". Leaves out what the board did not send (clean air is measured after the warm-up). */
export function gasDetailLine(row: TelemetryRow): string {
  const parts: string[] = [];
  if (row.gas_adc != null) parts.push(`raw ${row.gas_adc}`);
  if (row.gas_raw != null) parts.push(`smoothed ${row.gas_raw}`);
  if (row.gas_base != null) parts.push(`clean air ${row.gas_base}`);
  if (row.gas_ppm != null) parts.push(`about ${Math.round(row.gas_ppm)} ppm (estimate)`);
  return parts.join(" · ");
}

/** The reason the sensor counts as not working, or null while it works (or when an older board does not say). */
export function gasFaultText(health: NodeHealth | null): string | null {
  if (!health || health.gas_ok) return null;
  if (health.gas_fault === "below_min") return "The reading is too low: AO is not connected, or the sensor has no power. A working sensor reads well above 20 counts.";
  if (health.gas_fault === "above_max") return "The reading is too high: AO may be shorted to 3.3 V, or the divider is missing.";
  return "The reading is outside the believable range.";
}
