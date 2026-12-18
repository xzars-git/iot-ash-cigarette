"""Unit tests for dataset.load_split: the locked test set is what makes runs comparable."""
import csv
import tempfile
import unittest
from pathlib import Path

from annotator.store import ModelConfig
from dataset import load_split


def rows_for(*groups, view="phone"):
    """Two photos per group, enough for assign_groups."""
    return [{"file": f"{g}_{i}.jpg", "view": view, "group": g} for g in groups for i in range(2)]


class LoadSplitTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.model = ModelConfig("t", "", ["ash"], Path(self.tmp.name))
        self.path = Path(self.tmp.name) / "data" / "split.csv"
        self.path.parent.mkdir(parents=True)
        with self.path.open("w", encoding="utf-8", newline="") as fh:
            csv.writer(fh).writerows([["group", "split"], ["a", "train"], ["b", "val"], ["c", "test"]])

    def tearDown(self):
        self.tmp.cleanup()

    def test_saved_groups_keep_their_split_and_new_groups_never_go_to_test(self):
        new = [f"new{i}" for i in range(10)]   # many groups: a fresh split would put some in test
        split = load_split(self.model, rows_for("a", "b", "c", *new))
        self.assertEqual((split["a"], split["b"], split["c"]), ("train", "val", "test"))
        self.assertNotIn("test", {split[g] for g in new})
        self.assertEqual(load_split(self.model, rows_for("a", "b", "c", *new)), split)   # stored

    def test_no_new_groups_leaves_the_file_untouched(self):
        before = self.path.stat().st_mtime_ns
        load_split(self.model, rows_for("a", "b", "c"))
        self.assertEqual(self.path.stat().st_mtime_ns, before)


if __name__ == "__main__":
    unittest.main()


class HoldoutSessionTest(LoadSplitTest):
    def test_test_session_always_goes_to_test_and_others_never_do(self):
        split = load_split(self.model, rows_for("a", "b", "c", "live-test-night", "live-day-01", view="live"))
        self.assertEqual(split["live-test-night"], "test")
        self.assertNotEqual(split["live-day-01"], "test")


class ValSessionTest(LoadSplitTest):
    def test_val_session_always_goes_to_val(self):
        split = load_split(self.model, rows_for("a", "b", "c", "live-val-evening", view="live"))
        self.assertEqual(split["live-val-evening"], "val")
