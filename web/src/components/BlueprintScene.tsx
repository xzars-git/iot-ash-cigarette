/**
 * The Build guide's 3D view: the robot built from the numbers in state/blueprint.ts (where) and state/blueprint3d.ts
 * (how high, what colour, which details), so you can change a part by editing a number. No model file is loaded.
 * Drag to turn it, scroll or pinch to zoom, click a part to select it (it glows in the ember, like in the drawing).
 * The "pull apart" amount lifts each level away from the others, so you see what sits on which plate.
 *
 * It renders only when something changes (frameloop "demand"): a still view costs the GPU nothing, which keeps a laptop cool.
 * Loaded lazily with the page: three.js is big.
 *
 * Data flow: selected part + pull-apart amount ──props──▶ this scene; a click ──onSelect──▶ pages/Build.tsx
 */
import { Html, OrbitControls, useCursor } from "@react-three/drei";
import { Canvas, type ThreeEvent } from "@react-three/fiber";
import { useState } from "react";
import { BLUEPRINT, FRAME, numberOf, type Placed, type View } from "../state/blueprint";
import { liftOf, LOOKS, postSpan, toScene, UNIT, type Extra } from "../state/blueprint3d";
import { MAX_DPR, Studio } from "../scene/Studio";

const EMBER = "#d9530e";
const LEVELS: readonly View[] = ["under", "lower", "upper"];
const HALF_TURN = Math.PI / 2;

interface Props {
  selectedId: string;
  explode: number; // 0 together .. 1 fully pulled apart
  onSelect: (part: Placed) => void;
}

export default function BlueprintScene({ selectedId, explode, onSelect }: Props) {
  return (
    <Canvas frameloop="demand" camera={{ position: [29, 22, 33], fov: 38, near: 0.1, far: 200 }} dpr={[1, MAX_DPR]}>
      <Studio />
      <OrbitControls makeDefault enableDamping target={[3, 7, 0]} minDistance={12} maxDistance={60} maxPolarAngle={Math.PI * 0.62} />
      {LEVELS.map((view) => (
        <group key={view} position-y={liftOf(view, explode) * UNIT}>
          {view === "under" ? <UnderBase /> : <Plate {...(view === "lower" ? FRAME.lowerPlate : FRAME.upperPlate)} />}
          {BLUEPRINT.filter((part) => part.view === view).map((part) => (
            <PartModel key={part.id} part={part} selected={part.id === selectedId} onSelect={onSelect} />
          ))}
        </group>
      ))}
      <Posts explode={explode} />
    </Canvas>
  );
}

/** One material for every shape: the part's colour, metal where it is metal, an ember glow when selected. */
function Paint({ color, metal, selected }: { color: string; metal?: boolean; selected: boolean }) {
  return (
    <meshStandardMaterial color={color} metalness={metal ? 1 : 0.05} roughness={metal ? 0.3 : 0.55}
      emissive={selected ? EMBER : "#000000"} emissiveIntensity={selected ? 0.6 : 0} />
  );
}

function PartModel({ part, selected, onSelect }: { part: Placed; selected: boolean; onSelect: (part: Placed) => void }) {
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
          <mesh>
            <boxGeometry args={[length * UNIT, look.height * UNIT, width * UNIT]} />
            <Paint color={look.color} metal={look.metal} selected={selected} />
          </mesh>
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

/** A small detail on a part (a gearbox, a metal can, a battery cell): a box or a cylinder, placed from the part's middle. */
function ExtraShape({ extra, selected }: { extra: Extra; selected: boolean }) {
  const position = toScene(extra.at);
  if (extra.shape === "box") {
    const [length, width, height] = extra.size;
    return (
      <mesh position={position}>
        <boxGeometry args={[length * UNIT, height * UNIT, width * UNIT]} />
        <Paint color={extra.color} metal={extra.metal} selected={selected} />
      </mesh>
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

/** A round acrylic plate, see-through so the parts on the level below show through it. */
function Plate({ z, thickness }: { z: number; thickness: number }) {
  const radius = FRAME.plateRadius * UNIT;
  return (
    <mesh position={[0, (z + thickness / 2) * UNIT, 0]}>
      <cylinderGeometry args={[radius, radius, thickness * UNIT, 64]} />
      <meshStandardMaterial color="#cfe6ef" transparent opacity={0.35} roughness={0.1} depthWrite={false} />
    </mesh>
  );
}

/** What hangs under the base with no data of its own: the two wheels (tyre and rim) and the two casters. */
function UnderBase() {
  const { wheel, casters, casterRadius } = FRAME;
  return (
    <>
      {[wheel.y, -wheel.y].map((y) => (
        <group key={y} position={toScene([0, y, wheel.radius])} rotation-x={HALF_TURN}>
          <mesh>
            <cylinderGeometry args={[wheel.radius * UNIT, wheel.radius * UNIT, wheel.width * UNIT, 48]} />
            <Paint color="#1b1b1b" selected={false} />
          </mesh>
          <mesh>
            <cylinderGeometry args={[wheel.rimRadius * UNIT, wheel.rimRadius * UNIT, (wheel.width + 1) * UNIT, 40]} />
            <Paint color="#f2c21b" selected={false} />
          </mesh>
        </group>
      ))}
      {casters.map(([x, y]) => (
        <mesh key={x} position={toScene([x, y, casterRadius])}>
          <sphereGeometry args={[casterRadius * UNIT, 20, 14]} />
          <Paint color="#e8e6e1" selected={false} />
        </mesh>
      ))}
    </>
  );
}

/** The four brass posts between the plates: they stretch as the levels move apart. */
function Posts({ explode }: { explode: number }) {
  const { bottom, top } = postSpan(explode);
  return (
    <>
      {FRAME.posts.map(([x, y]) => (
        <mesh key={`${x}${y}`} position={toScene([x, y, (bottom + top) / 2])}>
          <cylinderGeometry args={[FRAME.postRadius * UNIT, FRAME.postRadius * UNIT, (top - bottom) * UNIT, 6]} />
          <Paint color="#c9a24a" metal selected={false} />
        </mesh>
      ))}
    </>
  );
}
