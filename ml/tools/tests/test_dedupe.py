"""Unit tests for dedupe.py (burst detection and time groups)."""
import unittest
from datetime import datetime
from pathlib import Path

from dedupe import build_rows, parse_name, session_rows


class DedupeTest(unittest.TestCase):
    def test_parse_name(self):
        self.assertEqual(parse_name("MVIMG_20261216_144433_1"),
                         ("MVIMG_20261216_144433", datetime(2026, 12, 16, 14, 44, 33), True))
        self.assertEqual(parse_name("random"), ("random", None, False))

    def test_burst_and_groups(self):
        files = ["d/MVIMG_20261216_144433.jpg", "d/MVIMG_20261216_144433_1.jpg",
                 "d/MVIMG_20261216_144434.jpg", "d/MVIMG_20261216_144500.jpg"]
        rows = {Path(r["file"]).stem: r for r in build_rows("webcam", files)}
        self.assertEqual(rows["MVIMG_20261216_144433_1"]["keep"], 0)
        self.assertEqual(rows["MVIMG_20261216_144433_1"]["burst_of"], "MVIMG_20261216_144433")
        self.assertEqual(rows["MVIMG_20261216_144434"]["group"], "webcam-01")
        self.assertEqual(rows["MVIMG_20261216_144500"]["group"], "webcam-02")

    def test_session_folder_is_one_group(self):
        files = ["d/day-01/CAP_20261218_100000.jpg", "d/day-01/CAP_20261218_103000.jpg"]
        rows = session_rows("live", "day-01", files)
        self.assertEqual({r["group"] for r in rows}, {"live-day-01"})   # 30 min apart, still one group
        self.assertEqual({r["keep"] for r in rows}, {1})


if __name__ == "__main__":
    unittest.main()
