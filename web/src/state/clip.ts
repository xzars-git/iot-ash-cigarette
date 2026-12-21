/**
 * Gas clips on the web side, as pure functions (tested in clip.test.ts): cut the server's bytes into JPEG frames, and write
 * the words the player shows. The wire format is described in server/ashserver/clips.py: each frame is a 4-byte little-endian
 * length followed by the JPEG bytes.
 *
 * Data flow: GET /api/clips/{id}/data ──ArrayBuffer──▶ splitClip ──▶ frames ──▶ components/ClipPlayer.tsx draws them
 */
import type { Clip } from "../api/types";
import { clock } from "./format";

const MAX_FRAME_BYTES = 8 * 1024 * 1024; // a frame longer than this is a broken length, not a picture

/** Cuts a clip's bytes into its frames, in order. A damaged or cut-off end keeps the good frames before it, and a length that
 * cannot be real ends the clip instead of allocating for it. */
export function splitClip(bytes: Uint8Array): Uint8Array[] {
  const frames: Uint8Array[] = [];
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  let at = 0;
  while (at + 4 <= bytes.length) {
    const size = view.getUint32(at, true);
    at += 4;
    if (size === 0 || size > MAX_FRAME_BYTES || at + size > bytes.length) break;
    frames.push(bytes.subarray(at, at + size));
    at += size;
  }
  return frames;
}

/** Where a picture sits in time compared with the alarm: "2.9 s before the alarm", "Gas alarm", "1.0 s after the alarm". */
export function framePhase(index: number, triggerFrame: number, fps: number): string {
  if (index === triggerFrame) return "Gas alarm";
  const seconds = (Math.abs(index - triggerFrame) / fps).toFixed(1);
  return index < triggerFrame ? `${seconds} s before the alarm` : `${seconds} s after the alarm`;
}

/** One line for a clip in the list: "14:15:32 · reading 612 · 5.0 s". `time` formats a unix time (the browser's clock by default). */
export function clipTitle(clip: Clip, time: (ts: number) => string = clock): string {
  const reading = clip.gas_raw === null ? "" : ` · reading ${clip.gas_raw}`;
  return `${time(clip.ts)}${reading} · ${(clip.frames / clip.fps).toFixed(1)} s`;
}
