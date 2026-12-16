# Tools (shared by all models)

| Tool | Run (from `ml/tools`) | Does |
|---|---|---|
| `dedupe.py` | `python dedupe.py ash-webcam` | Builds `ml/<model>/data/manifest.csv`: burst copies get `keep=0`, photos <5 s apart share a group |
| `annotator/` | `python -m annotator` | One labeling app for every model; pick the model at the top |
| tests | `python -m unittest discover -s tests -t .` | Core math, label files, dedupe rules |

Planned: `split.py` (group-aware train/val split, hardlinks into `processed/`).

## Annotator architecture

Functional core, imperative shell (Bernhardt) + humble view (Fowler):

| File | Job | Rule |
|---|---|---|
| `annotator/core.py` | Box, YOLO text, viewport math (zoom, pan, visible crop) | No tkinter, no files. Unit-tested. |
| `annotator/store.py` | Model configs, manifest, label files (atomic write) | No tkinter |
| `annotator/app.py` | Tkinter: draw state, forward events | No math, no file formats |

A model shows up in the dropdown when `ml/<model>/model.json` exists. Its `classes` map to keys 1-9.

## Label rules

- One YOLO `.txt` per image in `ml/<model>/data/labels/`, named after the image.
- **No file = not reviewed. Empty file = reviewed, no objects.**
- Drawing, moving or deleting a box saves at once. **N** marks the image reviewed (even with no boxes) and goes next.
  Clicking through the list or pressing P never marks anything reviewed.
- Draw one box per ash cluster; merge specks closer than ~2 cm.

## Keys

Left-drag draw · Ctrl+drag move · Right-drag pan · Wheel zoom at cursor · F fit ·
1-9 class · N reviewed + next · P prev · D delete last box · C clear · Q quit
