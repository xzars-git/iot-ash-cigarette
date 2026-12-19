/**
 * The deck's 3D figure: the real robot model (robot.glb) on its own, the camera gliding from one slide's shot to the
 * next. Kept quiet on purpose: one model, no desk or packets, and when a slide has no shot the canvas fades out and
 * stops rendering, so the deck costs nothing between 3D slides.
 *
 * Data flow: pages/Deck.tsx (current slide's Shot) ──props──▶ DeckModel ──▶ scene/Robot + a camera glide
 */
import { Canvas, useFrame } from "@react-three/fiber";
import { Suspense, useRef } from "react";
import * as THREE from "three";
import { Robot } from "../scene/Robot";
import { MAX_DPR, Studio } from "../scene/Studio";
import type { Shot } from "./slides";

const REST: Shot = { position: [2.4, 1.5, 2.6], target: [0.25, 0.45, 0] }; // where the camera waits between shots

export function DeckModel({ shot }: { shot?: Shot }) {
  const robot = useRef<THREE.Group>(null);
  const view = shot ?? REST;
  return (
    <div className={shot ? "deck-model on" : "deck-model"} aria-hidden="true">
      <Canvas camera={{ position: REST.position, fov: 44, near: 0.05 }} dpr={[1, MAX_DPR]}
        frameloop={shot ? "always" : "never"}>
        <Studio />
        <Glide shot={view} />
        <Suspense fallback={null}>
          <Robot pose={null} state={view.sweep ? "SWEEPING" : null} xray={!!view.xray} groupRef={robot} named={false} />
        </Suspense>
      </Canvas>
    </div>
  );
}

// reused every frame: no garbage while the camera glides
const goalPosition = new THREE.Vector3();
const goalTarget = new THREE.Vector3();

/** Eases the camera to the shot, frame-rate independent, so a slide change reads as one continuous move. */
function Glide({ shot }: { shot: Shot }) {
  const look = useRef(new THREE.Vector3(...REST.target));
  useFrame(({ camera }, dt) => {
    goalPosition.set(...shot.position);
    goalTarget.set(...shot.target);
    const ease = 1 - Math.exp(-dt * 3);
    camera.position.lerp(goalPosition, ease);
    look.current.lerp(goalTarget, ease);
    camera.lookAt(look.current);
  });
  return null;
}
