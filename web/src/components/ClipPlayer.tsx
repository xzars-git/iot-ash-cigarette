/**
 * Plays one gas clip: the frames a sensor node's camera recorded around a gas alarm, drawn on a canvas at the clip's own frame
 * rate, looping. The picture before the alarm is the one to watch: the sensor reacts seconds after the smoke starts, so who
 * caused it is in the frames before `trigger_frame`. Controls: play and pause, a slider to scrub, and a jump to the alarm.
 *
 * Why a canvas and not a <video>: the server keeps the raw JPEG frames (server/ashserver/clips.py), and no browser plays a
 * motion-JPEG file. Decoding is done by the browser (createImageBitmap, off the main thread); the bitmaps are closed when the
 * clip changes or the player goes away, so a few MB of pictures never pile up.
 *
 * Data flow: getClipData(id) ──bytes──▶ state/clip.splitClip ──frames──▶ createImageBitmap ──▶ canvas
 */
import { useEffect, useRef, useState } from "react";
import { ApiError, getClipData } from "../api/client";
import type { Clip } from "../api/types";
import { framePhase, splitClip } from "../state/clip";

/** Downloads a clip and decodes its pictures. A frame that does not decode is skipped. Throws when the download fails. */
async function loadFrames(clipId: number): Promise<ImageBitmap[]> {
  const parts = splitClip(new Uint8Array(await getClipData(clipId)));
  const decoded = await Promise.all(parts.map((part) => createImageBitmap(new Blob([part], { type: "image/jpeg" })).catch(() => null)));
  return decoded.filter((frame): frame is ImageBitmap => frame !== null);
}

/** `load` gives the pictures instead of the server (the made-up clip in ?demo draws its own). */
export function ClipPlayer({ clip, load }: { clip: Clip; load?: (clip: Clip) => Promise<ImageBitmap[]> }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const [frames, setFrames] = useState<ImageBitmap[] | null>(null);
  const [error, setError] = useState("");
  const [index, setIndex] = useState(0);
  const [playing, setPlaying] = useState(true);

  useEffect(() => {
    let current = true; // false once another clip was chosen or the player closed
    let loaded: ImageBitmap[] = [];
    setFrames(null);
    setError("");
    setIndex(0);
    setPlaying(true);
    (load ? load(clip) : loadFrames(clip.id))
      .then((next) => {
        loaded = next;
        if (!current) return;
        if (next.length === 0) setError("This clip has no readable pictures.");
        else setFrames(next);
      })
      .catch((failure) => current && setError(failure instanceof ApiError ? failure.message : "The clip could not be loaded."));
    return () => {
      current = false;
      loaded.forEach((frame) => frame.close());
    };
  }, [clip.id, load]);

  useEffect(() => {
    if (!frames || !playing) return;
    const timer = setInterval(() => setIndex((now) => (now + 1) % frames.length), 1000 / clip.fps);
    return () => clearInterval(timer);
  }, [frames, playing, clip.fps]);

  useEffect(() => {
    const target = canvas.current;
    const frame = frames?.[index];
    if (!target || !frame) return;
    if (target.width !== frame.width) {
      target.width = frame.width;
      target.height = frame.height;
    }
    target.getContext("2d")?.drawImage(frame, 0, 0);
  }, [frames, index]);

  if (error) return <p className="error" role="alert">{error}</p>;
  if (!frames) return <p className="empty" role="status">Loading the clip…</p>;
  const alarm = Math.min(clip.trigger_frame, frames.length - 1);
  return (
    <div className="clip-player">
      <canvas ref={canvas} role="img" aria-label="Replay of the gas alarm" />
      <p className={index === alarm ? "check-headline" : "check-note"}>{framePhase(index, alarm, clip.fps)}</p>
      <input type="range" min={0} max={frames.length - 1} value={index} aria-label="Position in the clip"
        onChange={(event) => { setPlaying(false); setIndex(Number(event.target.value)); }} />
      <div className="clip-controls">
        <button className="button" onClick={() => setPlaying(!playing)}>{playing ? "Pause" : "Play"}</button>
        <button className="button" onClick={() => { setPlaying(false); setIndex(alarm); }}>Jump to the alarm</button>
      </div>
    </div>
  );
}
