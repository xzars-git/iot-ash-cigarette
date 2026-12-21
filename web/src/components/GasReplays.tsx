/**
 * The "Gas replays" list on Records: each clip a sensor node recorded when its gas sensor triggered, newest first, with a Watch
 * button that opens the player under it. One clip is open at a time, so only one set of decoded pictures is in memory.
 *
 * Data flow: api/useClips (descriptions) ──▶ this list ──Watch──▶ components/ClipPlayer (downloads and plays one clip)
 */
import { useState } from "react";
import { useClips } from "../api/useClips";
import { clipTitle } from "../state/clip";
import { ClipPlayer } from "./ClipPlayer";
import "./replays.css";

export function GasReplays({ refreshKey }: { refreshKey: unknown }) {
  const clips = useClips(refreshKey);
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
              <h3>Gas alarm #{clip.id}</h3>
              <p>{clipTitle(clip)}</p>
            </div>
            <button className="button" aria-expanded={openId === clip.id} onClick={() => setOpenId(openId === clip.id ? null : clip.id)}>
              {openId === clip.id ? "Close" : "Watch"}
            </button>
          </div>
          {openId === clip.id && <ClipPlayer clip={clip} />}
        </li>
      ))}
    </ol>
  );
}
