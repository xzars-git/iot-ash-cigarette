/**
 * Where everything sits in the 3D world, and the pure maths the scene needs: desk cm → world units, the path a packet
 * takes, a point along that path, and the camera spot for each zoom level ("focus"). Pure, tested in layout.test.ts.
 *
 * Units: 1 world unit = 10 cm. The desk frame is the server's (the paper marker is (0, 0), x forward, y left, cm);
 * in three.js y is up, so desk (x, y) becomes world (x / 10, 0, -y / 10).
 *
 * Data flow: state/scene.ts packets ──routeOf + pointOnRoute──▶ scene/Packets.tsx; focus ──FOCI──▶ scene/CameraRig.tsx
 */
export type Vec3 = [number, number, number];

export type Focus = "world" | "webcam" | "server" | "mission" | "store" | "broker" | "robot";

/** The breadcrumb: Mission and Store live inside the Server. */
export const PARENT: Record<Focus, Focus | null> = {
  world: null, webcam: "world", server: "world", mission: "server", store: "server", broker: "world", robot: "world",
};

export const FOCUS_NAME: Record<Focus, string> = {
  world: "Desk", webcam: "Webcam", server: "Server", mission: "Mission", store: "Store", broker: "Broker", robot: "Robot",
};

export const DESK_SIZE: [number, number] = [10, 7]; // 100 × 70 cm, centred on the marker

/** The fixed parts (the robot moves: its place comes from the live pose). Server blocks sit inside the PC case. */
export const PLACES: Record<string, Vec3> = {
  webcam: [0, 6.2, -1.6],
  vision: [7.2, 3.2, -1],
  mission: [8.8, 3.2, -1],
  store: [7.2, 1.9, -1],
  mqtt: [8.8, 1.9, -1],
  api: [8, 0.7, -1],
  broker: [8, 0.6, 3.6],
  browser: [-8, 1.8, -1],
};

/** Desk cm (marker frame) → world units. */
export function deskToWorld(x: number, y: number, height = 0): Vec3 {
  return [x / 10, height, -y / 10];
}

/** The stops a packet makes. Robot messages really go through the broker, so they stop there on the way. */
export function routeOf(source: string, target: string): string[] {
  const viaBroker = (source === "robot") !== (target === "robot") && source !== "broker" && target !== "broker";
  return viaBroker ? [source, "broker", target] : [source, target];
}

/** Position at `progress` (0..1) along the stops, each hop arcing up so packets do not cut through the desk. */
export function pointOnRoute(stops: Vec3[], progress: number): Vec3 {
  const hops = stops.length - 1;
  const along = Math.min(Math.max(progress, 0), 1) * hops;
  if (along >= hops) return stops[hops]; // exact landing: sin(π) is not quite 0 in floating point
  const hop = Math.min(Math.floor(along), hops - 1);
  const t = along - hop;
  const [a, b] = [stops[hop], stops[hop + 1]];
  const lift = Math.sin(Math.PI * t) * Math.min(2, Math.hypot(b[0] - a[0], b[2] - a[2]) * 0.2);
  return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t + lift, a[2] + (b[2] - a[2]) * t];
}

/** Where the camera stands and looks for each focus. The robot's is relative to the robot (it moves). */
export const FOCI: Record<Focus, { position: Vec3; target: Vec3 }> = {
  world: { position: [0.5, 9, 16], target: [0.5, 1.2, 0] },
  webcam: { position: [0, 9, -0.9], target: [0, 0, 0.3] }, // from just above the webcam: what it sees
  server: { position: [8, 2.4, 5], target: [8, 1.9, -1] },
  mission: { position: [8.8, 3.6, 2.8], target: [8.8, 3.2, -1] },
  store: { position: [7.2, 2.3, 2.8], target: [7.2, 1.9, -1] },
  broker: { position: [8, 2.2, 7], target: [8, 0.8, 3.6] },
  robot: { position: [0, 3.2, 4.2], target: [0, 0.5, 0] },
};
