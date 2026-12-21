/**
 * A sensor node's status in words (tested in health.test.ts). The node reports when it starts, when a part's state changes, and
 * once an hour while all is quiet (server/ashserver/contracts.py Health); the server keeps the newest report with its time.
 *
 * Data flow: /api/status robots[].health ──▶ NodeHealth ──healthLine──▶ the "Sensor nodes" section of pages/Records.tsx
 */
import type { NodeHealth } from "../api/types";
import { clock, duration } from "./format";

/** True when every part of the node works. */
export const healthOk = (health: NodeHealth): boolean => health.gas_ok && health.camera_ok;

/** One line: "a1b2c3 reported at 14:00:03 · gas sensor ok · camera NOT working · Wi-Fi -52 dBm · up 5 h 00 min".
 * `time` formats a unix time (the browser's clock by default). */
export function healthLine(nodeId: string, health: NodeHealth, time: (ts: number) => string = clock): string {
  const part = (name: string, ok: boolean) => `${name} ${ok ? "ok" : "NOT working"}`;
  const wifi = health.wifi_dbm === null ? [] : [`Wi-Fi ${health.wifi_dbm} dBm`];
  const alarm = health.gas_alarm ? ["GAS ALARM"] : [];
  return [`${nodeId} reported at ${time(health.ts)}`, part("gas sensor", health.gas_ok), part("camera", health.camera_ok), ...alarm, ...wifi,
    `up ${duration(health.uptime_s)}`].join(" · ");
}
