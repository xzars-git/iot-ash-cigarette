/**
 * REST calls to the server (docs/backend-api.md). Same origin: in dev Vite forwards /api, in production FastAPI
 * serves this app, so the paths have no host.
 *
 * Token: the server checks one only when ASH_API_TOKEN is set. The app has no login (a LAN tool), so a token,
 * when needed, is kept in this browser: open the app once with ?token=<token> and it is remembered.
 */
import type { Alert, CameraView, CheckResult, Clip, Insights, InsightsSource, Job, Status, TelemetryRow } from "./types";

const TOKEN_KEY = "ashToken";

/** The API token: from ?token= (then remembered), or the remembered one, or "" (no token). */
export function apiToken(): string {
  const fromUrl = new URLSearchParams(window.location.search).get("token");
  if (fromUrl) saveToken(fromUrl);
  try {
    return localStorage.getItem(TOKEN_KEY) ?? "";
  } catch {
    return ""; // storage blocked (private window): only an open server works then
  }
}

/** Remember a token, from a ?token= link or typed into the app (an installed iPhone app has no address bar to open a link). */
export function saveToken(token: string): void {
  try {
    localStorage.setItem(TOKEN_KEY, token.trim());
  } catch {
    // storage blocked: nowhere to keep it
  }
}

/** A server refusal with its reason, e.g. 409 "vision is off: ...". */
export class ApiError extends Error {
  constructor(readonly status: number, message: string) {
    super(message);
  }
}

async function send(method: "GET" | "POST", path: string, photo?: Blob): Promise<Response> {
  const token = apiToken();
  const headers: Record<string, string> = token ? { Authorization: `Bearer ${token}` } : {};
  if (photo) headers["Content-Type"] = "image/jpeg";
  const reply = await fetch(path, { method, headers, body: photo });
  if (!reply.ok) {
    const body = await reply.json().catch(() => ({}));
    throw new ApiError(reply.status, body.detail ?? `${reply.status} ${reply.statusText}`);
  }
  return reply;
}

const call = <T>(method: "GET" | "POST", path: string, photo?: Blob): Promise<T> =>
  send(method, path, photo).then((reply) => reply.json());

export const getStatus = () => call<Status>("GET", "/api/status");
export const getJobs = () => call<{ jobs: Job[] }>("GET", "/api/jobs?limit=10").then((r) => r.jobs);
export const getAlerts = () => call<{ alerts: Alert[] }>("GET", "/api/alerts?limit=10").then((r) => r.alerts);
export const getTelemetry = (robot: string, since: number) =>
  call<{ rows: TelemetryRow[] }>("GET", `/api/telemetry?robot=${encodeURIComponent(robot)}&since=${since}&limit=300`)
    .then((r) => r.rows);
/** The history as numbers. `tz` is this browser's offset from UTC in seconds, so days and hours match the viewer's clock. */
export const getInsights = (source: InsightsSource, days: number) =>
  call<Insights>("GET", `/api/insights?source=${source}&days=${days}&tz=${-new Date().getTimezoneOffset() * 60}`);
/** A sensor node's readings since `since` (unix seconds), oldest first, up to 10000 (the route's maximum). A day at one reading per 30 s is
 * 2880: the limit must stay above that, because the route cuts off the NEWEST rows when it is reached. */
export const getNodeReadings = (node: string, since: number) =>
  call<{ rows: TelemetryRow[] }>("GET", `/api/telemetry?robot=${encodeURIComponent(node)}&since=${since}&limit=10000`).then((r) => r.rows);
/** Start a job. `trigger` is stored with it: the phone passes "phone" after a photo check. */
export const cleanNow = (trigger: "manual" | "phone" = "manual") =>
  call<{ accepted: boolean }>("POST", `/api/jobs?trigger=${trigger}`);
/** Is there ash in this photo (a JPEG)? The server looks; nothing moves. */
export const checkDesk = (photo: Blob) => call<CheckResult>("POST", "/api/check", photo);
export const stopNow = () => call<{ accepted: boolean }>("POST", "/api/stop");
/** Simulation only, between jobs: robot back on the marker, every swept spot forgotten, so the ash counts again. */
export const resetSim = () => call<{ reset: boolean }>("POST", "/api/sim/reset");
/** The webcam's newest picture (JPEG). Fetched, not an <img src>: an image tag cannot send the token header. */
export const getFrame = (width: number) => send("GET", `/api/frame.jpg?width=${width}`).then((reply) => reply.blob());
/** A job's "before" picture (JPEG), fetched for the same reason as getFrame. */
export const getJobPhoto = (jobId: number) => send("GET", `/api/jobs/${jobId}/photo.jpg`).then((reply) => reply.blob());
/** The newest gas clips (their descriptions, not the pictures). */
export const getClips = () => call<{ clips: Clip[] }>("GET", "/api/clips?limit=10").then((r) => r.clips);
/** One clip's bytes in the wire format (web/src/state/clip.ts splits them into frames). Fetched, not a URL: a tag cannot send the token header. */
export const getClipData = (clipId: number) => send("GET", `/api/clips/${clipId}/data`).then((reply) => reply.arrayBuffer());
export const getCamera = () => call<CameraView>("GET", "/api/camera");
