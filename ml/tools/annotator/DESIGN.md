# Annotator design

Status: built 2026-12-16 as a local PySide6 (Qt) desktop app. The owner chose desktop over a browser UI.

## Brief

- **Subject:** the labeling tool for the Ash Sweeper Bot datasets (`ash-webcam` now, `ash-robotcam` later).
- **Audience:** one person (the owner) labeling ~300 photos over several evenings; later, anyone reading the repo as a portfolio piece.
- **Job:** make labeling fast, precise and hard to get wrong, with free-form shapes, not only boxes.
- **Scale of theatre:** a tool. Craft goes into type, layout, feedback and one signature moment.
  No loader, no WebGL, no scroll effects. Usability (30 % of the bar) wins every tie.

## UX research: what the reference tools agree on

| Pattern | Seen in | Use here |
|---|---|---|
| Number keys pick the label/class | [Label Studio hotkeys](https://labelstud.io/guide/hotkeys) | 1-9 pick class |
| One key finishes a polygon, Esc cancels | [CVAT polygon drawing](https://docs.cvat.ai/docs/annotation/manual-annotation/shapes/annotation-with-polygons/manual-drawing/) | Enter or click first point closes, Esc cancels |
| Click to place points, click first point to close, drag points to edit | [Figma vector networks](https://help.figma.com/hc/en-us/articles/360040450213) · [Figma: edit vector](https://help.figma.com/hc/en-us/articles/360039957634) | Pen tool works the same way |
| One-click AI polygon with hover preview | [Roboflow Smart Polygon](https://docs.roboflow.com/annotate/use-roboflow-annotate/smart-polygon) | Later (needs SAM); not in v1 |
| Shortcut sheet in the tool itself | [Roboflow shortcuts](https://docs.roboflow.com/annotate/use-roboflow-annotate/keyboard-shortcuts) | `?` opens a shortcut sheet |

Checked against [Nielsen's 10 heuristics](https://www.nngroup.com/articles/ten-usability-heuristics/):
save status always visible (1), undo/redo (3), Figma/CVAT key conventions (4),
"reviewed" only on purpose (5), tools and keys visible on screen (6), keyboard + mouse paths (7).

## Label format decision

Every shape is saved as a **YOLO segmentation polygon**: `class x1 y1 x2 y2 ... xn yn` (normalized).
A box is saved as its 4 corners.

- Segmentation training reads it as is ([Ultralytics segment format](https://docs.ultralytics.com/datasets/segment/)).
- Detection training converts polygons to boxes by itself: `ultralytics/data/utils.py` (v8.4.41, lines 220-223)
  turns any file with rows longer than 6 values into boxes with `segments2boxes`.
- **Never mix** 5-value box rows with polygon rows in one file: the loader would read `cx cy w h` as two points.
  Writing boxes as 4-corner polygons avoids that.

## Concept

| | A. The sweep (process) | B. Evidence marking (material) | C. Ash on paper (material) |
|---|---|---|---|
| Idea | Labeling is clearing a desk: each photo is a desk, pressing Enter sweeps it away | Each ash cluster is marked like evidence at a scene | Shapes look like grease pencil on a lightbox |
| Anchor | The robot's whole job is sweeping ash; labeling teaches it | Ash as something found | Ash on rolling paper |
| Signature | The photo is wiped off by a bristle-edged mask, the next one sweeps in, its film cell flips to "swept" | Numbered tags drop on shapes | Strokes draw like a pencil |
| O / F / Fe / P | 4 / 5 / 5 / 2 | 3 / 3 / 4 / 4 | 3 / 3 / 3 / 3 |

**Pick A.** It is the only one tied to what this robot does, and it is cheap to build well.

```
Idea:        Every photo is a desk to clear. You mark the ash, then sweep the desk away.
Metaphor:    a broom pass across a desk
Signature:   Enter = the photo leaves under a bristle-edged wipe, the next one arrives, the film cell turns "swept"
Emotion:     calm, precise, a small reward each time a desk is cleared
Motion verb: sweep (left to right, fast start, soft settle)
Screenshot:  a desk photo half wiped, ash outlines in filter-tip amber, the film strip half swept
```

## Art direction

**Palette** (from the world of the subject: the ashtray, the cigarette, the ash):

| Role | Name | Hex | Use |
|---|---|---|---|
| ground | ashtray | `#121211` | canvas surround, app background |
| panel | soot | `#1b1b19` | side panels, film strip |
| ink | rolling paper | `#eceae4` | text, icons |
| muted | ash | `#8f8c85` | secondary text (AA on ground and panel) |
| line | | `rgba(236,234,228,.12)` | hairlines, dividers |
| accent | filter tip | `#e9a23b` | active tool, selected shape, focus ring, "swept" |

Class colors for shapes start with filter tip, then a fixed list that stays readable on grey ash and brown wood.
Why this is not the "near-black + one accent" AI tell: the accent is the cigarette filter, and it is a working color
(selection, focus, progress), not decoration.

**Type:** Host Grotesk (UI) + Martian Mono (coordinates, counters, file names, shortcut keys), both OFL and bundled in `fonts/`.
Supreme was the first pick, but its Fontshare license forbids sharing the files through a repository.
UI text 13-14 px, tabular figures for every number.

**Grid / layout (desktop first, it is a desktop tool; min width 1100 px):**
```
┌──────────────────────────────────────────────────────────────┐
│ model ▾  purpose                     swept 42 / 291   saved ● │  top bar
├────┬───────────────────────────────────────────┬─────────────┤
│ V  │                                           │ classes     │
│ B  │              canvas (photo)               │ 1 ash  ■    │
│ P  │                                           │─────────────│
│ L  │                                           │ shapes (3)  │
│ H  │                                           │ #1 polygon  │
│    │                                    zoom % │ #2 box      │
├────┴───────────────────────────────────────────┴─────────────┤
│ ▮▮▮▮▮▮▯▯▯▯▯▯▯▯  film strip: one cell per photo, swept/clean/todo │
└──────────────────────────────────────────────────────────────┘
```
**Shape:** 6 px radius on controls, 0 on the canvas and film cells. **Motion:** one ease (`power3.out`), 120-220 ms for UI,
480 ms for the sweep. Under reduced motion the sweep becomes a 120 ms crossfade.
**Idle:** the page is still at rest on purpose; it is a work surface. Hover, press and focus all answer.

## Tools

**One tool: the pen**, modelled on the Adobe Illustrator pen (owner's request, 2026-12-16: one flexible
tool instead of five). Every shape is a closed cubic Bezier path.

| Input | Pen behaviour | Source |
|---|---|---|
| Click / click-drag | Sharp point / smooth point with mirrored handles | [Adobe: Pen tool](https://helpx.adobe.com/illustrator/using/tool-techniques/pen-tool.html) |
| Click first point | Close the path | Adobe, [Figma vector networks](https://help.figma.com/hc/en-us/articles/360040450213) |
| Click the selected outline / a point | Add / delete anchor point | Adobe add/delete anchor behaviour |
| Ctrl | Direct selection: move a point, a handle, the shape | Adobe Direct Selection (A) |
| Alt | Convert point: sharp ↔ smooth; Alt-drag a handle breaks the mirror | [Adobe: convert anchor points](https://helpx.adobe.com/illustrator/desktop/draw-shapes-and-paths/modify-paths/convert-anchor-points-on-a-path.html) |
| Cursor badge | ✱ new, ○ close, + add, − remove | Adobe pen cursors; Nielsen heuristic 1 |

Wheel zooms at the pointer, Space/right/middle drag pans, F fits, 1-9 class, Delete removes the selected shape,
Ctrl+Z / Ctrl+Shift+Z, Enter marks reviewed and sweeps to the next, `?` lists all keys.

**Saving curves:** YOLO keeps straight polygons only, so each photo has an editable JSON (anchors + handles) and a
YOLO .txt flattened from it (curves sampled, then Ramer-Douglas-Peucker at 0.75 px). Reopening a photo shows the curves again.

## Architecture

Local desktop app, no server, no browser. Layers import only downward: `ui → canvas → store → yolo/geometry`.
The file-by-file map, setup and package list are in [../README.md](../README.md); rules (≤300 lines per file,
≤40 lines per function, nothing heavy on the UI thread) are in the repo's CLAUDE.md.

- **Why Qt (PySide6):** [labelme](https://github.com/wkentaro/labelme), the reference polygon labeler, is built on Qt;
  [QGraphicsView](https://doc.qt.io/qtforpython-6/PySide6/QtWidgets/QGraphicsView.html) gives antialiased shapes,
  zoom and hit-testing; `QUndoStack` gives undo/redo; `QThreadPool` decodes photos off the UI thread.
- **Zoom anchoring:** done by hand in `canvas/view.py`. Qt's AnchorUnderMouse reads a position that Qt records in its own
  mouseMoveEvent; overriding that event left the anchor at (0, 0), so zoom slid to the top-left (bug reported 2026-12-16).
- **Reduced motion:** if Windows "Show animations" is off, the sweep becomes a 120 ms fade.
