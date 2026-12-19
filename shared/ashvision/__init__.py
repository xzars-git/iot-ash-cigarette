"""ashvision: small, pure vision helpers that both the live demo (ml/tools) and the server need.

Modules:
    scene.py    small_gray, change_fraction: is the picture still, is it new (live demo auto save, server still check)
    patches.py  patches_from_result (YOLO result → outlines), is_almost_black (wrong camera / lens cover)

Why a package and not a copy: the blueprint's rule that shared code is moved, never copied, so a fix lands once.
Install once, from the repo root:  python -m pip install -e shared
"""
