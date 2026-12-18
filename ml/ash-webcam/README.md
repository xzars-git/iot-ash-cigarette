# ash-webcam

Detect cigarette ash on the desk from the webcam above the monitor. One model for webcam and phone photos.

- Class: `ash` (0). One shape per ash cluster.
- Raw data in `Dataset Cigarattes Ash/` (see `model.json`, `raw_dirs`):
  - `Dataset From Webcam App Ash Cleaner` and `Dataset Photo From Phone Project Ash Cleaner`: ash, 2026-12-16
    (291 unique photos, 953 ash shapes)
  - `Meja bersih webcam & photo`: clean desk, no ash, 2026-12-17 (55 unique photos, view `clean`)
- Missing: a second session with ash (night, other light) to test on another day.

## Results

All runs: 1280 px, split by burst group and locked in `data/split.csv`.
Test set: the same 28 photos (19 phone, 9 webcam) in every run.

| Run | Model (batch) | Train / val | Mask P | Recall | mAP50 | mAP50-95 | Patches found | Photos found | False alarms |
|---|---|---|---|---|---|---|---|---|---|
| 1. ash photos only | n-seg (8) | 205 / 58 | 0.82 | 0.59 | 0.66 | 0.35 | n/a | n/a | n/a |
| 2. + 55 clean desks | n-seg (8) | 237 / 81 | 0.80 | 0.55 | 0.70 | 0.35 | 71 / 83 | 28 / 28 | 1 / 23 |
| 3. bigger model | s-seg (4) | 237 / 81 | 0.72 | 0.54 | 0.62 | 0.33 | 70 / 83 | 28 / 28 | 0 / 23 |
| 4. + 300 synth photos | s-seg (4) | 537 / 81 | 0.77 | 0.60 | 0.69 | 0.38 | 70 / 83 | 28 / 28 | 3 / 23 |

mAP50 per camera (phone / webcam): run 2 0.74 / 0.63, run 3 0.65 / 0.59, run 4 0.72 / 0.64.
Only 9 webcam test photos, so the webcam numbers are rough.

Reading:
- mAP judges how exactly the outline is traced; ash has no clear edge, so it stays low.
- The robot scores (`robot_metrics.py`) match the job better: 86 % of ash patches were touched by a
  prediction, every test photo with ash got at least one hit, and 1 of 23 clean desks got a
  false alarm.
- The 23 clean desks are the val clean group (`clean-01`). The model never trained on them, but val
  picks `best.pt`, so the false-alarm count is a little optimistic. A clean group used only for this
  score would fix that.
- Runs 2 to 4 are within noise of each other on 28 test photos: a bigger model and synthetic photos
  did not clearly help. Synth gave the best mAP50-95 but 3 false alarms instead of 0 or 1.
- Pick for now: run 2 (n-seg), the smallest model with the same robot scores.
- All ash photos come from one day, so nothing is proven yet about other light or another day.
  More real photos (night, other light) will help more than a bigger model.

### Live webcam photos (run 5)

The test set grew to 61 photos: the 28 above plus `test-01`, 33 photos from the real webcam on the desk
(`Dataset Live Webcam/test-01`, locked to test). Run 2 was re-scored on this bigger test set (`--eval-only`),
then run 5 trained with the live sessions added: `day-01` to train, `val-01` to val (train 353 / val 123).

| Test part | Run 2 mAP50 | Run 5 mAP50 | Run 2 patches | Run 5 patches | Run 2 photos | Run 5 photos |
|---|---|---|---|---|---|---|
| all (61) | 0.48 | 0.55 | 97 / 174 | 122 / 174 | 52 / 61 | 61 / 61 |
| phone (19) | 0.74 | 0.67 | 46 / 54 | 42 / 54 | 19 / 19 | 19 / 19 |
| old webcam (9) | 0.63 | 0.59 | 25 / 29 | 26 / 29 | 9 / 9 | 9 / 9 |
| **live webcam (33)** | **0.38** | **0.49** | **26 / 91** | **54 / 91** | **24 / 33** | **33 / 33** |

False alarms on the 32 val clean desks: run 2 1, run 5 0. Live mask precision / recall: run 2 0.93 / 0.27,
run 5 0.97 / 0.37.

Reading:
- One live session roughly doubled the live patches found (26 → 54) and every live photo with ash now gets a hit.
  The domain gap is real, and real camera photos close it faster than anything else tried so far.
- Precision stays very high and recall stays low: the model is careful. A lower confidence threshold
  (tuned on val) should trade a little precision for more recall.
- Phone scores dropped a little (46 → 42 patches). With 19 phone test photos that is near noise, but watch it.
- Pick for now: run 5 (`runs/train-yolo11n-seg-live`), the robot's camera is the one that matters.

### Confidence threshold (run 5, val)

`python tune_conf.py ash-webcam --run train-yolo11n-seg-live`, on 91 val photos with ash and 32 clean desks:

| conf | Patches found | Photos found | False alarms |
|---|---|---|---|
| 0.05 | 210 / 248 (85 %) | 90 / 90 | 2 / 32 |
| 0.15 | 207 / 248 (83 %) | 90 / 90 | 2 / 32 |
| 0.20 | 205 / 248 (83 %) | 89 / 90 | 0 / 32 |
| **0.25** (default) | 204 / 248 (82 %) | 89 / 90 | 0 / 32 |
| 0.30 | 203 / 248 (82 %) | 89 / 90 | 0 / 32 |

Reading: the curve is flat. Going from 0.25 down to 0.05 finds only 6 more patches and adds 2 false alarms.
The missed patches are not weak guesses under the threshold; the model does not see them at all.
So conf stays at 0.25, and the way to more recall is more real webcam photos, not a lower threshold.
