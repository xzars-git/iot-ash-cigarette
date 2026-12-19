import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { PARTS } from "./parts";

interface Gltf {
  nodes: { name?: string; extras?: { bbox?: number[] } }[];
  meshes: { primitives: { indices?: number; attributes: { POSITION: number } }[] }[];
  accessors: { count: number }[];
  materials: { name?: string }[];
}

/** The glTF JSON inside public/models/robot.glb (a GLB is a 12-byte header, then a JSON chunk). */
function gltfJson(): { size: number; json: Gltf } {
  const file = readFileSync(new URL("../../public/models/robot.glb", import.meta.url));
  const length = file.readUInt32LE(12);
  return { size: file.length, json: JSON.parse(file.subarray(20, 20 + length).toString("utf8")) };
}

describe("robot.glb (models/robot/build_robot.py)", () => {
  const { size, json } = gltfJson();
  const names = json.nodes.map((node) => node.name);
  const primitives = json.meshes.flatMap((mesh) => mesh.primitives);

  it("has the nodes and the LED material Robot.tsx animates", () => {
    for (const name of ["wheel_L", "wheel_R", "broom_arm"]) expect(names).toContain(name);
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
    const triangles = primitives.reduce((sum, p) => sum + json.accessors[p.indices ?? p.attributes.POSITION].count / 3, 0);
    expect(primitives.length).toBeLessThanOrEqual(40);
    expect(triangles).toBeLessThanOrEqual(80_000);
    expect(size).toBeLessThan(1.5 * 1024 * 1024);
  });
});
