/**
 * The page state, as a PURE reducer: (state, action) → new state. Every REST reply and every /ws event goes through
 * here, so the components only draw; and the rules (what a telemetry message changes, how a job is tracked, what the
 * story log keeps) are plain functions tested in live.test.ts without a server or a browser.
 *
 * Data flow: useLive.ts ──actions──▶ reduce() ──LiveState──▶ pages/Dashboard.tsx ──▶ components
 */
import type { Alert, AshPoint, Job, LiveEvent, MissionSnapshot, NodeHealth, Pose, Robot, Status, Target, TelemetryRow } from "../api/types";
import { applyScene, initialScene, type SceneState } from "./scene";
import { storyOf } from "./story";

export { PACKET_SIZE } from "./scene";

export const TELEMETRY_SIZE = 300; // 10 minutes of points at one every 2 s: enough for the dashboard charts
export const STORY_SIZE = 20;

export interface StoryLine {
  ts: number;
  text: string;
}

export interface LiveState extends SceneState {
  connected: boolean; // the /ws stream is open
  authRequired: boolean; // the server answered 401: it needs an access token this browser does not have
  status: Status | null; // the last /api/status reply (broker, vision, robots)
  mission: MissionSnapshot | null;
  sim: boolean;
  robotState: string | null;
  telemetry: TelemetryRow[]; // oldest first
  observation: { patches: number; targets: Target[]; reason: string } | null;
  ash: AshPoint[]; // simulation only
  pose: Pose | null; // simulation only
  jobs: Job[]; // newest first
  alerts: Alert[]; // newest first
  story: StoryLine[]; // newest first
}

export const initialState: LiveState = {
  connected: false, authRequired: false, status: null, mission: null, sim: false, robotState: null, telemetry: [], observation: null,
  ash: [], pose: null, jobs: [], alerts: [], story: [], ...initialScene,
};

export type Action =
  | { kind: "connection"; connected: boolean }
  | { kind: "status"; status: Status }
  | { kind: "unauthorized" }
  | { kind: "jobs"; jobs: Job[] }
  | { kind: "alerts"; alerts: Alert[] }
  | { kind: "telemetry"; rows: TelemetryRow[] }
  | { kind: "event"; event: LiveEvent; at?: number }; // at: browser arrival time in ms (default: the event's ts)

export function reduce(state: LiveState, action: Action): LiveState {
  switch (action.kind) {
    case "connection":
      return { ...state, connected: action.connected };
    case "status": {
      const robot = action.status.robots.find((r) => r.online) ?? action.status.robots[0];
      return { ...state, authRequired: false, status: action.status, mission: action.status.mission, sim: action.status.sim,
        robotState: robot?.state ?? state.robotState };
    }
    case "unauthorized":
      return state.authRequired ? state : { ...state, authRequired: true };
    case "jobs":
      return { ...state, jobs: action.jobs };
    case "alerts":
      return { ...state, alerts: action.alerts };
    case "telemetry":
      return { ...state, telemetry: action.rows.slice(-TELEMETRY_SIZE) };
    case "event": {
      const ts = "ts" in action.event ? action.event.ts : 0;
      const next = applyScene(applyEvent(state, action.event), action.event, action.at ?? ts * 1000);
      const text = storyOf(action.event);
      if (!text) return next;
      return { ...next, story: [{ ts, text }, ...next.story].slice(0, STORY_SIZE) };
    }
  }
}

function applyEvent(state: LiveState, event: LiveEvent): LiveState {
  switch (event.type) {
    case "hello":
      return { ...state, mission: event.mission, sim: event.sim };
    case "state": {
      const { phase, reason, job_id, robot_id, steps } = event;
      return { ...state, mission: { phase, reason, job_id, robot_id, steps } };
    }
    case "flow":
      return applyRobotMessage(state, event);
    case "observation":
      return { ...state, observation: { patches: event.patches, targets: event.targets, reason: event.reason } };
    case "job":
      return { ...state, jobs: upsertJob(state.jobs, event) };
    case "alert":
      // the /ws alert has no database id; a negative timestamp is a unique list key that never clashes with one
      return { ...state, alerts: [{ id: -event.ts, ts: event.ts, text: event.text }, ...state.alerts] };
    case "world":
      return { ...state, ash: event.ash, pose: { x: event.x, y: event.y, heading: event.heading, swept: event.swept } };
    case "pose":
      return { ...state, robotState: event.state,
        pose: { x: event.x, y: event.y, heading: event.heading, swept: event.swept } };
  }
}

/** Robot → server messages carry the robot's own news: telemetry and its motion state. */
function applyRobotMessage(state: LiveState, event: Extract<LiveEvent, { type: "flow" }>): LiveState {
  if (event.source !== "robot" || !event.payload) return state;
  if (event.label === "telemetry") {
    const row = { ...(event.payload as unknown as TelemetryRow), robot_id: event.robot ?? "", ts: event.ts };
    return { ...state, telemetry: [...state.telemetry, row].slice(-TELEMETRY_SIZE) };
  }
  if (event.label === "state") return { ...state, robotState: String(event.payload.state) };
  // a sensor node's news (its status, going offline) is shown at once: the page does not wait for the next 5 s status poll
  if (event.label === "health") {
    const health = { ts: event.ts, ...(event.payload as unknown as Omit<NodeHealth, "ts">) };
    return updateRobot(state, event.robot ?? "", event.ts, (robot) => ({ ...robot, last_seen: event.ts, health }));
  }
  if (event.label === "online") {
    return updateRobot(state, event.robot ?? "", event.ts, (robot) => ({ ...robot, last_seen: event.ts, online: Boolean(event.payload?.online) }));
  }
  return state;
}

/** Changes one robot in the last status (adding it when the status does not list it yet). Without a status yet, nothing changes: the
 * first poll brings everything. */
function updateRobot(state: LiveState, id: string, ts: number, change: (robot: Robot) => Robot): LiveState {
  if (!state.status || !id) return state;
  const listed = state.status.robots.some((robot) => robot.id === id);
  const fresh: Robot = { id, online: true, state: null, ip: null, fw: null, last_seen: ts, telemetry: null, health: null };
  const robots = listed ? state.status.robots.map((robot) => (robot.id === id ? change(robot) : robot)) : [...state.status.robots, change(fresh)];
  return { ...state, status: { ...state.status, robots } };
}

/** A job event starts a row (result null) or finishes the row with the same id. */
function upsertJob(jobs: Job[], event: Extract<LiveEvent, { type: "job" }>): Job[] {
  const existing = jobs.find((job) => job.id === event.id);
  if (!existing) {
    const job = { id: event.id, robot_id: event.robot, trigger: "manual", started: event.ts, ended: null,
      result: event.result, reason: event.reason, ash_found: null, ash_left: null, sweeps: 0, has_photo: false };
    return [job, ...jobs];
  }
  const ended = event.result ? { ended: event.ts, result: event.result, reason: event.reason,
    ash_found: event.ash_found ?? null, ash_left: event.ash_left ?? null, sweeps: event.sweeps ?? 0,
    has_photo: event.has_photo ?? false } : {};
  return jobs.map((job) => (job.id === event.id ? { ...job, ...ended } : job));
}
