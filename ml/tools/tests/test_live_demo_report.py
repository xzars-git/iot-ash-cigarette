"""Unit test for live_demo.report.Report: log, snapshots, summary and zip (no camera or model needed)."""
import tempfile
import unittest
import zipfile
from pathlib import Path

import numpy as np

from live_demo.report import Report


class ReportTest(unittest.TestCase):
    def test_finish_zips_log_snapshots_and_summary(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = Report(Path(tmp) / "run", {"conf": 0.2})   # typed after the last prediction: must not show
            report.log_prediction([0.9, 0.4], 0.05, 0.25, 1280)
            report.log_prediction([], 0.05, 0.25, 1280)
            report.snapshot(np.zeros((40, 2000, 3), np.uint8), "auto")   # wider than SNAP_WIDTH: shrunk
            zipped = report.close(video_fps=30.0)
            names = sorted(zipfile.ZipFile(zipped).namelist())
            self.assertEqual(names[:2], ["log.csv", "snap_000000_auto.jpg"])
            self.assertIn("summary.txt", names)
            log = (Path(tmp) / "run" / "log.csv").read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(log), 3)                      # header + 2 predictions
            self.assertIn(",2,0.90 0.40,50,0.25,1280", log[1])
            summary = (Path(tmp) / "run" / "summary.txt").read_text(encoding="utf-8")
            self.assertIn("conf used: 0.25", summary)
            self.assertNotIn("conf: 0.2", summary)
            self.assertIn("model size used: 1280", summary)
            self.assertIn("predictions: 2, with ash: 1", summary)
            self.assertIn("model fps (average): 20.0", summary)


if __name__ == "__main__":
    unittest.main()
