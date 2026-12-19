/**
 * The AR maths: a three.js camera that sees the scene exactly as the webcam sees the real desk, so the 3D robot
 * lands on the real desk in the picture. Pure, tested in projection.test.ts.
 *
 * Frames (see server vision/localize.py):
 *   world   the 3D scene's units (scene/layout.ts): 1 unit = 10 cm, y up; desk (x fwd, y left) → (x/10, h, -y/10)
 *   marker  the paper marker, mm: x right, y = forward, z up; the desk is at z = -roof_mm
 *   webcam  OpenCV camera, mm: x right, y down, z into the picture (p = R · marker + t, from GET /api/camera)
 *   three   three.js camera space: x right, y up, looking down -z, in world units
 *
 * Data flow: GET /api/camera (or DEMO_CAMERA) ──arMatrices──▶ ar/ArCamera.tsx sets the three.js camera
 */
import * as THREE from "three";
import type { CameraView } from "../api/types";

const NEAR = 0.1; // 1 cm
const FAR = 200; // 20 m

/** The webcam lens as a three.js projection: pixel = (fx·x/z + cx, fy·y/z + cy), mapped to clip space. */
export function projectionOf(view: CameraView): THREE.Matrix4 {
  const [width, height] = view.size;
  const [fx, fy, cx, cy] = view.k;
  return new THREE.Matrix4().set(
    (2 * fx) / width, 0, 1 - (2 * cx) / width, 0,
    0, (2 * fy) / height, (2 * cy) / height - 1, 0,
    0, 0, -(FAR + NEAR) / (FAR - NEAR), (-2 * FAR * NEAR) / (FAR - NEAR),
    0, 0, -1, 0,
  );
}

/** world → three camera space: world units → marker mm → webcam mm → three axes (y and z flipped) in world units. */
export function viewOf(view: CameraView): THREE.Matrix4 {
  const worldToMarker = new THREE.Matrix4().set(
    0, 0, 100, 0, // marker x (right) = -desk y = world z
    100, 0, 0, 0, // marker y (forward) = desk x = world x
    0, 100, 0, -view.roof_mm, // marker z (up) = height, the desk lies roof_mm under the marker
    0, 0, 0, 1,
  );
  const [r, t] = [view.rotation, view.tvec];
  const markerToWebcam = new THREE.Matrix4().set(
    r[0], r[1], r[2], t[0],
    r[3], r[4], r[5], t[1],
    r[6], r[7], r[8], t[2],
    0, 0, 0, 1,
  );
  const webcamToThree = new THREE.Matrix4().makeScale(1 / 100, -1 / 100, -1 / 100);
  return webcamToThree.multiply(markerToWebcam).multiply(worldToMarker);
}

/**
 * Demo mode has no webcam: a made-up one, 60 cm behind the marker and 70 cm above it, looking at it.
 * Rows of R are the webcam's axes in marker coordinates: x = marker x, z = towards the marker, y = z × x.
 */
export const DEMO_CAMERA: CameraView = (() => {
  const eye = [0, -600, 700];
  const length = Math.hypot(...eye);
  const z = eye.map((v) => -v / length); // from the eye to the marker
  const y = [0, z[2], -z[1]]; // z × (1, 0, 0)
  const rotation = [1, 0, 0, ...y, ...z];
  const tvec = [0, 1, 2].map((row) => -(rotation[row * 3] * eye[0] + rotation[row * 3 + 1] * eye[1] + rotation[row * 3 + 2] * eye[2]));
  return { size: [1920, 1080], k: [1500, 1500, 960, 540], rotation, tvec: tvec as [number, number, number], roof_mm: 0 };
})();
