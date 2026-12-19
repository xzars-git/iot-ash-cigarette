"""Unit tests for live_demo.collect: photo folders and names, session names and splits."""
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from live_demo.collect import (BY_ID, is_valid_session, is_valid_spot, list_sessions, next_day_name, photo_target,
                               split_of, stamp, with_split)

RAW = {"live": "Dataset Cigarattes Ash/Dataset Live Webcam", "clean": "Dataset Cigarattes Ash/Meja bersih"}


class TargetTest(unittest.TestCase):
    def test_each_purpose_folder_and_name(self):
        when = "20261219_101500"
        self.assertEqual(photo_target(BY_ID["ash"], RAW, "day-02", when).as_posix(),
                         f"{RAW['live']}/day-02/CAP_{when}.jpg")
        self.assertEqual(photo_target(BY_ID["chessboard"], RAW, "c615", when).as_posix(),
                         f"Dataset Cigarattes Ash/Layouting Chessboard/c615/CHESS_{when}.jpg")
        self.assertEqual(photo_target(BY_ID["aruco"], RAW, "mount", when, spot="x30-y20").as_posix(),
                         f"Dataset Cigarattes Ash/ArUco Webcam/mount/ARUCO_{when}_x30-y20.jpg")

    def test_clean_goes_to_clean_folder_only_for_training(self):
        self.assertEqual(photo_target(BY_ID["ash"], RAW, "day-02", "t", clean=True).as_posix(),
                         f"{RAW['clean']}/LIVE_t.jpg")
        self.assertEqual(photo_target(BY_ID["ash"], RAW, "val-day-02", "t", clean=True).as_posix(),
                         f"{RAW['live']}/val-day-02/CAP_t.jpg")   # stays in its split

    def test_calibration_never_uses_ash_folders(self):
        for pid in ("chessboard", "aruco"):
            path = photo_target(BY_ID[pid], RAW, "s", "t", clean=True).as_posix()
            self.assertFalse(path.startswith((RAW["live"], RAW["clean"])), path)
            self.assertEqual(BY_ID[pid].size, (1920, 1080))


class NameTest(unittest.TestCase):
    def test_stamp_matches_dedupe(self):
        self.assertEqual(stamp(datetime(2026, 12, 18, 9, 5, 7)), "20261218_090507")

    def test_names_that_become_files(self):
        self.assertTrue(is_valid_session("day_01-b"))
        self.assertFalse(is_valid_session("a/b") or is_valid_session("") or is_valid_session("a b"))
        self.assertTrue(is_valid_spot("") and is_valid_spot("x30-y20"))
        self.assertFalse(is_valid_spot("x 30") or is_valid_spot("x/30"))

    def test_split_prefix(self):
        self.assertEqual(with_split("day-01", "test"), "test-day-01")
        self.assertEqual(with_split("test-day-01", "val"), "val-day-01")
        self.assertEqual(with_split("val-day-01", "train"), "day-01")
        self.assertEqual([split_of(n) for n in ("day-01", "val-x", "test-x")], ["train", "val", "test"])

    def test_next_day_name(self):
        self.assertEqual(next_day_name([]), "day-01")
        self.assertEqual(next_day_name(["day-01", "day-03", "val-day-02"]), "day-04")

    def test_list_sessions_counts_photos(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "day-01").mkdir()
            (Path(tmp) / "day-01" / "CAP_1.jpg").write_bytes(b"x")
            (Path(tmp) / "day-01" / "notes.txt").write_text("x")
            self.assertEqual(list_sessions(tmp), [("day-01", 1)])
            self.assertEqual(list_sessions(Path(tmp) / "missing"), [])


if __name__ == "__main__":
    unittest.main()
