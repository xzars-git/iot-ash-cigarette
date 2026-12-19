/**
 * Glowing packets: every `flow` event flies from the part that sent it to the part that got it, carrying its label
 * ("cmd/goto", "ack", "1 targets"). Robot messages stop at the broker on the way, as they really do.
 * Positions are set every frame on the three.js objects directly, so a flying packet never re-renders React.
 *
 * Data flow: LiveState.packets ──▶ Packets ──routeOf + pointOnRoute (layout.ts)──▶ positions
 */
import { Html } from "@react-three/drei";
import { useFrame } from "@react-three/fiber";
import { useRef, type RefObject } from "react";
import type * as THREE from "three";
import type { Packet } from "../state/scene";
import { PLACES, pointOnRoute, routeOf, type Vec3 } from "./layout";
import { COLORS } from "./look";

const HOP_MS = 700; // slow enough to read the label, fast enough to keep up with a step (~6 messages a second)

export function Packets({ packets, robot }: { packets: Packet[]; robot: RefObject<THREE.Group> }) {
  return <>{packets.map((packet) => <Flying key={packet.id} packet={packet} robot={robot} />)}</>;
}

function Flying({ packet, robot }: { packet: Packet; robot: RefObject<THREE.Group> }) {
  const group = useRef<THREE.Group>(null);
  const label = useRef<HTMLDivElement>(null);
  const stops = routeOf(packet.source, packet.target);

  useFrame(() => {
    if (!group.current || !label.current) return;
    const progress = (performance.now() - packet.born) / (HOP_MS * (stops.length - 1));
    const points = stops.map((stop) => placeOf(stop, robot));
    const flying = progress >= 0 && progress < 1 && points.every(Boolean);
    group.current.visible = flying;
    label.current.style.display = flying ? "" : "none"; // Html labels ignore the group's visibility
    if (flying) group.current.position.set(...pointOnRoute(points as Vec3[], progress));
  });

  return (
    <group ref={group} visible={false}>
      <mesh>
        <sphereGeometry args={[0.13, 12, 12]} />
        <meshStandardMaterial color={COLORS.accent} emissive={COLORS.accent} emissiveIntensity={2} />
      </mesh>
      <Html ref={label} position={[0, 0.35, 0]} center pointerEvents="none" className="label packet">{packet.label}</Html>
    </group>
  );
}

/** A part's place; the robot's is wherever it is now. Unknown parts give null, and that packet is not drawn. */
function placeOf(part: string, robot: RefObject<THREE.Group>): Vec3 | null {
  if (part === "robot") {
    const at = robot.current?.position;
    return at ? [at.x, 0.7, at.z] : null;
  }
  return PLACES[part] ?? null;
}
