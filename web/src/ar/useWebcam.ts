/**
 * The two server feeds the AR view needs: webcam pictures, drawn straight onto a <canvas> as fast as they come
 * (one request at a time, capped at MAX_FPS), and the camera view (lens + marker pose), refreshed now and then in
 * case the webcam or the marker moved. Demo mode has neither: it gets DEMO_CAMERA and no picture.
 *
 * Data flow: GET /api/frame.jpg ──ImageBitmap──▶ canvas (no React render per frame)
 *            GET /api/camera ──CameraView──▶ ar/ArCamera.tsx
 */
import { useEffect, useState, type RefObject } from "react";
import { ApiError, getCamera, getFrame } from "../api/client";
import type { CameraView } from "../api/types";
import { DEMO_CAMERA } from "./projection";

const FRAME_WIDTH = 960; // a quarter of 1080p: sharp on a laptop screen, light enough for ~15 pictures a second
const MAX_FPS = 15;
const RETRY_MS = 2000;
const CAMERA_REFRESH_MS = 5000;

const reasonOf = (failure: unknown) => (failure instanceof ApiError ? failure.message : "The server did not answer.");
const pause = (ms: number) => new Promise((resolve) => window.setTimeout(resolve, ms));

export interface Feed {
  problem: string; // "" while pictures arrive
  fps: number;
}

/** Keeps drawing the newest webcam picture onto `canvas` while `enabled`. */
export function useLiveFrames(canvas: RefObject<HTMLCanvasElement>, enabled: boolean): Feed {
  const [feed, setFeed] = useState<Feed>({ problem: "", fps: 0 });
  useEffect(() => {
    if (!enabled) return;
    let stopped = false;
    const run = async () => {
      let frames = 0;
      let since = performance.now();
      while (!stopped) {
        const started = performance.now();
        try {
          draw(canvas.current, await createImageBitmap(await getFrame(FRAME_WIDTH)));
          frames++;
          setFeed((old) => (old.problem ? { problem: "", fps: old.fps } : old)); // back: show it at once
        } catch (failure) {
          setFeed({ problem: reasonOf(failure), fps: 0 });
          await pause(RETRY_MS);
          continue;
        }
        if (started - since >= 1000) {
          const fps = Math.round((frames * 1000) / (started - since));
          setFeed((old) => (old.fps === fps && !old.problem ? old : { problem: "", fps }));
          [frames, since] = [0, started];
        }
        await pause(Math.max(0, 1000 / MAX_FPS - (performance.now() - started)));
      }
    };
    void run();
    return () => { stopped = true; };
  }, [canvas, enabled]);
  return feed;
}

function draw(target: HTMLCanvasElement | null, picture: ImageBitmap) {
  if (target) {
    if (target.width !== picture.width || target.height !== picture.height) {
      [target.width, target.height] = [picture.width, picture.height];
    }
    target.getContext("2d")?.drawImage(picture, 0, 0);
  }
  picture.close(); // free the decoded pixels now, not at the next garbage collection
}

/** The lens and marker pose: DEMO_CAMERA in demo mode, else the server's, refreshed every few seconds. */
export function useCameraView(demo: boolean): { view: CameraView | null; problem: string } {
  const [result, setResult] = useState<{ view: CameraView | null; problem: string }>(
    demo ? { view: DEMO_CAMERA, problem: "" } : { view: null, problem: "" });
  useEffect(() => {
    if (demo) return;
    const load = () => getCamera().then(
      (view) => setResult({ view, problem: "" }),
      (failure) => setResult((old) => ({ view: old.view, problem: reasonOf(failure) })), // keep the last good one
    );
    void load();
    const timer = window.setInterval(load, CAMERA_REFRESH_MS);
    return () => window.clearInterval(timer);
  }, [demo]);
  return result;
}
