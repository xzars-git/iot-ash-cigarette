# Detail: training pipeline (prelabel, train, synth, robot_metrics)

## Import graph today

```
annotator.store, annotator.yolo, annotator.geometry
        ▲
prelabel.py  ── defines kept_rows, _link, build_dataset, WEIGHTS (shared) + its own split
        ▲
train.py     ── imports kept_rows, _link, build_dataset, WEIGHTS from prelabel; defines the locked split
        ▲
synth.py     ── imports kept_rows from prelabel, load_or_make_split from train
```

The import arrows go from the main tool (`train`) into a side tool (`prelabel`). The layering is backwards.

## <a id="f1"></a>F1: Extract `dataset.py`

Proposed shape (behavior unchanged):

```
dataset.py   kept_rows(model)                       rows with keep=1
             read_split(model) -> {group: split}    read-only
             assign_new_groups(model, rows)         writes split.csv, never assigns test
             labeled_by_split(model, rows, split)
             link(src, dst)                         public, no leading underscore
             build_dataset(model, labeled, name, val="val") -> data.yaml
prelabel.py  train + predict suggestions only
train.py     train + evaluate + print
synth.py     cut + compose + write
```

The result: three scripts that each do one thing, one module that owns "what is in the dataset",
and no imports of private names.

## <a id="f2"></a>F2: `load_or_make_split` writes on every call

`train.py:51-66`: the function always opens `split.csv` with mode `"w"` and rewrites it. `synth.py:121`
calls it only to read. Today this is idempotent, because the same content is written back. The risk
comes later: if `assign_groups` changes, simply running `synth.py` would change the locked test set
without anyone noticing.

## <a id="f3"></a>F3: Second split policy in prelabel

`prelabel.py:44-57` `split_rows`: every 5th burst group goes to val (`VAL_EVERY = 5`), plus a fallback that borrows
one train photo as val. This was right while labels were sparse. Now all 291 ash photos are labeled, so
`todo` is empty for ash photos, and the tool's main output (suggestions) has no input left. Two options:

- Reuse the locked split (`read_split`) and delete `split_rows` and `VAL_EVERY`.
- Keep prelabel only for a future new photo session, and say so in its docstring.

## <a id="f4"></a>F4: YAML by string replace

`train.py:88`:
`data_yaml.read_text().replace("val: images/val", f"val: images/{folder}")`.
`build_dataset` writes the YAML lines as `f"{split}: images/{split}"`, so this works today. If the
format changes (for example, a path prefix or Windows separators), `replace` returns the text unchanged,
and evaluation runs on val while the output still prints the folder name. Give `build_dataset` a `val=`
parameter (or a small `write_yaml(out, train, val)` function) so each evaluation writes its own YAML from data, not text.

## <a id="f5"></a>F5: Which clean photos count as unseen

`split.csv`: `clean-01,val` and `clean-02,train`. `train.py:104` uses
`split[r["group"]] != "train"`, which means the 23 photos of `clean-01`. Ultralytics picks `best.pt` by val
fitness, and val includes these photos as background images (they lower precision when the model fires on them).
So the "false alarms on unseen clean desks" count has a small selection bias. The fix is cheap: call it
"clean val desks" in the README, or take the next clean photo session as a test-only clean group.

## <a id="f6"></a>F6: Missing test for the split lock

Suggested test (behavior, not implementation):

1. Make a temp model folder with a `split.csv` that holds groups A (train), B (val) and C (test).
2. Call the split function with rows for A, B, C and a new group D.
3. Assert that A, B and C keep their splits, and that D is not `test`.

This is the invariant that makes the 4-run comparison table trustworthy.

## Checked and fine

- `synth.py`: patches come only from train photos. The pasted labels move with their pixels (`transform`
  is unit-tested). The no-overlap rule keeps "one shape per cluster". The synth photos go only to train (`add_synth`).
- `robot_metrics.py`: a pure core (`patches_found`) is tested. Masks are compared at 1/4 scale, and the comment explains
  why. The model is only called at the edge.
- `prelabel.to_paths`: the docstring explains the bridge-line bug and why its own contours are used. This is a good root-cause fix.
- `train.py` has a why-comment on the removed `cache="ram"`, so the next reader will not add it back.
