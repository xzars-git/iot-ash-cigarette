/**
 * useLive: the page's one connection to the server. Opens /ws and feeds every event into the reducer; on every
 * (re)connect it reloads the REST data (status, jobs, alerts, the recent telemetry), so a page opened mid-job, or
 * back after the server restarted, catches up. Status is also polled every 5 s: the broker and vision health are
 * not /ws events. With ?demo in the URL it plays demo/script.ts instead (no server needed).
 *
 * Data flow: server ──/ws + REST──▶ useLive ──dispatch──▶ state/live.ts reduce() ──▶ the page
 */
import { useCallback, useEffect, useReducer } from "react";
import { isDemo, playDemo } from "../demo/player";
import { initialState, reduce } from "../state/live";
import { ApiError, apiToken, getAlerts, getJobs, getStatus, getTelemetry } from "./client";
import type { LiveEvent } from "./types";

const RECONNECT_MS = [1000, 2000, 5000, 10000]; // stays at the last step while the server is down
const STATUS_POLL_MS = 5000;
const TELEMETRY_HISTORY_S = 600;

export function useLive() {
  const [state, dispatch] = useReducer(reduce, initialState);

  /** A failed REST call. 401: the server needs a token this browser lacks, so the app asks for it. Anything else means the
   * server is down or restarting: nothing to show, and the socket's reconnect calls refresh again. */
  const reportIfUnauthorized = useCallback((error: unknown) => {
    if (error instanceof ApiError && error.status === 401) dispatch({ kind: "unauthorized" });
  }, []);

  /** Reload everything REST gives; called on (re)connect and after a command. Failures wait for the next try. */
  const refresh = useCallback(async () => {
    try {
      const [status, jobs, alerts] = await Promise.all([getStatus(), getJobs(), getAlerts()]);
      dispatch({ kind: "status", status });
      dispatch({ kind: "jobs", jobs });
      dispatch({ kind: "alerts", alerts });
      const robot = status.robots.find((r) => r.online) ?? status.robots[0];
      if (robot) {
        const rows = await getTelemetry(robot.id, status.server_time - TELEMETRY_HISTORY_S);
        dispatch({ kind: "telemetry", rows });
      }
    } catch (error) {
      reportIfUnauthorized(error);
    }
  }, [reportIfUnauthorized]);

  useEffect(() => {
    if (isDemo()) return playDemo(dispatch); // ?demo: a scripted job, no server (demo/script.ts)
    let socket: WebSocket | null = null;
    let attempt = 0;
    let retry: number | undefined;
    let closed = false;

    const connect = () => {
      const token = apiToken();
      const url = `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws${token ? `?token=${encodeURIComponent(token)}` : ""}`;
      socket = new WebSocket(url);
      socket.onopen = () => {
        attempt = 0;
        dispatch({ kind: "connection", connected: true });
        void refresh();
      };
      socket.onmessage = (message) =>
        dispatch({ kind: "event", event: JSON.parse(message.data) as LiveEvent, at: performance.now() });
      socket.onclose = () => {
        dispatch({ kind: "connection", connected: false });
        if (closed) return;
        retry = window.setTimeout(connect, RECONNECT_MS[Math.min(attempt++, RECONNECT_MS.length - 1)]);
      };
    };

    void refresh(); // at once, not only on connect: the REST data must show even when /ws is blocked or down
    connect();
    const poll = window.setInterval(() => getStatus().then((status) => dispatch({ kind: "status", status }), reportIfUnauthorized),
      STATUS_POLL_MS);
    return () => {
      closed = true;
      window.clearTimeout(retry);
      window.clearInterval(poll);
      socket?.close();
    };
  }, [refresh, reportIfUnauthorized]);

  return { state, refresh };
}
