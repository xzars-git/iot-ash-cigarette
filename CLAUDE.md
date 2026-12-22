# Coding rules for this repo

The owner is learning; code must explain itself to a new engineer. These rules apply to every change.

## 1. Architecture and modularity
- **Separation of concerns.** Keep UI/view, state, business logic, data/storage and AI/model inference in separate modules.
  Never pile everything into one big file.
- **File size: 200-300 lines max.** When a file passes that, stop adding features and propose a refactor into sub-modules.
- **Single responsibility.** One main job per function or class. Functions under ~30-40 lines.

## 2. Efficiency and performance
- Pick time- and memory-efficient algorithms. No needless nested loops over images, matrices or tensors.
- Manage resources: free image buffers, dispose controllers/streams, no leaks during real-time inference.
- **Never block the UI/main thread** with heavy work (image decode, file export, dataset builds, model inference).
  Use a worker thread, isolate or background task.

## 3. Clean code and documentation
- Descriptive, consistent names. No confusing abbreviations.
- **Every module starts with a docstring**: what it is for, where it sits in the architecture, and how data flows through it.
- **Docstrings on every public class and function**: purpose, inputs/outputs, and *why* it works this way.
  Exempt: Qt event overrides (`paintEvent`, `mousePressEvent`, ...), test methods, and one-line helpers whose name says it all.
- **Comments explain why, not what**: the reason behind a formula (coordinate conversions, tensor pre-processing),
  a trade-off, or a bug it prevents.
- Keep docs next to the code current: README per folder (setup, how to run), DESIGN/architecture notes for decisions.
- **No truncated code** when showing changes: write the full, runnable section, never `# ... existing code ...`.
- **Progress log.** After each finished piece of work, add or update its entry in `docs/progress-log.md`:
  Plan, Actual (with commit hashes), Result (numbers), Drift (why actual differed), Next.

## Project map
- `docs/` plan, architecture, shopping list, visuals (HTML)
- `references/` offline datasheets and pinouts
- `ml/<model>/` one folder per model (data, labels, config)
- `server/` PC server (FastAPI + MQTT + SQLite). Setup and run: `server/README.md`. APIs and data: `docs/backend-api.md`
- `contracts/asyncapi.yaml` MQTT contract between server and robot (source of truth)
- `firmware/iot-ash/` the ESP32-S3 program (PlatformIO, C++): today the MQ-135 gas sensor + Wi-Fi + LED + gas-alarm replay video (camera) learning project; the robot firmware grows from it. Pin map: `docs/pin-map.md`. Setup, wiring and the PlatformIO folder guide: `firmware/iot-ash/README.md`
- `shared/` the `ashvision` package (pixel maths used by server and ml tools): `pip install -e shared`
- `web/` the web app (React + TS + Vite): Live AR view + How it works (3D) + Build guide (blueprint of where each part goes) + Records + Deck (interview slides) (`?demo` runs without a server); design: `web/DESIGN.md`. Setup: `web/README.md`, plan: `docs/web-app-plan.md`
- `models/robot/` the 3D robot, built by a Blender script from the shopping list → `web/public/models/robot.glb`. Build: `models/robot/README.md`
- `models/world/` the How it works props (desk, C615 on its arm, PC, monitor, router) → `web/public/models/world.glb`. Build: `models/world/README.md`
- `ml/tools/` shared tools: dedupe, annotator (PySide6), tests. Setup: `ml/tools/README.md`
