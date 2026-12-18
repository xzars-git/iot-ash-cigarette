# Live demo design

Status: rebuilt 2026-12-18 after the first laptop run showed a black picture at 5 fps with no way to fix it
from the window.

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

## Layout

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
