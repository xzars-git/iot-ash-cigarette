"""Unit tests for annotator.sets: which set (train/val/test/new) each photo is in, read-only."""
import csv
import tempfile
import unittest
from pathlib import Path

from annotator.sets import photo_sets, set_counts, set_indices
from annotator.store import ModelConfig


class PhotoSetsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.model = ModelConfig("t", "", ["ash"], root)
        data = root / "data"
        data.mkdir()
        rows = [("a/1.jpg", "live-day-01"), ("a/2.jpg", "live-test-01"), ("a/3.jpg", "live-day-02")]
        with (data / "manifest.csv").open("w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            writer.writerow(["file", "view", "group", "burst_of", "keep"])
            writer.writerows([(f, "live", g, "", 1) for f, g in rows])
        self.split = data / "split.csv"
        with self.split.open("w", newline="", encoding="utf-8") as fh:
            csv.writer(fh).writerows([["group", "split"], ["live-day-01", "train"], ["live-test-01", "test"]])
        self.images = [root / f for f, _ in rows]

    def tearDown(self):
        self.tmp.cleanup()

    def test_each_photo_gets_its_set_and_group_and_the_split_file_is_not_touched(self):
        before = self.split.stat().st_mtime_ns
        sets = photo_sets(self.model, self.images, root=Path(self.tmp.name))
        self.assertEqual(sets, [("train", "live-day-01"), ("test", "live-test-01"), ("new", "live-day-02")])
        self.assertEqual(self.split.stat().st_mtime_ns, before)   # the annotator never decides a split

    def test_indices_and_counts_per_set(self):
        sets = [("train", "g"), ("test", "h"), ("test", "h"), ("new", "k")]
        states = [2, None, 0, None]
        self.assertEqual(set_indices(sets, "test"), [1, 2])
        self.assertEqual(set_indices(sets, "all"), [0, 1, 2, 3])
        self.assertEqual(set_counts(sets, states, "test"), (1, 2))   # (reviewed, total)
        self.assertEqual(set_counts(sets, states, "all"), (2, 4))


if __name__ == "__main__":
    unittest.main()
