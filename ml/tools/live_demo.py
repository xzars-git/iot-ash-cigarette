"""Live demo: run a trained ash model on the webcam and draw what it finds, in real time.

Where it sits
-------------
    webcam ─▶ CameraThread (keeps only the newest frame)
                   │
                   ├─▶ ModelThread: YOLO predict ─▶ newest outlines + model fps
                   │
                   └─▶ DemoWindow (Qt timer): newest frame + newest outlines + both fps

Why two threads: the window must never wait for the model (repo rule: no inference on the UI thread).
The video stays smooth at camera speed, and the outlines update at model speed. Keeping only the newest
frame means the model always sees "now", never a queue of old frames.

Keys: S saves the raw frame (no drawing) into the live photo folder, session `misses-<date>`, so a patch the
model missed can be labeled and trained on later. Q or Esc quits.

Every run also writes a test report (demo_report.py): log.csv, annotated snapshots and summary.txt in
ml/<model>/demo-reports/<date_time>/, zipped on quit so it can be sent as one file.

Usage (from ml/tools):  python live_demo.py ash-webcam --run train-yolo11n-seg-live   (training PC)
                        python live_demo.py ash-webcam --weights best.pt              (laptop, copied weights)
                        [--camera 0] [--conf 0.25] [--imgsz 1280]
"""
import argparse
import json
import threading
import time
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import QApplication, QLabel

from annotator.store import ROOT, list_models
from demo_report import Report, new_report_folder

ACCENT = (59, 162, 233)   # BGR of the annotator's filter-tip orange #e9a23b, so both tools look alike
WINDOW = "Ash Sweeper live demo"


class CameraThread(threading.Thread):
    """Reads the webcam as fast as it delivers and keeps only the newest frame."""

    def __init__(self, index):
        super().__init__(daemon=True)
        self.capture = cv2.VideoCapture(index, cv2.CAP_DSHOW)   # DirectShow opens in ~1 s on Windows, MSMF ~5 s
        self.capture.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)       # ask high; the camera picks its nearest mode
        self.capture.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)
        self.frame, self.frame_id, self.running = None, 0, self.capture.isOpened()
        self.lock = threading.Lock()

    def run(self):
        while self.running:
            ok, frame = self.capture.read()
            if not ok:
                self.running = False   # unplugged or busy: let the main loop end cleanly
                break
            with self.lock:
                self.frame, self.frame_id = frame, self.frame_id + 1
        self.capture.release()

    def newest(self):
        """→ (frame id, frame) or (0, None) before the first frame."""
        with self.lock:
            return self.frame_id, self.frame


class ModelThread(threading.Thread):
    """Predicts on the newest camera frame in a loop; the window reads the newest result."""

    def __init__(self, yolo, camera, imgsz, conf, report):
        super().__init__(daemon=True)
        self.yolo, self.camera, self.imgsz, self.conf, self.report = yolo, camera, imgsz, conf, report
        self.outlines, self.fps, self.running = [], 0.0, True
        self.lock = threading.Lock()

    def run(self):
        seen = 0
        while self.running and self.camera.running:
            frame_id, frame = self.camera.newest()
            if frame is None or frame_id == seen:
                time.sleep(0.005)   # no new frame yet; do not predict the same frame twice
                continue
            start = time.perf_counter()
            result = self.yolo.predict(frame, imgsz=self.imgsz, conf=self.conf, verbose=False)[0]
            seconds = time.perf_counter() - start
            outlines = []
            if result.masks is not None:   # masks.xy is already in frame pixels
                outlines = list(zip(result.masks.xy, result.boxes.conf.tolist()))
            self.report.log_prediction([conf for _, conf in outlines], seconds)
            with self.lock:
                self.outlines, self.fps = outlines, 1 / seconds
            seen = frame_id

    def newest(self):
        with self.lock:
            return self.outlines, self.fps


def draw(frame, outlines, lines):
    """Copy of frame with each outline (filled 35 %, edged, confidence tag) and text lines top-left.
    outlines: [(Nx2 points in frame pixels, confidence)]. Pure, so it is tested without a camera."""
    scale = max(frame.shape[1] / 1280, 0.5)   # text sized for a 1280 px frame, grown with bigger cameras
    polygons = [(np.round(points).astype(np.int32), conf) for points, conf in outlines if len(points) >= 3]
    fill = frame.copy()
    for polygon, _ in polygons:
        cv2.fillPoly(fill, [polygon], ACCENT)
    shown = cv2.addWeighted(fill, 0.35, frame, 0.65, 0)
    # edges and tags after the blend, so they stay full strength
    for polygon, conf in polygons:
        cv2.polylines(shown, [polygon], True, ACCENT, max(round(2 * scale), 1), cv2.LINE_AA)
        x, y = polygon[polygon[:, 1].argmin()]   # the outline's top point, so the tag touches its own patch
        outlined_text(shown, f"{conf:.2f}", (int(x), max(int(y) - round(6 * scale), round(16 * scale))), 0.5 * scale,
                      ACCENT)
    for i, text in enumerate(lines):
        outlined_text(shown, text, (round(12 * scale), round((26 + 26 * i) * scale)), 0.6 * scale, (255, 255, 255))
    return shown


def outlined_text(image, text, origin, size, color):
    """Text with a dark edge, so it reads on a light desk and a dark monitor alike."""
    thickness = max(round(size * 2), 1)
    cv2.putText(image, text, origin, cv2.FONT_HERSHEY_SIMPLEX, size, (0, 0, 0), thickness + 3, cv2.LINE_AA)
    cv2.putText(image, text, origin, cv2.FONT_HERSHEY_SIMPLEX, size, color, thickness, cv2.LINE_AA)


def save_raw(model, frame):
    """Write the frame as live/misses-<date>/CAP_<time>.jpg (the capture page's naming, so dedupe groups it).
    → path, or None when a photo with this second's name already exists (never overwrite)."""
    live = json.loads((model.dir / "model.json").read_text(encoding="utf-8"))["raw_dirs"]["live"]
    now = datetime.now()
    path = ROOT / live / f"misses-{now:%Y%m%d}" / f"CAP_{now:%Y%m%d_%H%M%S}.jpg"
    if path.exists():
        return None
    path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(path), frame, [cv2.IMWRITE_JPEG_QUALITY, 95])
    return path


def main():
    """Open the camera and the model, then show frames until Q or Esc."""
    from ultralytics import YOLO
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("model")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--run", help="run folder in ml/<model>/runs/ (on the training PC)")
    source.add_argument("--weights", help="path to a copied best.pt (on another laptop; runs/ is git-ignored)")
    parser.add_argument("--camera", type=int, default=0, help="camera index (0 = first camera)")
    parser.add_argument("--conf", type=float, default=0.25)   # tune_conf.py: lower finds almost nothing more
    parser.add_argument("--imgsz", type=int, default=1280)    # the size the model trained at
    args = parser.parse_args()
    model = next(m for m in list_models() if m.name == args.model)
    weights = Path(args.weights) if args.weights else model.dir / "runs" / args.run / "weights" / "best.pt"
    if not weights.exists():
        raise SystemExit(f"No weights at {weights}")
    yolo = YOLO(str(weights))
    camera = CameraThread(args.camera)
    if not camera.running:
        raise SystemExit(f"Camera {args.camera} did not open. Try --camera 1, or close apps using it.")
    report = Report(new_report_folder(model.dir), {
        "weights": weights, "conf": args.conf, "imgsz": args.imgsz, "camera": args.camera, "device": device_name()})
    camera.start()
    worker = ModelThread(yolo, camera, args.imgsz, args.conf, report)
    worker.start()
    app = QApplication([])
    window = DemoWindow(model, camera, worker, report, args.run or weights.name)
    window.show()
    app.exec()


def device_name():
    """GPU name, or CPU: the model fps in a report only means something next to the hardware."""
    import torch
    return torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU"


class DemoWindow(QLabel):
    """Shows the newest frame with the newest outlines ~60 times a second; S saves, Q or Esc quits.
    Why Qt and not cv2.imshow: the installed OpenCV is the headless build (no windows); PySide6 is already
    installed for the annotator. A QTimer pulls frames, so the window never waits on the camera or the model."""

    def __init__(self, model, camera, worker, report, run_name):
        super().__init__()
        self.model, self.camera, self.worker, self.report, self.run_name = model, camera, worker, report, run_name
        self.note, self.note_until, self.shown_at, self.video_fps = "", 0.0, time.perf_counter(), 0.0
        self.frame = self.shown = None
        self.frame_id = 0
        self.setWindowTitle(WINDOW)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet("background: #121211;")
        self.setMinimumSize(320, 180)
        self.resize(1280, 720)
        self.timer = QTimer(self, timeout=self.tick)
        self.timer.start(15)

    def tick(self):
        """Draw the newest frame; close when the camera stops."""
        if not self.camera.running:
            self.close()
            return
        frame_id, frame = self.camera.newest()
        if frame is None or frame_id == self.frame_id:
            return   # redraw only on a new camera frame, so "video fps" is the camera's real rate
        self.frame, self.frame_id = frame, frame_id
        outlines, model_fps = self.worker.newest()
        now = time.perf_counter()
        self.video_fps = 0.9 * self.video_fps + 0.1 / max(now - self.shown_at, 1e-3)   # smoothed: readable
        self.shown_at = now
        lines = [f"{self.run_name}  |  ash patches: {len(outlines)}",
                 f"video {self.video_fps:4.1f} fps   model {model_fps:4.1f} fps   {frame.shape[1]}x{frame.shape[0]}",
                 self.note if now < self.note_until else "S save raw frame   Q quit"]
        shown = self.shown = np.ascontiguousarray(draw(frame, outlines, lines))
        if self.report.due():
            self.report.snapshot(shown, "auto")
        image = QImage(shown.data, shown.shape[1], shown.shape[0], shown.strides[0], QImage.Format.Format_BGR888)
        self.setPixmap(QPixmap.fromImage(image).scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio,
                                                       Qt.TransformationMode.SmoothTransformation))

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Q, Qt.Key.Key_Escape):
            self.close()
        elif event.key() == Qt.Key.Key_S and self.frame is not None:
            path = save_raw(self.model, self.frame)
            self.report.snapshot(self.shown, "saved")
            self.note = f"saved {path.parent.name}/{path.name}" if path else "already saved this second"
            self.note_until = time.perf_counter() + 2

    def closeEvent(self, event):
        stopped = not self.camera.running   # the camera ended on its own, not by Q
        self.worker.running = self.camera.running = False
        self.worker.join(timeout=5)   # let the last prediction land in the log before it closes
        size = (self.frame.shape[1], self.frame.shape[0]) if self.frame is not None else (0, 0)
        zipped = self.report.finish(self.video_fps, size)
        print(("Camera stopped giving frames. " if stopped else "") + f"Report: {zipped}  (send this file)")
        super().closeEvent(event)


if __name__ == "__main__":
    main()
