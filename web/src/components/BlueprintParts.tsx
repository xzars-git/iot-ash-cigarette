/**
 * The parts of the 3D blueprint: every part of state/blueprint.ts drawn from its look in state/blueprint3d.ts. Edges are
 * rounded (a hard-edged box looks like a toy), a pin header is a black housing with gold pins, and the part that is
 * selected glows in the ember. A click picks the nearest part, a hover turns the cursor into a hand.
 *
 * Where it sits: BlueprintScene.tsx puts one PartModel per part inside its level's group; BlueprintFrame.tsx reuses Paint.
 */
import { Html, RoundedBox, useCursor } from "@react-three/drei";
import type { ThreeEvent } from "@react-three/fiber";
import { useState } from "react";
import { numberOf, type Placed } from "../state/blueprint";
import { LOOKS, toScene, UNIT, type Extra } from "../state/blueprint3d";

export const EMBER = "#d9530e";
const HALF_TURN = Math.PI / 2;
const GOLD = "#d4a640";
const PITCH = 2.54; // mm between the pins of a header

/** One material for every shape: the part's colour, metal where it is metal, an ember glow when selected. */
export function Paint({ color, metal, selected }: { color: string; metal?: boolean; selected: boolean }) {
  return (
    <meshStandardMaterial color={color} metalness={metal ? 1 : 0.05} roughness={metal ? 0.28 : 0.5}
      emissive={selected ? EMBER : "#000000"} emissiveIntensity={selected ? 0.6 : 0} />
  );
}

/** A box with softly rounded edges. The radius is capped so a thin board (1.6 mm) does not turn into a pill. */
function Block({ size, color, metal, selected }: { size: readonly [number, number, number]; color: string; metal?: boolean; selected: boolean }) {
  const radius = Math.min(0.04, 0.45 * Math.min(...size));
  return (
    <RoundedBox args={[...size]} radius={radius} smoothness={3}>
      <Paint color={color} metal={metal} selected={selected} />
    </RoundedBox>
  );
}

export function PartModel({ part, selected, onSelect }: { part: Placed; selected: boolean; onSelect: (part: Placed) => void }) {
  const look = LOOKS[part.id];
  const [hover, setHover] = useState(false);
  useCursor(hover);
  const [length, width] = look.box ?? part.size;
  const choose = (event: ThreeEvent<MouseEvent>) => { // the nearest part gets the click, not the plate or a part behind it
    event.stopPropagation();
    onSelect(part);
  };
  return (
    <>
      {part.at.map(([x, y], copy) => (
        <group key={`${x}${y}`} position={toScene([x, y, look.z + look.height / 2])} onClick={choose}
          onPointerOver={(event) => { event.stopPropagation(); setHover(true); }} onPointerOut={() => setHover(false)}>
          <Block size={[length * UNIT, look.height * UNIT, width * UNIT]} color={look.color} metal={look.metal} selected={selected} />
          {look.extras?.map((extra, index) => <ExtraShape key={index} extra={extra} selected={selected} />)}
          {copy === 0 && ( // one number badge per part, so the drawing's numbers can be found here
            <Html center position={[0, (look.height / 2) * UNIT + 0.7, 0]} zIndexRange={[10, 0]} style={{ pointerEvents: "none" }}>
              <span className={selected ? "bp3d-num on" : "bp3d-num"}>{numberOf(part.id)}</span>
            </Html>
          )}
        </group>
      ))}
    </>
  );
}

/** A small detail on a part (a gearbox, a metal can, a battery cell, a pin header), placed from the part's middle. */
function ExtraShape({ extra, selected }: { extra: Extra; selected: boolean }) {
  const position = toScene(extra.at);
  if (extra.shape === "pins") return <PinHeader extra={extra} position={position} selected={selected} />;
  if (extra.shape === "box") {
    const [length, width, height] = extra.size;
    return (
      <group position={position}>
        <Block size={[length * UNIT, height * UNIT, width * UNIT]} color={extra.color} metal={extra.metal} selected={selected} />
      </group>
    );
  }
  // a three.js cylinder stands along Y (the robot's up): turn it onto the axis the data asks for
  const rotation: [number, number, number] = extra.axis === "x" ? [0, 0, HALF_TURN] : extra.axis === "y" ? [HALF_TURN, 0, 0] : [0, 0, 0];
  return (
    <mesh position={position} rotation={rotation}>
      <cylinderGeometry args={[extra.radius * UNIT, extra.radius * UNIT, extra.length * UNIT, 32]} />
      <Paint color={extra.color} metal={extra.metal} selected={selected} />
    </mesh>
  );
}

/** A row of pins in a black housing: `count` pins 2.54 mm apart, along the robot's X or Y axis. */
function PinHeader({ extra, position, selected }: { extra: Extract<Extra, { shape: "pins" }>; position: [number, number, number]; selected: boolean }) {
  const along = extra.axis === "x" ? 0 : 1; // robot axis the row runs along
  const housing: [number, number, number] = [PITCH, PITCH, 2.5];
  housing[along] = PITCH * extra.count;
  const [length, width, height] = housing;
  return (
    <group position={position}>
      <Block size={[length * UNIT, height * UNIT, width * UNIT]} color="#1a1a1a" selected={selected} />
      {Array.from({ length: extra.count }, (_, index) => {
        const offset = (index - (extra.count - 1) / 2) * PITCH;
        const spot: [number, number, number] = [0, 0, 0];
        spot[along] = offset;
        const [px, py, pz] = toScene(spot);
        return (
          <mesh key={index} position={[px, py + (height / 2 + 1.2) * UNIT, pz]}>
            <boxGeometry args={[0.64 * UNIT, 2.4 * UNIT, 0.64 * UNIT]} />
            <meshStandardMaterial color={GOLD} metalness={1} roughness={0.3} />
          </mesh>
        );
      })}
    </group>
  );
}
