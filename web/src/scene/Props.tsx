/**
 * The still parts of the world, each built from simple shapes: the desk (5 cm map grid, paper marker, ash, swept
 * spots), the webcam on its stand with its view lines, the PC with the server's blocks inside, the MQTT broker and
 * the browser screen. Each part glows when it just did something and zooms in when clicked.
 *
 * Data flow: LiveState (ash, swept, active) ──props──▶ these parts; clicks ──onFocus──▶ pages/Simulation.tsx
 */
import { Edges, Grid, Instance, Instances, Line } from "@react-three/drei";
import type { AshPoint } from "../api/types";
import { DESK_SIZE, deskToWorld, PLACES, type Focus, type Vec3 } from "./layout";
import { Label } from "./Label";
import { clickable, COLORS, useGlow } from "./look";

type Active = Record<string, number>;

export function Desk({ ash, swept }: { ash: AshPoint[]; swept: [number, number][] }) {
  const [width, depth] = DESK_SIZE;
  return (
    <group>
      <mesh position={[0, -0.15, 0]}>
        <boxGeometry args={[width, 0.3, depth]} />
        <meshStandardMaterial color={COLORS.desk} />
      </mesh>
      {/* the 5 cm map cells the server reasons about */}
      <Grid args={[width, depth]} position={[0, 0.003, 0]} cellSize={0.5} sectionSize={2.5} cellColor="#8a7360"
        sectionColor="#a88d74" cellThickness={0.6} sectionThickness={1} />
      <mesh position={[0, 0.006, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <planeGeometry args={[0.9, 0.9]} />
        <meshStandardMaterial color="#f4f1ea" />
      </mesh>
      <mesh position={[0, 0.008, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <planeGeometry args={[0.55, 0.55]} />
        <meshStandardMaterial color="#111" />
      </mesh>
      <Label at={[0, 0.05, 0.75]} small>marker (0, 0)</Label>
      <SweptSpots swept={swept} opacity={0.3} />
      {ash.map((point, index) => <Ash key={index} point={point} />)}
    </group>
  );
}

/** Every swept spot in ONE draw call (instancing): the list grows all job long, and each draw call costs on a
 * laptop GPU. Used by the desk here and by the AR view over the webcam picture. */
export function SweptSpots({ swept, opacity }: { swept: [number, number][]; opacity: number }) {
  return (
    // ponytail: room for 1000 spots (64 kB); spots past that are not drawn. Raise it if a job ever sweeps more.
    <Instances limit={1000}>
      <circleGeometry args={[0.5, 32]} />
      <meshBasicMaterial color={COLORS.accent} transparent opacity={opacity} depthWrite={false} />
      {swept.map(([x, y], index) => (
        <Instance key={index} position={deskToWorld(x, y, 0.01)} rotation={[-Math.PI / 2, 0, 0]} />
      ))}
    </Instances>
  );
}

function Ash({ point }: { point: AshPoint }) {
  const [x, , z] = deskToWorld(point.x, point.y);
  return (
    <group position={[x, 0.02, z]}>
      {/* a few flat grey crumbs read as ash better than one disc */}
      {[[0, 0, 0.22], [0.18, 0.1, 0.14], [-0.15, -0.12, 0.12]].map(([dx, dz, r], index) => (
        <mesh key={index} position={[dx, 0, dz]} scale={[1, 0.3, 1]}>
          <sphereGeometry args={[r, 12, 8]} />
          <meshStandardMaterial color={COLORS.ash} transparent opacity={point.cleaned ? 0.12 : 1} />
        </mesh>
      ))}
      <Label at={[0, 0.5, 0]} small>
        {point.cleaned ? "swept" : `ash ${Math.round(point.conf * 100)}%`}
      </Label>
    </group>
  );
}

export function Webcam({ last, onSelect }: { last?: number; onSelect: () => void }) {
  const glow = useGlow(last);
  const head = PLACES.webcam;
  const corners: Vec3[] = [[-4.5, 0, -3.2], [4.5, 0, -3.2], [4.5, 0, 3.2], [-4.5, 0, 3.2]];
  return (
    <group {...clickable(onSelect)}>
      <mesh position={[0, 3.2, -3.4]}>
        <cylinderGeometry args={[0.06, 0.06, 6.4, 8]} />
        <meshStandardMaterial color="#888" />
      </mesh>
      <mesh position={[0, 6.4, -2.5]} rotation={[Math.PI / 2, 0, 0]}>
        <cylinderGeometry args={[0.05, 0.05, 1.8, 8]} />
        <meshStandardMaterial color="#888" />
      </mesh>
      <mesh position={[head[0], head[1] + 0.2, head[2]]}>
        <boxGeometry args={[0.9, 0.35, 0.35]} />
        <meshStandardMaterial ref={glow} color="#1c1c1c" emissive={COLORS.accent} />
      </mesh>
      {/* the head is small from the default view: an invisible ball around it makes it easy to click */}
      <mesh position={head}>
        <sphereGeometry args={[1, 8, 8]} />
        <meshBasicMaterial transparent opacity={0} depthWrite={false} />
      </mesh>
      {corners.map((corner, index) => (
        <Line key={index} points={[head, corner]} color={COLORS.accent} transparent opacity={0.25} lineWidth={1} />
      ))}
      <Label at={[head[0] + 1.4, head[1] + 0.3, head[2]]}>Webcam (C615)</Label>
    </group>
  );
}

const BLOCKS: { id: string; name: string; focus: Focus }[] = [
  { id: "vision", name: "Vision", focus: "server" },
  { id: "mission", name: "Mission", focus: "mission" },
  { id: "store", name: "Store", focus: "store" },
  { id: "mqtt", name: "MQTT link", focus: "server" },
  { id: "api", name: "API", focus: "server" },
];

export function ServerCase({ active, onFocus }: { active: Active; onFocus: (focus: Focus) => void }) {
  return (
    <group>
      {/* the glass case wraps the blocks: if it caught clicks, no block inside could ever be clicked */}
      <mesh position={[8, 1.9, -1]} raycast={() => null}>
        <boxGeometry args={[3.6, 4.4, 1.6]} />
        <meshStandardMaterial color={COLORS.glass} transparent opacity={0.07} depthWrite={false} />
        <Edges color="#777" />
      </mesh>
      {BLOCKS.map((block) => (
        <Block key={block.id} name={block.name} at={PLACES[block.id]} last={active[block.id]}
          onSelect={() => onFocus(block.focus)} />
      ))}
      <Label at={[8, 4.5, -1]}>Server (your PC)</Label>
    </group>
  );
}

function Block({ name, at, last, onSelect, size = [1.3, 0.8, 0.9] }:
  { name: string; at: Vec3; last?: number; onSelect: () => void; size?: Vec3 }) {
  const glow = useGlow(last);
  return (
    <group position={at} {...clickable(onSelect)}>
      <mesh>
        <boxGeometry args={size} />
        <meshStandardMaterial ref={glow} color={COLORS.block} emissive={COLORS.accent} />
      </mesh>
      <Label at={[0, 0, size[2] / 2 + 0.05]} small>{name}</Label>
    </group>
  );
}

export function Broker({ last, onSelect }: { last?: number; onSelect: () => void }) {
  return (
    <group>
      <Block name="MQTT broker" at={PLACES.broker} last={last} onSelect={onSelect} size={[1.8, 0.6, 1]} />
      <mesh position={[PLACES.broker[0] + 0.6, 1.3, PLACES.broker[2]]}>
        <cylinderGeometry args={[0.03, 0.03, 0.9, 6]} />
        <meshStandardMaterial color="#888" />
      </mesh>
    </group>
  );
}

export function Screen({ last }: { last?: number }) {
  const glow = useGlow(last);
  const [x, y, z] = PLACES.browser;
  return (
    <group position={[x, y, z]} rotation={[0, 0.5, 0]}>
      <mesh>
        <boxGeometry args={[3, 1.9, 0.12]} />
        <meshStandardMaterial ref={glow} color="#1a1f26" emissive={COLORS.accent} />
      </mesh>
      <mesh position={[0, -1.4, 0]}>
        <boxGeometry args={[0.2, 1, 0.2]} />
        <meshStandardMaterial color="#666" />
      </mesh>
      <Label at={[0, 1.3, 0]}>This page</Label>
    </group>
  );
}
