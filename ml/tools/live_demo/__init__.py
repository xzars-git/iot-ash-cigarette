"""Live demo: run a trained ash model on the webcam in real time, with a test report to send back.

Modules (each imports only the ones below it):

    __main__.py  options, load the model, start Qt and the window
    window.py    DemoWindow: wires camera, model thread and report to the panels
    panels.py    layout only (top bar, picture stage, side panel), annotator theme
    camera.py    Qt Multimedia camera: names, modes (size, fps, format), newest frame as BGR numpy
    model.py     ModelThread (predict on the newest frame) and draw() (outlines on a frame)
    report.py    test report (log.csv, snapshots, summary, zip) and save_raw (frames to label)

Design and states: DESIGN.md. Run from ml/tools:  python -m live_demo ash-webcam --weights best.pt
"""
