# Tools (shared by all models)

Setup once: `python -m pip install -r requirements.txt` (PySide6).

| Tool | Run (from `ml/tools`) | Does |
|---|---|---|
| `dedupe.py` | `python dedupe.py ash-webcam` | Builds `ml/<model>/data/manifest.csv`: burst copies get `keep=0`, photos <5 s apart share a group |
| `annotator/` | `python -m annotator` | One labeling app for every model; pick the model at the top |
| tests | `python -m unittest discover -s tests -t .` | Core shapes, label files, dedupe rules |

Planned: `split.py` (group-aware train/val split, hardlinks into `processed/`).

Design, UX sources and architecture of the annotator: [annotator/DESIGN.md](annotator/DESIGN.md).

## Label rules

- One YOLO **segmentation** `.txt` per image in `ml/<model>/data/labels/`: `class x1 y1 x2 y2 ...` (normalized).
  Boxes are saved as 4 corners. Detection training converts polygons to boxes by itself.
- **No file = not reviewed. Empty file = reviewed, no objects.**
- Every edit saves at once. **N** marks the photo reviewed (even with no shapes) and sweeps to the next.
  Arrow keys and the film strip only browse; they never mark anything reviewed.
- One shape per ash cluster; merge specks closer than ~2 cm.

## Tools and keys

| Key | Tool |
|---|---|
| V | Select: move, drag corners, double-click edge to add a point, Alt+click to remove one |
| B | Box |
| P | Pen: click points, click the first point or Enter to close, Backspace undoes a point, Esc cancels |
| L | Lasso: hold and trace, release to close |
| H / Space | Pan (right or middle drag also pans) |

Wheel zoom · F fit · 1-9 class · Delete removes shape · Ctrl+Z / Ctrl+Shift+Z · N reviewed + next · ← → browse · ? all keys
