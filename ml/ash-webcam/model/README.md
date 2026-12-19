# The ash-webcam model in use

`model-ash-detector.pt` (6 MB) is the model the server and the live demo use. It is **in git** (the only `.pt` that is:
see the exception in `.gitignore`), so `git pull` brings it to every PC.

Why a fixed folder: training runs live in `runs/<name>/weights/` (git-ignored, large, one per run). This folder is the
one place every tool looks, so nothing needs a path setting.

- Now: run 5 (`runs/train-yolo11n-seg-live`), see `docs/progress-log.md`.
- The server finds it here by default (`ASH_WEIGHTS` overrides). The live demo: `--weights ../ash-webcam/model/model-ash-detector.pt`.
- A new model: copy the new run's weights over this file, commit it, and note the run in `docs/progress-log.md`.
