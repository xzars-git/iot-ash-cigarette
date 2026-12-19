# The ash-webcam model in use

Put the model the server and the live demo use here: `model-ash-detector.pt` (6 MB, git-ignored like every `.pt`).

Why a fixed folder: training runs live in `runs/<name>/weights/` (also git-ignored) and change with every run.
This folder is the one place every PC looks, so copying one file is the whole setup.

- Where it comes from: run 5, `runs/train-yolo11n-seg-live/weights/model-ash-detector.pt` on the training PC.
- On another PC (the webcam laptop): copy that file here, by flash drive or Google Drive.
- The server finds it here by default (`ASH_WEIGHTS` overrides). The live demo: `--weights ../ash-webcam/model/model-ash-detector.pt`.
- A new model: copy the new run's file over this one, then note the run in `docs/progress-log.md`.
