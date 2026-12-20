/**
 * The Live view: the webcam picture with the 3D layer drawn over it in the webcam's own perspective, so the virtual
 * robot drives on the real desk to the real ash. Two layers of the same size: a 2D canvas for the pictures, and the
 * R3F canvas (transparent) for the AR scene; captions sit in the corners.
 *
 * Data flow: useLiveFrames ──pictures──▶ <canvas>; useCameraView ──lens + pose──▶ ArCamera; LiveState ──▶ ArScene
 */
import { Canvas } from "@react-three/fiber";
import { useRef, type CSSProperties } from "react";
import { isDemo } from "../demo/player";
import { MAX_DPR } from "../scene/Studio";
import type { LiveState } from "../state/live";
import { ArCamera } from "./ArCamera";
import { ArScene } from "./ArScene";
import { useCameraView, useLiveFrames } from "./useWebcam";

export function ArView({ state }: { state: LiveState }) {
  const demo = isDemo();
  const picture = useRef<HTMLCanvasElement>(null);
  const feed = useLiveFrames(picture, !demo);
  const camera = useCameraView(demo);
  const [width, height] = camera.view?.size ?? [16, 9];
  const live = !demo && !feed.problem;
  const target = state.observation?.targets[0];

  return (
    <figure className="ar" style={{ "--ratio": width / height } as CSSProperties}>
      <canvas ref={picture} className="ar-picture" hidden={!live} />
      {camera.view && (
        <Canvas className="ar-layer" gl={{ alpha: true, antialias: true }} dpr={[1, MAX_DPR]}>
          <ArCamera view={camera.view} />
          <ArScene state={state} picture={live} />
        </Canvas>
      )}
      <figcaption className="ar-caption">
        <span className="corner top-left">
          {demo ? "Demo · drawn desk, no webcam" : live ? <>Webcam <span className="num">{feed.fps} fps</span></> : "Webcam"}
        </span>
        {state.sim && <span className="corner top-right tag">virtual robot</span>}
        {target && (
          <span className="corner bottom-left">
            Nearest ash <span className="num">{target.dist_cm.toFixed(1)} cm · {target.turn_deg.toFixed(0)}°</span>
          </span>
        )}
      </figcaption>
      {!demo && (feed.problem || !camera.view) && (
        <p className="ar-problem" role="status">
          {feed.problem || (camera.problem ? `${camera.problem}. Put the whole marker in the picture, white border included, away from the edge.` : "Finding the paper marker…")}
        </p>
      )}
    </figure>
  );
}
