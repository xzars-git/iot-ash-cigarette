/**
 * The virtual robot: the Blender model of the real build (models/robot, every part from docs/shopping-list.md at
 * real size), loaded from /models/robot.glb. It glides to each live pose (one every 100 ms); its wheels roll by the
 * distance each one really travels (so turning in place spins them opposite ways), the broom arm swings while it
 * sweeps, and the status LED pulses. Zoomed in ("x-ray"), each part gets a numbered callout (the list: parts.ts).
 * A soft dark patch under it stands in for a shadow: real-time shadow maps cost a second render a frame.
 *
 * Data flow: LiveState.pose / robotState ──props──▶ Robot ──groupRef──▶ Packets + CameraRig (where the robot is now)
 * Model contract (models/robot/build_robot.py): nodes wheel_L, wheel_R, broom_arm, the material led_green, and every
 * PARTS node with its box in userData.bbox (the parts are merged into one mesh per material, so a node has no mesh).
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
// rad: one stroke goes from rest to +0.9, through +0.55 where the brush crosses the sweep spot just past the
// dustpan lip (14 cm ahead: rules.py SWEEP_AT_CM; the arm length in models/robot/parts_top.py is set for it)
const BROOM_SWING = 1.8;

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
      <mesh position={[-0.2, 0.003, 0]} rotation={[-Math.PI / 2, 0, 0]} renderOrder={-1}>
        {/* the plates' footprint (21 x 15 cm, centred 2 cm behind the turning centre) plus a soft edge */}
        <planeGeometry args={[2.9, 2.3]} />
        <meshBasicMaterial map={shadowTexture()} color="#000" transparent opacity={0.55} depthWrite={false} />
      </mesh>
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

/** Where each PARTS callout sits: just above the top of its part's box, in world units. */
function calloutsOf(model: THREE.Object3D): Vec3[] {
  return PARTS.map(({ node }) => {
    const box = model.getObjectByName(node)?.userData.bbox as number[] | undefined;
    if (!box) return [0, 0, 0];
    const [minX, , minZ, maxX, maxY, maxZ] = box;
    return [((minX + maxX) / 2) * METRES, maxY * METRES + 0.08, ((minZ + maxZ) / 2) * METRES];
  });
}

let shadow: THREE.Texture | undefined;
/** A radial fade, white in the middle to clear at the edge, drawn once on a 64 px canvas and shared. */
function shadowTexture(): THREE.Texture {
  if (shadow) return shadow;
  const canvas = Object.assign(document.createElement("canvas"), { width: 64, height: 64 });
  const paint = canvas.getContext("2d")!;
  const fade = paint.createRadialGradient(32, 32, 6, 32, 32, 32);
  fade.addColorStop(0, "rgba(255,255,255,1)");
  fade.addColorStop(1, "rgba(255,255,255,0)");
  paint.fillStyle = fade;
  paint.fillRect(0, 0, 64, 64);
  shadow = new THREE.CanvasTexture(canvas);
  return shadow;
}

/** The status LED's material: found by name, since merging joins the LED with nothing else of its colour. */
function ledOf(model: THREE.Object3D): THREE.MeshStandardMaterial | undefined {
  let led: THREE.MeshStandardMaterial | undefined;
  model.traverse((child) => {
    const material = (child as THREE.Mesh).material as THREE.MeshStandardMaterial | undefined;
    if (material?.name === "led_green") led = material;
  });
  return led;
}

/** Every frame: glide to the newest pose, roll each wheel by its own travel, swing the broom, pulse the LED. */
function useRobotMotion(groupRef: RefObject<THREE.Group>, model: THREE.Object3D, pose: Pose | null, state: string | null) {
  const parts = useMemo(() => ({
    left: model.getObjectByName("wheel_L"),
    right: model.getObjectByName("wheel_R"),
    broom: model.getObjectByName("broom_arm"),
    led: ledOf(model),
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
