/**
 * Shared look and feel of the 3D scene: the colours (the web app's tokens, as three.js needs plain hex), the glow a
 * part gets when it just did something, and the click handlers every selectable part uses.
 */
import type { ThreeEvent } from "@react-three/fiber";
import { useFrame } from "@react-three/fiber";
import { useEffect, useRef } from "react";
import type * as THREE from "three";

export const COLORS = {
  accent: "#ff8a3d", // the ember (web/DESIGN.md)
  desk: "#6b5440",
  block: "#3a332d",
  ash: "#55504b",
};

const GLOW_MS = 900;

/** 1 right when the part was active, fading to 0 over GLOW_MS. */
export function glowOf(last: number | undefined, now: number): number {
  return last === undefined ? 0 : Math.max(0, 1 - (now - last) / GLOW_MS);
}

/** A material ref whose emissive glow follows the part's last activity, updated every frame (no React re-render). */
export function useGlow(last: number | undefined) {
  const material = useRef<THREE.MeshStandardMaterial>(null);
  useFrame(() => {
    if (material.current) material.current.emissiveIntensity = glowOf(last, performance.now()) * 1.6;
  });
  return material;
}

/** The same glow on a material loaded from a model (world.glb): it turns ember while the part is active. */
export function useModelGlow(material: THREE.Material | undefined, last: number | undefined) {
  const standard = material as THREE.MeshStandardMaterial | undefined;
  useEffect(() => void standard?.emissive.set(COLORS.accent), [standard]);
  useFrame(() => {
    if (standard) standard.emissiveIntensity = glowOf(last, performance.now()) * 1.6;
  });
}

/** Click to select (the nearest part wins, not everything behind it), with a pointer cursor on hover. */
export function clickable(onSelect: () => void) {
  return {
    onClick: (event: ThreeEvent<MouseEvent>) => { event.stopPropagation(); onSelect(); },
    onPointerOver: (event: ThreeEvent<PointerEvent>) => { event.stopPropagation(); document.body.style.cursor = "pointer"; },
    onPointerOut: () => { document.body.style.cursor = ""; },
  };
}
