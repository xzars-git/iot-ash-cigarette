/**
 * The "Gas replays" list: each clip a sensor node recorded when its gas sensor triggered, newest first, with a Watch button that
 * opens the player under it. One clip is open at a time, so only one set of decoded pictures is in memory. The clips are given
 * by the page (the server's, or the made-up one in ?demo, with `load` to draw its pictures).
 *
 * Data flow: pages/SensorNode (clips from api/useClips, or demo/node) ──▶ this list ──Watch──▶ components/ClipPlayer
 */
import { useState } from "react";
import type { Clip } from "../api/types";
import { clipTitle } from "../state/clip";
import { ClipPlayer } from "./ClipPlayer";
import "./replays.css";

export function GasReplays({ clips, load }: { clips: Clip[]; load?: (clip: Clip) => Promise<ImageBitmap[]> }) {
  const [openId, setOpenId] = useState<number | null>(null);

  if (clips.length === 0) {
    return <p className="empty">No gas alarm has recorded a clip yet. A sensor node with a camera (firmware/iot-ash) sends one when its gas sensor triggers.</p>;
  }
  return (
    <ol className="clips" aria-label="Gas replays, newest first">
      {clips.map((clip) => (
        <li key={clip.id}>
          <div className="clip-row">
            <div>
              <h4>Gas alarm #{clip.id}</h4>
              <p>{clipTitle(clip)}</p>
            </div>
            <button className="button" aria-expanded={openId === clip.id} onClick={() => setOpenId(openId === clip.id ? null : clip.id)}>
              {openId === clip.id ? "Close" : "Watch"}
            </button>
          </div>
          {openId === clip.id && <ClipPlayer clip={clip} load={load} />}
        </li>
      ))}
    </ol>
  );
}
