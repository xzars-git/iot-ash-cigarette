# ml/tools code quality review (2026-12-17)

Scope: everything in `ml/tools` (annotator, dedupe, prelabel, train, synth, robot_metrics, tests).
Checked against the repo rules in `CLAUDE.md` and the installed skill principles: Karpathy (simple,
surgical, goal-driven), pstack (laziness protocol, boundary discipline, fix root causes, test
behavior), Matt Pocock (deep modules, clear seams) and gstack (review before ship).
Report only: no code was changed.

## Verdict

**Healthy, with one structural problem worth fixing before the next feature.** The
rules that can be measured all pass. No file is over 300 lines (the largest is
`canvas/view.py` at 283). No function is over 40 lines. Every module has a docstring. All 23
tests pass. The annotator has a clean layered structure that the README documents.

The weak spot is the training pipeline (`prelabel.py`, `train.py`, `synth.py`). It grew one script
at a time, and the shared dataset logic ended up living inside `prelabel.py`, where it does not belong.
That causes most of the findings below.

## Findings, most important first

**1. The shared dataset code lives in the wrong module.** `train.py` imports `kept_rows`,
`build_dataset`, `WEIGHTS` and even the private `_link` from `prelabel.py`, and `synth.py` imports
from both `prelabel.py` and `train.py`. `prelabel.py` is a tool for one job, label suggestions, but it
has become the de facto dataset library. The real concepts (kept rows, the locked split,
building a YOLO folder) belong in one `dataset.py` module. Then `prelabel`, `train` and `synth` become thin
scripts that all import from it. This is the "code judo" move: no new behavior, and the import
tangle disappears. Details: [01_pipeline.md](01_pipeline.md#f1).

**2. Reading the split also writes it.** `load_or_make_split` rewrites `data/split.csv` every
time it is called, and `synth.py` calls it only to *read* the split. Today the rewrite produces
the same file, so nothing breaks. But a script that is meant to only read now has a write side
effect on the one file whose whole purpose is to stay locked. Separate the two: `read_split()` that only
reads, and `assign_new_groups()` that writes, called only by `train.py`. Details:
[01_pipeline.md](01_pipeline.md#f2).

**3. Two split policies.** `prelabel.split_rows` uses its own rule (every 5th burst group goes to
val), while `train.py` has the real, locked 70/20/10 split. Now that all photos are labeled,
prelabel's rule only adds a second idea a reader has to keep in their head. It should reuse the locked split, or
the prelabel tool should be retired now that its job is done. Details: [01_pipeline.md](01_pipeline.md#f3).

**4. `evaluate()` edits YAML by string replacement.** It makes a per-folder YAML by replacing the text
`"val: images/val"`. If `build_dataset` ever writes that line differently, the replace silently
does nothing, and every "test" score is really a val score, with no error. `build_dataset`
should take the val folder as a parameter and write the YAML itself. Details:
[01_pipeline.md](01_pipeline.md#f4).

**5. "Unseen clean desks" are the val clean photos.** The false-alarm count uses clean photos with
split != train, which is `clean-01` (val). Val chooses `best.pt` (early stopping and the best
epoch), so these photos are not fully unseen. The model was never trained on them, but they
influenced which weights were kept. This is a measurement honesty issue, not a code bug. Name
it correctly in the README, or hold back a clean group that only the robot metrics use.
Details: [01_pipeline.md](01_pipeline.md#f5).

**6. The most important invariant has no test.** "The test set is locked, and new groups never
go to test" is the reason `split.csv` exists, yet `assign_groups` and `load_or_make_split` have no
test. `synth.transform` and `robot_metrics.patches_found` are tested, which is good. One small
test that adds a new group to an existing split and checks that it never lands in test would guard the
whole comparison table. Details: [01_pipeline.md](01_pipeline.md#f6).

**7. The docs are behind the code.** `ml/tools/README.md`:
- The train row is stale: it still says it "trains YOLO11n-seg into runs/train/".
- A blank line breaks the Run table, so the train row renders as loose text.
- There are no rows for `synth.py` and `robot_metrics.py`.
- It says PySide6 is "the only dependency".

`requirements.txt` lists only PySide6, but training needs `ultralytics`, `opencv` and `numpy`. A
new engineer following the README cannot run training. Details:
[02_annotator_and_docs.md](02_annotator_and_docs.md#docs).

**8. Missing docstrings on public items (repo rule 3).** There are about 60 public functions and classes
without one, mostly Qt event overrides (`mousePressEvent`, `paintEvent`) and the main classes
`Canvas`, `PenTool`, `MainWindow`. Qt overrides are self-explanatory and can be exempt, but the
main classes and the `main()` of each script should have one. Details:
[02_annotator_and_docs.md](02_annotator_and_docs.md#docstrings).

## Smaller notes

- `robot_metrics.score_test_photos` returns a 4-tuple built from `totals[0..3]`. A small
  `NamedTuple` would make the call site in `train.py` self-explanatory.
- `conf=0.25` is repeated in `prelabel.py` and `robot_metrics.py`.
- There is a stray `yolo11n.pt` (5.4 MB) and a `runs/` folder in `ml/tools/`. Both are git-ignored, but they are
  clutter next to `weights/`.

## Suggested order

1. Fix the README, `requirements.txt` and the "unseen" wording (finding 7, then 5). This is docs only and safe.
2. Add the split-lock test (finding 6). It must pass before any refactor.
3. Extract `dataset.py`, with a read-only `read_split`, and pass the val folder to
   `build_dataset` (findings 1, 2, 4). Run the tests and `train.py --eval-only` on one run, and check that
   the scores are unchanged.
4. Decide whether prelabel stays (finding 3).
5. Add docstrings to the main classes and scripts (finding 8).

## Status (same day)

Fixed: findings 1-8 and the NamedTuple note. The new module is `dataset.py`. `load_split` writes only when new
groups appear, `write_yaml` replaces the string edit, prelabel uses the locked split, and
`tests/test_dataset.py` guards the lock (it was checked to fail when the lock is removed). For finding 5, the
README now names the clean desks as the val group. Verified: 25 tests OK, `split.csv` unchanged, and
`train.py --eval-only` on run 2 reproduces the README numbers exactly (mAP50 0.70, 71/83, 28/28, 1/23).
Open: the stray `ml/tools/yolo11n.pt` and `ml/tools/runs/` are left for the owner to delete.

## Detail files

- [01_pipeline.md](01_pipeline.md): prelabel, train, synth, robot_metrics
- [02_annotator_and_docs.md](02_annotator_and_docs.md): annotator, measurements, docs
