/**
 * What is drawn over the webcam picture, in the desk's own place: the 5 cm grid around the marker, a ring on each
 * ash patch (dim once swept), the swept spots, a dimension line from the robot to the ash it is heading for, and a
 * ring that spreads from the marker each time the server measures. In simulation, the virtual robot drives on it.
 * Without a picture (demo mode) the desk itself is drawn, so the view is never empty.
 *
 * Data flow: LiveState (ash, pose, robotState, active.vision) ──▶ these shapes, in world units (scene/layout.ts)
 */
import { Line } from "@react-three/drei";
import { useFrame } from "@react-three/fiber";
import { Suspense, useMemo, useRef } from "react";
import * as THREE from "three";
import type { AshPoint, Pose } from "../api/types";
import { Label } from "../scene/Label";
import { deskToWorld, type Vec3 } from "../scene/layout";
import { COLORS } from "../scene/look";
import { Desk } from "../scene/Props";
import { Robot } from "../scene/Robot";
import type { LiveState } from "../state/live";

const GRID_CM: [number, number] = [40, 30]; // half extents around the marker: the part of the desk the robot uses
const RING_MS = 1400;
const motion = window.matchMedia("(prefers-reduced-motion: reduce)"); // read live: the setting can change

export function ArScene({ state, picture }: { state: LiveState; picture: boolean }) {
  const robot = useRef<THREE.Group>(null);
  const swept = state.pose?.swept ?? [];
  return (
    <>
      <ambientLight intensity={0.8} />
      <directionalLight position={[2, 8, 4]} intensity={1.3} />
      {picture ? (
        <>
          <DeskGrid />
          {swept.map(([x, y], index) => (
            <mesh key={index} position={deskToWorld(x, y, 0.01)} rotation={[-Math.PI / 2, 0, 0]}>
              <circleGeometry args={[0.5, 32]} />
              <meshBasicMaterial color={COLORS.accent} transparent opacity={0.22} depthWrite={false} />
            </mesh>
          ))}
          {state.ash.map((point, index) => <AshRing key={index} point={point} />)}
        </>
      ) : <Desk ash={state.ash} swept={swept} />}
      <MeasureRing last={state.active.vision} />
      {state.sim && (
        <Suspense fallback={null}>
          <Robot pose={state.pose} state={state.robotState} xray={false} groupRef={robot} />
        </Suspense>
      )}
      <Dimension pose={state.pose} ash={state.ash} />
    </>
  );
}

/** The 5 cm map cells on the real desk; the two lines through the marker are brighter (the desk's axes). */
function DeskGrid() {
  const geometry = useMemo(() => {
    const [halfX, halfY] = GRID_CM;
    const points: number[] = [];
    for (let x = -halfX; x <= halfX; x += 5) points.push(...deskToWorld(x, -halfY), ...deskToWorld(x, halfY));
    for (let y = -halfY; y <= halfY; y += 5) points.push(...deskToWorld(-halfX, y), ...deskToWorld(halfX, y));
    return new THREE.BufferGeometry().setAttribute("position", new THREE.Float32BufferAttribute(points, 3));
  }, []);
  return (
    <group>
      <lineSegments geometry={geometry}>
        <lineBasicMaterial color="#ede7dd" transparent opacity={0.16} />
      </lineSegments>
      <Line points={[deskToWorld(-GRID_CM[0], 0), deskToWorld(GRID_CM[0], 0)]} color="#ede7dd" transparent opacity={0.45} lineWidth={1} />
      <Line points={[deskToWorld(0, -GRID_CM[1]), deskToWorld(0, GRID_CM[1])]} color="#ede7dd" transparent opacity={0.45} lineWidth={1} />
    </group>
  );
}

function AshRing({ point }: { point: AshPoint }) {
  return (
    <group position={deskToWorld(point.x, point.y, 0.02)}>
      <mesh rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[0.3, 0.38, 40]} />
        <meshBasicMaterial color={point.cleaned ? "#a0978d" : COLORS.accent} transparent opacity={point.cleaned ? 0.5 : 0.95} />
      </mesh>
      <Label at={[0, 0.55, 0]} small>{point.cleaned ? "swept" : `ash ${Math.round(point.conf * 100)}%`}</Label>
    </group>
  );
}

/** Spreads from the marker when the server measures: the system's heartbeat, drawn where it measures from. */
function MeasureRing({ last }: { last?: number }) {
  const ring = useRef<THREE.Mesh>(null);
  const material = useRef<THREE.MeshBasicMaterial>(null);
  useFrame(() => {
    if (!ring.current || !material.current) return;
    const progress = last === undefined || motion.matches ? 1 : (performance.now() - last) / RING_MS;
    ring.current.visible = progress < 1;
    ring.current.scale.setScalar(0.3 + progress * 3.5);
    material.current.opacity = 0.6 * (1 - progress);
  });
  return (
    <mesh ref={ring} position={[0, 0.015, 0]} rotation={[-Math.PI / 2, 0, 0]} visible={false}>
      <ringGeometry args={[0.95, 1, 64]} />
      <meshBasicMaterial ref={material} color={COLORS.accent} transparent depthWrite={false} />
    </mesh>
  );
}

/** "Measure, then move": a dashed line from the robot to the nearest ash still to sweep, with its length. */
function Dimension({ pose, ash }: { pose: Pose | null; ash: AshPoint[] }) {
  if (!pose) return null;
  const distance = (point: AshPoint) => Math.hypot(point.x - pose.x, point.y - pose.y);
  const target = ash.filter((point) => !point.cleaned).sort((a, b) => distance(a) - distance(b))[0];
  if (!target) return null;
  const from = deskToWorld(pose.x, pose.y, 0.03);
  const to = deskToWorld(target.x, target.y, 0.03);
  const middle: Vec3 = [(from[0] + to[0]) / 2, 0.35, (from[2] + to[2]) / 2];
  return (
    <group>
      <Line points={[from, to]} color={COLORS.accent} lineWidth={2} dashed dashSize={0.18} gapSize={0.12} />
      <Label at={middle}>{distance(target).toFixed(1)} cm</Label>
    </group>
  );
}
