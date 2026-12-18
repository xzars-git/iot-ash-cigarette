# localization: Phase 5, where the robot is on the desk

Plan: [docs/ash-sweeper-plan.md](../docs/ash-sweeper-plan.md), section 1a. Done when a marker on a box moved by hand
is located with less than 3 cm error.

## Print (once)

`python localization/print_targets.py` writes the two sheets to `localization/print/` (PDF to print, PNG to preview):

| Sheet | What | Print notes |
|---|---|---|
| `chessboard_A4.pdf` | 10 × 7 squares of 25 mm (OpenCV looks for the 9 × 6 inner corners) | A4 landscape, **actual size / 100 %**, tape flat on cardboard so it cannot bend |
| `aruco_id7_A4.pdf` | ArUco `DICT_4X4_50`, ID 7, black square 80 mm | A4, **actual size / 100 %**, matte paper, cut on the dashed line (keeps a 10 mm white border) |

After printing, measure the 100 mm line on each sheet. If it is not 100 mm, the printer scaled the page:
print again with "Actual size" (not "Fit to page"). The sizes are written into the code, so a scaled print
makes every distance wrong by the same factor.

Checked on the 300 dpi previews: OpenCV finds all 9 × 6 corners, squares measure 25.00 mm, the marker reads
as ID 7 with an 80 mm side.

## Calibration photos and the tool

~20 webcam photos of the chessboard: near and far, centre and every corner of the picture, tilted
left, right, forward and back. The whole board must be in each photo. Then run `server/tools/calibrate.py`;
steps in [server/README.md](../server/README.md#lens-calibration-phase-5-once-per-webcam-and-resolution).
The localization code itself is `server/ashserver/vision/localize.py`.
