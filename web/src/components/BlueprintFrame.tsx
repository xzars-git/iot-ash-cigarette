/**
 * The kit that carries the parts, in the 3D blueprint: the two acrylic plates (with the screw heads of the four posts), the
 * brass posts between them, the two wheels with their tread, and the two casters. All sizes come from FRAME in
 * state/blueprint.ts, the same numbers the drawing uses.
 *
 * Where it sits: BlueprintScene.tsx puts a Plate in the lower and upper level, UnderBase in the base level, Posts between.
 */
import { useLayoutEffect, useRef } from "react";
import * as THREE from "three";
import { FRAME } from "../state/blueprint";
import { postSpan, toScene, UNIT } from "../state/blueprint3d";
import { Paint } from "./BlueprintParts";

const HALF_TURN = Math.PI / 2;
const SCREW_HEAD = { radius: 2.6, height: 2 };
const TREAD = { count: 24, length: 3, depth: 2.2, inset: 4 }; // mm: blocks around the tyre; inset = width taken off each side

/** A round acrylic plate, see-through so the level below shows through it, with a bright cut edge and the posts' screw heads. */
export function Plate({ z, thickness }: { z: number; thickness: number }) {
  const radius = FRAME.plateRadius * UNIT;
  return (
    <>
      <mesh position={[0, (z + thickness / 2) * UNIT, 0]}>
        <cylinderGeometry args={[radius, radius, thickness * UNIT, 64]} />
        <meshStandardMaterial color="#cfe6ef" transparent opacity={0.3} roughness={0.08} depthWrite={false} />
      </mesh>
      <mesh position={[0, (z + thickness / 2) * UNIT, 0]} rotation-x={HALF_TURN}>
        <torusGeometry args={[radius, (thickness / 2) * UNIT, 6, 64]} />
        <meshStandardMaterial color="#e6f4f9" transparent opacity={0.55} roughness={0.1} depthWrite={false} />
      </mesh>
      {FRAME.posts.flatMap(([x, y]) => [z - SCREW_HEAD.height / 2, z + thickness + SCREW_HEAD.height / 2].map((screwZ) => (
        <mesh key={`${x}${y}${screwZ}`} position={toScene([x, y, screwZ])}>
          <cylinderGeometry args={[SCREW_HEAD.radius * UNIT, SCREW_HEAD.radius * UNIT, SCREW_HEAD.height * UNIT, 16]} />
          <Paint color="#c4c7cb" metal selected={false} />
        </mesh>
      )))}
    </>
  );
}

/** What hangs under the base with no data of its own: the two wheels (tyre, tread, rim, hub) and the two casters. */
export function UnderBase() {
  const { wheel, casters, casterRadius } = FRAME;
  return (
    <>
      {[wheel.y, -wheel.y].map((y) => (
        <group key={y} position={toScene([0, y, wheel.radius])} rotation-x={HALF_TURN}>
          <mesh>
            <cylinderGeometry args={[wheel.radius * UNIT, wheel.radius * UNIT, wheel.width * UNIT, 48]} />
            <Paint color="#1b1b1b" selected={false} />
          </mesh>
          <Treads radius={wheel.radius} width={wheel.width} />
          <mesh>
            <cylinderGeometry args={[wheel.rimRadius * UNIT, wheel.rimRadius * UNIT, (wheel.width + 1) * UNIT, 40]} />
            <Paint color="#f2c21b" selected={false} />
          </mesh>
          <mesh>
            <cylinderGeometry args={[6 * UNIT, 6 * UNIT, (wheel.width + 2) * UNIT, 20]} />
            <Paint color="#c4c7cb" metal selected={false} />
          </mesh>
        </group>
      ))}
      {casters.map(([x, y]) => (
        <mesh key={x} position={toScene([x, y, casterRadius])}>
          <sphereGeometry args={[casterRadius * UNIT, 24, 16]} />
          <Paint color="#c4c7cb" metal selected={false} />
        </mesh>
      ))}
    </>
  );
}

/** The tread blocks around a tyre, as one instanced mesh (one draw call for all of them). The wheel's axis is local Y. */
function Treads({ radius, width }: { radius: number; width: number }) {
  const mesh = useRef<THREE.InstancedMesh>(null);
  useLayoutEffect(() => {
    const placeholder = new THREE.Object3D();
    for (let index = 0; index < TREAD.count; index += 1) {
      const angle = (index / TREAD.count) * Math.PI * 2;
      placeholder.position.set(Math.sin(angle) * radius * UNIT, 0, Math.cos(angle) * radius * UNIT);
      placeholder.rotation.set(0, angle, 0); // the block's Z axis points out from the axle
      placeholder.updateMatrix();
      mesh.current?.setMatrixAt(index, placeholder.matrix);
    }
    if (mesh.current) mesh.current.instanceMatrix.needsUpdate = true;
  }, [radius]);
  return (
    <instancedMesh ref={mesh} args={[undefined, undefined, TREAD.count]}>
      <boxGeometry args={[TREAD.length * UNIT, (width - TREAD.inset) * UNIT, TREAD.depth * UNIT]} />
      <Paint color="#2a2a2a" selected={false} />
    </instancedMesh>
  );
}

/** The four brass posts between the plates: they stretch as the levels move apart. */
export function Posts({ explode }: { explode: number }) {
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
