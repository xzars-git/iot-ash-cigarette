"""Unit tests for live_demo.collect (folders, names, sessions) and live_demo.settle (when auto save fires)."""
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

import numpy as np

from live_demo.collect import (BY_ID, is_valid_session, is_valid_spot, list_sessions, next_day_name, photo_target,
                               split_of, stamp, with_split)
from live_demo.settle import SettleDetector, change_fraction

RAW = {"live": "Dataset Cigarattes Ash/Dataset Live Webcam", "clean": "Dataset Cigarattes Ash/Meja bersih"}
W, H = 80, 60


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


def desk():
    return np.full((H, W), 120, np.uint8)


def with_specks(image, n):
    """Copy with n dark 2x2 specks, like ash dropped on the desk."""
    out = image.copy()
    for i in range(n):
        out[10 + 4 * i:12 + 4 * i, 10:12] = 30
    return out


def feed(detector, frame, start, end):
    """Feed one frame from start to end seconds in 0.25 s steps. → number of saves."""
    return sum(detector.update(frame, t) for t in np.arange(start, end - 1e-9, 0.25))


class SettleTest(unittest.TestCase):
    def test_change_fraction_counts_changed_pixels(self):
        self.assertEqual(change_fraction(desk(), desk()), 0)
        self.assertEqual(change_fraction(desk(), with_specks(desk(), 1)), 4 / (W * H))

    def test_saves_once_when_still(self):
        d = SettleDetector()
        self.assertEqual(feed(d, desk(), 0, 0.75), 0)
        self.assertEqual(feed(d, desk(), 0.75, 5), 1)

    def test_motion_restarts_the_timer(self):
        d, hand = SettleDetector(), desk()
        hand[:, :40] = 200
        feed(d, desk(), 0, 0.75)
        feed(d, hand, 0.75, 1.0)
        self.assertEqual(feed(d, desk(), 1.0, 1.75), 0)
        self.assertEqual(feed(d, desk(), 1.75, 2.5), 1)

    def test_new_scene_saves_but_noise_does_not(self):
        d = SettleDetector()
        feed(d, desk(), 0, 2)
        self.assertEqual(feed(d, with_specks(desk(), 1), 2, 4), 0)
        self.assertEqual(feed(d, with_specks(desk(), 5), 4, 6), 1)

    def test_manual_save_counts(self):
        d = SettleDetector()
        d.mark_saved(desk())
        self.assertEqual(feed(d, desk(), 0, 3), 0)


if __name__ == "__main__":
    unittest.main()
