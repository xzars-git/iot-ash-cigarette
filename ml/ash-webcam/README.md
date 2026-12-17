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
