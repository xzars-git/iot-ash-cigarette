# capture-web: collect desk photos from a real camera

A browser page for building the `live` view of the ash dataset. Pick a camera by name, watch the
live preview, and let auto mode save one sharp photo each time the desk scene settles.

## Run

From the **repo folder** (the page reads `ml/ash-webcam/model.json`, so the server must serve the repo root):

```
python ml/tools/capture-web/serve.py
```

Use this, not `python -m http.server`: it tells the browser never to cache, so after a `git pull` the
page always runs the new code.

Open `http://localhost:8000/ml/tools/capture-web/` in **Chrome or Edge** (they can write straight to a folder).

1. **Choose repo folder**: pick the repo folder (the one with `ml/` inside). It is remembered next time.
2. **Find cameras**: allow the camera, then click the camera you want (built-in or USB). The facts list shows the
   size in use, the largest size, measured fps, megapixels and aspect ratio.
3. Pick a session chip (existing sessions with their photo counts, or `+ day-NN` for the next new day), or type a
   **session** name (`day-01`, `night-lamp`, ...) and pick **Use these photos for**: Training (the split is chosen
   for you), Validation or Test. Validation/Test add a `val-`/`test-` prefix to the folder name, which locks the whole
   session in that split (`dataset.py`). The folder is created if it does not exist.
   The name starts empty on purpose, and the note under it warns when that folder already has photos, so a
   new session is never mixed into an old one by accident.
4. Press **A** to start auto save (it is off at start and after every camera switch, so nothing is saved by surprise).
   Drop ash, pull your hand away. When the ring closes, the photo is saved. Turning auto on never saves the scene
   already in front of the camera; use Space for that.
5. Plug in another camera any time: the list updates by itself, and you switch with one click.

| Key | Does |
|---|---|
| A | Auto save on/off |
| Space | Save now |
| C | Clean desk mode: saves `LIVE_*.jpg` into the clean folder (in a Validation or Test session it stays in the session folder, so it stays in that split) |

## Modes: what you collect (keys 1 / 2 / 3)

The same flow in every mode: camera, session name, auto save when the picture is still. Only these change:

| Mode | Saves into | File | Camera size | For |
|---|---|---|---|---|
| **Ash** | `raw_dirs.live/<session>` (model.json) | `CAP_<time>.jpg` (clean: `LIVE_`) | largest | the ash dataset |
| **Chessboard** | `Dataset Cigarattes Ash/Layouting Chessboard/<session>` | `CHESS_<time>.jpg` | exactly 1920 × 1080 | lens calibration (`server/tools/calibrate.py`) |
| **ArUco** | `Dataset Cigarattes Ash/ArUco Webcam/<session>` | `ARUCO_<time>_<spot>.jpg` | exactly 1920 × 1080 | the marker position check (< 3 cm) |

- Chessboard and ArUco open the camera at exactly 1920 × 1080, the resolution the server uses. A lens calibration
  fits one resolution. If the camera has no such mode, the page says so and nothing is saved.
- Chessboard: the webcam may sit anywhere, because you move the board. Cover the centre, every corner and every
  edge of the picture, near and far, tilted. Then run `python server/tools/calibrate.py "<session folder>" --name c615-1080p`.
- ArUco: the webcam must be at its final mount. Put the marker on a spot you measured, type the spot
  (e.g. `x30-y20` = 30 cm right, 20 cm forward of your zero mark on the desk), and step out of the picture.
- These folders are not in `model.json`, so `dedupe.py` never turns board or marker photos into ash training data.
- Split picker and Clean desk exist only in Ash mode.

## Calibration (the auto-save thresholds)

The two meters show live values; the mark on each is your threshold. Tune under **Calibration**:

| Setting | Default | Raise it when |
|---|---|---|
| Still for (s) | 1.0 | photos still catch your hand leaving |
| Moving above | 0.01 | the ring never fills on a still desk (flicker, noise) |
| New scene from | 0.001 | the same scene is saved twice |

## Files

| File | Job |
|---|---|
| `js/settle.js` | When to save: still long enough and new enough. Pure, tested |
| `js/modes.js` | Ash / Chessboard / ArUco: which folder and file name, camera size, settle default. Pure, tested |
| `js/camera.js` | List cameras with names, open one at its largest size or an exact size, measure fps |
| `js/storage.js` | Folder access, time stamps, session names and splits. Never overwrites |
| `js/ui.js` | Renders the list, meters, ring, status and contact strip |
| `js/session.js` | Session panel: name, split picker, existing-session chips, the warning note |
| `serve.py` | Local server with no caching (run from anywhere) |
| `js/main.js` | State, frame loop (on the video's own frame clock), keys |

Tests: `npm test` from this folder (Node 20+; runs `tests/*.test.mjs`).
