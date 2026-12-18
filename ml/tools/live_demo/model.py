"""The model side of the live demo: predict on the newest frame in a thread, and draw outlines on a frame.

Where it sits
-------------
    CameraSource.newest() ─▶ ModelThread (YOLO predict) ─▶ newest() ─▶ window draws with draw()
                                        └─▶ Report.log_prediction (every prediction)

Why a thread: the window must never wait for the model (repo rule: no inference on the UI thread). On the
laptop's CPU one prediction takes ~200 ms; the video keeps the camera's speed and the outlines follow at the
model's speed. Only the newest frame is predicted, so the model always looks at "now", never a backlog.
"""
import threading
import time

import cv2
import numpy as np

ACCENT = (59, 162, 233)   # BGR of the annotator's filter-tip orange #e9a23b, so both tools look alike


class ModelThread(threading.Thread):
    """Predicts on the newest camera frame while a report is set (= while recording); idle otherwise.
    conf and imgsz can be changed while it runs: they are read once per prediction."""

    def __init__(self, yolo, camera, conf, imgsz):
        super().__init__(daemon=True)
        self.yolo, self.camera, self.report = yolo, camera, None
        self.conf, self.imgsz = conf, imgsz
        self.outlines, self.fps, self.running = [], 0.0, True
        self.lock = threading.Lock()

    def run(self):
        seen = 0
        while self.running:
            report = self.report   # one read: Stop may set it to None mid-loop
            frame_id, frame = self.camera.newest()
            if report is None or frame is None or frame_id == seen:
                time.sleep(0.005)   # not recording, or no new frame: do not predict the same frame twice
                continue
            conf, imgsz = self.conf, self.imgsz
            start = time.perf_counter()
            result = self.yolo.predict(frame, imgsz=imgsz, conf=conf, verbose=False)[0]
            seconds = time.perf_counter() - start
            outlines = []
            if result.masks is not None:   # masks.xy is already in frame pixels
                outlines = list(zip(result.masks.xy, result.boxes.conf.tolist()))
            report.log_prediction([c for _, c in outlines], seconds, conf, imgsz)
            with self.lock:
                self.outlines, self.fps = outlines, 1 / seconds
            seen = frame_id

    def newest(self):
        """→ (outlines [(points, confidence)], model fps)."""
        with self.lock:
            return self.outlines, self.fps

    def clear(self):
        """Forget the last outlines and fps (after Stop, or a camera switch, they describe another picture)."""
        with self.lock:
            self.outlines, self.fps = [], 0.0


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


def is_almost_black(frame, limit=12):
    """True when the picture is nearly black (lens cover, IR camera, dark room). Samples every 16th pixel:
    the answer is the same and it costs ~0.1 ms instead of ~5 ms on a 1080p frame."""
    return float(frame[::16, ::16].mean()) < limit


def device_name():
    """GPU name, or CPU: model fps only means something next to the hardware."""
    import torch
    return torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU"
