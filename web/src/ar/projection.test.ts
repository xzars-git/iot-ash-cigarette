import * as THREE from "three";
import { describe, expect, it } from "vitest";
import type { CameraView } from "../api/types";
import { deskToWorld } from "../scene/layout";
import { DEMO_CAMERA, projectionOf, viewOf } from "./projection";

/** Where a desk point (cm) lands in the picture, through the three.js matrices, in pixels. */
function pixelOf(view: CameraView, x: number, y: number) {
  const point = new THREE.Vector3(...deskToWorld(x, y)).applyMatrix4(viewOf(view)).applyMatrix4(projectionOf(view));
  return [((point.x + 1) / 2) * view.size[0], ((1 - point.y) / 2) * view.size[1]];
}

/** The same point by the OpenCV pinhole formula the server uses: marker mm → webcam → pixel. */
function pinhole(view: CameraView, x: number, y: number) {
  const marker = [-y * 10, x * 10, -view.roof_mm];
  const r = view.rotation;
  const c = [0, 1, 2].map((row) => r[row * 3] * marker[0] + r[row * 3 + 1] * marker[1] + r[row * 3 + 2] * marker[2] + view.tvec[row]);
  return [view.k[0] * (c[0] / c[2]) + view.k[2], view.k[1] * (c[1] / c[2]) + view.k[3]];
}

describe("AR projection", () => {
  it("puts the marker at the picture centre in the demo camera", () => {
    const [u, v] = pixelOf(DEMO_CAMERA, 0, 0);
    expect(u).toBeCloseTo(960, 3);
    expect(v).toBeCloseTo(540, 3);
  });

  it("matches the OpenCV pinhole for a tilted, turned webcam", () => {
    const rotation = new THREE.Matrix4().makeRotationFromEuler(new THREE.Euler(2.4, 0.3, -0.5)).elements;
    const r = [rotation[0], rotation[4], rotation[8], rotation[1], rotation[5], rotation[9], rotation[2], rotation[6], rotation[10]];
    const view: CameraView = { size: [1920, 1080], k: [1450, 1440, 950, 530], rotation: r, tvec: [40, -30, 800], roof_mm: 12 };
    for (const [x, y] of [[0, 0], [20, -10], [-15, 25]]) {
      const [u, v] = pixelOf(view, x, y);
      const [pu, pv] = pinhole(view, x, y);
      expect(u).toBeCloseTo(pu, 3);
      expect(v).toBeCloseTo(pv, 3);
    }
  });

  it("shows desk forward as up in the demo picture (the far side of the desk)", () => {
    expect(pixelOf(DEMO_CAMERA, 10, 0)[1]).toBeLessThan(540);
    expect(pixelOf(DEMO_CAMERA, 0, 10)[0]).toBeLessThan(960); // desk left is picture left
  });
});
