# Detail: annotator, measurements, docs

## Measurements

Measured with an `ast` script that counts file lines, function lines and missing docstrings. The test suite
was run with `python -m unittest discover -s tests -t .` (23 tests, OK).

| Rule (CLAUDE.md) | Result |
|---|---|
| Files ≤ 300 lines | Pass. Largest: `canvas/view.py` 283, `ui/main_window.py` 259, `canvas/pen_tool.py` 232 |
| Functions ≤ 40 lines | Pass. None over 40 |
| Module docstring | Pass, except `tests/__init__.py` (an empty marker, fine) |
| Docstring on every public class/function | About 60 missing, see below |
| Separation of concerns | The annotator passes (pure `geometry`/`yolo`, disk in `store`, Qt in `ui`/`canvas`). The pipeline does not, see 01 F1 |
| No UI-thread blocking | Pass. `ui/image_loader.py` decodes on a `QThreadPool` and drops stale results by request id |

`view.py` at 283 lines is the one to watch. The next canvas feature should go into a new module, not into `view.py`.

## <a id="docstrings"></a>Missing docstrings

Worth adding (main types and entry points):

- `canvas/view.py` `Canvas`, `canvas/pen_tool.py` `PenTool`, `ui/main_window.py` `MainWindow`
- `ui/image_loader.py` `ImageLoader`, `ui/film_strip.py` `FilmStrip`, `ui/sweep.py` `SweepOverlay`
- `main()` in `dedupe.py`, `prelabel.py`, `train.py`, `synth.py`, `annotator/app.py`
- `prelabel.kept_rows` (moves to `dataset.py` anyway)

Fine to exempt: Qt event overrides (`paintEvent`, `mousePressEvent`, `keyPressEvent`, and so on), `setUp` and
`tearDown`, one-line path helpers in `store.py` whose names say everything (`label_path`, `shapes_path`).
If you agree, write that exemption into CLAUDE.md, so the rule and the code agree.

## <a id="docs"></a>Docs out of date

`ml/tools/README.md`:

1. The Run table has a blank line before the `train` row, so the row renders as plain text.
2. The `train` row says "trains YOLO11n-seg at 1280 px into `runs/train/`". It now trains any `--weights` into
   `runs/train-<weights>[-synth]/`, with `--batch`, `--synth` and `--eval-only`, and prints robot metrics.
3. There are no rows for `synth.py` and `robot_metrics.py`.
4. The tests row lists "geometry, YOLO text, label files, dedupe". It is missing robot_metrics and synth.
5. The Setup section says PySide6 is "the only dependency". `requirements.txt` has only `PySide6==6.12.1`.
   Training and prelabel need `ultralytics` (which brings `torch`, `opencv-python` and `numpy`). Add a second file,
   `requirements-train.txt`, or a section, so the annotator stays light.
