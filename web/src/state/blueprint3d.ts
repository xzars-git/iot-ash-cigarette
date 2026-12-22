/**
 * The 3D side of the blueprint, written to be edited by hand: for each part in state/blueprint.ts, how high it sits, how
 * tall it is, its colour and the small details that make it look real (a gearbox on a motor, the MQ-135's metal can,
 * the battery cells, a pin header). No Blender and no model file: change a number here and the 3D view changes. The part's
 * top-view footprint (size, at) comes from blueprint.ts, so the drawing and the 3D view can never disagree about where a part is.
 *
 * Units: mm. Height `z` is the BOTTOM of the part above the desk. An extra's `at` is its centre, measured from the middle
 * of the part's base box: dx forward, dy left, dz up. Frame as models/robot: X forward, Y left, Z up.
 * Plates: the lower plate is 44-47 mm above the desk, the upper one 77-80 (FRAME in blueprint.ts).
 * `wire` draws a jumper wire from the ESP32 (or from `from`) to the part, in that colour.
 *
 * Also here: the "pull apart" (exploded view) maths, the wire's route, and the move from the robot's frame into three.js's.
 *
 * Data flow: this file + state/blueprint.ts ──▶ components/BlueprintScene.tsx and its parts
 */
import { FRAME, type View } from "./blueprint";

export type Vec3 = readonly [number, number, number];

interface ExtraBase {
  at: Vec3;
  color: string;
  metal?: boolean;
}
export type Extra =
  | (ExtraBase & { shape: "box"; size: Vec3 }) // size: length (X), width (Y), height (Z)
  | (ExtraBase & { shape: "cylinder"; radius: number; length: number; axis: "x" | "y" | "z" })
  | { shape: "pins"; count: number; axis: "x" | "y"; at: Vec3 }; // a 2.54 mm pin header: black housing, gold pins

export interface Look {
  z: number;
  height: number;
  color: string;
  metal?: boolean;
  box?: readonly [number, number]; // a base box other than the footprint, e.g. a PCB that stands on its edge
  extras?: readonly Extra[];
  wire?: { color: string; from?: string }; // a jumper wire from the ESP32 (or from this part id) to this part
}

const PCB_BLUE = "#1f4fa3";
const PCB_BLACK = "#141414";
const STEEL = "#c4c7cb";
const YELLOW = "#f2c21b";
const WHITE = "#e8e6e1";
const PLASTIC = "#222222";
const chip = (size: Vec3, at: Vec3): Extra => ({ shape: "box", size, at, color: "#0c0c0c" });
const header = (count: number, x: number): Extra => ({ shape: "pins", count, axis: "y", at: [x, 0, 2.05] }); // on a flat module's edge
const flatModule = (z: number, color: string, extras: readonly Extra[], wire?: Look["wire"]): Look => ({ z, height: 1.6, color, extras, wire });

// the TCRT5000 board stands on its edge under the plate rim, its black head near the desk, looking down
const EDGE_SENSOR: Look = {
  z: 14, height: 30, color: PCB_BLUE, box: [1.6, 14], wire: { color: "#bdbdbd" },
  extras: [{ shape: "box", size: [6, 10, 6], at: [0, 0, -19], color: PLASTIC }],
};

/** One look per part id in BLUEPRINT (the test fails if one is missing). */
export const LOOKS: Readonly<Record<string, Look>> = {
  motors: { z: 22.5, height: 20, color: STEEL, metal: true, wire: { color: "#d33b2c", from: "drv8833" },
    extras: [{ shape: "box", size: [37, 22.5, 18.8], at: [15, 0, 0], color: YELLOW }] },
  // the kit's slotted disc turns through the sensor's U-shaped gap
  wheel_sensors: { z: 31, height: 12, color: PCB_BLUE, wire: { color: "#3ddc84" },
    extras: [{ shape: "cylinder", radius: 10, length: 1.2, axis: "y", at: [0, 0, -4.5], color: "#111111" }] },
  battery: { z: 50, height: 2, color: PCB_BLACK, extras: [
    { shape: "box", size: [77, 20.5, 11], at: [-3, 11, 6.1], color: PLASTIC },
    { shape: "box", size: [77, 20.5, 11], at: [-3, -11, 6.1], color: PLASTIC },
    { shape: "cylinder", radius: 9.25, length: 65, axis: "x", at: [-3, 11, 11.4], color: "#1d8a8a" },
    { shape: "cylinder", radius: 9.25, length: 65, axis: "x", at: [-3, -11, 11.4], color: "#1d8a8a" },
  ] },
  breadboard: { z: 80, height: 8.5, color: WHITE, extras: [{ shape: "box", size: [47.2, 2, 1], at: [0, 0, 4.6], color: PLASTIC }] },
  esp32: { z: 88.5, height: 1.6, color: PCB_BLACK, extras: [
    { shape: "box", size: [50.8, 2.5, 8.5], at: [2, 11.4, -5.05], color: PLASTIC },
    { shape: "box", size: [50.8, 2.5, 8.5], at: [2, -11.4, -5.05], color: PLASTIC },
    { shape: "box", size: [25.5, 18, 3.1], at: [18, 0, 2.35], color: STEEL, metal: true },
  ] },
  drv8833: flatModule(80, "#b8322a", [chip([6.5, 4.4, 1.2], [1, 0, 1.4]), header(6, -7)], { color: YELLOW }),
  ina219: flatModule(80, PCB_BLUE, [{ shape: "box", size: [7, 10, 8], at: [10, 0, 4.8], color: "#2d6fd6" }, header(6, -10)], { color: "#2d6fd6" }),
  mpu6050: flatModule(80, PCB_BLUE, [chip([4, 4, 1.2], [2, 0, 1.4]), header(8, -6.5)], { color: "#8a3fd1" }),
  aht20: flatModule(80, PCB_BLUE, [chip([3, 3, 1.2], [1.5, 3, 1.4]), header(4, -4.5)], { color: "#2d8f6f" }),
  mq135: flatModule(80, PCB_BLUE, [
    { shape: "cylinder", radius: 10.5, length: 4, axis: "z", at: [4, 0, 3.2], color: PLASTIC },
    { shape: "cylinder", radius: 9.5, length: 13, axis: "z", at: [4, 0, 11.2], color: STEEL, metal: true },
    header(4, -13.5),
  ], { color: "#555555" }),
  mosfet: { z: 47, height: 1.6, color: PCB_BLUE, wire: { color: "#e8822a" },
    extras: [{ shape: "box", size: [15, 6, 9], at: [0, -9, 3.7], color: "#2d6fd6" }] },
  tcrt_fl: EDGE_SENSOR,
  tcrt_fr: EDGE_SENSOR,
  tcrt_r: { ...EDGE_SENSOR, wire: undefined }, // the spare is not wired
  dustpan: { z: 0, height: 1.5, color: WHITE, extras: [
    { shape: "box", size: [2, 84, 42], at: [-21.5, 0, 22.25], color: WHITE },
    { shape: "box", size: [43, 1.5, 16], at: [0, 42.75, 7.25], color: WHITE },
    { shape: "box", size: [43, 1.5, 16], at: [0, -42.75, 7.25], color: WHITE },
    { shape: "box", size: [24, 3, 50], at: [-0.5, -44.5, 38.25], color: WHITE },
  ] },
  servo: { z: 54.6, height: 22.7, color: "#2b2b30", wire: { color: "#e8822a" }, extras: [
    { shape: "box", size: [32.5, 2.5, 10], at: [0, -5.1, 0], color: "#2b2b30" },
    { shape: "cylinder", radius: 6, length: 3, axis: "y", at: [4, 7.4, 6], color: WHITE }, // the horn the arm clips on
  ] },
  camera: { z: 80, height: 18, color: PLASTIC, extras: [
    { shape: "box", size: [1.6, 8.5, 8.5], at: [3, 0, 5], color: PCB_BLACK },
    { shape: "cylinder", radius: 4, length: 6, axis: "x", at: [7, 0, 5], color: "#0c0c0c" },
    { shape: "cylinder", radius: 2.2, length: 0.8, axis: "x", at: [10.2, 0, 5], color: "#3b5b7a", metal: true }, // the glass
  ] },
};

/** Where each level goes when you pull the robot apart all the way (mm): the base drops, the decks rise. */
const LIFT: Readonly<Record<View, number>> = { under: -40, lower: 15, upper: 70 };

/** How far a level is moved for a "pull apart" amount from 0 (together) to 1 (fully apart). */
export const liftOf = (view: View, amount: number): number => LIFT[view] * amount;

/** The brass posts run from the lower plate's top to the upper plate's underside; both ends move with their level. */
export function postSpan(amount: number): { bottom: number; top: number } {
  return {
    bottom: FRAME.lowerPlate.z + FRAME.lowerPlate.thickness + liftOf("lower", amount),
    top: FRAME.upperPlate.z + liftOf("upper", amount),
  };
}

/**
 * The route of a jumper wire between two points (mm): each end leaves its part straight up, and the middle arches over
 * everything, so the wire never runs through a part. Both ends and a point above the higher end are the corners.
 */
export function wirePath(from: Vec3, to: Vec3): Vec3[] {
  const arch = Math.max(from[2], to[2]) + 14;
  const above = ([x, y, z]: Vec3): Vec3 => [x, y, z + 6];
  return [from, above(from), [(from[0] + to[0]) / 2, (from[1] + to[1]) / 2, arch], above(to), to];
}

/** One three.js unit is a centimetre: a 135 mm robot is 13.5 units, a good size for the camera and its limits. */
export const UNIT = 0.1;

/** The robot's frame (X forward, Y left, Z up, mm) in three.js's (X forward, Y up, Z right, cm): a right-handed move. */
export const toScene = ([x, y, z]: Vec3): [number, number, number] => [x * UNIT, z * UNIT, -y * UNIT];
