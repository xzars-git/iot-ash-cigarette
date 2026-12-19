/**
 * Makes the R3F canvas look through the webcam: its camera gets the webcam's lens and pose (ar/projection.ts), and
 * is marked `manual` so R3F never resets the projection on a resize (the lens does not change with the window).
 */
import { useThree } from "@react-three/fiber";
import { useLayoutEffect, useMemo } from "react";
import * as THREE from "three";
import type { CameraView } from "../api/types";
import { projectionOf, viewOf } from "./projection";

export function ArCamera({ view }: { view: CameraView }) {
  const set = useThree((three) => three.set);
  const camera = useMemo(() => {
    const webcam = Object.assign(new THREE.PerspectiveCamera(), { manual: true });
    webcam.matrixAutoUpdate = false; // the pose is set as a matrix, never from position / rotation
    return webcam;
  }, []);

  useLayoutEffect(() => {
    camera.projectionMatrix.copy(projectionOf(view));
    camera.projectionMatrixInverse.copy(camera.projectionMatrix).invert();
    camera.matrix.copy(viewOf(view)).invert(); // the camera's place in the world is the inverse of its view
    camera.updateMatrixWorld(true);
    set({ camera });
  }, [camera, view, set]);

  return null;
}
