import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { PARTS } from "./parts";

interface Gltf {
  nodes: { name?: string; extras?: { bbox?: number[] } }[];
  meshes: { primitives: { indices?: number; attributes: { POSITION: number } }[] }[];
  accessors: { count: number }[];
  materials: { name?: string }[];
}

/** The glTF JSON inside a public/models/*.glb (a GLB is a 12-byte header, then a JSON chunk). */
function gltfJson(name: string): { size: number; json: Gltf } {
  const file = readFileSync(new URL(`../../public/models/${name}`, import.meta.url));
  const length = file.readUInt32LE(12);
  return { size: file.length, json: JSON.parse(file.subarray(20, 20 + length).toString("utf8")) };
}

/** Draw calls (one per primitive) and triangles of a model. */
function costOf(json: Gltf) {
  const primitives = json.meshes.flatMap((mesh) => mesh.primitives);
  const triangles = primitives.reduce((sum, p) => sum + json.accessors[p.indices ?? p.attributes.POSITION].count / 3, 0);
  return { drawCalls: primitives.length, triangles };
}

describe("robot.glb (models/robot/build_robot.py)", () => {
  const { size, json } = gltfJson("robot.glb");
  const names = json.nodes.map((node) => node.name);

  it("has the nodes and the LED material Robot.tsx animates", () => {
    for (const name of ["wheel_L", "wheel_R", "broom_arm", "broom_flap"]) expect(names).toContain(name);
    expect(json.materials.map((material) => material.name)).toContain("led_green");
  });

  it("has a node with a bounding box for every part in the x-ray list (parts.ts)", () => {
    for (const part of PARTS) {
      const bbox = json.nodes.find((node) => node.name === part.node)?.extras?.bbox;
      expect(bbox, part.node).toHaveLength(6);
    }
  });

  // the budget for an i3 laptop with Intel UHD graphics: draw calls cost the most there (merge.py keeps them low)
  it("stays within the low-end laptop budget", () => {
    const { drawCalls, triangles } = costOf(json);
    expect(drawCalls).toBeLessThanOrEqual(40);
    expect(triangles).toBeLessThanOrEqual(80_000);
    expect(size).toBeLessThan(1.5 * 1024 * 1024);
  });
});

describe("world.glb (models/world/build_world.py)", () => {
  const { size, json } = gltfJson("world.glb");

  it("has the props and the glowing materials Props.tsx uses", () => {
    const names = json.nodes.map((node) => node.name);
    for (const name of ["desk", "webcam", "pc", "monitor", "router"]) expect(names).toContain(name);
    const materials = json.materials.map((material) => material.name);
    for (const name of ["c615_ring", "router_led", "monitor_screen"]) expect(materials).toContain(name);
  });

  it("stays within the low-end laptop budget", () => {
    const { drawCalls, triangles } = costOf(json);
    expect(drawCalls).toBeLessThanOrEqual(30);
    expect(triangles).toBeLessThanOrEqual(30_000);
    expect(size).toBeLessThan(512 * 1024);
  });
});
