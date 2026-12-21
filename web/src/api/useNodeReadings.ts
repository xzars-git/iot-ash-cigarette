/**
 * The gas readings of the sensor node for the last 24 hours, loaded when the page opens, every 30 s, and when `refreshKey`
 * changes (the page passes the newest alert's id: an alarm raises an alert, so the chart shows it at once). ?demo has no server,
 * and no node yet is `null`: both give no readings.
 *
 * Data flow: (nodeId, refreshKey) ──▶ api/client.getNodeReadings ──▶ TelemetryRow[] ──▶ pages/SensorNode.tsx
 */
import { useEffect, useState } from "react";
import { isDemo } from "../demo/player";
import { getNodeReadings } from "./client";
import type { TelemetryRow } from "./types";

const DAY_S = 86400;
const REFRESH_MS = 30000; // a catch-up: live readings arrive over /ws, this only fills in what was missed while the page was away

export function useNodeReadings(nodeId: string | null, refreshKey: unknown): TelemetryRow[] {
  const [rows, setRows] = useState<TelemetryRow[]>([]);

  useEffect(() => {
    if (nodeId === null || isDemo()) return;
    let current = true; // false once the page closed or the node or key changed: that answer is no longer wanted
    const load = () =>
      getNodeReadings(nodeId, Date.now() / 1000 - DAY_S)
        .then((next) => current && setRows(next))
        .catch(() => undefined); // keep the chart as it was: a failed refresh is not worth an error here
    void load();
    const timer = window.setInterval(load, REFRESH_MS);
    return () => {
      current = false;
      window.clearInterval(timer);
    };
  }, [nodeId, refreshKey]);

  return rows;
}
