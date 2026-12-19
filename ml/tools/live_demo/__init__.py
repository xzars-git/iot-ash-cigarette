"""Live demo: one webcam window to test the ash model (with a report to send back) and to collect every photo set
(ash photos, chessboard for lens calibration, ArUco marker check).

Modules (each imports only the ones below it):

    __main__.py  options, load the model, start Qt and the window
    window.py    DemoWindow: purpose switch; wires camera, model thread, report and collector to the panels
    panels.py    layout only (top bar, picture stage, side panel with the Test page), annotator theme
    collect_panel.py  layout of the Collect page (session, split, spot, auto, stillness, save)
    widgets.py   layout helpers both pages share (padded rows, segment buttons, style state)
    collector.py Collector: settle check, save on a writer thread, session notes
    camera.py    Qt Multimedia camera: names, modes (size, fps, format), pick_mode, newest frame as BGR numpy
    model.py     ModelThread (predict on the newest frame) and draw() (outlines on a frame)
    report.py    test report (log.csv, snapshots, summary, zip) and save_raw (frames to label)
    settle.py    SettleDetector: when a scene is still and new (pure)
    collect.py   purposes, photo folders and names, sessions (pure)

Design and states: DESIGN.md. Run from ml/tools:  python -m live_demo ash-webcam [--weights best.pt]
"""
