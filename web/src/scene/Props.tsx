/**
 * The still parts of the world: the desk's working area (5 cm map grid, paper marker, ash, swept spots) drawn here,
 * and the real-looking props loaded from /models/world.glb (models/world: the oak desk, the C615 on its arm, the PC
 * tower, the monitor, the Wi-Fi router). The server's blocks are drawn inside the PC. Each part glows when it just
 * did something and zooms in when clicked.
 *
 * Data flow: LiveState (ash, swept, active) ──props──▶ these parts; clicks ──onFocus──▶ pages/System.tsx
 */
import { Grid, Instance, Instances, Line, useGLTF } from "@react-three/drei";
import type { AshPoint } from "../api/types";
import { DESK_SIZE, deskToWorld, PLACES, type Focus, type Vec3 } from "./layout";
import { Label } from "./Label";
import { clickable, COLORS, useGlow, useModelGlow } from "./look";

type Active = Record<string, number>;

const WORLD_URL = "/models/world.glb";

/** The working area. `slab`: draw a desk under it (the AR demo); How it works stands it on the oak desk instead. */
export function Desk({ ash, swept, slab = true }: { ash: AshPoint[]; swept: [number, number][]; slab?: boolean }) {
  const [width, depth] = DESK_SIZE;
  return (
    <group>
      {slab && (
        <mesh position={[0, -0.15, 0]}>
          <boxGeometry args={[width, 0.3, depth]} />
          <meshStandardMaterial color={COLORS.desk} />
        </mesh>
      )}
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

/** One prop node from world.glb. Its parent there is scaled cm → scene units; taken out on its own, the node
 * needs that scale back, around it (not on it: its position is in cm too). */
function Prop({ name }: { name: string }) {
  return <group scale={0.1}><primitive object={useGLTF(WORLD_URL).nodes[name]} /></group>;
}

/** The oak desk everything stands on (230 x 93 cm). */
export function Table() {
  return <Prop name="desk" />;
}

export function Webcam({ last, onSelect }: { last?: number; onSelect: () => void }) {
  const { materials } = useGLTF(WORLD_URL);
  useModelGlow(materials.c615_ring, last); // the ring round the lens lights up when a picture is taken
  const head = PLACES.webcam;
  const corners: Vec3[] = [[-4.5, 0, -3.2], [4.5, 0, -3.2], [4.5, 0, 3.2], [-4.5, 0, 3.2]];
  return (
    <group {...clickable(onSelect)}>
      <Prop name="webcam" />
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
      {/* not clickable: the PC is only the case; its blocks inside are what zoom in */}
      <Prop name="pc" />
      {BLOCKS.map((block) => (
        <Block key={block.id} name={block.name} at={PLACES[block.id]} last={active[block.id]}
          onSelect={() => onFocus(block.focus)} />
      ))}
      <Label at={[8, 4.9, -1]}>Server (your PC)</Label>
    </group>
  );
}

function Block({ name, at, last, onSelect }: { name: string; at: Vec3; last?: number; onSelect: () => void }) {
  const glow = useGlow(last);
  const size: Vec3 = [1.3, 0.8, 0.9];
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

/** Mosquitto runs on the PC; the robot reaches it over Wi-Fi, so the router is where its messages are seen to pass. */
export function Broker({ last, onSelect }: { last?: number; onSelect: () => void }) {
  const { materials } = useGLTF(WORLD_URL);
  useModelGlow(materials.router_led, last);
  const [x, , z] = PLACES.broker;
  return (
    <group {...clickable(onSelect)}>
      <Prop name="router" />
      <mesh position={[x, 0.6, z]}>
        <boxGeometry args={[2, 1.4, 1.2]} />
        <meshBasicMaterial transparent opacity={0} depthWrite={false} />
      </mesh>
      <Label at={[x, 1.9, z]}>MQTT broker</Label>
    </group>
  );
}

export function Screen({ last }: { last?: number }) {
  const { materials } = useGLTF(WORLD_URL);
  useModelGlow(materials.monitor_screen, last);
  const [x, , z] = PLACES.browser;
  return (
    <group>
      <Prop name="monitor" />
      <Label at={[x, 3.1, z]}>This page</Label>
    </group>
  );
}

useGLTF.preload(WORLD_URL);
