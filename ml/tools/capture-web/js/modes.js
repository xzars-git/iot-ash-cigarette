/**
 * modes.js: what the app collects. One plain object per mode; pure functions, unit-tested in node.
 *
 * Where it sits:  main.js state.mode ─▶ MODES[mode] ─▶ camera size, settle default, hint (ui.js)
 *                 main.js save() ─▶ photoTarget ─▶ storage.js folderAt + writeNew
 *
 *   ash         <raw_dirs.live>/<session>/CAP_<stamp>.jpg   (clean: LIVE_ into raw_dirs.clean)
 *   chessboard  Dataset Cigarattes Ash/Layouting Chessboard/<session>/CHESS_<stamp>.jpg
 *   aruco       Dataset Cigarattes Ash/ArUco Webcam/<session>/ARUCO_<stamp>[_<spot>].jpg
 *
 * Why the calibration folders are written here and not in model.json raw_dirs: dedupe.py turns every
 * raw_dirs entry into ash training data, and board or marker photos must never end up there.
 * Why exactly 1920x1080: a lens calibration fits one resolution, and the server runs the webcam at 1080p
 * (server/tools/calibrate.py rejects photos of another size).
 */
import { splitOf } from "./storage.js";

const CALIBRATION_SIZE = { width: 1920, height: 1080 };

export const MODES = {
  ash: {
    id: "ash", label: "Ash", prefix: "CAP", size: "largest", minChange: 0.001,
    hint: "The ring fills while the desk is still. A starts auto save, Space saves now.",
  },
  chessboard: {
    id: "chessboard", label: "Chessboard", prefix: "CHESS", size: CALIBRATION_SIZE, minChange: 0.02,
    folder: "Dataset Cigarattes Ash/Layouting Chessboard",
    hint: "Move the board to a new spot and hold it still. Cover the centre, every corner and every edge.",
  },
  aruco: {
    id: "aruco", label: "ArUco", prefix: "ARUCO", size: CALIBRATION_SIZE, minChange: 0.005,
    folder: "Dataset Cigarattes Ash/ArUco Webcam",
    hint: "Put the marker on a spot, type the spot, step out of the picture.",
  },
};

/** Spots become part of a file name: letters, digits, - and _ only; empty is allowed. */
export const isValidSpot = (spot) => /^[A-Za-z0-9_-]*$/.test(spot);

/**
 * Where the next photo goes → { path (repo-relative folder), name (file name) }.
 * Ash: clean desk photos go to raw_dirs.clean as LIVE_, except in a val-/test- session, where they stay
 * in the session folder as CAP_ so they stay in that split (dataset.py reads the folder name).
 * Clean desk only exists in ash mode; the spot only in ArUco mode.
 */
export function photoTarget(mode, { rawDirs, session, clean = false, spot = "" }, stamp) {
  if (mode.id === "ash" && clean && splitOf(session) === "train") return { path: rawDirs.clean, name: `LIVE_${stamp}.jpg` };
  const path = mode.id === "ash" ? `${rawDirs.live}/${session}` : `${mode.folder}/${session}`;
  const tail = mode.id === "aruco" && spot ? `_${spot}` : "";
  return { path, name: `${mode.prefix}_${stamp}${tail}.jpg` };
}
