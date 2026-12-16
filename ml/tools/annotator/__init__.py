"""Ash Sweeper annotator: a local PySide6 app to label photos for every model in ml/.

Layers (each only imports the ones below it):

    app.py            entry point
    ui/               window, panels, flow control        (Qt widgets)
    canvas/           drawing surface and the pen tool    (Qt graphics)
    store.py          files on disk: configs, manifest, JSON + YOLO labels
    yolo.py           YOLO label text format               (pure)
    geometry.py       Bezier paths, flattening, hit-tests  (pure)
    theme.py          colours, fonts, stylesheet

Design decisions and UX sources: DESIGN.md. Setup and usage: ../README.md.
"""
