# ml/tools: shared tools for every model

## Setup (once)

Requirements: Python 3.10+ on Windows/macOS/Linux.

```bash
cd "ml/tools"
python -m pip install -r requirements.txt         # annotator + dedupe: PySide6 only
python -m pip install -r requirements-train.txt   # prelabel, train, synth: ultralytics (brings torch, opencv, numpy)
python -m unittest discover -s tests -t .         # should print OK
```

| Package | Why |
|---|---|
| PySide6 6.12.1 | Desktop UI (Qt). QGraphicsView gives a zoomable, antialiased canvas; QUndoStack gives undo; QThreadPool decodes photos off the UI thread |
| ultralytics 8.3.227 | YOLO11 segmentation training and prediction. Kept in its own file so the annotator stays light |
| stdlib only otherwise | csv, json, tempfile, os.replace (atomic writes), unittest |

## Run

| Tool | Command (from `ml/tools`) | Does |
|---|---|---|
| dedupe | `python dedupe.py ash-webcam` | Builds `ml/<model>/data/manifest.csv`: burst copies get `keep=0`; photos < 5 s apart share a group (for a leak-free train/val split later); each session subfolder (from capture) is one group |
| capture | `python ml/tools/capture-web/serve.py` (no-cache server), then open `localhost:8000/ml/tools/capture-web/` in Chrome or Edge | Browser capture page: pick a camera by name (resolution, fps), live preview; auto mode saves one photo each time the desk scene settles (A auto, Space save, C clean desk). Writes into the `live` raw folder, `<session>/CAP_*.jpg`; pick Training, Validation or Test per session (`val-`/`test-` folders are locked in that split). Details: [capture-web/README.md](capture-web/README.md) |
| annotator | `python -m annotator` | Labeling app for every model in `ml/` (pick the model at the top) |
| tests | `python -m unittest discover -s tests -t .` | geometry, YOLO text, label files, dedupe, split lock, robot metrics, synth labels (capture page: `node --test capture-web/tests/settle.test.mjs`) |
| prelabel | `python prelabel.py ash-webcam [--predict-only]` | Trains a small YOLO-seg model on your labels and writes *suggestions* for to-do photos (JSON with `"auto": true`, no .txt, so they stay to do until you fix them and press Enter). Uses the locked split. Needs a GPU. Re-run every ~50 reviewed photos of a new session |
| train | `python train.py ash-webcam [--weights yolo11s-seg.pt] [--batch 8] [--synth] [--eval-only]` | The real model: splits reviewed photos 70/20/10 by burst group (phone and webcam in every split), locks the split in `data/split.csv` (new groups go to train/val only, except `val-`/`test-` capture sessions, which always go to val/test), trains into `runs/train-<weights>[-synth]/`, then scores the test set (all, phone, webcam) and prints the robot scores |
| tune conf | `python tune_conf.py ash-webcam --run <run folder>` | Sweeps the confidence threshold on val (never test): patches found, photos found and false alarms per threshold. Predicts each photo once, then filters by confidence |
| live demo | `python -m live_demo ash-webcam --run <run folder>` (or `--weights <path to .pt>` on another laptop) | Window to test the model on the webcam. Nothing runs at launch: 1 choose the camera by name and its mode (size, fps, MJPEG), 2 check the preview, 3 Start recording (R) runs the model and records a report until Stop recording, which zips it. Confidence is a typed number, model size a list; both apply live and every log row records them. S saves the raw frame to `misses-<date>` (to label later) and snapshots it in the report. Reports: `ml/<model>/demo-reports/<date_time>.zip` (Open folder). Design: [live_demo/DESIGN.md](live_demo/DESIGN.md) |
| synth | `python synth.py ash-webcam [--count 300]` | Copy-paste augmentation: pastes ash patches from train photos onto clean train desks into `processed/synth/`. `train.py --synth` adds them to train only |

Pipeline modules:

| Module | Job |
|---|---|
| `dataset.py` | Shared by the scripts: kept manifest rows, the locked split, YOLO folder + data.yaml |
| `robot_metrics.py` | Scores for the robot's job: patches found, photos found, false alarms on clean desks |

## Capture on another laptop

The webcam laptop needs only the repo, Python (for a tiny local server) and Chrome or Edge:

1. `git clone https://github.com/xzars-git/iot-ash-cigarette.git`, then in that folder `python ml/tools/capture-web/serve.py`.
2. Open `http://localhost:8000/ml/tools/capture-web/`, choose the repo folder, pick the camera.
3. Photos are git-ignored, so copy `Dataset Cigarattes Ash/Dataset Live Webcam/` (and any new `LIVE_*.jpg` in the clean
   folder) back to the same paths on the training PC (USB stick, Google Drive or a shared folder), then run `dedupe.py`.

## Live demo on the webcam laptop

1. On the training PC, copy the model: `ml/ash-webcam/runs/train-yolo11n-seg-live/weights/best.pt` (6 MB,
   git-ignored) to the laptop, for example into `ml/tools/`.
2. On the laptop, in the repo: `git pull`, then once:
   `cd ml/tools`, `python -m pip install -r requirements.txt -r requirements-train.txt` (PySide6 + ultralytics).
3. Run: `python -m live_demo ash-webcam --weights <path to the .pt file>`.
   In the window: choose the webcam by name under Camera (not an "IR" camera), check the picture, keep a mode
   with 25+ fps (MJPEG stays fast at 1920×1080), then Start recording (R). Move ash around, press S when the
   model misses a patch.
4. Stop recording (R again, or quitting) zips the report into `ml/ash-webcam/demo-reports/<date_time>.zip`;
   Open folder shows it. Send that zip. Copy any new
   `Dataset Live Webcam/misses-<date>/` photos back too, like the capture photos, to label them.

No GPU on the laptop: the model runs on the CPU, so expect a few model fps at model size 1280; the video stays
smooth because the model has its own thread. Model size 640 is ~4x faster but can miss small specks. The report's
summary records the device and fps, so runs can be compared.

## Annotator architecture

Each layer only imports the layers below it, so the pure parts can be tested without a window.

```
annotator/
├── app.py              entry point: Qt app + theme + MainWindow
├── ui/                 the window (Qt widgets)
│   ├── main_window.py  controller: load → edit → save → next
│   ├── panels.py       layout of top bar, side panel, footer (no behaviour)
│   ├── film_strip.py   progress strip, one cell per photo; long reviewed runs fold into "N done"
│   ├── sweep.py        the Enter transition (fade if Windows animations are off)
│   ├── image_loader.py background decode + prefetch, stale results dropped by request id
│   ├── undo.py         snapshot undo command
│   └── shortcuts.py    key bindings + ? sheet from one table
├── canvas/             the drawing surface (Qt graphics)
│   ├── view.py         Canvas: photo, shape list, zoom anchored at the pointer, pan
│   ├── pen_tool.py     Adobe-style pen state machine
│   ├── path_item.py    paints one shape, its anchors, handles, number tag
│   └── cursors.py      cursors that show what the next click does
├── store.py            disk: model.json, manifest, shapes JSON + YOLO txt (atomic)
├── sets.py             which set each photo is in (train/val/test/new), read from split.csv only (pure)
├── yolo.py             YOLO segmentation text format          (pure)
├── geometry.py         Bezier anchors, flatten, split, hit-tests (pure)
├── theme.py            palette, fonts, stylesheet
├── fonts/              Host Grotesk + Martian Mono (OFL) and their licenses
└── DESIGN.md           UX research, concept, decisions with sources
```

Data per photo:

| File | Role |
|---|---|
| `ml/<model>/data/shapes/<stem>.json` | Editable source: anchors + curve handles, normalized 0..1 |
| `ml/<model>/data/labels/<stem>.txt` | YOLO segmentation export, rebuilt from the JSON on every save. **No file = not reviewed; empty = reviewed, no ash** (only when Enter was pressed on a photo with no shapes, which sets `"clean": true` in the JSON. Other empty files are removed when the app loads, so those photos return to to-do) |

Detection training reads the polygon rows too (Ultralytics converts them to boxes). Boxes are never
written as 5-value rows, because mixing row types breaks that conversion.

## Using the pen

| Do | Result |
|---|---|
| Click | Sharp point |
| Click + drag | Smooth point with mirrored curve handles |
| Click the first point / double-click / Enter | Close the shape |
| Right-click or Backspace / Esc | Remove the last point / cancel the shape |
| Click the selected shape's outline / one of its points | Add a point / remove it |
| Ctrl + click / drag | Select a shape; move a point, a handle or the whole shape |
| Alt + click a point | Sharp ↔ smooth. Alt + drag a handle moves it alone |
| 1-9 | Class (re-labels the selected shape) |
| Wheel / Space + drag / F | Zoom at pointer / pan (right-drag too when not drawing) / fit |
| Ctrl+Z, Ctrl+Shift+Z | Undo, redo |
| Enter or Ctrl+Enter | Mark reviewed (even with no shapes) and sweep to the next photo. While drawing, Enter closes the shape first; Ctrl+Enter closes it and moves on |
| All / Training / Validation / Test (top bar) | Show one set only, with reviewed/total per set. Enter, the arrows and the strip stay inside it. The footer shows each photo's group and set. Read from `split.csv` (never written by the annotator); groups not split yet count as New, under All |
| ← → / film strip | Browse without marking anything reviewed. A half-drawn shape is kept: come back and keep clicking (until the app closes). Runs of 10+ reviewed photos fold into one "N done" block; arrowing into one (or clicking it) opens it, leaving folds it again |
| Ctrl + ← → | Jump to the previous / next photo that is not reviewed (skips finished ones) |

Photo order: when a model loads, reviewed photos come first and to-do photos after (each in time order),
and the app opens on the first to-do photo, so you continue where you left off.

The cursor badge shows what a click will do: ✱ new shape, ○ close, + add point, − remove point.

Label rule: one shape per ash cluster; merge specks closer than ~2 cm.
