import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { PARTS } from "./parts";

/** The glTF JSON inside public/models/robot.glb (a GLB is a 12-byte header, then a JSON chunk). */
function gltfJson() {
  const file = readFileSync(new URL("../../public/models/robot.glb", import.meta.url));
  const length = file.readUInt32LE(12);
  return { size: file.length, json: JSON.parse(file.subarray(20, 20 + length).toString("utf8")) };
}

describe("robot.glb (models/robot/build_robot.py)", () => {
  const { size, json } = gltfJson();
  const nodes: { name?: string }[] = json.nodes;

  it("has the nodes Robot.tsx animates", () => {
    const names = nodes.map((node) => node.name);
    for (const name of ["wheel_L", "wheel_R", "broom_arm", "led_status"]) expect(names).toContain(name);
  });

  it("has a node for every part in the x-ray list (parts.ts)", () => {
    const names = nodes.map((node) => node.name);
    for (const part of PARTS) expect(names).toContain(part.node);
  });

  it("stays small enough for a quick page load", () => {
    expect(size).toBeLessThan(1.5 * 1024 * 1024);
  });
});
