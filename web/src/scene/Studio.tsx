/**
 * The light both 3D views share, tuned for a low-end laptop (i3 with Intel UHD graphics, 4 GB RAM):
 * - a tiny studio environment (a few glowing panels) rendered ONCE into a 64 px cube map, so metal and plastic
 *   get real reflections for the cost of one texture lookup per pixel, no real-time shadows;
 * - one key light for shape;
 * - a resolution that adapts: pixel ratio up to 1.5, dropping to 1 when the frame rate falls.
 *
 * Where it sits: World.tsx and ArScene.tsx put <Studio /> inside their <Canvas>.
 */
import { Environment, Lightformer, PerformanceMonitor } from "@react-three/drei";
import { useThree } from "@react-three/fiber";
import { memo } from "react";

export const MAX_DPR = 1.5; // above this, a 4K-ish laptop screen costs 2-4x the pixels for little visible gain

// memo: drei redraws the environment whenever its children change, and fresh JSX counts as a change. The pages
// re-render on every live event (~10 a second), so without memo the "rendered once" map was redrawn each time.
export const Studio = memo(function Studio() {
  const setDpr = useThree((state) => state.setDpr);
  return (
    <>
      {/* a range, not 1.5: R3F clamps a range to the screen, so a 1.0 screen is never rendered at 1.5 */}
      <PerformanceMonitor onDecline={() => setDpr(1)} onIncline={() => setDpr([1, MAX_DPR])} />
      <ambientLight intensity={0.25} />
      <directionalLight position={[3, 8, 5]} intensity={1.6} />
      <Environment resolution={64} frames={1}>
        {/* a softbox overhead, two strips at the sides, a dim warm fill from the front (the ember of the UI) */}
        <Lightformer form="rect" intensity={3} position={[0, 6, 0]} rotation-x={Math.PI / 2} scale={[8, 8, 1]} />
        <Lightformer form="rect" intensity={1.5} position={[-6, 2, 0]} rotation-y={Math.PI / 2} scale={[10, 2, 1]} />
        <Lightformer form="rect" intensity={1.5} position={[6, 2, 0]} rotation-y={-Math.PI / 2} scale={[10, 2, 1]} />
        <Lightformer form="rect" intensity={0.6} color="#ffb27a" position={[0, 1, 6]} scale={[10, 3, 1]} />
      </Environment>
    </>
  );
});
