/**
 * The 3D world of the Simulation page: the desk with the robot and ash, the webcam above it, the PC with the
 * server's blocks, the broker and the browser screen, plus the packets flying between them. Clicking a part asks the
 * page to zoom in; the camera then glides to that part (CameraRig). Loaded lazily with the page: three.js is big.
 *
 * Data flow: LiveState + focus ──props──▶ World ──▶ Props / Robot / Packets; clicks ──onFocus──▶ pages/Simulation.tsx
 */
import { Canvas, useFrame } from "@react-three/fiber";
import { Suspense, useRef, type RefObject } from "react";
import * as THREE from "three";
import type { LiveState } from "../state/live";
import { FOCI, type Focus } from "./layout";
import { Packets } from "./Packets";
import { Broker, Desk, Screen, ServerCase, Table, Webcam } from "./Props";
import { Robot } from "./Robot";
import { MAX_DPR, Studio } from "./Studio";

interface Props {
  state: LiveState;
  focus: Focus;
  onFocus: (focus: Focus) => void;
}

export function World({ state, focus, onFocus }: Props) {
  const robot = useRef<THREE.Group>(null);
  return (
    <Canvas camera={{ position: FOCI.world.position, fov: 45, near: 0.05 }} dpr={[1, MAX_DPR]}>
      <Studio />
      <CameraRig focus={focus} robot={robot} />
      <Desk ash={state.ash} swept={state.pose?.swept ?? []} slab={false} />
      <Suspense fallback={null}>{/* the props come from world.glb (~200 kB): the desk area shows meanwhile */}
        <Table />
        <Webcam last={state.active.webcam} onSelect={() => onFocus("webcam")} />
        <ServerCase active={state.active} onFocus={onFocus} />
        <Broker last={state.active.broker} onSelect={() => onFocus("broker")} />
        <Screen last={state.packets.at(-1)?.born} /> {/* every live event reaches this page */}
      </Suspense>
      <Suspense fallback={null}>{/* the robot model loads on its own: the rest of the world shows meanwhile */}
        <Robot pose={state.pose} state={state.robotState} xray={focus === "robot"} groupRef={robot}
          onSelect={() => onFocus("robot")} />
      </Suspense>
      <Packets packets={state.packets} robot={robot} />
    </Canvas>
  );
}

const aspectOf = (camera: THREE.Camera) => (camera instanceof THREE.PerspectiveCamera ? camera.aspect : 1.7);

// reused every frame: no garbage while the camera glides
const goalPosition = new THREE.Vector3();
const goalTarget = new THREE.Vector3();

/** Glides the camera to the focus's spot; the robot's spot moves with the robot. */
function CameraRig({ focus, robot }: { focus: Focus; robot: RefObject<THREE.Group> }) {
  const look = useRef(new THREE.Vector3(...FOCI.world.target));
  useFrame(({ camera }, dt) => {
    goalPosition.set(...FOCI[focus].position);
    goalTarget.set(...FOCI[focus].target);
    if (focus === "robot" && robot.current) {
      goalPosition.add(robot.current.position);
      goalTarget.add(robot.current.position);
    }
    // a narrow view (phone, side pane) would cut the server off: stand further back, along the same line of sight
    if (focus === "world") goalPosition.sub(goalTarget).multiplyScalar(Math.max(1, 1.35 / aspectOf(camera))).add(goalTarget);
    const ease = 1 - Math.exp(-dt * 2.5); // frame-rate independent: the same glide at 30 or 144 fps
    camera.position.lerp(goalPosition, ease);
    look.current.lerp(goalTarget, ease);
    camera.lookAt(look.current);
  });
  return null;
}
