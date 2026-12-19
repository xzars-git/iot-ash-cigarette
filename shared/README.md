# shared: the `ashvision` package

Small, pure vision helpers used by both `ml/tools` (live demo) and `server` (vision service). They are moved here,
not copied, so a fix lands in one place.

| Module | Has |
|---|---|
| `ashvision/scene.py` | `small_gray`, `change_fraction`: is the picture still / new |
| `ashvision/patches.py` | `patches_from_result` (YOLO result → outlines), `is_almost_black` |

Install once, from the repo root (in your own terminal):

```
python -m pip install -e shared
```

`-e` means "editable": the code is used from this folder, so a `git pull` updates it with no reinstall.

Tests: `python -m unittest discover -s shared/tests -t shared`
