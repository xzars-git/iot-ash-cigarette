# Progress log: plan vs actual

One entry per piece of work, newest at the bottom. Each entry answers four questions:

- **Plan**: what we meant to do, and why.
- **Actual**: what we really did (commits in brackets).
- **Result**: the evidence: numbers, tests, photos counted.
- **Drift**: where actual differed from plan, and why. "None" is a valid answer.

Then **Next** says what the entry unblocked. The big plan lives in [ash-sweeper-plan.md](ash-sweeper-plan.md);
this file is the diary of how it really went.

---

## 2026-12-16 · Phase 0: plan the robot

- **Plan:** write the project plan, shopping list and architecture before buying or coding anything.
- **Actual:** plan with phases 0-11, visuals, shopping list, offline datasheets [59f1b42], architecture
  proposal with sources [6a20c21], `ml/` folder per model [41bbd9d], docs moved into `docs/` [75a0b2b],
  project README [dd94284], repo coding rules in CLAUDE.md [d44d21f].
- **Result:** a plan to follow; datasheets in `references/` so later work needs no web search.
- **Drift:** none.
- **Next:** label the first photos.

## 2026-12-16 · Annotator v1 (labeling app)

- **Plan:** a small tool to draw ash outlines on photos and save YOLO labels.
- **Actual:** started as a dedupe manifest plus a simple annotator [8144032], then rebuilt as a PySide6 desktop app
  with polygon tools [3ef85d8], then Adobe-style pen, zoom fix, async loading [bf6251a], right-click undo
  [dee34d0], reviewed photos first and Ctrl+arrow jumps [a404b37], Enter marks reviewed [9930303],
  half-drawn shapes survive browsing [ca08eaf].
- **Result:** every phone and webcam photo could be labeled with curves, fast.
- **Drift:** the first simple annotator was too clumsy for curved ash blobs, so it was rebuilt in Qt the same evening.
- **Next:** label all photos, then train.

## 2026-12-17 · Phase 4: first ash models (runs 1-4)

- **Plan:** train YOLO11-seg on the labeled photos, scored on a locked test set (precision and recall), plus
  robot scores: patches found, photos found, false alarms on clean desks.
- **Actual:** labels, locked split, prelabel, synthetic copy-paste photos, robot metrics [11f5af9];
  dataset.py split out and review fixes [277f433].
- **Result** (test set, mask mAP50 · patches found · photos found · false alarms):

  | Run | Model | mAP50 | Patches | Photos | False alarms |
  |---|---|---|---|---|---|
  | 1 | n-seg | 0.66 | | | |
  | 2 | n-seg + clean desks | 0.70 | 71/83 | 28/28 | 1/23 |
  | 3 | s-seg | 0.62 | | | |
  | 4 | s-seg + synth | 0.69 | | | 3/23 |

- **Drift:** the bigger model (s-seg) and synthetic photos did not beat the small one. Run 2 was picked.
- **Next:** test on the real robot camera, not only on phone photos.

## 2026-12-18 · Webcam capture tool

- **Plan:** a Python script that saves a webcam photo each time the desk scene settles.
- **Actual:** built `capture.py` with session folders [bc5002f], then replaced it with a browser page
  (`ml/tools/capture-web/`) [265739a]: pick a camera by name, live preview, auto save when the scene settles.
  Then a live camera list and auto save only when switched on [c2ad57e].
- **Result:** works on a second laptop with only Chrome and Python; 8 unit tests for the settle detector.
- **Drift:** Python → browser, because the webcam sits on another laptop and the browser shows camera names
  and a nicer UI with no install.
- **Next:** shoot the first live session.

## 2026-12-18 · First live session and annotator fold

- **Plan:** shoot a real desk session with the webcam, prelabel it, review it.
- **Actual:** day-01 shot (76 photos) and labeled [3f54997]; annotator film strip now folds runs of 10+
  reviewed photos into one "N done" block [cf3938f]; zips ignored by git [13271a8].
- **Result:** 76 live photos labeled; prelabel drafts helped.
- **Drift:** none.
- **Next:** live photos for validation and test too, not only training.

## 2026-12-18 · Train / Validation / Test sessions

- **Plan:** let the capture page save straight into a val or test session folder, so live photos also land in
  the locked sets.
- **Actual:** split picker per session [1784067]; no default session name and a warning on an existing folder
  [e7e1e85]; session chips and a no-cache server [93d23ff]; annotator shows one set at a time [526e82b].
- **Result:** val-01 (33 photos) and test-01 (33) shot, labeled and locked in `split.csv`.
- **Drift:** a test shoot landed inside day-01 by mistake, because Chrome ran a cached old copy of the page.
  Fixed with `serve.py` (no cache), an empty default session name and the existing-folder warning. The photos
  were sorted by time into val-01 and test-01 by hand.
- **Next:** score run 2 on the live test, then retrain with the live photos.

## 2026-12-18 · Run 2 on live photos, then run 5

- **Plan:** measure run 2 on the new live test (the "before"), retrain with day-01 + val-01 as run 5
  (the "after"), compare.
- **Actual:** `train.py` now prints robot scores per camera view and takes `--run NAME`, so new runs never
  overwrite old ones (not committed yet). Run 5 `train-yolo11n-seg-live` started: train 353, val 123.
- **Result (before, run 2):**

  | Test | mAP50 | Patches | Photos |
  |---|---|---|---|
  | all | 0.48 | 97/174 | 52/61 |
  | phone | 0.74 | 46/54 | 19/19 |
  | old webcam | 0.63 | 25/29 | 9/9 |
  | **live webcam** | **0.38** | **26/91** | **24/33** |

  False alarms on val clean desks: 1/32. Live precision 0.93 but recall 0.27: run 2 misses most real
  webcam ash (domain gap).
- **Result (after, run 5):**

  | Test | mAP50 | Patches | Photos |
  |---|---|---|---|
  | all | 0.55 | 122/174 | 61/61 |
  | phone | 0.67 | 42/54 | 19/19 |
  | old webcam | 0.59 | 26/29 | 9/9 |
  | **live webcam** | **0.49** | **54/91** | **33/33** |

  False alarms 0/32. Live precision 0.97, recall 0.37. Live patches found doubled (26 → 54) from one session.
  Full table and reading: `ml/ash-webcam/README.md`.
- **Drift:** phone scores dipped a little (46 → 42 patches), near noise on 19 photos. Recall is still low:
  the model is careful, not blind.
- **Next:** tune the confidence threshold on val for more recall, shoot more live sessions (other light, other
  days), commit run 5 results.

## 2026-12-18 · Confidence threshold on val

- **Plan:** lower the confidence threshold to trade a little precision for more recall, picked on val (not test).
- **Actual:** `ml/tools/tune_conf.py` predicts each val photo once and scores 8 thresholds from 0.05 to 0.30;
  unit test `tests/test_tune_conf.py`.
- **Result:** flat curve. conf 0.25: 204/248 patches, 0/32 false alarms. conf 0.05: 210/248, 2/32 false alarms.
- **Drift:** the plan expected a real recall gain. There is none: missed patches get no prediction at all,
  even at 0.05. Conf stays at 0.25.
- **Next:** more recall must come from data: more live webcam sessions (other light, other days).

## 2026-12-18 · Live demo with a test report

- **Plan:** a script that runs run 5 on the webcam in real time, draws the ash outlines and shows fps, to demo
  the model and to see on the real desk where it misses ash.
- **Actual:** `ml/tools/live_demo.py`: a camera thread keeps the newest frame, a model thread predicts, a Qt window
  draws both. S saves the raw frame into `Dataset Live Webcam/misses-<date>/` for labeling. `demo_report.py` writes
  `log.csv` (every prediction), a snapshot every 10 s and on S, and `summary.txt`, then zips it on quit.
  `--weights` lets the laptop use a copied `best.pt`. Tests: `test_live_demo.py`, `test_demo_report.py`.
- **Result:** smoke run on the training PC with a fake camera replaying live test photos at 1920x1080:
  video 30 fps, model ~60 fps on the RTX 3080 Ti, report zip with 4 snapshots and 337 logged predictions.
  Not yet run on the real webcam.
- **Drift:** three changes from the plan. The user wants it on the webcam laptop, not the training PC, so
  `--weights` and the zipped report were added to send results back. `cv2.imshow` failed because the installed
  OpenCV is the headless build, so the window uses PySide6 (already installed) instead of reinstalling OpenCV.
  The first "video fps" counted window redraws, not camera frames; fixed to redraw only on a new frame.
- **Next:** run it on the laptop, send the zip, review the misses, label `misses-<date>`, retrain.

## 2026-12-18 · Live demo v2: a real test window

- **Plan:** the first laptop run showed a black picture at 5 fps and no way to fix it in the window. Make
  testing easy: pick the camera, see clear numbers, export the report without quitting.
- **Actual:** rebuilt as the package `ml/tools/live_demo/` (`python -m live_demo`), in the annotator's theme.
  Camera through Qt Multimedia: picker by name, mode picker (size, fps, format; default is the biggest 25+ fps
  mode up to 1080p, MJPEG first). Confidence slider and model size picker that apply live. Big numbers for
  patches, model fps and video fps. A note bar when the picture is almost black. Save frame with a shutter
  flash. Export report and Open folder buttons. Design notes in `live_demo/DESIGN.md`.
- **Result:** 45 unit tests pass (new: camera modes, default mode, QImage → BGR). Offscreen check with fake
  cameras and the real run 5 model: running, save flash, export, black-picture note and no-camera states all
  render as designed. Not yet run on the laptop's real webcam: this PC has no camera Qt can see.
- **Drift:** v1 used OpenCV for the camera; it only knows camera numbers and picked a slow raw 1080p mode on its
  own, which is the likely cause of the black 5 fps picture. The screenshots also caught two font bugs before
  shipping (OpenCV draws no "·"; the UI font has no "●").
- **Next:** run v2 on the laptop, pick the webcam and an MJPEG mode, send the zip.

## 2026-12-18 · Live demo v3: choose, check, then record

- **Plan:** the user asked that nothing starts at launch: pick the camera first, then start recording on
  purpose. Confidence should be typed, not dragged.
- **Actual:** three steps shown on the empty picture area. No camera opens at launch; choosing one opens a
  preview only (no model, no report). Start recording (R) creates a report and runs the model; camera and mode
  are locked while recording; Stop recording zips the report. Confidence is a number box (0.05 to 0.90, applies
  on Enter). Each log row now also records the conf and model size in use. `--camera` option removed.
- **Result:** 45 unit tests pass. Offscreen run with fake cameras and the real model: 8 state checks pass
  (model idle at launch and in preview, Start disabled until frames arrive, camera locked while recording,
  model idle after Stop, zip written); typing "0.4" + Enter set conf 0.40 and the log rows show it.
  Screenshots of launch, preview, recording, save flash, stopped, black picture and no camera checked by eye.
- **Drift:** screenshots caught three layout bugs before shipping (ragged step lines, clipped shortcut hint,
  "103.8" running into "29.6"). Still not run on a real webcam.
- **Next:** run v3 on the laptop and send the zip.

## 2026-12-18 · First real webcam test (3 reports from the laptop)

- **Plan:** run the live demo on the webcam laptop, send the zipped reports, see where run 5 finds and misses ash.
- **Actual:** 3 sessions on the Logi C615 at 1920×1080 · 30 fps · MJPEG, Intel CPU, model size 1280:
  2.4 min (v2), 2.5 min (v2, conf down to 0.15 / 0.05 at times), 0.8 min (v3, conf 0.25).
- **Result:**
  - Camera fixed: the right webcam by name, 16 to 25 video fps (v1 showed black at 5 fps).
  - Model speed on the laptop CPU: 0.35 to 0.73 s per prediction, 1.3 to 2.1 model fps.
  - Spread ash is found well: dense patches get one outline at 0.6 to 0.9 confidence, every snapshot.
  - Misses: a few scattered specks with no dense patch (0 patches while specks are visible).
  - False alarms at low conf (0.15 and below): small hits on a cigarette butt, the desk edge, and the ashtray
    while it was being moved. At 0.25 the ashtray in place was not marked.
  - Overlapping outlines on one patch (two masks cut by a straight line): cosmetic, the robot uses the union.
- **Drift:** the v3 summary said conf 0.2 while every log row used 0.25 (typed just before Stop, applied when
  the box lost focus). Fixed: the summary now shows the conf and model size the rows actually used.
- **Next:** copy the laptop's `misses-<date>` frames back and label them; shoot a session of scattered specks
  and one with the ashtray moved around (hard cases); try model size 960 on the laptop for speed.

## 2026-12-18 · Localization print sheets + backend blueprint

- **Plan:** print-ready chessboard and ArUco sheets for Phase 5; a backend design checked for architecture
  problems before any server code.
- **Actual:** `localization/print_targets.py` writes `chessboard_A4` and `aruco_id7_A4` (PDF + PNG), each with
  a 100 mm check line. `docs/backend-blueprint.md`: one-process FastAPI server, vision in a worker thread,
  pure mission state machine, one MQTT contract, SQLite schema, API, failure modes, tests, build order.
- **Result:** OpenCV on the 300 dpi previews finds 9 × 6 corners, 25.00 mm squares, marker ID 7, 79.93 mm side.
  The blueprint settles 3 conflicts in the older docs: two topic drafts (`ash/` vs `ashbot/`) → one
  `ashbot/{id}/` contract; dashboard as MQTT client → dashboard talks to the server only; separate vision topic
  → dropped (vision stays inside the server).
- **Drift:** found 3 open questions the plan did not answer: a deep-sleeping robot cannot hear MQTT, the model
  has no hand class for the "no hand in view" rule, and the robot camera is a new domain for the model.
  Decided the first one the same day: automatic light sleep with Wi-Fi power save (robot stays on MQTT);
  timed deep sleep is the fallback if the INA219 shows the battery drains too fast.
- **Next:** print the sheets, take ~20 chessboard photos, build the calibration tool; then build order step 1
  (contracts + MQTT + telemetry store + fake robot).

## 2026-12-18 · Server build step 1: MQTT link, telemetry store, API, fake robot

- **Plan:** blueprint build step 1. Done when fake telemetry lands in SQLite and shows on the API.
- **Actual:** `contracts/asyncapi.yaml` (all 10 channels) + `server/ashserver/` (contracts, config, mqtt_link,
  store, api, main) + `server/tools/fake_robot.py`; 536 lines of Python in total, the largest file 112 lines.
- **Result:** 11 unit tests pass (no broker needed). End to end with a local test broker:
  - fake telemetry every 1 s → 77 rows on `/api/telemetry`, robot online / IDLE on `/api/status`;
  - server stopped → fake robot printed `FAILSAFE: no server heartbeat for 3.2 s`, then `heartbeat back` on restart;
  - fake robot killed → `/api/status` showed it `online: false` from its last will.
- **Drift:**
  - Mosquitto would not install from here (winget source error, no Chocolatey package), so the end-to-end run
    used amqtt, a small Python broker, in a throwaway venv. Mosquitto still needs the installer (admin click).
  - The end-to-end run found a real bug the unit tests missed: the server's own `ashbot/server/online`
    matched the `ashbot/+/online` subscription, so "server" was stored as a robot. Now a test covers it.
  - The first "power loss" test was wrong: Ctrl-C sent a clean MQTT disconnect, and that cancels the last
    will. The fake robot now exits hard on Ctrl-C.
- **Next:** install Mosquitto. Then Phase 5: calibration photos → the calibration tool → `localize.py`
  (build step 2).

## 2026-12-18 · Localization code: lens calibration tool + marker pose (tested on synthetic frames)

- **Plan:** blueprint build step 2, the parts that need no hardware: the calibration tool and the
  localization maths, tested before any real photo exists.
- **Actual:** `server/tools/calibrate.py` (chessboard photos → lens JSON + coverage map, rejects photos without
  the whole board or at another resolution), `server/ashserver/vision/localize.py` (ArUco ID 7 pose with
  solvePnP IPPE_SQUARE, pixel → desk point from the robot, `steer` → turn / distance), `server/tests/synthetic.py`
  (draws the board / marker as a known camera at a known pose).
- **Result:** 20 server tests pass. On synthetic frames (1280×720, f = 1000 px):
  - calibration from 13 board poses: fx 995 (true 1000, 0.5 % off), centre exact, error 0.19 px;
  - marker at 0.9 m, tilted 45°: position within 3.4 mm;
  - ash 30 cm ahead / 12 cm left: found at 30.16 / 11.89 cm (2 mm error; the Phase 5 target is < 3 cm).
- **Drift:** the tool lives in `server/tools/` (not `localization/`), so the runtime code and its tests share one
  package and one test helper. The turn sign is now in the contract: turn_deg > 0 = left.
  Synthetic frames have no blur, noise or lens distortion, so real numbers will be worse.
- **Next:** print the board, take ~20 photos at 1080p, run the tool; then a live check with the marker on a
  box (< 3 cm) and the vision service (build step 3).

## 2026-12-18 · Backend reference doc (APIs and data)

- **Plan:** one page listing every API, MQTT topic, table and setting the server has, for the dashboard work.
- **Actual:** `docs/backend-api.md`, written from the code (routes.py, contracts.py, schema.sql, config.py),
  with the planned endpoints and tables kept in a separate "not built yet" section. Linked from
  `server/README.md` and `CLAUDE.md`.
- **Result:** 2 REST endpoints, 10 MQTT topics, 2 tables, 7 settings documented.
- **Drift:** none.
- **Next:** keep this page in step with each build step (3: vision, 4: mission, 6: dashboard API).

## 2026-12-19 · Capture page: Chessboard and ArUco modes

- **Plan:** collect the Phase 5 photos (lens calibration board, marker on known spots) in the same capture page
  as the ash photos, with the same flow: camera, session, auto save when the picture is still.
- **Actual:** `ml/tools/capture-web/js/modes.js` holds one config per mode (folder, file prefix, camera size,
  "new scene" default, hint). Chessboard and ArUco open the webcam at exactly 1920 × 1080 and save into
  `Dataset Cigarattes Ash/Layouting Chessboard/<session>` and `.../ArUco Webcam/<session>`; ArUco adds the measured
  spot to the file name. Keys 1 / 2 / 3 switch mode. `storage.target()` moved into `modes.photoTarget()`.
- **Result:** 14 capture-web tests pass (6 new for modes, plus the moved folder rules). In the browser, switching
  modes shows the right controls and thresholds with no console errors.
- **Drift:**
  - The first chessboard set was shot on a phone (Xiaomi 14T Pro, 40/45 boards found, 0.44 px). It calibrates the
    phone, not the webcam, which is why the calibration modes now force the webcam at 1080p.
  - The camera and folder saving were not tested here: the browser pane blocks the camera.
  - `npm test` now runs every `tests/*.test.mjs`; `node --test tests/` does not work on Windows with Node 22.
- **Next:** shoot ~20 chessboard photos with the webcam in Chessboard mode, run `calibrate.py`; then ArUco photos on
  measured spots and a tool that compares them with `localize.py`.

## 2026-12-19 · One webcam app: collecting moves into the live demo

- **Plan:** the live demo window handles every data-collection job (Ash photos, Chessboard, ArUco) next to Test
  model, and the browser capture page is deleted.
- **Actual:** a Purpose switch (F1-F4) at the top of the side panel; the Camera section is shared; the panel swaps
  between the Test page and a new Collect page. New modules in `ml/tools/live_demo`: `collect.py` (purposes, folders,
  names, sessions; port of modes.js + storage.js), `settle.py` (port of settle.js), `collect_panel.py` (layout),
  `collector.py` (settle check, JPEG writes on one worker thread). Chessboard and ArUco lock the camera mode to
  1920 × 1080 (`camera.mode_index`). `--run` / `--weights` are optional: without them the window opens without
  torch, for collecting only. `ml/tools/capture-web/` deleted; READMEs, DESIGN.md and the server calibration steps
  point to the live demo.
- **Result:** 59 unit tests pass (13 new for collect + settle, 1 for the mode lock). An offscreen run of the real
  window with fake frames: each purpose shows the right controls and threshold, ArUco `Save now` wrote
  `ARUCO_<stamp>_x30-y20.jpg`, Chessboard auto save fired once after the board settled, Ash clean wrote `LIVE_*.jpg`
  into the clean folder; a bad spot is refused.
- **Drift:**
  - Not yet run on the real webcam here: the 1080p lock and the real save speed need a check on the PC.
  - A bad spot blocked saves in every purpose at first (the hidden box was still checked); fixed to ArUco only.
- **Next:** on the PC, `python -m live_demo ash-webcam`, F3 Chessboard, ~20 photos, then `calibrate.py`.

## 2026-12-19 · Live demo: code quality pass (pstack thermo-nuclear review)

- **Plan:** a strict review of bfccc63 for structure, lightness and the repo rules, then fix what holds up.
- **Actual:**
  - The page shortcuts (R/S, Space/A/C) are switched on with their page, so 3 actions lost their "which page?" check.
  - Shared layout helpers moved to `widgets.py`, which ends the panels ↔ collect_panel import cycle and the
    `padded` parameter that worked around it.
  - The mode choice became the pure `camera.pick_mode` (tested), replacing two window methods.
  - `Collector.block()` replaces the window writing the collector's fields.
  - `save()` refusals are a plain `_refusal()`.
  - `build_collect_page` (42 lines) was split.
  - The settle tests moved to `tests/test_settle.py`.
- **Result:**
  - 60 unit tests pass.
  - Every live_demo file is ≤ 300 lines (window.py 300) and every function ≤ 40 lines; no unused imports.
  - Offscreen window runs: all three purposes save the right files; on a 720p-only camera Chessboard refuses with the reason; collect-page keys are off on the Test page.
- **Drift:** none in behaviour. The review report is in the session scratchpad, not the repo.
- **Next:** check on the real webcam (Chessboard locks to 1920 × 1080).

## 2026-12-19 · Lens calibration of the C615 at 1080p

- **Plan:** about 20 chessboard photos from the webcam at 1920 × 1080, then `calibrate.py`; good means an error under 1 px
  and every picture zone covered.
- **Actual:** 115 `CHESS_*` photos, all 1920 × 1080, taken with the live demo (Chessboard purpose) into
  `Dataset Cigarattes Ash/Chessboard-Data-Collecting/Chessboard-Data-Collecting`.
  `python tools/calibrate.py "<that folder>" --name c615-1080p` → `server/calibration/c615-1080p.json` (committed)
  and `c615-1080p_coverage.png`.
- **Result:**
  - board found in 93 of 115 photos;
  - error 0.46 px;
  - fx 1502, fy 1501, centre (945, 524) vs the image centre (960, 540): about 72° diagonal field of view;
  - all 9 zones have corners; the worst photo is 1.89 px.
- **Drift:**
  - 5 times more photos than needed, which is fine.
  - 22 photos had no full board (board partly out of the picture or blurred) and were skipped by the tool.
  - The folder is not the default `Layouting Chessboard/<session>`; the tool takes any folder.
- **Next:** mount the webcam in its final place, then ArUco photos on measured spots, and a tool that compares them with
  `localize.py` (target < 3 cm).

## 2026-12-19 · Marker check on the real webcam: within the 3 cm goal

- **Plan:** ArUco photos on measured spots, and a tool that compares `localize.py` with the tape measure (goal < 3 cm).
- **Actual:**
  - 151 ArUco photos from the live demo, but with no spot in the names (the Spot box was empty), so no tape values.
  - `server/tools/check_markers.py` checks without them. The marker always lies on the same desk, so all poses
    should fit one plane; the spread off it and each marker's tilt against it are the pose error.
  - Outliers are found against a median plane and left out by name. Three photos were taken while the webcam
    pointed at the room.
  - Reviewed with pstack thermo-nuclear: two fit functions merged into one `desk_fit`; the "too few photos" guard
    moved after the outlier drop; no `sys.path` hack (run with `-m`); a clean message on a wrong photo size.
- **Result:**
  - the marker was found in 138 of 151 photos (missed ones: board out of view);
  - 135 used, 51-100 cm from the camera;
  - 2.6 mm rms off the desk plane (max 11.3 mm);
  - tilt error median 0.56°, 95% under 1.74°;
  - so 95% of desk points 50 cm from the robot are within **15 mm**: goal 30 mm met;
  - 5 new unit tests (synthetic poses and rendered frames); all server tests pass.
- **Drift:** a relative check, not an absolute one. It catches depth and tilt error, which is the main risk, but not a
  uniform scale error (that would need the measured spots or a second marker).
- **Next:** build step 3, the vision service (YOLO ash + marker on the same frame → desk points).

## 2026-12-19 · Build step 3: vision service

- **Plan:**
  - `camera.py` + `detect.py` + `service.py`: `measure()` returns ash targets in cm from a live frame;
  - the shared pixel maths moved (not copied) into a package;
  - vision is optional in the server, and `/api/status` says why it is off.
- **Actual:**
  - `shared/ashvision` (`scene.py`: small_gray, change_fraction; `patches.py`: YOLO outlines, is_almost_black), moved out
    of `ml/tools/live_demo`, installed with `pip install -e shared`.
  - `server/ashserver/vision/`:
    - `Camera`: reader thread plus start checks: size, new-frame fps, black, frozen;
    - `Detector`: run 5, torch loaded lazily;
    - `VisionService`: two frames 0.5 s apart → still?, then ash and marker → targets via `desk_point` / `steer`;
    - `Vision`: what the server holds, or why not;
    - the CLI: `--probe`, `--photo`.
  - Settings via a typed `ASH_<FIELD>` loop. The lifespan starts vision off the event loop.
  - Reviewed with pstack thermo-nuclear: the service is built once (`VisionService.from_settings`), the targets are a
    plain loop, and the `measure()` refusals are tested.
- **Result:**
  - 41 server tests, 7 shared, 60 ml/tools: all pass;
  - synthetic: the ash target comes back within 1 cm of the known desk point;
  - real photos through the real model: an ArUco photo gives "marker: True, ash 0"; a live ash photo gives "2 patches,
    marker not seen" (no targets without the robot, as designed).
- **Drift:**
  - The probe found that camera index 0 is the **OBS Virtual Camera**. Its placeholder passed the first fps check
    (60 reads/s of one picture). Fixed: fps now counts only frames that change, and a still picture is refused
    by name.
  - The C615 was not visible during the session (unplugged or busy), so the live "done" check waits for the user.
  - A CLI module `python -m ashserver.vision` instead of a `service.py` main (keeps service.py on one job).
- **Next:** the user plugs in the C615, then runs `--probe` and one live measure with the paper marker and ash, and measures
  one target with a ruler. Then step 4: the mission core.

## 2026-12-19 · Mission core + simulation backend (web app Phase A)

- **Plan:** the web app's Simulation page needs real server logic to show. So: the mission core (blueprint step 4),
  a live event stream for the browser, and a simulation mode where a virtual robot cleans the real ash the webcam sees.
- **Actual:**
  - `mission/machine.py`: a pure `step(mission, event) → (mission, effects)`; `rules.py`: 15 cm steps, stop 5 cm
    short, sweep within 8 cm and 15°, 10 s ack timeout, 30 s pause limit, abort after 2 failed steps or 40 steps.
  - `mission/runner.py`: one queue, the only command sender; jobs, job events and alerts in SQLite.
  - `events.py` + `/ws`: every part reports `flow` (part → part with the payload), `state`, `observation`, `job`,
    `alert`, and in simulation `world` / `pose`.
  - REST: `POST /api/jobs` (Clean now), `POST /api/stop`, `GET /api/jobs`, `/api/alerts`, `/api/map`, `POST /api/sim/reset`.
  - `sim/`: `SimRobot` (its own MQTT client on the real contract, robot speeds, heartbeat failsafe), `SimVision`
    (the paper marker = start pose; swept ash cleaned virtually), `World`. `ASH_SIM=1` wires them in; the mission
    has no sim code.
  - Reviewed with pstack thermo-nuclear: one `World.ahead` for the pose maths, unknown flow nodes raise,
    `Store.job_events` public, an unused argument removed.
- **Result:** 62 server tests pass (19 mission, 4 sim incl. a full simulated job that ends "desk clean", 5 API/ws).
- **Drift:**
  - The goto contract now allows `dist_cm = 0`: within reach but off to the side, the robot must turn in place
    before sweeping. Found while writing the steering test.
  - "Same target fails twice → skip" became "abort after 2 failed steps in a row": skipping needs desk-frame
    target identity, which only the simulation has so far.
  - `desk_cells` and `/api/frame.jpg` moved to the Simulation page phase, where their panels are built.
- **Next:** live run (needs Mosquitto + the C615): `ASH_SIM=1`, pour ash, Clean now. Then Phase B: the web app
  shell + Dashboard (`web/`, Vite + React + TypeScript).

## 2026-12-19 · Backend bug review before the web app

- **Plan:** a correctness review of every new endpoint and the runner (the earlier review was structure only).
- **Actual:** three bugs, each with a failing test first, then the fix (commit below):
  - `/ws` needs the `websockets` package under uvicorn (the TestClient tests cannot see it): added to requirements;
  - a broker that drops mid-publish raised `MqttError` into the runner and killed it, so no Stop could go out:
    `Link.send` now raises `ConnectionError`, which the runner already handles;
  - any failed effect (e.g. "database is locked") killed the runner the same way: each effect now logs and carries on;
  - `POST /api/jobs` now refuses with "broker not connected" instead of starting a job that aborts 10 s later.
  - Added `tools/watch.py` (`--clean`): the story log in the terminal for the live test.
- **Result:** 67 server tests pass.
- **Drift:** none in scope; checked and fine: JSON types on /ws (the detector returns plain floats), token checks
  on REST and /ws, stale measurements after a stop (the machine ignores them).
- **Next:** the live sim test on the laptop (server/README.md, "Mission and simulation").

## 2026-12-19 · Docs brought up to date + second backend review

- **Plan:** while the owner sets up the laptop live test: update every doc that drifted from the code, check the
  architecture against the blueprint, and run a bug review (pstack thermo-nuclear-review) of the backend changes.
- **Actual:**
  - New `docs/web-app-plan.md` (the approved web app decisions, now in the repo). Updated README (repo map, roadmap),
    architecture.md (status, `web/` replaces Flutter, real server packages), backend-blueprint.md (status, modules,
    simulation, built API, failure modes, known limits), ash-sweeper-plan.md (phase 10), CLAUDE.md (project map),
    server/README.md.
  - Architecture check found one gap: a job left open by a crash stayed "running". The store now aborts open jobs
    at start (blueprint section 9).
  - The review found no critical bugs; fixed: a stop lost to a broker blip is resent each second; a measurement over
    10 s counts as unusable; late measurements are cancelled when a job ends; `/ws` notices a closed tab without
    waiting for an event; the sim robot stops moving when its broker drops. Accepted limits are listed in the blueprint.
- **Result:** 70 server tests pass (failing first: open-job abort, stop resend, measurement timeout).
- **Drift:** the `/ws` close fix has no unit test: FastAPI's TestClient cancels the handler itself, so a test passed
  on the old code too and was removed. It is checked in the live run (Ctrl-C with `tools.watch` attached).
- **Next:** the owner's live sim test on the laptop, then Phase B (web app shell + Dashboard).

## 2026-12-19 · Webcam picked by name; the model travels with git

- **Plan:** the laptop probe showed one camera at index 0 giving 1080p at 5 fps (the C615's raw mode, or the built-in
  webcam), and nothing at 1-4. The owner wants the Logitech used, and to pick the camera in the terminal.
- **Actual:**
  - The server picks the webcam by name (`ASH_CAMERA_NAME`, default `C615`, the calibrated one) via pygrabber,
    which lists DirectShow devices in OpenCV's index order. A missing camera error lists what Windows has.
  - `--probe` lists the cameras, asks for a number, tests that one and shows its video mode (MJPG / YUY2).
  - MJPEG is requested before and after the size, plus 30 fps (OpenCV versions differ on which DirectShow keeps).
  - The model in use moved to `ml/ash-webcam/model/` and is tracked in git (6 MB; runs stay ignored).
- **Result:** 72 server tests pass (camera by name, re-asking on a wrong answer).
- **Drift:** not verified on the real camera yet: whether the C615 now gives MJPEG at 30 fps is the laptop's next probe.
- **Next:** the owner runs `git pull`, `pip install -r server/requirements-vision.txt` (pygrabber) and `--probe`.
- **Update (same day):** the laptop probe found the C615 by name but in YUY2 at 5 fps: DirectShow ignored the
  "MJPEG twice + 30 fps" request. `open_capture` now tries three orders (MJPEG then size; size then MJPEG; size,
  30 fps, then MJPEG) on fresh opens and keeps the first the camera reports as MJPG; `--probe` prints each attempt.
  73 tests pass. Still to verify on the laptop.

## 2026-12-19 · Preflight checklist for the live test

- **Plan:** the owner had to guess the next step after each command. One command should check everything the
  simulation needs and say what to fix, then how to start.
- **Actual:** `python -m ashserver.preflight` (server/): packages, model file, lens calibration, Mosquitto, webcam
  (by name, MJPEG, fps, with each MJPEG request tried). Each line OK or FIX with the exact command; all OK prints
  the start steps. `try_camera` moved into `vision/camera.py`, shared by `--probe` and preflight. README's simulation
  section now starts with it.
- **Result:** 77 server tests pass. On this PC it correctly flags the missing websockets / pygrabber and Mosquitto.
- **Next:** the owner runs it on the laptop.

## 2026-12-19 · First live simulated job: passed

- **Plan:** prove the foundation on real hardware minus the robot: C615 + run 5 + ArUco + Mosquitto + mission +
  virtual robot, on the laptop, through `python -m ashserver.preflight` then `tools.watch --clean`.
- **Actual:** preflight all OK (C615 by name at index 1, MJPG, 23-24 fps). Job 1, 19:52:41 to 19:52:55:
  - measure: 1 ash patch, target 23.6 cm at -133° from the marker;
  - goto turn -132.9°, 15.0 cm (step cap); robot pose after it (-10.21, -10.99) cm = 15 cm along -132.9°;
  - measure: 8.7 cm at -0° (expected 8.6: 1 mm of real measurement noise); goto 3.7 cm (stop 5 cm short);
  - measure: 5.1 cm at -1° → sweep → measure: 0 targets → "desk clean".
  - Timings match the sim robot's speeds: the 133° turn took 2.2 s at 60°/s, 15 cm took 3 s at 5 cm/s.
- **Result:** 14 s, 3 commands, every one over real MQTT with its ack; repeated measurements agree within 1-2 mm.
- **Drift:**
  - Four start-up snags on the laptop, each fixed in code: DirectShow ignored MJPEG in one request order (now
    three orders are tried); the camera index changes between PCs (now picked by name); cmd's `set X=1 && ...`
    kept a trailing space that switched the simulation off (values are now trimmed); and a missing server gave
    a traceback (now one line with the start commands). The preflight checklist came out of this.
  - Not checked yet: the absolute accuracy (is the ash really 23.6 cm from the marker?), and Ctrl-C with
    `tools.watch` attached (the /ws shutdown fix).
- **Next:** measure one target with a ruler; then Phase B (web app shell + Dashboard).

## 2026-12-19 · Web app Phase B: shell + Dashboard

- **Plan:** `web/` with Vite + React + TypeScript, served by FastAPI at `/`; a Dashboard with health, mission
  (Clean now / Stop), desk, sensors, story log, jobs and alerts, fed by REST + `/ws`.
- **Actual:** files written by hand (no template leftovers): typed API mirror, REST client with the server's refusal
  reasons, `useLive` (one `/ws` with reconnect, REST reload, 5 s status poll), a PURE reducer + story wording +
  time formats with Vitest, six components, dark/light tokens. FastAPI mounts `web/dist` last (`ASH_WEB_DIST`).
  Quality pass: the desk card's simulation special case removed (targets already say it); the alert key explained.
- **Result:** `npm run build` 50 kB gzipped; 5 Vitest tests; 79 server tests. Browser check on a scratch database:
  health shows the server's own reasons, sensor sparklines, jobs with result and duration; Clean now shows
  "vision not ready: ..."; 375 px wide stacks to one column with no sideways scroll.
- **Drift:**
  - The browser check found the page stayed empty when `/ws` could not open (REST loaded only on connect). Fixed:
    REST loads at start too. (`/ws` itself could not open on this PC: `websockets` is not installed here.)
  - The refusal now reads "vision not ready: ..." (it read "vision is off: off ...").
  - No token prompt: `?token=` once in the URL is remembered (no login, as decided).
- **Next:** check the live Dashboard during a simulated job on the laptop; then Phase C (the 3D Simulation page).
- **Update (same day), live on the laptop:** the Dashboard ran during a simulated job (Job 2: 14 s, desk clean):
  all four health dots green, the story log filled step by step, sensor sparklines moving, "1 of 1 swept".
  The owner's wide screen showed a layout gap (4 grid columns, stretched cards, Alerts alone on a row): now at most
  3 columns, cards keep their height, Jobs and Alerts stack beside the story log, health stays on one row at 820 px.


## 2026-12-19 · Web app Phase C: the 3D Simulation page

- **Plan:** one 3D world (desk, robot, ash, webcam, PC with the server's blocks, broker, browser screen), packets
  with real labels, click to zoom in (Webcam, Server, Mission, Store, Broker, Robot x-ray), side panels, lazy-loaded;
  plus `GET /api/frame.jpg` for the camera panel.
- **Actual:** (1f916ff) React Three Fiber + drei, shapes built in code. `state/scene.ts` (pure, tested) turns events into
  packets, glows, MQTT messages and transitions. `?demo` replays the first live job by the mission's own rules, so
  the page runs with no server. Zoom = the same world with the camera gliding to a part, plus a card with a
  breadcrumb, numbered sentences and live numbers. `/api/frame.jpg` encodes off the event loop and draws on a copy.
- **Result:** 13 Vitest tests, 81 server tests. Build: Dashboard 53 kB gzipped; the Simulation chunk 237 kB, loaded
  only on that tab. Browser check in demo mode: every zoom opens and Esc closes it, packets fly via the broker,
  the robot drives the real job's path, no console errors, 375 px wide with no sideways scroll.
- **Drift:**
  - The browser check found three click bugs: labels caught clicks, the glass PC case caught clicks meant for the
    blocks inside, and the webcam head was too small to hit. Labels and the case are now click-through; the webcam
    has an invisible hit ball.
  - A narrow view cut the server off: the default camera now stands further back when the view is narrow, and the
    card goes under the 3D view below 1100 px.
  - The camera panel fetches the picture instead of `<img src>`: an image tag cannot send the token header.
- **Next:** on the laptop, `git pull`, then `npm ci` and `npm run build` in `web\`, run a simulated job and watch it
  on the Simulation tab (the live camera picture is the one part demo mode cannot show).

## 2026-12-19 · Web app redesign: the robot on the live webcam (AR)

- **Plan (owner feedback after the live test):** the webcam picture must be the biggest thing; the virtual robot
  must clean the ash *inside* the webcam picture; the many-small-cards layout felt uncomfortable. Redesign with
  the `/awwwards` method.
- **Actual:** (a98ff68) `web/DESIGN.md` (concept: the desk is a measured drawing, everything in cm from the paper marker;
  ember accent; Supreme + Martian Mono, self-hosted). Server: `GET /api/camera` (lens + marker pose, found on the
  vision worker thread) and `frame.jpg?width=`. Web: a three.js camera built from the webcam's own lens and pose
  (`ar/projection.ts`, tested against the OpenCV pinhole formula), pictures drawn onto a canvas at up to 15 a
  second with the 3D layer on top (grid, ash rings, robot, dimension line, a ring per measurement). Three pages:
  Live (home: video + rail, one screen tall, buttons pinned at the bottom on a phone), How it works (the 3D world
  with its explanation column), Records.
- **Result:** 16 Vitest tests, 83 server tests. Demo-mode browser check at 1024 and 375 px: no page scroll on
  desktop, no sideways scroll on a phone, AR robot drives to the ash with the dimension line.
- **Drift:** demo mode has no webcam, so it draws the desk under a made-up camera; the AR alignment on the real
  picture is not checked yet (needs the laptop). Lens distortion is ignored (a few pixels at the corners).
- **Next:** on the laptop, check that the virtual robot sits on the paper marker in the real picture and that the
  ash rings land on the real ash.

## 2026-12-19 · The robot model in Blender, from the shopping list

- **Plan (owner ask):** a more detailed AR robot, made of the parts on the shopping list; Blender installed.
- **Actual:** (880e0ec) `models/robot/` builds the model by script in Blender 5.3.1 (no hand modelling): the 2WD acrylic
  kit at 21 × 15 cm with brass posts, TT motors and treaded wheels, caster, Battery Shield with two 18650 cells,
  the ESP32-S3 board with the OV5640 on its ribbon, DRV8833, INA219, D4184, MPU6050, AHT20/BMP280, MQ-135,
  breadboard, MG90S with the broom arm, dustpan, three TCRT5000, status LED, jumper wires. Exported as
  `robot.glb`; the web app loads it in the AR view and on How it works. Wheels roll by the distance each really
  travels; the broom swings while sweeping. The x-ray shows numbered callouts with a matching parts list.
- **Result:** `robot.glb` 482 kB; 19 Vitest tests (3 new: the model has every animated node and every listed
  part, and stays under 1.5 MB); demo-mode browser check, no console errors.
- **Drift:** 20 full-name labels piled up in the x-ray, so they became numbers with the list beside them. Full
  metal rendered black in three.js (no reflections), so metals use metalness 0.5. The robot, now true to size,
  was too small to click: it got an invisible hit area like the webcam.
- **Next:** on the laptop, check the real-size robot on the real desk in the AR view; measure the parts when they
  arrive and correct the sizes.

## 2026-12-19 · A more realistic robot that stays light on a low-end laptop

- **Plan (owner ask):** the robot as realistic as possible, still smooth on an i3 10th gen with 4 GB RAM and
  Intel UHD graphics. On that GPU the cost is draw calls and pixels, not triangles: add detail, then merge.
- **Actual:** (3104660) `models/robot/details.py`: SMD resistors and capacitors on the boards, jumper wires that leave
  black Dupont housings standing on the real header pins, the servo's brown/red/orange cable, red/black motor
  leads from solder tabs. `merge.py`: one mesh per material (the wheels and broom arm merged only within
  themselves, so they still move); each part keeps its node with its box in `extras.bbox` for the callouts.
  Metals back to real metal. Web: `scene/Studio.tsx`, a 64 px studio environment rendered once (reflections,
  no shadow maps), one key light, pixel ratio capped at 1.5 and dropped to 1 when the frame rate falls; a soft
  shadow patch under the robot (one textured plane); the swept spots drawn with instancing (one draw call).
- **Result:** robot 206 → 30 draw calls, 12.5k → 21k triangles, 482 → 686 kB. Whole Live AR frame (demo):
  40 draw calls, 22k triangles. A budget test now fails above 40 draw calls, 80k triangles or 1.5 MB.
  19 Vitest tests pass.
- **Drift:** the LED is found by its material (`led_green`), not a node, because merging removes per-part
  meshes. The swept spots were one draw call each and grew all job long; found while measuring, fixed the same
  way. The frame rate could not be measured here (the browser pane was hidden, which throttles it).
- **Next:** on the laptop, look at the fps caption on Live and the feel of How it works; then the How it works
  world in the same style.

## 2026-12-19 · How it works: real-looking props, still light

- **Plan (owner ask):** the How it works world as realistic as the robot, still smooth on the i3 / 4 GB laptop.
- **Actual:** (71f0c39) `models/world/` builds the props by script in Blender, reusing the robot's shapes, merge and
  export: an oak desk on steel legs, the C615 on a clamp arm, the PC tower with a glass side (fans, board, cooler,
  RAM, PSU; the server's blocks still drawn inside by the app), the monitor, and a Wi-Fi router for the broker
  spot (the broker card now says Mosquitto runs on the PC and the robot reaches it over Wi-Fi). The lens ring,
  the router LEDs and the screen glow ember when their part works. `merge.py` takes the groups to keep apart and
  the unit as arguments.
- **Result:** `world.glb` 199 kB, 21 draw calls, 4.4k triangles. Whole How it works frame (demo): 74 draw calls,
  27k triangles. 21 Vitest tests (2 new: world props and budget).
- **Drift:** a prop taken out of the file lost its parent's cm → scene scale and showed 10x too big; each prop now
  gets that scale back around it. Measuring found the studio light map, meant to render once, redrawn on every
  live event (~10 a second): drei redraws it when its children change, and new JSX counts as a change. `Studio`
  is now memoised; this also helps the Live view.
- **Next:** the fps on the laptop for both pages.

## 2026-12-19 · Reset demo button

- **Plan (owner ask):** run the simulated cleaning again on the same real ash, for a demo.
- **Actual:** (ab6d4fd) the server already had `POST /api/sim/reset` (robot back on the marker, swept spots
  forgotten), but the web app never called it. Live's mission card now has **Reset demo** in simulation,
  enabled between jobs; a refusal shows the server's reason. One server test for `World.reset`.
- **Result:** 84 server tests, 21 Vitest tests pass.
- **Drift:** none: the gap was a missing button, not missing logic.
- **Next:** try it on the laptop: Clean now, wait for Done, Reset demo, Clean now again.

## 2026-12-19 · Job results: what each job cleaned, with a "before" picture

- **Plan (owner pick, from the product critique):** show the outcome the user cares about ("is my desk clean?")
  instead of the mission's states.
- **Actual:** (08fcdf7) server: `cleaning_jobs` gets `ash_found` (first good measurement), `ash_left` (last good one),
  `sweeps` and `photo` (the webcam at the first good measurement, ash outlined, 640 px); an older database gets the
  columns on start. The runner counts them; `GET /api/jobs/{id}/photo.jpg` serves the picture; the end-of-job
  `/ws` event carries the counts. Web: `state/outcome.ts` turns a job into plain words ("Cleaned all 3 ash spots",
  "Stopped by you · 1 of 3 cleaned", "Did not finish: robot offline"); between jobs the Live mission card shows
  it instead of "Waiting"; Records lists each job with its picture.
- **Result:** 87 server tests (4 new: counts and photo in a full simulated job, store, migration, photo route),
  25 Vitest tests (4 new). Demo-mode check: "Cleaned the ash spot · in 14 s · 1 sweep" on Live and Records.
- **Drift:** "Cleaned all 1 ash spot" read badly: one spot has its own sentence. The picture is not checked in the
  browser here (demo mode has no webcam); the API test covers the route. In simulation the real ash stays, so
  there is no "after" picture yet: it comes with the real robot.
- **Next:** on the laptop: Clean now, then look at Records for the picture.

## 2026-12-19 · The robot swept under itself: the stop distance now fits its shape

- **Plan (owner report, laptop screenshots):** the virtual robot said "Sweeping" with the ash 4.8 cm from its
  centre, under the chassis, not at the brush and dustpan in front.
- **Actual:** (37518e1) root cause in `mission/rules.py`: `STOP_AT_CM = 5` / `REACH_CM = 8` are measured from the
  turning centre, but the 21 cm robot's dustpan lip is 12.5 cm ahead of it. Now `SWEEP_AT_CM = 14` (just past the
  lip) and `REACH_CM = 17`; `sim/world.py` sweeps that spot. The model's broom arm is 86 mm (it reaches the spot
  from the servo shaft) and its stroke swings through it. The demo, the How it works card and the blueprint follow.
- **Result:** 88 server tests (4 rewritten in plain distances: they failed first for the predicted reasons), 25
  Vitest tests. Demo check: the robot stops with the ash 14.0 cm ahead and the swept spot lies in front of the
  dustpan.
- **Drift:** the demo job is now one drive and one sweep (10.8 s), not the old recorded Job 1. The robot cannot
  reverse, so ash already under the chassis is swept "from there" (a known limit, noted in rules.py).
- **Next:** on the laptop, run a job and check that the swept ring sits in front of the dustpan on the real picture.

## 2026-12-20 · The robot at the real kit's size, with a front excavator arm

- **Plan (owner report + sketch):** the AR robot looked far bigger than the real round plate, and a broom
  swinging in from the side made no mechanical sense. Wanted: the true round kit, and an arm in front, like an
  excavator.
- **Actual:** (dcae912) `parts_frame.py` is now the round 2WD kit (CNC Store KIT-0007): 135 mm plates, lower one
  notched for the 65 mm wheels, 30 mm posts, two nylon casters; every size is a knob at the top. New
  `sweeper.py`: a dustpan with a servo tower, the MG90S with its shaft across the robot, an arm, and a hinged
  brush flap (one servo, no second joint: the flap is held upright while pulling and trails up on the way back,
  so the return never pushes ash out). `merge.py` keeps a nested moving group (`broom_flap` inside
  `broom_arm`) apart. Web: the arm swings about the shaft, the flap lifts on the return; shadow, click area and
  label fit the smaller robot. `SWEEP_AT_CM` 14 → 12, `REACH_CM` 17 → 15 (the lip is now 11.2 cm ahead).
- **Result:** robot.glb 31 draw calls, 22.6k triangles, 789 kB (budget 40 / 80k / 1.5 MB). 88 server tests, 25
  Vitest tests, tsc clean. Browser check: the arm rests forward-up, clear of the camera; the demo ash is swept.
- **Drift:** sizes are the seller's figures, not measured. The stroke was only seen at rest and mid-swing (the
  hidden browser pane throttles frames), not frame by frame.
- **Next:** measure the real kit (plate diameter, plate gap, wheel track, caster places) and set the knobs;
  then print or cut the arm and dustpan.

## 2026-12-20 · Web redesign: a drawing sheet, not a dark card dashboard

- **Plan (owner: "still AI slop, make it clean and elegant", /awwwards):** keep the concept (the desk is a
  measured drawing) but drop the two tells the skill names: near-black plus one hot accent, and a card per thing.
- **Actual:** (c87950c) light paper theme with graphite ink and hairlines, no cards or shadows (`styles.css` rewritten,
  `web/DESIGN.md` system section). Live: the picture with its health and sensors line as its caption; the rail
  holds one action that follows the state (Clean now while idle, Stop during a job, Reset demo as a text link),
  the robot as three measured numbers (`Readout.tsx`) and the steps. Records: one index of jobs with the before
  picture (a hatched blank when there is none) under a summary sentence (`jobsSummary`, tested), then alerts.
  `Health`, `Desk` and `RobotCard` removed (their content moved to Live).
- **Result:** 26 Vitest tests (1 new), tsc clean. Browser check at 800 px and 375 px: no sideways scroll, the
  top bar stays on one line, How it works reads on the paper background.
- **Drift:** demo mode has no job photos, so the photo rows were seen only as blanks. The real webcam picture on
  the light page is not checked yet.
- **Next:** the interview deck page (owner request).

## 2026-12-20 · Interview deck: how it was built and why

- **Plan (owner):** a fourth menu to present the project in an interview, in sequence, from the angle of how it was
  built and why each option was chosen, so a technical question has its answer on a slide. Light 3D only.
- **Actual:** `web/src/deck/slides.ts` holds 13 slides in build order (problem, architecture, hardware, ash model,
  localization, driving, sweeper, MQTT, server, simulation, web app, lessons); each decision is "pick, over what,
  why", each result a number from this log or `docs/architecture.md`. `pages/Deck.tsx` draws it (arrow keys,
  Page Up/Down, Home/End, a segmented slide bar; `#deck/N` opens a slide). `deck/DeckModel.tsx` shows the real
  robot model on 4 slides with one camera glide between shots, and stops rendering on the others.
  `Robot.tsx` got a `named` prop so the deck shows the model without its label.
- **Result:** 29 Vitest tests (3 new: unique ids, every choice has a reason, at most 5 slides with 3D), tsc clean.
  Browser check at 800 px and 375 px, no sideways scroll.
- **Drift:** in the hidden browser pane the 3D draws a frame only per screenshot, so the arm's rest pose looked
  wrong at first; a few frames later it was right. The slide wording is mine from the docs: the owner should
  read it once and change anything they would not say.
- **Next:** rehearse with it; replace "1 person" style facts with anything stronger once the robot runs.

## 2026-12-20 · Deck: real pictures and the training curve

- **Plan (owner):** the deck should show the real work, not only text: the dataset photos, the chessboard corner
  map from the lens calibration, and a visualizer for the model.
- **Actual:** `ml/tools/deck_figures.py` builds small committed copies from the git-ignored sources:
  `web/public/deck/dataset.jpg` (12 training photos with the hand outlines in the app's orange, 2 clean desks),
  `predictions.jpg` (run 5 on val photos), `chessboard.jpg` (54 corners × 93 photos) and
  `web/src/deck/training.json` (run 5's val mask mAP50 / P / R per epoch). New slide 5 "The data", the model slide
  shows the predictions plus `deck/TrainingChart.tsx` (plain SVG curve, best epoch marked), the localization
  slide shows the corner map. Live page: the marker hint now asks for the whole marker (19b99c6).
- **Result:** 14 slides; 30 Vitest tests (1 new: every picture file exists), tsc clean. Images 118-199 kB each.
  Browser check at 800 px and 375 px, no sideways scroll.
- **Drift:** in the processed set `LIVE_*` are the clean desks and `CAP_*` the webcam photos with ash, not
  live vs old webcam as I first assumed. On a short window (600 px) the model slide's last number needs a scroll
  in the figure; at 1080 px it fits.
- **Next:** the owner finishes the laptop test with the marker fully in the picture.

## 2026-12-20 · Deck: a figure on every slide, and what each field taught me

- **Plan (owner):** every slide without a visual gets one; add what I learned per field (AI, IoT, backend,
  frontend, cloud), with the tweaks that did not work the first time, to show the engineering calls behind a
  project built with an AI pair. Cloud: the server will move to AWS later.
- **Actual:** `deck/fields.ts` adds 5 field slides plus a new closing slide. Each field slide has the lessons on the
  left and 4 real "tried → saw → changed" attempts on the right, all taken from this log's Drift lines. The cloud
  slide is marked as a plan (not built) and lists what has to change: where vision runs, TLS on MQTT, start small.
  Build slides got figures: the real desk photo (problem), flow diagrams with a loop line (driving, MQTT, the
  mission's states on the server slide) and to-scale bars (206 → 31 draw calls). `deck/Evidence.tsx` draws the
  figure (moved out of `pages/Deck.tsx`), `deck/types.ts` holds the shared types. pstack thermo-nuclear review:
  fixed an import cycle, one duplicated rule (`hasEvidence`) and a non-null assertion.
- **Result:** 19 slides, every one with a figure (the test now requires it); 30 Vitest tests, tsc clean.
  Browser check at 800 px on slides 11, 13, 14, 18 and 19.
- **Drift:** the attempts are worded in the first person from the log. Some were found by me (the AI pair)
  while building, so the owner should keep only the ones they can tell as their own call.
- **Next:** the owner reads slides 14-19 once and trims the attempts to the ones they will tell.

## 2026-12-20 · Deck: architecture, system design, and why AI at all

- **Plan (owner):** explain the whole architecture and each field's architecture (AI, IoT, backend, frontend,
  cloud) and the system design; and say honestly why vision and AI instead of a sensor-only robot like a robot
  vacuum: not the best practice, chosen on purpose to learn every field, including AI on a robot.
- **Actual:** new slide 3 "Why AI, and not just sensors like a robot vacuum?" (a comparison table, "not the best
  practice, on purpose"); the architecture slide gets a layer table (runs on, built with, talks to); new slide 5
  "System design: what happens when a part fails" (one owner for commands, a failure → response table from
  `mission/rules.py` and the contract); each field slide gets its own component flow above the attempts (the IoT
  one says the firmware is planned). `Evidence.tsx` draws tables (`Sheet`, row headers for screen readers).
- **Result:** 21 slides; 30 Vitest tests, tsc clean. Browser check at 800 px on slides 3, 4 and 16.
- **Drift:** at 800 × 600 the field slides need a scroll in the figure (flow + 4 attempts); at 1080 px they should
  fit, but this is not checked on the owner's screen.
- **Next:** the owner reads slides 3-5 and 16-21 once.

## 2026-12-20 · The robot cleans the whole patch, not just its centre

- **Plan (owner, from the AR view):** the robot only went to the thick ring (a patch's centre) and swept there; it
  should clean the whole outline, from the near edge to the sides and the far edge.
- **Actual:** the cause was two things: a patch was one target at its centroid, and the simulation counted the whole
  patch as cleaned once that point was swept. New `vision/coverage.py`: `cover_points` lays a grid over the outline
  plus half a step beyond its rim, then adds a spot wherever a 1 cm sample of the patch is still out of reach, so any
  shape is covered (square, lumpy, thin L are tests). `plan_target` picks the nearest reachable spot. `Target` stays
  one per patch (so "ash found / left" still counts patches) but now carries `cover`, all the spots left.
  `SimVision` removes swept spots per spot, so a patch stays a target until every spot is swept; the real service
  plans again from the remaining outline after every sweep. The pstack review found the sweep landed up to 3 cm
  off its spot, which broke the grid's overlap: `REACH_CM` 15 → 12.5 and `FACE_DEG` 15 → 5, so a sweep lands within
  1.2 cm (`LANDING_ERROR_CM`), and the spacing is derived from that (5.4 cm). Brush radius moved to
  `mission/rules.py`; `MAX_STEPS` 40 → 200. The AR view draws a small ring per spot, grey once swept, no label.
- **Result:** 98 server tests (10 new or changed: guarantee for 3 shapes, nearest-first, under-chassis, a wide patch
  stays a target until all spots are swept, a full job on a wide patch, a drive-first steering case); 30 web tests,
  tsc clean. A scripted job on two patches like the screenshot (40 + 12 spots): 51 sweeps, 105 commands, desk
  clean; planning a patch takes ~5 ms.
- **Drift:** (1) the first version aimed the sweep from up to 15 cm away; the review caught that the planned spot
  and the real landing differed by 3 cm. (2) Ash nearer than 7 cm to the robot (under its chassis) cannot be swept,
  as the robot cannot reverse. It used to loop until the step cap and abort; now it is never chosen, and stays in
  the list for when the robot has moved. (3) A job on a big patch is ~50 sweeps: slow on the real robot. The knobs
  are `BRUSH_RADIUS_CM` (measure the real brush) and `FACE_DEG`. Not checked on the real webcam yet.
- **Next:** the owner runs it on the laptop with the marker fully in the picture and reports sweeps and time.

## 2026-12-20 · README in Indonesian: usage guide

- **Plan (owner):** scan the project and write a full usage README in Indonesian: summary and features,
  prerequisites with versions, install and environment setup, how to run and build.
- **Actual:** the root `README.md` is rewritten (the old English one was out of date: topics `ash/...`, "training,
  server, app not started"). Versions come from `requirements*.txt`, `package.json`, `pyproject.toml` and the tools
  installed on the dev PC. The environment section lists every `ASH_*` setting of `server/ashserver/config.py`.
  The owner asked for a `.env` file, but the project has no `.env` loader (settings are read from environment
  variables only); the README says so instead of describing a file that nothing reads.
- **Result:** every command in it was run or read from the tool's own usage text: server tests (98 pass),
  `unittest ... -t .`, `calibrate.py` usage, `fake_robot.py --help`.
- **Drift:** not verified: a fresh clone on a clean PC (the install steps follow the READMEs and the dev PC), Linux
  and macOS, and the Mosquitto version range.
- **Next:** the owner follows it once on the laptop and reports any step that fails.

## 2026-12-20 · System design document in Indonesian

- **Plan (owner):** one full system design and architecture document in Indonesian, with Mermaid diagrams, the
  folder structure and layer duties, the state management and dependency injection patterns, the data model and the
  third-party integrations. Asked for as `docs/ARCHITECTURE.md`.
- **Actual:** `docs/system-design.md`. The asked name could not be used: Windows ignores letter case, so
  `ARCHITECTURE.md` would overwrite `docs/architecture.md` (English, with the sources and the firmware task table).
  Contents: context, module, sequence, state-machine, web-state, ER and AWS-plan diagrams (7 Mermaid blocks); folder
  and module duties with a "must not" column; an ownership table for every piece of state; the DI techniques actually
  used (composition root `create_app`, constructor and function injection, observer, `Depends`, `lifespan`, test
  doubles); SQLite tables, MQTT payloads, in-memory models, coordinate frames; a third-party table with what happens
  when each fails; failure modes, limits, security, and the AWS plan marked as a plan.
- **Result:** read against the code: `main.py`, `runner.py`, `mqtt_link.py`, `events.py`, `store/`, `contracts.py`,
  `config.py`, `web/src/state`, `api/useLive.ts`, `App.tsx`. All 7 diagrams rendered with Mermaid 10.9.1 in the
  browser pane (a scratch page, not in the repo).
- **Drift:** one table cell says "no arrow points up" in the module diagram; that holds for the imports I read, but
  I did not run an import-graph tool. The firmware rows are plan, not code. Linked from `README.md`.
- **Next:** the owner reads sections 4 and 9 once; they are the ones an interviewer will ask about.

## 2026-12-20 · Development guide in Indonesian

- **Plan (owner):** an inventory of features and routes, plus a contribution guide (coding conventions and how to
  add a feature), from the patterns already in the repository, saved as `docs/DEVELOPMENT_GUIDE.md`.
- **Actual:** three parts, each one mode: (1) reference: features with a status column, the 11 REST routes with
  parameters and errors, `/ws` event types with the code that sends them, MQTT topics, commands, a test map;
  (2) reference: the CLAUDE.md rules plus conventions the code follows (naming with units, the `Where it sits`
  module docstring, frozen dataclasses, `to_thread` for the store, pure reducers, CSS rules, commit style);
  (3) how-to: 11 recipes (REST endpoint, MQTT message, setting, mission rule, table or column, live event, web page,
  Deck slide, AI model, 3D robot part, tool) each with the pattern file to copy and a check command, plus a closing
  checklist. Every claim was matched to code: route list and errors from `api/routes.py`, event sources by grep of
  `hub.publish`, test counts by listing the folders.
- **Result:** `grep -c "@router" server/ashserver/api/routes.py` = 11; server tests 98 in 15 files; web tests 30 in
  8 files. No code changed, so the test suites were not rerun for this entry.
- **Drift:** the project has no formatter, linter or CI, so the conventions are what the code does, not what a tool
  enforces; the guide says so. Line length "about 120" is measured (21 server lines are longer), not configured.
- **Next:** the owner reads section 3 once and adds a recipe the next time a step surprised them.

## 2026-12-20 · Code flow document in Indonesian

- **Plan (owner):** trace the main logic flow and write it as `docs/CODE_FLOW.md` in Indonesian: entry points, data
  flow of each core feature from UI to storage or API, Mermaid sequence diagrams, error handling and edge cases.
- **Actual:** a read-only subagent traced the code (pstack `how`) and returned the document; I checked a sample of
  its claims against the code (the Windows selector event loop in `__main__.py`, the fake robot not subscribing to
  `cmd/*`, the reconnect backoff reset, the alert text, the AR constants, the sim speeds, the JPEG quality, the
  negative alert id) and fixed its wording (first person, the `rtk` command prefix). Contents: 6 entry points,
  8 feature flows with numbered steps and `file:function` references, 5 diagrams (a full job, telemetry to screen,
  startup, a failure with a lost stop, the mission states), 14 error-handling sections.
- **Result:** all 5 Mermaid diagrams rendered (Mermaid 10.9.1, scratch page, not in the repo). Linked from README.
  No code changed.
- **Drift:** the trace found a real gap that is **not fixed**: `mqtt_link.apply_message` writes to SQLite outside any
  `try`, so a `sqlite3.OperationalError` ends the MQTT task while `link.connected` stays true (no messages, no
  heartbeat; the robot would stop on its failsafe). The mission has its own guard (`Runner._safely`); the MQTT path has
  none. It is written in section 4.7 of the document.
- **Next:** decide whether to fix the MQTT gap (catch `sqlite3.Error`, log, carry on; add a test).

## 2026-12-20 · A locked database no longer ends the MQTT link

- **Plan:** fix the gap the code-flow trace found: `apply_message` wrote to SQLite outside any `try`.
- **Actual:** test first (`test_a_locked_database_does_not_lose_the_message_or_stop_the_link`; ack, telemetry and
  online with a store that raises `sqlite3.OperationalError`). It failed with the error escaping, for all three. Fix in
  `mqtt_link.py`: the writes moved into `_save`, called inside `try / except sqlite3.Error`; the error is logged and the
  decoded message is still returned, so an ack reaches the mission. Without it a locked write ended the MQTT task while
  `link.connected` stayed true (no messages, no heartbeat).
- **Result:** 99 server tests pass (1 new). `docs/CODE_FLOW.md` section 4.7 and `docs/system-design.md` updated.
- **Drift:** a failed write loses that one telemetry row or robot update; nothing retries it. Telemetry arrives every
  2 s, so the next one fills the gap. Review: inline (about 12 changed lines, one branch), no separate pass.
- **Next:** the owner runs the laptop test and tells me the sweeps and time for a real patch.

## 2026-12-20 · The app installs on a phone (PWA)

- **Plan (owner):** a phone app; I recommended a PWA first (the web app already works at 375 px) and a Kotlin
  Multiplatform companion later, if the goal is to learn mobile. The owner said yes to the PWA.
- **Actual:** `public/manifest.webmanifest`, icons (`web/scripts/make_icons.py`: paper, ink ring, ember dot, 180 / 192 /
  512 / maskable), tags in `index.html` (theme-color now the paper colour), `public/sw.js` registered from `main.tsx`
  in a build over HTTPS or localhost. A token prompt (`TokenPrompt`, `authRequired` in the reducer) for an installed
  iPhone app, which has no address bar for `?token=`. Docs: web README ("On a phone"), the Indonesian README (4.5).
- **Review (pstack thermo-nuclear) found, and I fixed:** (1) a real leak path: any navigation was treated as the app page,
  so opening `/api/jobs/3/photo.jpg` in a tab stored the private picture under `/` and showed it offline: now only a
  navigation to `/`; (2) a failed cache write made the page fall back to a stale copy; (3) a 5xx did not fall back to the
  kept page; (4) the background refresh had no `waitUntil` (iOS kills it); (5) activation deleted every cache on the
  origin; (6) redirected replies could be cached; plus duplicate token code, a prompt with no hint for a refused token,
  and a silent registration failure. Documented, not fixed: offline only has pages already opened; unhashed `/models`
  and `/deck` files can be one visit stale; old hashed scripts stay until `VERSION` changes.
- **Result:** 47 web tests (16 new). The browser pane cannot run service workers (even a one-line worker fails to
  register there), so `src/pwa.test.ts` runs the real `sw.js` in a node vm with a fake cache and network. Checked by
  mutation: removing each fix makes one test fail (navigation scope, 5xx fallback, cache-write errors, keep-alive,
  cache prefix, redirect guard). The token prompt was checked against the real server with a token, at 800 px and
  375 px, including the refused-token hint.
- **Drift:** not verified on a real phone: Install, the home-screen icon, an offline reopen. Install needs HTTPS (a plain
  `http://192.168...` link gets no Install button): the options are in the READMEs. `/ws` could not open in my check
  because `websockets` is not installed on this PC (as noted on 2026-12-19).
- **Next:** the owner sets up HTTPS (Tailscale Serve is the simplest) and installs it on the phone; then a Kotlin
  companion app if they want the mobile skill.

## 2026-12-20 · Phone app: HTTPS steps with Tailscale Serve

- **Plan (owner):** "guide me" through HTTPS for the PWA.
- **Actual:** read Tailscale's docs (Serve command, Enabling HTTPS) instead of writing the command from memory:
  `tailscale serve --bg 8000` after MagicDNS and HTTPS are on in the admin console; stop with
  `tailscale serve --https=443 off`; the certificate lists the PC's name in a public log, so rename a sensitively named PC
  first; Funnel is the public-internet mode and is not used. Put the command in `web/README.md` and the README (4.5).
- **Result:** docs only; not run, because it needs the owner's Tailscale account and a phone.
- **Drift:** not checked that `/ws` passes through Serve (it should; the Live page must say "Live", not "Connecting").
- **Next:** the owner follows the steps and reports the first thing that fails.

## 2026-12-20 · Check the desk from the phone

- **Plan (owner):** the phone takes a photo of the desk, the system checks it for ash first, so the webcam model does
  not run on a clean desk; the phone can also trigger the cleaning.
- **Actual:** `POST /api/check` (body: a photo): the same ash model on one photo, no marker or robot needed, the live
  outlines untouched; returns {ash, patches, best_conf, photo with the ash outlined}. New `vision/photo.py` (safe decode,
  one drawing function shared with the Live picture). The Live rail has **Check the desk**: photo (camera on a phone),
  shrunk to 1920 px JPEG in the browser, checked, and only if ash is found **Start cleaning** appears
  (`POST /api/jobs?trigger=phone`; the job stores `phone`, the schema already reserved it). Honest scope: the webcam model
  runs only during a job today, so this saves wasted jobs now and a scan loop later; it does not make an idle PC lighter.
- **Measured (real model, phone photos it never trained on, shrunk like the app does):** ash found in 75 of 76 photos
  that have ash (val 56/57, test 19/19), 0 false alarms on 24 clean desks; 0.03 s per check on this PC's GPU (the laptop's CPU
  is not measured). End to end through the route and in the browser: "Found 3 ash spots, most sure 89%" and "No ash found".
- **Review (pstack thermo-nuclear) found, and I fixed:** the size cap trusted `Content-Length` (a chunked or lying upload
  was buffered whole): now counted as it arrives; a small file could declare a huge picture: the size is read from the header
  and refused over 50 MP before decoding (Pillow, in `requirements-vision.txt`); a slow check could hold the single vision
  worker in front of a job: one check at a time, and Clean now says 409 while the model works; the trigger was shared mutable
  state: it now rides in the `CleanNow` and `BeginJob` events; plus a stale result after a job, double taps and late answers,
  a live region that re-read the whole photo, and `shrinkPhoto` details (explicit orientation, canvas freed). Each server fix
  was checked by mutation (removing it fails a test).
- **Result:** 115 server tests (16 new), 51 web tests (4 new), tsc clean, build ok.
- **Drift:** (1) the first button was "Clean now" next to the existing Clean now bar: renamed **Start cleaning**.
  (2) The button first needed the live `/ws` stream; the check is plain REST, so that condition was removed.
  (3) `phone` is a label, not a lock: the server does not link a check to the job after it. (4) Not covered by tests:
  `shrinkPhoto` and `DeskCheck` (no browser test setup here; I checked them by hand in the browser pane with the real
  model), and a job that starts in the few milliseconds between the 409 guard and the model call (it waits behind one
  check at most).
- **Next:** the owner tries it on the real phone over HTTPS, and tells me the time per check on the laptop's CPU and
  whether "No ash found" is ever wrong on their desk.

## 2026-12-20 · The first real-webcam job, then a steadier counter and a shortcut after small moves

- **Plan (owner):** run the simulation on the laptop's real webcam; then "improve it".
- **Actual (the laptop run):** job 18 cleaned all 10 spots of one patch in 53 s: 8 sweeps, 9 gotos, 17 commands, no
  blocked or timeout. Two weak points in its log: the "x / y ash cleaned" counter went up and down and the total changed
  between 9 and 10 (the real model's outline moves a little each measurement, so the sim re-planned the spots every time:
  the re-anchoring the review had flagged), and about half the commands were small turn-and-nudge moves, each followed by a
  new measurement.
- **Fix 1 (sim only):** `World.desk` keeps the planned spots of each patch (a reset clears it), so the counter and the AR rings
  are steady and every spot is swept once. A patch the first picture missed, or ash poured away from the old patch, is added
  when a later picture shows it (ash poured onto an old patch needs a reset). The map is built from the plan, so it clears
  with the reset. The real path is unchanged: it plans again from the remaining outline, because real ash disappears.
- **Fix 2:** `rules.NUDGE_CM = 2`: after a goto of at most 2 cm (or a turn in place) the machine sends the sweep at once on the
  ack (`Mission.sweep_next`, `_sweep_now`), without measuring again. A failed nudge, a stop or a long drive still go back to
  measuring.
- **Review (pstack) found, and I fixed:** the frozen plan would have hidden ash poured later without a reset (a regression: before,
  it was cleaned), so new patches now join the plan; the nudge path skipped the step cap, and a sweep sent in the same
  millisecond as its goto could reuse the id (now always above it); the comments claimed more than the code checks (the turn and
  the scene are trusted after a nudge: now written down); the tests missed edge, timeout, stop, duplicate ack, boundary, zero,
  failure reset and cap cases (all added).
- **Result:** 131 server tests (16 new). Timed with the real runner and robot speeds, 12 spots, 1 s per measurement:
  79 s → 73 s. **Only about 8 %**: my estimate of 35 s was wrong. The shortcut removes only the measurement after a nudge;
  each spot still costs the 3 s sweep (a simulation assumption), a 1 s measurement after it, and a turn.
- **Drift:** not done: ordering the spots by least turning (a turn is 0.4 to 0.9 s of 6 s a spot, so little to gain), and
  `NUDGE_CM` stays at 2 cm (4 cm would skip two more measurements in the laptop log, at more trust in a robot that slips).
  The real gain has to come from the real robot: the servo's real stroke time and the real brush radius (fewer spots).
- **Next:** the owner repeats the run, and reports the Records photo and the AR robot position.

## 2026-12-20 · A photo-first Live page on the phone

- **Plan (owner):** the first real phone test worked (Tailscale HTTPS, the app, a photo check), but "the UX and UI are bad on
  a phone".
- **Actual:** I looked at the page at 390 px (demo data) before changing it. The phone's main job, Check the desk, started
  580 px down the 1449 px page, under the webcam picture and a large status headline; two equally large buttons (Take a
  photo, Clean now) competed; the verdict, the photo and Start cleaning were spread over a long card.
  Now the phone page is one column in a new order, by CSS alone (`.rail { display: contents }`, `order`): Check the desk,
  the status, the picture, the robot numbers, the steps. Idle: one big **Take a photo**; after a photo that shows ash the
  verdict and **Start cleaning** come first and the photo under them, so no scrolling is needed. Clean now is a quiet
  outline button under the status. A running job hides the photo card and pins the Stop bar to the bottom (it was pinned
  all the time, over a Clean now bar). The desktop layout is unchanged.
  Code: `DeskCheck.tsx` is the view, `useDeskCheck.ts` holds the state and requests (moved, one behaviour change: the photo
  and request try blocks became `checkPhoto`), `outcome.ts:checkAction` decides which one button shows (2 new tests).
- **Review (pstack) found, and I fixed:** an unused `Step` export, a 48-line hook body (the photo step is now
  `checkPhoto`), and a CSS rule that `.rail > section:first-child` would have overridden (the mission card's top line).
- **Result:** 53 web tests, type check and build pass. Checked in the browser pane at 390 px with demo data: the running
  and idle screens and the layout order (no horizontal overflow). The after-photo screen was checked in the DOM
  (Start cleaning at 179 px, above the fold) with a faked server answer, not as a screenshot, because the demo starts a new
  job by itself and drops the result. **Not tested on a real phone yet.**
- **Drift:** none from the plan I gave the owner; Clean now stays on the phone as a quiet button, because a narrow desktop
  window shares the same layout.
- **Next:** the owner tries it on the phone. Open: an idle camera mode (the webcam runs 24/7 now), and an insights page
  built from the Records data.

## 2026-12-20 · The Insights page

- **Plan (owner):** "the app has record data: shouldn't we turn it into insights?" The first plan had a Dashboard page that was
  never built; Records only lists jobs.
- **Actual:** `GET /api/insights?source&days&tz` and a new **Insights** page (second tab). The server aggregates: the jobs in a
  pure function (`store/insights.py:summarise`, tested on plain dicts), the telemetry in SQL (a row every 2 s is about 43 000
  a day, never read into Python: air by hour is an `AVG ... GROUP BY hour`, battery per job is two indexed lookups a job).
  The page shows one sentence, four numbers (finished %, ash cleaned %, time per sweep, battery per job), ash cleaned each day,
  the air by hour of the day with the dirtiest hour named, and three lists (how jobs ended, what started them, why they failed).
  The real robot, the simulation and both are kept apart (`sim-...` robot ids are the simulation) and the page starts on the
  source that matches the server. `tz` comes from the browser so a night job lands on the right day. `?demo` shows labelled,
  made-up numbers. The top bar now scrolls sideways on a phone (five pages did not fit 390 px).
- **Review (pstack) found, and I fixed:** the busiest-day and dirtiest-hour rule was written twice (the page and the sentence
  helper): one `peakIndex` now; a loose row type in `Breakdown`; an empty note line in a stat.
- **Result:** 147 server tests (16 new), 63 web tests (12 new), type check and build pass. Looked at in the browser pane on
  demo data at desktop width and at 390 px: no sideways scroll, all five tabs visible. **Not yet checked on real data:** the
  laptop's database has few real jobs, and most history is simulated, so the numbers will be thin at first.
- **Drift:** not built: an insight for "what time of day do jobs happen" and a per-job drill-down (Records has the list);
  the air number is the MQ-135's raw value, so only its change across the day is meaningful (the page says so).
- **Next:** the idle camera. The owner suggested the webcam checks the desk every 15 minutes and sleeps in between.

## 2026-12-20 · A desk patrol every N minutes, and a webcam that sleeps when nobody asks for a picture

- **Plan (owner):** "the webcam is on all the time while I am away: maybe check the desk every 15 minutes", and when ash is
  found, "clean by itself".
- **Actual:** two opt-in settings, both off by default because they change what the machine does while nobody looks:
  `ASH_PATROL_MINUTES` (`patrol.py`: every N minutes measure the desk with the same webcam + model as a job; `plan()` decides
  clean / alert / skip) and `ASH_CAMERA_IDLE_S` (`Camera.tend`: a camera nobody asked for in N s is released, and the next
  `newest()` wakes it with the start checks; a wake that failed, or a reader that died because the webcam was unplugged or taken
  by another app, is retried every 30 s, so closing that app is enough). The robot starts by itself only when the desk is
  measured with the marker in view and no hand in the way, nothing else uses the robot, camera or model (checked again after
  the measurement), and the newest job was not stopped by the owner or aborted: then a patrol raises one alert and leaves
  the robot alone until a job that someone started has run. The same ash raises one alert, not one every 15 minutes.
  Jobs started by a patrol carry trigger `auto` (Insights counts them: "Patrol, by itself"). `/api/status` has `patrol`; the
  Live page says in one line that the robot may start by itself, and when the next check is.
- **Review (pstack) found, and I fixed:** the same ash would have raised an alert at every check (now one per stretch);
  `Store.online_robot_id` replaces a copy of the "first online robot" rule in the patrol.
- **Result:** 167 server tests (20 new: camera sleep, wake, failed wake, dead reader; the patrol's plan and checks; status),
  67 web tests (4 new). **Not tried on the real C615:** how long a wake takes, and whether the first picture after a wake is
  well exposed (the start checks read 5 warm-up frames and reject a black picture, so a bad one refuses instead of measuring).
- **Drift:** a wake costs about a second on the first measurement; an open Live page keeps the camera awake (it polls the
  picture). Not built: quiet hours, a patrol that waits for the marker to come into view, a "pause the patrol" button
  (setting `ASH_PATROL_CLEAN=0` or stopping a job pauses the cleaning today).
- **Next:** the owner turns both on at the laptop (`ASH_PATROL_MINUTES=15`, `ASH_CAMERA_IDLE_S=300`), lets a patrol find
  ash, and reports the wake time and what the job log says.

## 2026-12-21 · Robot bring-up begins: the pin map and a first firmware that says "I am online"

- **Plan (owner):** "all the parts have arrived: what do I do first?" Plan given: check the parts and each 18650 with the
  multimeter (3.6 to 4.2 V, polarity), solder the header pins, then bring the robot up in small steps: (1) the board says it
  is online, (2) motors with the wheels in the air, (3) turning with the MPU6050, (4) edge sensors, (5) servo and broom,
  (6) air and battery sensors, (7) safety tests (3 s heartbeat failsafe, lift and tip).
- **Actual:** `docs/pin-map.md` (11 pins chosen from the Freenove S3 CAM pinout: the camera's 14 pins, the PSRAM's 35 to 37,
  USB, UART0, the strapping pins and the RGB LED are left alone; 10 k pull-downs on the four motor inputs; the MQ-135 output on
  ADC1 through a divider) and `firmware/ashbot/` (PlatformIO, Arduino, `256dpi/MQTT` for QoS 1 and the last will): Wi-Fi, the
  broker, and the contract's `online` message with its last will. The robot id is the board's MAC. `pins.h` holds the map as code.
  The Wi-Fi password lives in `config.h`, which is in `.gitignore`.
- **Result:** the server accepts the firmware's exact messages (a new test, `test_the_robot_firmwares_first_messages_are_accepted`,
  pins the two strings). **Not compiled and not run on a board:** PlatformIO is not installed on this PC, so the C++ is
  checked only by reading it against the library's API. The pin map is checked against the Freenove picture, not against the
  owner's board.
- **Drift:** the third TCRT5000 is not wired (no free non-strapping pin left); pins 38 to 40 take the SD slot's lines, so the SD
  slot is unavailable while the robot runs.
- **Next:** the owner runs Test 1 in `firmware/ashbot/README.md` (the board appears as a robot on the Live page), then step 2.

## 2026-12-21 · A basics project before the robot code: blink and Wi-Fi

- **Plan (owner):** "for the basic test, let's test the Wi-Fi connection and a blinking LED, so I learn the fundamentals."
- **Actual:** `firmware/basics/` (its own PlatformIO project): the on-board LED (GPIO2, labelled IO2) blinks fast while the board
  joins the Wi-Fi and slowly once it is connected, and the serial monitor prints the IP and the signal strength. The blink uses
  `millis()`, not `delay()`, and the comments say why (the robot must never freeze). Part B wires an LED with a 220 Ω resistor
  on GPIO14 to show Ohm's law, and four small experiments follow. Also: `firmware/ashbot` now prints Serial on the UART
  port by default (`dd17b3b`).
- **Change the same day (owner):** "I want to work directly in ashbot instead of two projects". `firmware/basics/` was deleted and its
  lessons moved into `firmware/ashbot`: the LED now shows how far the connection got (fast = no Wi-Fi, medium = Wi-Fi but no
  broker, slow = online), so Test 0 (blink + Wi-Fi) needs no PC software, and Test 1 adds Mosquitto and the server. The
  connect code is no longer blocking: the loop keeps blinking while it retries.
- **Result:** not compiled and not run on a board (PlatformIO is not installed on the PC that wrote it).
- **Drift:** GPIO2 is also the pin map's front-left edge sensor (`docs/pin-map.md`): the on-board LED will follow that sensor's
  output, which is harmless, but it is a shared pin.
- **Next:** the owner runs Part A, then Test 1 in `firmware/ashbot/README.md`.

## 2026-12-21 · One firmware project: `iot-ash`, with the MQ-135 gas sensor, Wi-Fi and an LED

- **Plan (owner):** "I connected the gas sensor to the ESP32; I want to learn the basics of a sensor and Wi-Fi, and make the LED
  blink when the gas sensor is active." Then: "keep iot-ash" (the PlatformIO wizard project the owner made in `firmware/`,
  replacing `firmware/ashbot`, which the owner deleted).
- **Actual:** `firmware/iot-ash/`: reads the MQ-135 on GPIO1 (ADC1) through a 10 k + 20 k divider, smooths it, compares it with a
  clean-air baseline measured after a warm-up (hysteresis: on above +150 counts, off below +75), blinks the on-board LED while
  gas is active, and serves a web page and `/gas` JSON over Wi-Fi. The README holds the wiring, the tuning guide and a reference
  of the PlatformIO folders. `firmware/ashbot` is removed from git (its code is in commit `ab5b26b`); `CLAUDE.md`,
  `docs/pin-map.md` and a test docstring now point to `iot-ash`.
- **Found in the owner's wiring:** the sensor was on "A18", which is GPIO19: an ADC2 pin (does not work with Wi-Fi) and the USB D- line.
  Move it to GPIO1. The pin map now lists the Arduino names (`A0` to `A19` = GPIO1 to GPIO20).
- **Result:** not compiled and not run on a board (PlatformIO is not installed on this PC). The contract test for the robot's
  `online` message stays: it pins the exact strings any robot firmware must send.
- **Next:** the owner moves the wire, builds, and reports the monitor lines (baseline, and the `above` column while smoke or an
  alcohol swab is near). Then the same Wi-Fi code gets the MQTT `online` message and the robot's motors, step by step.

## 2026-12-21 · `iot-ash` split into modules: `lib/` parts, `include/` project settings, a short `main.cpp`

- **Plan (owner):** "keep it simple first so it is easy to read and understand; do not put all code into main.cpp; use the
  `include` and `lib` folders for what they are for", then "make a modular architecture".
- **Actual:** `main.cpp` is about 60 lines and only connects the parts. Three independent modules in `lib/`:
  `GasSensor` (reads and smooths the MQ-135, two thresholds, a warm-up), `StatusLed` (on, off, blinking, no `delay()`),
  `WifiConnection` (joins and reports). `include/` holds the project's own `pins.h` (with a build-time ADC1 check),
  `settings.h` (the numbers to tune) and `config.example.h` (the Wi-Fi secret moved there from `src/`). A module in `lib/` never
  includes another module or `include/`: it takes its pin and numbers in its constructor, so the robot project can reuse it. Simplified on
  purpose: the web page and the automatic baseline from the first version are gone (fixed thresholds tuned by hand first); both
  are named as next steps in the README.
- **Result:** compiles and links with PlatformIO 6.2.0 for the ESP32-S3 (`SUCCESS`, flash 14.5 %), in a scratch copy with a dummy
  `config.h`. I found the PlatformIO install on this PC (`~/.platformio`) only after the first version was written, so the
  earlier "not compiled" notes for `firmware/*` no longer apply to this project. **Not run on a board.**
- **Next:** the owner moves the sensor wire to GPIO1 (with the divider), copies `config.h`, uploads, and reports the clean-air number.

## 2026-12-21 · `iot-ash`: the first real run, and a pink blinking RGB LED above 400

- **Plan (owner):** after the first upload, with readings between about 90 and 510 in clean air: "above 400 the LED should turn
  pink and blink".
- **Actual:** the upload first failed ("No serial data received"): the owner uses the native USB port (COM3, VID 303A) and the chip
  ran a program that ignores uploads; fixed by BOOT + EN/RST, and `-DARDUINO_USB_CDC_ON_BOOT=1` so Serial uses that port.
  Then: `StatusLed` drives the on-board WS2812 (GPIO48, `rgbLedWrite`) in a colour; `settings.h` has `GAS_ON_ABOVE = 400`,
  `GAS_OFF_BELOW = 300`, the pink and the warm-up blue. The old plain LED (GPIO2) is no longer used.
- **Result:** compiles and links (flash 14.3 %). Not yet seen on the board: whether GPIO48 is this board's RGB pin, and how the pink looks.
- **Finding:** the clean-air numbers swing by hundreds within seconds (92 to 514). Breath near the sensor, a heater that has not settled,
  or an unsteady input would all do this; the threshold of 400 may fire without gas. The next step is to read the number with the
  sensor undisturbed, and to move to an automatic baseline if the drift stays.

## 2026-12-21 · `iot-ash` sends its readings to the server on the owner's PC

- **Plan (owner):** "make sure the Wi-Fi connects, and send the data to the local server that runs on my computer"; and "pick a
  striking colour, whatever it is" (the pink became bright red; a colour test still runs at power-up).
- **Actual:** a new module `lib/ServerLink` (MQTT through `256dpi/MQTT`): it sends the contract's `online` message with a last will
  and one `telemetry` message `{"gas_raw": N}` every 2 s to `ashbot/<mac>/...`; the topics and JSON live only in that module.
  The contract had `battery_v` as required, which would have dropped every message from a board without a battery monitor, so
  it is now optional (`contracts.py`, `asyncapi.yaml` `required: []`, the web `Telemetry` type and a card that read it). The
  server stores the readings like any robot's: the Live page's Sensors strip and Insights' "Air by hour" use them.
  The owner's local `include/config.h` got `MQTT_HOST` (this PC's Wi-Fi address, 10.44.121.74) and `MQTT_PORT`.
- **Result:** the firmware compiles and links with MQTT 2.6.0 (flash 14.7 %); 169 server tests (2 new/changed: a gas-only telemetry
  is accepted, and the "malformed" example became a non-number), 67 web tests, type check pass. **Not run on the board yet,
  and no end-to-end run:** Mosquitto is not installed on this PC, so the broker, the firewall and the server run are the owner's next steps
  (written in `firmware/iot-ash/README.md`).
- **Drift / limits:** the server treats the node as a robot (a "Clean now" with only this node online would send commands nobody
  hears); a connect to an unreachable broker blocks the loop for up to about a second, so the LED blink stutters until the server runs.
- **Next:** the owner installs Mosquitto, adds the listener and the firewall rule, starts the server, uploads, and checks the Live page.

## 2026-12-21 · A 5 second replay of who was there when the gas alarm goes off

- **Plan (owner):** "the camera is connected: record 5 seconds of video, so that when the gas sensor is active it shows a replay of
  who triggered it". Assumed (not asked): a replay needs the seconds BEFORE the alarm (the sensor reacts late), so the clip is 3 s
  before plus 2 s after; it is watched on the web app's Records page.
- **Actual, firmware (`firmware/iot-ash`):** three new modules in `lib/`: `CameraSource` (esp32-camera, 640 x 480 JPEG),
  `ClipRecorder` (a ring of 50 fixed slots in PSRAM, 10 pictures a second, so nothing is allocated while running; on the alarm it
  keeps the lead-up and 20 more pictures, and builds the clip), `ClipUpload` (one HTTP POST). `main.cpp` triggers on the rising
  edge of the gas alarm, with a 60 s cooldown, and sends when the clip is ready. If the camera or the memory fails, the gas sensor,
  the LED and the readings still work.
- **Actual, server:** `clips.py` (the wire format: each JPEG with a 4-byte little-endian length, validated by its framing and JPEG
  markers, not decoded), table `clips`, `Store.add_clip/clips/clip_data` (newest 50 kept), routes `POST /api/clips`,
  `GET /api/clips`, `GET /api/clips/{id}/data`; a clip also raises an alert. **Actual, web:** `state/clip.ts` (cut the bytes into
  frames, the words), `ClipPlayer` (canvas, play and pause, a slider, jump to the alarm), `GasReplays` on Records.
  Why the browser plays the frames itself: it cannot play a motion-JPEG file, and the server has no video transcoder.
- **Result:** 179 server tests (10 new), 74 web tests (7 new), the firmware compiles and links (flash 17.8 %). Checked in the browser pane:
  a generated 50-frame clip sent to a temporary server loaded on Records, played, and "Jump to the alarm" showed frame 29, labelled
  "Gas alarm", with the alert "Gas detected by ... replay #1". **Not run on the real board:** the camera start, the picture quality,
  the memory use (about 5 MB of the 8 MB PSRAM is planned) and the upload time are untested.
- **Drift / limits:** the upload blocks the loop for a few seconds; the server must listen on the network (`ASH_HTTP_HOST=0.0.0.0`),
  which exposes its buttons to the Wi-Fi, so a token is needed (documented); a frame that does not decode is skipped, which shifts the
  alarm marker by one; the clip is not tied to a job.
- **Next:** the owner seats the camera cable, starts the server on the network with a token, uploads, triggers the sensor, and reports the monitor lines.

## 2026-12-21 · One LED for the whole board, an alarm sent at once, and a status once an hour

- **Plan (owner):** the LED should cycle one colour per part when all is fine (camera white, gas yellow, Wi-Fi blue, as examples), blink
  that part's colour when it is not working, and blink red when the gas reaches its limit; the server should get an alert at once on a
  gas alarm, every reading should carry a time, and after hours of quiet only an hourly status should be sent.
- **Actual, firmware:** `StatusDisplay` (the LED: a solid colour a second in the order camera white, gas yellow, Wi-Fi blue, server
  purple = all fine; a blinking colour = that part is broken, taking turns if several; red blinking fast over everything for a gas
  alarm), `NodeReporter` (decides when to send: an alarm at once on a gas alarm, a broken part, or the Wi-Fi coming back with how
  long it was down; kept and sent when the link is up; readings every 2 s during an alarm or a fault, otherwise one reading and one
  status per hour), `GasSensor::isWorking` (a reading outside 20 to 4000 counts as a broken sensor), `ClipRecorder::isHealthy` (no picture for
  5 s, or never started, counts as a broken camera), `ServerLink::sendAlarm/sendHealth`. I added the server link as a fourth part (purple): a board that
  cannot reach the server cannot raise an alert, so it is worth showing.
- **Actual, server and web:** two new MQTT messages in the contract (`alarm`, `health`, in `asyncapi.yaml` and `contracts.py`); an alarm
  becomes an alert (stored, and published to `/ws` as it arrives); `robots.health` keeps the newest status with its time (a migration for
  older databases); Records shows it under "Sensor nodes". The clip upload's alert now says the replay is ready (the alarm itself was
  announced when it happened). Times: the server stamps each message on arrival (the board has no clock), which is how every reading has a time.
- **Result:** 184 server tests (5 new or changed), 78 web tests (4 new), the firmware compiles and links (flash 17.8 %). **Not run on the
  board:** the colours and the cycle, how the camera fault is judged on real hardware, and the real hourly cycle.
- **Limits:** a gas wire left floating can still read a believable number (only clear cases such as ground or a short are caught); the camera
  is not retried after a failed start (reset the board); a long upload pauses the LED for a few seconds.
- **Next:** the owner uploads it, watches the colour cycle, unplugs the camera or the Wi-Fi to see the blinking, and triggers the gas alarm.

## 2026-12-21 · Faults blink fast, and every failure becomes an alert

- **Plan (owner):** the blinking of a broken part should be fast too, and when any function fails, send it to the server as an alert, not
  only the gas alarm.
- **Actual:** a broken part now blinks at the same fast speed as the gas alarm (120 ms); the colour tells them apart (red = gas).
  Every failure reaches the server as an alert: the camera and the gas sensor at once (they already did); the Wi-Fi once it is back, with how
  long it was down; the link to the server once it is back (new `server_fault`, counted only when the Wi-Fi was fine, so one outage is not told
  twice); and, new on the server, a node that goes offline (power, Wi-Fi or the link lost: the broker sends its last will within about 15 s)
  raises an alert by itself, once, when it was online before. To show an alert live, `apply_message` now also returns the alert text and
  `Link.received` publishes it (the alarm case moved there from a special case).
- **Result:** 187 server tests (3 new: server_fault, offline once, a first-seen offline node is no alert; the Link test now runs through
  `apply_message`), the firmware compiles and links. **Not run on the board.**
- **Limits:** no "it works again" alert yet (a fault is told when it starts, or when an outage ends); a gas sensor wire left floating can read a
  believable number; the board cannot tell the server about a Wi-Fi or power loss while it lasts, so the server's own offline alert is what covers it.

## 2026-12-21 · A Sensor node menu in the web app (with a demo), and a script to start the server on the network

- **Plan (owner):** "how do I start the server and the web app for monitoring?", then "make this function a new menu in the web app, for the demo".
- **Actual, web:** a new page **Sensor node** (menu after Insights): a virtual copy of the board's RGB LED drawn with CSS animations (all fine: white, yellow, blue,
  purple one colour a second; a broken part: its colour blinking fast; gas alarm: red blinking; offline: grey), a sentence for what it shows, the last status
  report and the parts, the gas readings of the last 24 hours as bars (the highest one marked), the node's alerts, and the gas replays, moved here from
  Records (Records is jobs and alerts again). The LED state is worked out from the server's data (`state/node.ts`: offline over alarm over fault; a reading
  counts as an alarm only if it is under 30 s old, because a quiet board reports once an hour). In `?demo` there is no board: a made-up node with five buttons
  (all fine, camera not working, gas sensor not working, gas alarm, offline) and a sample replay drawn in the browser (someone walks up, smoke rises).
- **Actual, server:** `server/run-lan.ps1 -Token "..."`: starts the server on the network with the token, prints the web address and the PC's address for the board.
  Tested: it listens on 0.0.0.0:8000, answers 401 without the token and 200 with it, and serves the web page.
- **Result:** 87 web tests (9 new), type check and build pass. Checked in the browser pane with `?demo`: the five states change the LED class and the sentence; the
  keyframes were checked by stepping the animation clock (0 s white, 1 s yellow, 2 s blue, 3 s purple; the blink flips at 0.12 s), because the pane draws no frames
  and has reduce-motion on, which the page respects (a still colour). The sample replay loads, plays and jumps to the alarm. **Not checked with a real board.**
- **Limits:** the page shows one node (the first that has reported); the gas alarm limit (400) is a copy of the firmware's `GAS_ON_ABOVE` in `state/node.ts`: change both;
  Wi-Fi and server faults cannot be told apart on the page (the server only knows the board went silent), so they show as offline.

## 2026-12-21 · First real run of the sensor node: a sensitive, self-calibrating gas alarm; changes sent at once, routine reports every 30 s

- **What the owner saw:** the board connected, and the Sensor node page showed it online. The gas reading was 0 all the time, and the board correctly said "gas sensor not working"
  (yellow blinking, alert). With a 20 k resistor to GND on GPIO1, an unconnected AO reads exactly 0: the sensor signal is not reaching the pin (checklist in the README).
  The screen also showed repeated "gas sensor gives no believable reading" alerts and 70 readings in 3 minutes.
- **Plan (owner):** make the gas trigger much more sensitive for testing; send data every 30 s to be efficient but still real-time, and send a CHANGE (like the sensor dying) at once.
- **Actual, firmware:** `GasSensor` now measures clean air itself (10 s after the 60 s warm-up) and alarms on a RISE above it (`GAS_RISE_ON` = 25, very sensitive, for testing; `GAS_RISE_OFF` = 12),
  with the baseline following slow drift (about 4 min), replacing the fixed 400 and 300; "working" has a 3 s hold in both directions, which stops the flapping that caused the repeated alerts.
  `NodeReporter`: a change (alarm on or off, a part breaking or working) sends a reading and a status at once, an alarm also an alert; otherwise one report every 30 s (5 s during a gas alarm), not 2 s while a part is broken.
  The status message carries the board's own `gas_alarm` flag.
- **Actual, server and web:** `Health.gas_alarm` (default false: older firmware still works). The web page no longer keeps its own copy of the threshold: the LED follows `health.gas_alarm`.
  The page now updates at once: a node's `health` and `online` messages arrive over `/ws` (the server already announced them) and are applied to the status without waiting for the 5 s poll; readings
  that arrive live are merged into the 24 hour chart; a "Gas now" figure with "N s ago" ticks every second.
- **Result:** 188 server tests (1 new), 96 web tests (4 new live-news tests, 3 for merging readings, 2 for "ago", the LED tests rewritten), the firmware compiles (flash 17.8 %). **Not run on the board with a working gas sensor.**
- **Limits:** "at once" means about 3 s for the gas sensor and 5 s for the camera, because the board waits that long before it believes a fault (to avoid false alarms); a clean-air baseline taken while the room is already smoky
  would be too high; a gas wire left floating can still read a believable number.
- **Next:** the owner fixes the sensor wiring (README, "If the gas reading is 0"), uploads, and tests with breath, an alcohol swab or smoke.

## 2026-12-21 · Why the page was not real-time: the server had no WebSocket library

- **Finding:** the owner's page was not real-time. The server log said "No supported WebSocket library detected": `/ws` answered 404, the page showed "Connecting"
  for ever and only refreshed by polling every 5 s. `websockets` is in `requirements.txt` (with a note that the tests cannot catch it missing), but the owner's Python never installed it.
  Fix for the owner: `pip install websockets` in their own terminal, then restart the server. `run-lan.ps1` now warns when it is missing.
- **Measured, with the library:** an isolated setup (a second Mosquitto on port 1884, a second server and database, a fake board with its own id, so the owner's running system was not touched) published a
  "gas sensor broke" status. The page showed the alert 144 ms later and the yellow fault state 145 ms later: the push path works, from the board's message to the screen.
  (A first attempt used the owner's broker with the server's fixed MQTT client name and briefly knocked the owner's server off it; it reconnected by itself. A second instance must never share the broker.)
- **Also fixed:** the 24 hour chart ran out of its column with 335 bars, and the route cuts off the NEWEST rows when its limit is reached, so a day at one reading per 30 s (2880) would have hidden the last 16 hours at the old limit of 1000.
  The fetch asks for up to 10000, and the chart reduces any series to at most 120 bars, each the highest reading of its bucket (so a spike is never averaged away).

## 2026-12-21 · Sensor node page redesign (awwwards pass)

- **Plan (owner):** make the Sensor node page look better, using the /awwwards skill.
- **Actual:** one idea, the board's light. `--lamp` drives the hero lens, the top rule, the number's dot and the chart's newest point (concept card in `web/DESIGN.md`).
  New pure helpers `state/chart.ts` (scales and nearest point, tested) and `alertKind` in `state/node.ts` (tested); new components `StripChart`, `NodeParts`, `NodeAlerts`;
  `NodeLed` is now a lens and exports `lampClass`; `SensorNode.tsx` and `node.css` rewritten. Alerts became a timeline with coloured markers.
- **Result:** `tsc` clean, 108 web tests pass, build OK. Checked in the browser pane on desktop (all demo states, chart hover and keyboard) and at 390px (no overflow).
- **Drift:** the blink is 2 Hz on the page, not the board's 4 Hz (web pages should stay under 3 flashes a second). The live animation could not be watched in a background pane; the colour keyframes were stepped through the Web Animations API instead.
- **Next:** look at it with a real board once the gas sensor is wired.

## 2026-12-21 · LED shows "warming up" (orange, slow blink)

- **Plan (owner):** the MQ-135 needs time to heat, so the LED should show a different state while it warms up.
- **Actual:** `StatusDisplay::update` got a `warmingUp` flag (true until the clean-air baseline exists, about 70 s). While it is true and no part is broken, the LED blinks `COLOR_WARMING` (orange)
  every 500 ms; a broken part or a gas alarm still wins. Colour and speed are in `include/settings.h`; README table and step 5 updated.
- **Result:** the firmware compiles (scratch copy, dummy `config.h`). Not run on the board yet. The web page has no warm-up state: the board does not report it, so it shows the normal cycle.
- **Next:** upload and watch for 70 s of orange. If the web page should show it too, add a `warming_up` field to the status message (contract, server and page).

## 2026-12-21 · Raw gas data, estimated ppm and the reason for "sensor not working" go to the server

- **Plan (owner):** the sensor reacts to lighter gas, yet the board says "not working": send the raw data and a processed ppm, so the numbers and the cause are visible.
- **Actual, firmware:** `GasSensor` gained `rawSample()` (newest single reading), `ppm()` (estimate: 400 ppm x (Rs_clean / Rs)^2.769, the usual MQ-135 CO2 fit; the load resistor cancels, the 2/3 divider and 3.1 V ADC range are constants) and `faultReason()` (`below_min` / `above_max`).
  Telemetry now carries `gas_raw, gas_adc, gas_base, gas_ppm`; the status carries `gas_fault`; a `sensor_fault` alarm carries the reading that made it look broken. The serial line prints them too.
- **Actual, server and web:** contract (`asyncapi.yaml`, `contracts.py`), three new `telemetry` columns with a migration for an older database, alert text "(reading N)". The Sensor node page shows "raw · smoothed · clean air · about N ppm (estimate)" and the fault reason in words (`state/gas.ts`).
- **Result:** firmware compiles; 191 server tests (3 new; one expectation updated), 114 web tests (6 new), tsc clean. Not run on the board.
- **Limit:** ppm is an estimate for CO2, not lighter gas; with a clean-air reading of only a few counts it is meaningless. The likely cause of "not working" with a reacting sensor: clean air reads under `GAS_VALID_MIN` (20).
- **Next:** the owner uploads, reads `raw` in clean air and in lighter gas, and we set `GAS_VALID_MIN` and `GAS_RISE_ON` from those numbers.

## 2026-12-21 · First real gas run: the alarm never stopped, the node went "offline" after every replay

- **What the owner saw (Sensor node page):** the sensor works (clean air 933, raw about 960, up to 3275 with lighter gas), 57 gas alarms in 20 minutes, and "went offline" alerts right next to each "Replay #N" alert.
- **Causes:** (1) `GAS_RISE_ON` 25 was a test value: the sensor drifts 30 to 40 counts around 950, so it alarmed all the time. (2) Sending a clip blocks the loop for some seconds while the MQTT client's default keep-alive is 10 s,
  so the broker published the board's last will (offline) after each replay; the board was not rebooting (uptime 17 min).
- **Actual:** `GAS_RISE_ON` 150 / `GAS_RISE_OFF` 75; MQTT keep-alive 60 s; clip cooldown 60 s to 5 min; clip 5 fps (a third of the size); CPU 160 MHz; camera clock 10 MHz (heat). README: tuning and a "Keeping the board cool" section.
- **Result:** the firmware compiles. Not run on the board: the keep-alive fix and the thresholds should be confirmed by a run with no "offline" after a replay and no alarms in clean air; heat not measured.
- **Limits:** a baseline measured at 70 s of warm-up can still be a little low while the heater settles (it follows slow drift afterwards); an alarm that stays on for minutes keeps the old baseline.
- **Next:** the owner uploads, then we check the Sensor node page (alerts, replay) and the board's temperature by touch.

## 2026-12-22 · Build guide page: a blueprint of where every part goes

- **Plan (owner):** a showcase in the web app that works as a tutorial and blueprint of the robot: where each sensor and module is placed.
- **Actual:** new page `#build` (`pages/Build.tsx`). A top-view SVG drawing to scale for three levels (under the base, lower deck, upper deck), 17 numbered parts in assembly order; a card for the selected part (where, how, wires) and one pin table for the whole robot with the pins to leave alone.
  The facts live in `state/blueprint.ts` and come from the 3D model's positions and `docs/pin-map.md`. The two LM393 wheel sensors are marked "to buy" with the encoder pin still open.
- **Result:** 122 web tests (8 new: no off-limit pin, no pin used twice except I2C, sorted table, parts on the plates, the drawing's axis swap); tsc clean, build OK; looked at in the browser at desktop and phone width (no horizontal overflow), click and Enter select a part.
- **Drift:** one state (the selected part) instead of two: the level shown is the level of the selected part. Page needs no server.
- **Limit:** sizes are the usual module sizes, not measured on the owner's parts; the owner's kit has the encoder discs on the inner motor shafts (seen in a photo), so the wheel sensors sit at y = ±19 mm by estimate.
- **Next:** measure the real parts and fix the numbers; choose the encoder pins (only GPIO45/46, both strapping, are left) and add them to `docs/pin-map.md`.

## 2026-12-22 · Build guide gets a 3D view made from editable numbers

- **Plan (owner):** show the 3D picture on the blueprint too, with a resource that is easier to define than the Blender model, and more realistic is fine.
- **Actual:** a **Drawing / 3D** switch on the Build page. The 3D scene (`components/BlueprintScene.tsx`) is generated from data, with no model file: `state/blueprint.ts` gives where each part is (the same numbers as the drawing),
  `state/blueprint3d.ts` gives each part's height, colour and details (gearbox on the motors, the MQ-135 metal can, battery cells, the dustpan walls). A **Pull apart** slider lifts the three levels and stretches the posts. Click a part in 3D, in the drawing or in the list: the same selection and number badges everywhere.
  It renders only on change (`frameloop="demand"`) and loads lazily, so a still view costs the GPU nothing.
- **Result:** 128 web tests (6 new: a look for every part, each part on its own plate, pull-apart maths, the move into three.js's frame); tsc clean; build OK; looked at in the browser at desktop and phone width (no horizontal overflow).
- **Drift:** one shared `FRAME` (plates, posts, wheels, casters) now feeds both the drawing and the 3D view, so the two cannot disagree. A phone finger on the 3D box turns the model instead of scrolling the page (the usual trade-off of orbit controls).
- **Limit:** shapes are boxes and cylinders, not the Blender model's detail (no jumper wires, no SMD parts); heights are estimates from the 3D model, not measured on the owner's parts.
- **Next:** measure the real parts and fix the numbers in `blueprint3d.ts`; add the front arm to the 3D servo if wanted.

## 2026-12-22 · Build guide 3D: semi-realistic, with wires

- **Plan (owner):** the 3D looked low-poly; for the blueprint only, a semi-realistic look is fine (weight is not a worry).
- **Actual:** same data-driven scene, much more detail: rounded edges on every box (drei `RoundedBox`), pin headers (black housing and gold pins) on the I2C and sensor modules, 24 tread blocks on each tyre (one instanced mesh), steel hubs and casters, screw heads on the plates, a bright cut edge on the acrylic, the encoder discs through the wheel sensors, the servo horn and the camera glass, reflections from the shared studio light, and a soft contact shadow that follows the base when the robot is pulled apart.
  New: **jumper wires** (a "Show wires" switch): a tube from the ESP32 to each wired part (from the driver to the motors), arching over the parts, ending at the pull-apart positions; the selected part's wire glows and a click on a wire selects the part. Colours and which part has a wire are in `state/blueprint3d.ts` (`wire`).
  Split into `BlueprintParts` (parts), `BlueprintFrame` (plates, posts, wheels), `BlueprintWires` and `BlueprintScene` (canvas), each under 150 lines.
- **Result:** 130 web tests (2 new: wire routes and sources); tsc clean; build OK; looked at in the browser at desktop width, no console errors. It still renders only on change (`frameloop="demand"`).
- **Limit:** boxes and cylinders with rounded edges, not the Blender model's detail (no SMD parts, no silkscreen text, wire routes are arches, not the real wiring); the 3D draw-call count is higher than the live views (about 150), acceptable because the page is still and lazy.
- **Next:** if it feels heavy on the owner's laptop, instance the repeated boxes; measure the real parts and fix the numbers in `blueprint3d.ts`.
