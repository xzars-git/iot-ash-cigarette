/**
 * The virtual robot, built from boxes and cylinders (no 3D model files). It glides to each live pose (the server sends
 * one every 100 ms), its wheels turn while it drives or turns, its brush spins while it sweeps, and its LED pulses.
 * Zoomed in ("x-ray"), the shell turns see-through and the parts inside are labelled.
 *
 * Data flow: LiveState.pose / robotState ──props──▶ Robot ──groupRef──▶ Packets + CameraRig (where the robot is now)
 */
import { useFrame } from "@react-three/fiber";
import { useRef, type RefObject } from "react";
import type * as THREE from "three";
import type { Pose } from "../api/types";
import { Label } from "./Label";
import { clickable, COLORS } from "./look";
import { deskToWorld } from "./layout";

interface Props {
  pose: Pose | null;
  state: string | null;
  xray: boolean;
  groupRef: RefObject<THREE.Group>;
  onSelect?: () => void; // none: not clickable (the AR view)
}

const WHEEL_SPEED = 6; // rad/s: only has to look right, the pose is what is true

/** Parts shown in x-ray: what each one is, where it sits (robot frame: x forward, y up, z right). */
const INSIDE: { name: string; at: [number, number, number] }[] = [
  { name: "ESP32-S3 (brain, Wi-Fi)", at: [0.1, 0.5, 0] },
  { name: "battery", at: [-0.4, 0.5, 0] },
  { name: "motor + driver", at: [0, 0.5, 0.55] },
  { name: "brush", at: [0.85, 0.3, 0] },
  { name: "edge sensors", at: [0.75, 0.05, -0.45] },
];

export function Robot({ pose, state, xray, groupRef, onSelect }: Props) {
  const { wheels, brush, led } = useRobotMotion(groupRef, pose, state);

  return (
    <group ref={groupRef} {...(onSelect ? clickable(onSelect) : {})}>
      <mesh position={[0, 0.3, 0]}>
        <boxGeometry args={[1.4, 0.45, 1.1]} />
        <meshStandardMaterial color={COLORS.robot} transparent opacity={xray ? 0.18 : 1} depthWrite={!xray} />
      </mesh>
      <mesh position={[0.1, 0.32, 0]}>
        <boxGeometry args={[0.6, 0.05, 0.45]} />
        <meshStandardMaterial color="#2f7d4f" />
      </mesh>
      <mesh position={[-0.4, 0.3, 0]}>
        <boxGeometry args={[0.4, 0.2, 0.6]} />
        <meshStandardMaterial color="#3b4a6b" />
      </mesh>
      <mesh position={[0.2, 0.56, 0]}>
        <sphereGeometry args={[0.06, 12, 12]} />
        <meshStandardMaterial ref={led} color={COLORS.ok} emissive={COLORS.ok} />
      </mesh>
      <group ref={wheels}>
        {[0.6, -0.6].map((side) => (
          <mesh key={side} position={[0, 0.22, side]} rotation={[Math.PI / 2, 0, 0]}>
            <cylinderGeometry args={[0.22, 0.22, 0.12, 20]} />
            <meshStandardMaterial color="#222" />
          </mesh>
        ))}
      </group>
      <mesh ref={brush} position={[0.85, 0.15, 0]} rotation={[Math.PI / 2, 0, 0]}>
        <cylinderGeometry args={[0.15, 0.15, 1, 16]} />
        <meshStandardMaterial color={COLORS.accent} />
      </mesh>
      {xray ? INSIDE.map((part) => (
        <Label key={part.name} at={part.at} small>{part.name}</Label>
      )) : (
        <Label at={[0, 1, 0]}>Robot{state ? ` · ${state.toLowerCase()}` : ""}</Label>
      )}
    </group>
  );
}

/** Every frame: glide to the newest pose, spin the wheels or brush for the robot's state, pulse the LED. */
function useRobotMotion(groupRef: RefObject<THREE.Group>, pose: Pose | null, state: string | null) {
  const wheels = useRef<THREE.Group>(null);
  const brush = useRef<THREE.Mesh>(null);
  const led = useRef<THREE.MeshStandardMaterial>(null);
  useFrame((frame, dt) => {
    const group = groupRef.current;
    if (!group) return;
    // pose events come every 100 ms: ease towards the newest one so the motion looks continuous
    const [x, , z] = deskToWorld(pose?.x ?? 0, pose?.y ?? 0);
    const ease = 1 - Math.exp(-dt * 12);
    group.position.x += (x - group.position.x) * ease;
    group.position.z += (z - group.position.z) * ease;
    const heading = ((pose?.heading ?? 0) * Math.PI) / 180;
    const error = heading - group.rotation.y;
    group.rotation.y += Math.atan2(Math.sin(error), Math.cos(error)) * ease; // the short way round, never 350° back

    const spin = WHEEL_SPEED * dt;
    wheels.current?.children.forEach((wheel, index) => {
      // turning in place: the two wheels go opposite ways
      const sign = state === "TURNING" && index === 1 ? -1 : 1;
      if (state === "DRIVING" || state === "TURNING") wheel.rotation.y += sign * spin;
    });
    if (brush.current && state === "SWEEPING") brush.current.rotation.y += spin * 3;
    if (led.current) led.current.emissiveIntensity = 0.6 + 0.4 * Math.sin(frame.clock.elapsedTime * 4);
  });
  return { wheels, brush, led };
}
