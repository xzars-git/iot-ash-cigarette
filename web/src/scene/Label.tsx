/**
 * A text label pinned to a 3D spot (drei Html). Labels never catch the mouse: a click on a label must reach the
 * part under it, or clicking "Mission" would do nothing.
 */
import { Html } from "@react-three/drei";
import type { ReactNode } from "react";
import type { Vec3 } from "./layout";

export function Label({ at, small = false, children }: { at: Vec3; small?: boolean; children: ReactNode }) {
  return (
    <Html position={at} center pointerEvents="none" className={small ? "label small-label" : "label"}>{children}</Html>
  );
}
