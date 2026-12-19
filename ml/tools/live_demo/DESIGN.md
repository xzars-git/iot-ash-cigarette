# Live demo design

Status: rebuilt 2026-12-18 after the first laptop run showed a black picture at 5 fps with no way to fix it
from the window. 2026-12-19: became the one webcam app; it took over every photo collection job from the
browser capture page (deleted), see Purposes.

## Brief

- **Subject:** the live test window for the ash model, run on the webcam laptop (CPU, no GPU).
- **Audience:** the owner, testing at the desk; the zipped report goes to whoever reviews the model.
- **Job:** in 3 seconds, see whether the model finds ash on the real desk, and change what matters
  (camera, mode, confidence, model size) without restarting. Every test leaves a report behind.
- **Scale of theatre:** a tool, like the annotator. Same palette and fonts. No loader, no animation
  except one: the shutter flash on save.

## What went wrong in v1, and the fix

| v1 problem | Cause | v2 |
|---|---|---|
| Black picture | OpenCV opened camera index 0, which can be an IR or virtual camera, and the window could not change it | Camera picker **by name** (Qt Multimedia lists names) |
| 5 fps video | Raw YUY2 at 1080p over USB is slow; OpenCV picked it silently | Mode picker shows size, fps and format; the default is the largest mode at 25+ fps, MJPEG first |
| Settings only on the command line | | Confidence slider and model size picker, live |
| Report only on quit | | Export report button at any time, plus Open folder |
| Black frames look like "no ash" | | A note under the picture when it is almost black |

## Flow (v3)

Nothing runs at launch. The window walks through three steps, shown on the empty picture area:

| Step | What runs | Panel |
|---|---|---|
| 1. Choose a camera | nothing | Camera list says "Choose a camera"; Start is disabled |
| 2. Check the picture | camera preview only (no model, no report) | Start recording turns on once frames arrive |
| 3. Recording | model + report (log, snapshots); camera and mode are locked so the report stays one setup | Stop recording zips the report; Save frame is on |

Why: the first version started the first camera, the model and a report at launch, so a wrong camera filled
a report with black frames before anything could be chosen. Confidence is a typed number (0.05 to 0.90),
not a slider: exact values like 0.25 are what the tuning table talks about. Each log row records the conf and
model size in use, so a change mid-recording stays visible in the report.

## Purposes (v4)

One app for everything the webcam does. The Purpose switch sits at the top of the side panel (F1-F4); the Camera
section under it is shared; the rest of the panel is the Test page or the Collect page.

| Purpose | Needs a model | Saves | Camera mode |
|---|---|---|---|
| Test model | yes (`--run` / `--weights`) | report zip, `misses-<date>/CAP_*` on S | user picks |
| Ash photos | no | `raw_dirs.live/<session>/CAP_*`; Clean desk (C): `raw_dirs.clean/LIVE_*` (Training sessions only) | user picks |
| Chessboard | no | `Layouting Chessboard/<session>/CHESS_*` | locked to 1920×1080 |
| ArUco | no | `ArUco Webcam/<session>/ARUCO_*_<spot>` | locked to 1920×1080 |

- Why one app: the browser page could not use the webcam while the demo had it, and it could not see the
  camera's real modes. Qt lists them by name, so the 1080p MJPEG mode is picked, not guessed.
- Without weights the window opens at once (no torch import); Test model is greyed out.
- Auto save (A) saves one photo each time the picture has been still for `still s` and differs from the last
  photo by `new from` (settle.py). Turning auto on never saves the scene already in front; Space saves now.
  Auto goes off on every camera, mode or purpose switch, so nothing is saved by surprise.
- Chessboard and ArUco lock the mode to 1920×1080, the server's resolution: a lens calibration fits one
  resolution. A camera without that mode saves nothing and says why.
- Those two folders are not in `model.json`, so `dedupe.py` never turns board or marker photos into ash data.
- Photos are written on one worker thread (collector.py), so a 1080p JPEG never stalls the preview.

## Layout (Test model page)

```
┌ Ash Sweeper  live demo · best.pt · CPU ····························· ● recording 03:12 ┐
│                                                      │ Camera                         │
│                                                      │ [ Logitech C920           ▾ ]  │
│               video + ash outlines                   │ [ 1920×1080 · 30 fps · MJPEG ▾]│
│                                                      │ Detection                      │
│                                                      │ Confidence  [ 0.25      ⇅ ]    │
│                                                      │ Model size  [ 1280 ▾ ]         │
│                                                      │ Live                           │
│                                                      │   3        5.2       30.0      │
│                                                      │ patches  model fps  video fps  │
├ note: picture is almost black … (only when it is) ───┤ [ Start recording       R ]    │
│                                                      │ [ Save frame            S ]    │
│                                                      │ Report                         │
│                                                      │ 12 snapshots · 1,204 predictions│
│                                                      │ [ Open folder ]                │
└──────────────────────────────────────────────────────┴ R record · S save · Q quit ─────┘
```

Collect page (under Purpose and Camera): Session name and its note (warns when the folder already has photos),
the existing sessions with photo counts, Training / Validation / Test (Ash), Spot (ArUco), Auto save and Clean
desk, the Stillness bar with the live motion / new-vs-last numbers over their three knobs, Save now, Saved, Open
folder.

- The picture gets all the space; the panel is 300 px, the annotator's side width plus room for the stats.
- Numbers use the mono font (Martian Mono) so they do not jump as they change.
- Section headings are the annotator's muted 12 px headings: Camera, Detection, Live, Report.

## Signature moment

**Shutter:** pressing S (or Save frame) flashes a 3 px accent border around the picture for 180 ms and the
snapshot count ticks up. It answers "did it save?" without a dialog. Motion verb: *snap like a shutter*.

## States

| State | Picture area shows |
|---|---|
| No camera found | "No camera found. Plug in the webcam, then pick it above." |
| Camera opening | "Opening <name>…" |
| Camera error | the error text from Qt |
| Almost black picture | the picture, plus the note bar: lens cover, or an IR camera; try another camera |
| Running | the picture with outlines; the model's numbers update in the panel |
