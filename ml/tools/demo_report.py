"""Test report for live_demo.py: what the model saw, saved as one zip the user can send for review.

Where it sits
-------------
    live_demo ModelThread ──▶ Report.log_prediction ──▶ log.csv        (one row per prediction)
    live_demo DemoWindow  ──▶ Report.snapshot        ──▶ snap_*.jpg     (every SNAP_EVERY_S, and on S)
    on quit               ──▶ Report.finish          ──▶ summary.txt + <folder>.zip

Why: the demo runs on another laptop (where the webcam is), so the numbers and pictures must travel as one
file. The log holds every prediction, so misses and false alarms can be found later without the video.
"""
import csv
import platform
import shutil
import threading
import time
from datetime import datetime
from pathlib import Path

import cv2

SNAP_EVERY_S = 10   # one annotated picture per 10 s: ~360 per hour, ~50 MB; enough to see what happened
SNAP_WIDTH = 1280   # snapshots are for looking at, not for training, so smaller files are fine


class Report:
    """One demo run's folder: log.csv, snap_*.jpg, summary.txt; zipped by finish()."""

    def __init__(self, folder, settings):
        """folder: new report folder (created). settings: {name: value} written at the top of the summary."""
        self.folder, self.settings = Path(folder), settings
        self.folder.mkdir(parents=True, exist_ok=True)
        self.start = time.perf_counter()
        self.predictions, self.with_ash, self.model_seconds, self.snaps = 0, 0, 0.0, 0
        self.last_auto_snap = -SNAP_EVERY_S
        self.lock = threading.Lock()   # the model thread logs, the window thread snapshots
        self.log_file = open(self.folder / "log.csv", "w", newline="", encoding="utf-8")
        self.log = csv.writer(self.log_file)
        self.log.writerow(["time_s", "patches", "confidences", "model_ms"])

    def log_prediction(self, confidences, model_seconds):
        """Append one prediction: how many patches, their confidences, how long the model took."""
        with self.lock:
            self.predictions += 1
            self.with_ash += bool(confidences)
            self.model_seconds += model_seconds
            self.log.writerow([f"{time.perf_counter() - self.start:.2f}", len(confidences),
                               " ".join(f"{c:.2f}" for c in confidences), f"{model_seconds * 1000:.0f}"])

    def due(self):
        """True when the next automatic snapshot is due."""
        return time.perf_counter() - self.last_auto_snap >= SNAP_EVERY_S

    def snapshot(self, annotated, reason):
        """Save an annotated frame as snap_<seconds>_<reason>.jpg (reason: auto or saved)."""
        seconds = time.perf_counter() - self.start
        if reason == "auto":
            self.last_auto_snap = time.perf_counter()
        h, w = annotated.shape[:2]
        if w > SNAP_WIDTH:
            annotated = cv2.resize(annotated, (SNAP_WIDTH, round(h * SNAP_WIDTH / w)), interpolation=cv2.INTER_AREA)
        cv2.imwrite(str(self.folder / f"snap_{seconds:06.0f}_{reason}.jpg"), annotated, [cv2.IMWRITE_JPEG_QUALITY, 85])
        self.snaps += 1

    def summary_lines(self, video_fps, frame_size):
        """The summary as text lines: settings, then the run's totals."""
        minutes = (time.perf_counter() - self.start) / 60
        model_fps = self.predictions / self.model_seconds if self.model_seconds else 0.0
        lines = [f"{name}: {value}" for name, value in self.settings.items()]
        lines += [f"computer: {platform.node()} ({platform.processor() or platform.machine()})",
                  f"camera frame: {frame_size[0]}x{frame_size[1]}",
                  f"run time: {minutes:.1f} min",
                  f"predictions: {self.predictions}, with ash: {self.with_ash}",
                  f"model fps (average): {model_fps:.1f}",
                  f"video fps (last): {video_fps:.1f}",
                  f"snapshots: {self.snaps}"]
        return lines

    def finish(self, video_fps, frame_size):
        """Close the log, write summary.txt, zip the folder next to it. → zip path."""
        with self.lock:
            self.log_file.close()
        (self.folder / "summary.txt").write_text("\n".join(self.summary_lines(video_fps, frame_size)) + "\n",
                                                 encoding="utf-8")
        return Path(shutil.make_archive(str(self.folder), "zip", self.folder))


def new_report_folder(model_dir):
    """ml/<model>/demo-reports/<date_time>/ (git-ignored: reports travel as zips, not commits)."""
    return Path(model_dir) / "demo-reports" / f"{datetime.now():%Y%m%d_%H%M%S}"
