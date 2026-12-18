"""Files the live demo writes: the test report (to send for review) and raw frames (to label later).

Where it sits
-------------
    ModelThread ──▶ Report.log_prediction ──▶ demo-reports/<run>/log.csv      (one row per prediction)
    window      ──▶ Report.snapshot        ──▶ demo-reports/<run>/snap_*.jpg   (every SNAP_EVERY_S, and on S)
    Export / quit ─▶ Report.export         ──▶ summary.txt + demo-reports/<run>.zip
    S           ──▶ save_raw               ──▶ Dataset Live Webcam/misses-<date>/CAP_*.jpg

Why a zip: the demo runs on the webcam laptop, so its numbers and pictures must travel as one file. The log
holds every prediction, so misses and false alarms can be found later without the video.
"""
import csv
import json
import platform
import shutil
import threading
import time
from datetime import datetime
from pathlib import Path

import cv2

from annotator.store import ROOT

SNAP_EVERY_S = 10   # one annotated picture per 10 s: ~360 per hour, ~50 MB; enough to see what happened
SNAP_WIDTH = 1280   # snapshots are for looking at, not for training, so smaller files are fine


class Report:
    """One demo session's folder: log.csv, snap_*.jpg, summary.txt; export() zips it, any number of times."""

    def __init__(self, folder, settings):
        """folder: new report folder (created). settings: {name: value} for the summary; the window updates it
        when the camera, mode or confidence changes, so the summary shows what was used last."""
        self.folder, self.settings = Path(folder), settings
        self.folder.mkdir(parents=True, exist_ok=True)
        self.start = time.perf_counter()
        self.predictions, self.with_ash, self.model_seconds, self.snaps = 0, 0, 0.0, 0
        self.used = set()   # (conf, imgsz) pairs that produced log rows
        self.last_auto_snap = -SNAP_EVERY_S
        self.lock = threading.Lock()   # the model thread logs, the window thread exports
        self.log_file = open(self.folder / "log.csv", "w", newline="", encoding="utf-8")
        self.log = csv.writer(self.log_file)
        self.log.writerow(["time_s", "patches", "confidences", "model_ms", "conf", "imgsz"])

    def log_prediction(self, confidences, model_seconds, conf, imgsz):
        """Append one prediction: patches, their confidences, model time, and the conf / model size in use
        (they can change while recording, so each row says which setting produced it)."""
        with self.lock:
            if self.log_file.closed:
                return
            self.predictions += 1
            self.with_ash += bool(confidences)
            self.model_seconds += model_seconds
            self.used.add((conf, imgsz))
            self.log.writerow([f"{self.elapsed():.2f}", len(confidences),
                               " ".join(f"{c:.2f}" for c in confidences), f"{model_seconds * 1000:.0f}",
                               f"{conf:.2f}", imgsz])

    def elapsed(self):
        return time.perf_counter() - self.start

    def due(self):
        """True when the next automatic snapshot is due."""
        return time.perf_counter() - self.last_auto_snap >= SNAP_EVERY_S

    def snapshot(self, annotated, reason):
        """Save an annotated frame as snap_<seconds>_<reason>.jpg (reason: auto or saved)."""
        if reason == "auto":
            self.last_auto_snap = time.perf_counter()
        h, w = annotated.shape[:2]
        if w > SNAP_WIDTH:
            annotated = cv2.resize(annotated, (SNAP_WIDTH, round(h * SNAP_WIDTH / w)), interpolation=cv2.INTER_AREA)
        cv2.imwrite(str(self.folder / f"snap_{self.elapsed():06.0f}_{reason}.jpg"), annotated,
                    [cv2.IMWRITE_JPEG_QUALITY, 85])
        self.snaps += 1

    def summary_lines(self, video_fps):
        """The summary as text lines: settings, then the session's totals."""
        model_fps = self.predictions / self.model_seconds if self.model_seconds else 0.0
        # conf / imgsz come from the log rows, not the boxes: a value typed just before Stop (applied when the box
        # lost focus) never produced a prediction, and the first laptop report showed it as if it had
        lines = [f"{name}: {value}" for name, value in self.settings.items() if name not in ("conf", "imgsz")]
        used = sorted(self.used) or [(self.settings.get("conf"), self.settings.get("imgsz"))]
        lines.append("conf used: " + ", ".join(sorted({f"{c:.2f}" if c is not None else "?" for c, _ in used})))
        lines.append("model size used: " + ", ".join(sorted({str(s) for _, s in used})))
        lines += [f"computer: {platform.node()} ({platform.processor() or platform.machine()})",
                  f"run time: {self.elapsed() / 60:.1f} min",
                  f"predictions: {self.predictions}, with ash: {self.with_ash}",
                  f"model fps (average): {model_fps:.1f}",
                  f"video fps (last): {video_fps:.1f}",
                  f"snapshots: {self.snaps}"]
        return lines

    def export(self, video_fps):
        """Write summary.txt and zip the folder next to it (replacing an older zip). Logging continues. → zip."""
        with self.lock:
            if not self.log_file.closed:
                self.log_file.flush()
            (self.folder / "summary.txt").write_text("\n".join(self.summary_lines(video_fps)) + "\n",
                                                     encoding="utf-8")
            return Path(shutil.make_archive(str(self.folder), "zip", self.folder))

    def close(self, video_fps):
        """Final export, then stop logging. → zip path."""
        zipped = self.export(video_fps)
        with self.lock:
            self.log_file.close()
        return zipped


def new_report_folder(model_dir):
    """ml/<model>/demo-reports/<date_time>/ (git-ignored: reports travel as zips, not commits)."""
    return Path(model_dir) / "demo-reports" / f"{datetime.now():%Y%m%d_%H%M%S}"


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
