/**
 * The server's data shapes, as the web app uses them. Mirrors docs/backend-api.md (REST and /ws); when the server
 * changes a field, change it here too and the TypeScript build points at every place that uses it.
 *
 * Data flow: client.ts (REST) and useLive.ts (/ws) produce these; state/live.ts folds them into the page state.
 */

export type Phase = "IDLE" | "LOCATING" | "DRIVING" | "SWEEPING" | "PAUSED";

export interface MissionSnapshot {
  phase: Phase;
  reason: string;
  job_id: number | null;
  robot_id: string | null;
  steps: number;
}

export interface Telemetry {
  battery_v: number | null; // null: a sensor node without a battery monitor
  temp_c: number | null;
  humidity: number | null;
  gas_raw: number | null;
  gas_adc?: number | null; // the newest single ADC reading (gas_raw is smoothed)
  gas_base?: number | null; // the clean-air counts the board measured
  gas_ppm?: number | null; // an estimate from the MQ-135 CO2 curve: rough and relative
}

export interface TelemetryRow extends Telemetry {
  robot_id: string;
  ts: number;
}

/** A sensor node's newest status report (server/ashserver/contracts.py Health), with the time the server received it. */
export interface NodeHealth {
  ts: number;
  uptime_s: number;
  gas_ok: boolean; // the gas sensor gives a believable reading
  camera_ok: boolean; // the camera delivers pictures
  gas_alarm: boolean; // the board's gas alarm is on right now (the board decides: its own threshold, not a copy here)
  wifi_dbm: number | null;
  gas_fault?: string | null; // why the gas sensor is not working: below_min or above_max
}

export interface Robot {
  id: string;
  online: boolean;
  state: string | null;
  ip: string | null;
  fw: string | null;
  last_seen: number | null;
  telemetry: TelemetryRow | null;
  health: NodeHealth | null; // only a sensor node sends it; null for a robot
}

/** The patrol (server/ashserver/patrol.py): the desk is checked by itself every `minutes`. `last` is the newest check that looked at the desk. */
export interface PatrolInfo {
  minutes: number;
  clean: boolean; // true: ash starts a job by itself (trigger "auto"); false: only an alert
  next_ts: number | null;
  last: { ts: number; action: "clean" | "alert" | "skip"; why: string } | null;
}

export interface Status {
  server_time: number;
  broker: { connected: boolean; error: string };
  vision: { ok: boolean; reason: string };
  mission: MissionSnapshot;
  sim: boolean;
  patrol: PatrolInfo | null; // null when the patrol is off
  robots: Robot[];
}

export interface Job {
  id: number;
  robot_id: string;
  trigger: string;
  started: number;
  ended: number | null;
  result: string | null; // null while the job runs
  reason: string | null;
  ash_found: number | null; // ash patches at the first good measurement; null: none was good (or still running)
  ash_left: number | null; // ... at the last good measurement
  sweeps: number;
  has_photo: boolean; // the "before" picture: GET /api/jobs/{id}/photo.jpg
}

export interface Alert {
  id: number;
  ts: number;
  text: string;
}

/** A gas clip's description (GET /api/clips): a few seconds of camera frames a sensor node recorded around a gas alarm. */
export interface Clip {
  id: number;
  robot_id: string; // the node that recorded it
  ts: number; // when the server received it
  fps: number;
  frames: number;
  trigger_frame: number; // the frame where the alarm went off; earlier frames show the lead-up
  gas_raw: number | null; // the sensor reading at the alarm
  size: number; // bytes
}

export type InsightsSource = "all" | "real" | "sim";

/** One hour of the day in the viewer's zone: the average raw gas reading, or null when no reading fell in it. */
export interface AirHour {
  hour: number;
  gas: number | null;
  n: number;
}

/** GET /api/insights: the history as numbers (server/ashserver/store/insights.py). A ratio is null when there is nothing to divide by. */
export interface Insights {
  source: InsightsSource;
  days: number;
  jobs: { total: number; done: number; stopped: number; aborted: number; success_rate: number | null };
  ash: { found: number; cleaned: number; left: number; clean_rate: number | null }; // ash patches
  speed: { s_per_sweep: number | null; avg_job_s: number | null };
  by_trigger: Record<string, number>; // manual, phone
  failures: { reason: string; count: number }[]; // aborted jobs only, the most common first
  per_day: { day: string; jobs: number; cleaned: number }[]; // oldest first, ends today, empty days are zeros
  battery: { avg_drop_v: number | null; jobs: number };
  air: AirHour[]; // always 24 entries
}

/** An ash patch as the robot needs it: from the robot, in cm. */
export interface Target {
  forward_cm: number;
  left_cm: number;
  turn_deg: number;
  dist_cm: number;
  conf: number;
  cover: [number, number][]; // every spot of the patch still to sweep, from the robot (the target is the nearest)
}

/** POST /api/check: what the server saw in a photo. `photo` is the same picture with the ash outlined, base64 JPEG. */
export interface CheckResult {
  ash: boolean;
  patches: number;
  best_conf: number | null; // the most sure patch, 0 to 1; null when there is none
  photo: string;
}

/** Simulation: one spot the brush must visit on the desk (desk frame = the paper marker, cm); a patch has several. */
export interface AshPoint {
  x: number;
  y: number;
  conf: number;
  cleaned: boolean;
}

/** Simulation: the virtual robot's pose and the spots it swept. */
export interface Pose {
  x: number;
  y: number;
  heading: number;
  swept: [number, number][];
}

/** GET /api/camera: the webcam's lens (pixels) and where the paper marker sits (marker → camera: p = R p + t, mm). */
export interface CameraView {
  size: [number, number];
  k: [number, number, number, number]; // fx, fy, cx, cy
  rotation: number[]; // 3 × 3, row by row
  tvec: [number, number, number];
  roof_mm: number; // marker height above the desk
}

/** Every /ws message. "ts" is the server clock in unix seconds. */
export type LiveEvent =
  | { type: "hello"; mission: MissionSnapshot; sim: boolean }
  | { type: "flow"; ts: number; source: string; target: string; label: string; robot?: string; payload?: Record<string, unknown> }
  | ({ type: "state"; ts: number; previous: Phase } & MissionSnapshot)
  | { type: "observation"; ts: number; still: boolean; marker_seen: boolean; reason: string; patches: number; targets: Target[] }
  | { type: "job"; ts: number; id: number; robot: string; result: string | null; reason: string;
      ash_found?: number | null; ash_left?: number | null; sweeps?: number; has_photo?: boolean } // these 4: at the end
  | { type: "alert"; ts: number; text: string }
  | ({ type: "world"; ts: number; ash: AshPoint[] } & Pose)
  | ({ type: "pose"; ts: number; robot: string; state: string } & Pose);
