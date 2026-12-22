/**
 * The Build guide's 3D view: the robot built from the numbers in state/blueprint.ts (where) and state/blueprint3d.ts
 * (how high, what colour, which details), so you can change a part by editing a number. No model file is loaded. It is
 * drawn semi-realistic on purpose (rounded edges, pin headers, wheel tread, screws, reflections, a soft shadow, jumper
 * wires): this page is not live, so it can afford more detail than the live 3D views.
 *
 * Drag to turn it, scroll or pinch to zoom, click a part (or its wire) to select it; it glows in the ember, like in the
 * drawing. "Pull apart" lifts each level away from the others, so you see what sits on which plate.
 *
 * It renders only when something changes (frameloop "demand"): a still view costs the GPU nothing, which keeps a laptop cool.
 * Loaded lazily with the page: three.js is big.
 *
 * Data flow: selected part + pull-apart amount + wires on/off ──props──▶ this scene; a click ──onSelect──▶ pages/Build.tsx
 */
import { ContactShadows, OrbitControls } from "@react-three/drei";
import { Canvas } from "@react-three/fiber";
import { BLUEPRINT, FRAME, type Placed, type View } from "../state/blueprint";
import { liftOf, UNIT } from "../state/blueprint3d";
import { MAX_DPR, Studio } from "../scene/Studio";
import { Plate, Posts, UnderBase } from "./BlueprintFrame";
import { PartModel } from "./BlueprintParts";
import { Wires } from "./BlueprintWires";

const LEVELS: readonly View[] = ["under", "lower", "upper"];

interface Props {
  selectedId: string;
  explode: number; // 0 together .. 1 fully pulled apart
  showWires: boolean;
  onSelect: (part: Placed) => void;
}

export default function BlueprintScene({ selectedId, explode, showWires, onSelect }: Props) {
  return (
    <Canvas frameloop="demand" camera={{ position: [24, 18, 27], fov: 38, near: 0.1, far: 200 }} dpr={[1, MAX_DPR]}>
      <Studio />
      <OrbitControls makeDefault enableDamping target={[3, 7, 0]} minDistance={12} maxDistance={60} maxPolarAngle={Math.PI * 0.62} />
      {/* the soft shadow stays under the wheels, wherever the base goes when the robot is pulled apart */}
      <ContactShadows position={[0, liftOf("under", explode) * UNIT - 0.01, 0]} opacity={0.4} scale={34} blur={2.6} far={22} resolution={256} />
      {LEVELS.map((view) => (
        <group key={view} position-y={liftOf(view, explode) * UNIT}>
          {view === "under" ? <UnderBase /> : <Plate {...(view === "lower" ? FRAME.lowerPlate : FRAME.upperPlate)} />}
          {BLUEPRINT.filter((part) => part.view === view).map((part) => (
            <PartModel key={part.id} part={part} selected={part.id === selectedId} onSelect={onSelect} />
          ))}
        </group>
      ))}
      <Posts explode={explode} />
      {showWires && <Wires explode={explode} selectedId={selectedId} onSelect={onSelect} />}
    </Canvas>
  );
}
