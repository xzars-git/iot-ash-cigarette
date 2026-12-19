"""The ash model: YOLO run 5 on one frame → ash outlines in frame pixels.

Where it sits
-------------
    service.measure() (vision worker thread) ─▶ Detector.predict(frame) ─▶ [(points px, confidence)]

Why the import is inside __init__: ultralytics pulls in torch (seconds, ~1 GB). The server imports this module
only when vision is switched on (ASH_VISION=1), and tests use a fake detector, so they never pay for it.
"""
from ashvision.patches import patches_from_result


class Detector:
    """One loaded model. Not thread-safe: the service calls it from its single worker thread only."""

    def __init__(self, weights, conf=0.25, imgsz=1280):
        """conf 0.25: the best on val (ml/tools/tune_conf.py). imgsz 1280: the size the model was trained at."""
        from ultralytics import YOLO
        self.yolo, self.conf, self.imgsz = YOLO(str(weights)), conf, imgsz

    def predict(self, frame):
        """BGR frame → [(Nx2 outline points in frame pixels, confidence)]."""
        result = self.yolo.predict(frame, imgsz=self.imgsz, conf=self.conf, verbose=False)[0]
        return patches_from_result(result)
