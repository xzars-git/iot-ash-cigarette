"""UI package: the window around the canvas.

    main_window.py   MainWindow: controller, runs the labeling flow (load → edit → save → next)
    panels.py        layout builders for top bar, side panel and footer (no behaviour)
    film_strip.py    progress strip, one cell per photo
    sweep.py         the Enter transition (broom wipe, or a fade under reduced motion)
    image_loader.py  background photo decoding + prefetch of the next photo
    undo.py          snapshot-based undo/redo command
    shortcuts.py     key bindings and the ? help sheet, from one table
"""
