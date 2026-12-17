# ML

One folder per model. Shared scripts live in `tools/`.

| Model | Camera | Job | Status |
|---|---|---|---|
| [ash-webcam](ash-webcam/) | Webcam above the monitor + phone photos (one model for both) | Find ash on the whole desk so the PC can send the robot there | 291 photos labeled, training |
| [ash-robotcam](ash-robotcam/) | ESP32-S3 camera on the robot | Confirm the spot is clean after sweeping | No data yet |

Add a new model by copying one model folder.

## Layout of a model folder

```
<model>/
├── data/
│   ├── manifest.csv   # git: file, view, group, burst_of, keep, split
│   ├── labels/        # git: YOLO .txt, one per image
│   └── processed/     # git-ignored: hardlinks to raw photos in YOLO layout
├── data.yaml          # git: YOLO dataset config
└── runs/              # git-ignored: training output, weights
```

Raw photos stay read-only outside git, in `Dataset Cigarattes Ash/`.
Pipeline: raw → manifest → dedupe → label → split → train → evaluate. See `docs/architecture.md`.
