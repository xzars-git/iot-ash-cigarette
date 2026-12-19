/**
 * The virtual robot: the Blender model of the real build (models/robot, every part from docs/shopping-list.md at
 * real size), loaded from /models/robot.glb. It glides to each live pose (one every 100 ms); its wheels roll by the
 * distance each one really travels (so turning in place spins them opposite ways), the broom arm swings while it
 * sweeps, and the status LED pulses. Zoomed in ("x-ray"), each part gets a numbered callout (the list: parts.ts).
 *
 * Data flow: LiveState.pose / robotState ──props──▶ Robot ──groupRef──▶ Packets + CameraRig (where the robot is now)
 * Model contract (models/robot/build_robot.py): nodes wheel_L, wheel_R, broom_arm, led_status, and every PARTS node.
 */
import { useGLTF } from "@react-three/drei";
import { useFrame } from "@react-three/fiber";
import { useMemo, useRef, type RefObject } from "react";
import * as THREE from "three";
import type { Pose } from "../api/types";
import { Label } from "./Label";
import { deskToWorld, type Vec3 } from "./layout";
import { clickable } from "./look";
import { PARTS } from "./parts";

const MODEL_URL = "/models/robot.glb";
const METRES = 10; // the model is in metres; the scene's unit is 10 cm
const WHEEL_RADIUS = 0.325; // world units (32.5 mm)
const HALF_TRACK = 0.89; // wheel centre from the turning centre (89 mm)
const BROOM_REST = -0.9; // rad: the arm waits beside the dustpan, out of the brush's way
const BROOM_SWING = 1.2; // rad: how far one sweep stroke goes

interface Props {
  pose: Pose | null;
  state: string | null;
  xray: boolean;
  groupRef: RefObject<THREE.Group>;
  onSelect?: () => void; // none: not clickable (the AR view)
}

export function Robot({ pose, state, xray, groupRef, onSelect }: Props) {
  const { scene } = useGLTF(MODEL_URL);
  // each canvas (Live and How it works) needs its own copy: one three.js object can have only one parent
  const model = useMemo(() => scene.clone(true), [scene]);
  const callouts = useMemo(() => calloutsOf(model), [model]);
  useRobotMotion(groupRef, model, pose, state);

  return (
    <group ref={groupRef} {...(onSelect ? clickable(onSelect) : {})}>
      <primitive object={model} scale={METRES} />
      {onSelect && (
        // the real-size robot is small from the default view: an invisible ball makes it easy to click
        <mesh position={[0, 0.6, 0]}>
          <sphereGeometry args={[1.6, 12, 8]} />
          <meshBasicMaterial transparent opacity={0} depthWrite={false} />
        </mesh>
      )}
      {xray ? callouts.map((at, index) => <Label key={index} at={at} small>{index + 1}</Label>) : (
        <Label at={[0, 1.7, 0]}>Robot{state ? ` · ${state.toLowerCase()}` : ""}</Label>
      )}
    </group>
  );
}

useGLTF.preload(MODEL_URL);

/** Where each PARTS callout sits: just above the top of its part, in world units (numbers short: no pile-ups). */
function calloutsOf(model: THREE.Object3D): Vec3[] {
  model.updateMatrixWorld(true);
  return PARTS.map(({ node }) => {
    const part = model.getObjectByName(node);
    if (!part) return [0, 0, 0];
    const box = new THREE.Box3().setFromObject(part);
    const centre = box.getCenter(new THREE.Vector3());
    return [centre.x * METRES, box.max.y * METRES + 0.08, centre.z * METRES];
  });
}

/** Every frame: glide to the newest pose, roll each wheel by its own travel, swing the broom, pulse the LED. */
function useRobotMotion(groupRef: RefObject<THREE.Group>, model: THREE.Object3D, pose: Pose | null, state: string | null) {
  const parts = useMemo(() => ({
    left: model.getObjectByName("wheel_L"),
    right: model.getObjectByName("wheel_R"),
    broom: model.getObjectByName("broom_arm"),
    led: (model.getObjectByName("led_status") as THREE.Mesh | undefined)?.material as THREE.MeshStandardMaterial | undefined,
  }), [model]);
  const sweepStart = useRef(0);

  useFrame((frame, dt) => {
    const group = groupRef.current;
    if (!group) return;
    const [x, , z] = deskToWorld(pose?.x ?? 0, pose?.y ?? 0);
    const ease = 1 - Math.exp(-dt * 12); // pose events come every 100 ms: ease towards the newest one
    const [moveX, moveZ] = [(x - group.position.x) * ease, (z - group.position.z) * ease];
    const error = ((pose?.heading ?? 0) * Math.PI) / 180 - group.rotation.y;
    const turn = Math.atan2(Math.sin(error), Math.cos(error)) * ease; // the short way round, never 350° back
    group.position.x += moveX;
    group.position.z += moveZ;
    group.rotation.y += turn;

    // rolling without slipping: forward travel ∓ the turn's arc; the axle is the model's Y (three.js: -Z)
    const forward = moveX * Math.cos(group.rotation.y) - moveZ * Math.sin(group.rotation.y);
    if (parts.left) parts.left.rotation.z -= (forward - turn * HALF_TRACK) / WHEEL_RADIUS;
    if (parts.right) parts.right.rotation.z -= (forward + turn * HALF_TRACK) / WHEEL_RADIUS;

    const time = frame.clock.elapsedTime;
    if (state !== "SWEEPING") sweepStart.current = time;
    const stroke = state === "SWEEPING" ? 0.5 - 0.5 * Math.cos((time - sweepStart.current) * 4) : 0;
    if (parts.broom) parts.broom.rotation.y += (BROOM_REST + stroke * BROOM_SWING - parts.broom.rotation.y) * ease;
    if (parts.led) parts.led.emissiveIntensity = 0.6 + 0.4 * Math.sin(time * 4);
  });
}
