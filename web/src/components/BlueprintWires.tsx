/**
 * The jumper wires of the 3D blueprint: one tube from the ESP32 (or from the part named in `wire.from`, e.g. the motors
 * from the driver) to every part that has a `wire` in state/blueprint3d.ts. A wire arches over the parts, ends in the
 * pull-apart positions of its two levels, and glows in the ember when its part is selected; clicking it selects the part.
 *
 * Where it sits: BlueprintScene.tsx, outside the level groups, because a wire joins two levels that move differently.
 */
import type { ThreeEvent } from "@react-three/fiber";
import * as THREE from "three";
import { BLUEPRINT, type Placed } from "../state/blueprint";
import { liftOf, LOOKS, toScene, UNIT, wirePath, type Vec3 } from "../state/blueprint3d";
import { EMBER } from "./BlueprintParts";

const WIRE_RADIUS = 0.6; // mm: a jumper wire
const SPREAD = 2.5; // mm between the points where wires leave the same board, so they do not start on one spot
const MIDDLE_SLOT = 4.5; // the slot that leaves from the middle: about ten wires leave the ESP32 (28 mm wide)

interface Props {
  explode: number;
  selectedId: string;
  onSelect: (part: Placed) => void;
}

/** The top of copy `copy` of a part, where a wire plugs in, with the part's level moved for the pull-apart amount. */
function topOf(part: Placed, copy: number, explode: number, sideways = 0): Vec3 {
  const [x, y] = part.at[copy];
  const { z, height } = LOOKS[part.id];
  return [x, y + sideways, z + height + liftOf(part.view, explode)];
}

export function Wires({ explode, selectedId, onSelect }: Props) {
  const slots = new Map<string, number>(); // how many wires already leave each source board
  return (
    <>
      {BLUEPRINT.flatMap((part) => {
        const wire = LOOKS[part.id].wire;
        if (!wire) return []; // a part with no wire (the spare edge sensor, the dustpan)
        const from = wire.from ?? "esp32";
        const source = BLUEPRINT.find((candidate) => candidate.id === from);
        if (!source) return [];
        const { color } = wire;
        const slot = slots.get(from) ?? 0;
        slots.set(from, slot + 1);
        return part.at.map((_, copy) => (
          <Wire key={`${part.id}${copy}`} color={part.id === selectedId ? EMBER : color} thick={part.id === selectedId}
            path={wirePath(topOf(source, 0, explode, (slot - MIDDLE_SLOT) * SPREAD), topOf(part, copy, explode))} onSelect={() => onSelect(part)} />
        ));
      })}
    </>
  );
}

function Wire({ path, color, thick, onSelect }: { path: Vec3[]; color: string; thick: boolean; onSelect: () => void }) {
  const curve = new THREE.CatmullRomCurve3(path.map((point) => new THREE.Vector3(...toScene(point))));
  const choose = (event: ThreeEvent<MouseEvent>) => {
    event.stopPropagation();
    onSelect();
  };
  return (
    <mesh onClick={choose}>
      <tubeGeometry args={[curve, 40, (thick ? 1.6 : 1) * WIRE_RADIUS * UNIT, 6, false]} />
      <meshStandardMaterial color={color} roughness={0.55} emissive={thick ? EMBER : "#000000"} emissiveIntensity={thick ? 0.4 : 0} />
    </mesh>
  );
}
