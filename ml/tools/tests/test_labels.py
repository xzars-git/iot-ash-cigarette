"""Unit tests for annotator/yolo.py (export text) and annotator/store.py (files on disk)."""
import tempfile
import unittest
from pathlib import Path as FsPath

from annotator.geometry import Anchor, Path
from annotator.store import (ModelConfig, clear_annotation, is_suggestion, label_count, load_annotation,
                             remove_empty_leftovers, save_annotation, save_suggestion)
from annotator.yolo import parse_yolo_text, to_yolo_text


class YoloTextTest(unittest.TestCase):
    def test_roundtrip(self):
        polys = [(0, [(0.1, 0.1), (0.5, 0.2), (0.3, 0.6)])]
        back = parse_yolo_text(to_yolo_text(polys))
        self.assertEqual(back[0][0], 0)
        self.assertAlmostEqual(back[0][1][2][1], 0.6)

    def test_rows_are_never_5_values(self):
        text = to_yolo_text([(0, [(0.1, 0.1), (0.3, 0.1), (0.3, 0.3), (0.1, 0.3)])])
        self.assertEqual(len(text.split()), 9)

    def test_legacy_box_row_becomes_corners(self):
        ((cls, pts),) = parse_yolo_text("0 0.5 0.5 0.2 0.4\n")
        self.assertEqual(pts[0], (0.4, 0.3))

    def test_tiny_shapes_skipped(self):
        self.assertEqual(to_yolo_text([(0, [(0.1, 0.1), (0.2, 0.2)])]), "")


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.model = ModelConfig("t", "", ["ash"], FsPath(self.tmp.name))
        self.image = FsPath("photo.jpg")

    def tearDown(self):
        self.tmp.cleanup()

    def test_not_reviewed_then_empty_then_shapes(self):
        self.assertEqual(load_annotation(self.model, self.image, 400, 200), ([], False))
        self.assertIsNone(label_count(self.model, self.image))
        save_annotation(self.model, self.image, [], 400, 200)
        self.assertEqual(label_count(self.model, self.image), 0)
        curve = Path(0, [Anchor.corner(10, 10), Anchor.corner(200, 10), Anchor.corner(100, 150)])
        curve.anchors[1].set_out_mirrored(260, 80)
        save_annotation(self.model, self.image, [curve], 400, 200)
        paths, reviewed = load_annotation(self.model, self.image, 400, 200)
        self.assertTrue(reviewed)
        self.assertTrue(paths[0].anchors[1].smooth)                  # curve survives via the JSON
        self.assertAlmostEqual(paths[0].anchors[1].out_x, 260)
        self.assertEqual(label_count(self.model, self.image), 1)
        self.assertEqual(list(FsPath(self.tmp.name).rglob("*.tmp")), [])

    def test_clear_makes_photo_not_reviewed_again(self):
        save_annotation(self.model, self.image, [], 400, 200)
        clear_annotation(self.model, self.image)
        self.assertEqual(load_annotation(self.model, self.image, 400, 200), ([], False))
        clear_annotation(self.model, self.image)   # clearing twice must not raise

    def test_empty_leftovers_removed_but_deliberate_clean_kept(self):
        leftover, clean, labeled = FsPath("a.jpg"), FsPath("b.jpg"), FsPath("c.jpg")
        self.model.labels_dir.mkdir(parents=True)
        (self.model.labels_dir / "a.txt").write_text("")             # old tool: empty txt, no JSON
        save_annotation(self.model, clean, [], 400, 200)              # Enter on an empty photo
        tri = Path(0, [Anchor.corner(10, 10), Anchor.corner(200, 10), Anchor.corner(100, 150)])
        save_annotation(self.model, labeled, [tri], 400, 200)
        self.assertEqual(remove_empty_leftovers(self.model, [leftover, clean, labeled]), 1)
        self.assertIsNone(label_count(self.model, leftover))
        self.assertEqual(label_count(self.model, clean), 0)
        self.assertEqual(label_count(self.model, labeled), 1)

    def test_suggestion_stays_to_do_until_saved(self):
        tri = Path(0, [Anchor.corner(10, 10), Anchor.corner(200, 10), Anchor.corner(100, 150)])
        save_suggestion(self.model, self.image, [tri], 400, 200)
        paths, reviewed = load_annotation(self.model, self.image, 400, 200)
        self.assertEqual((len(paths), reviewed), (1, False))          # shown, but still to do
        self.assertTrue(is_suggestion(self.model, self.image))
        self.assertEqual(remove_empty_leftovers(self.model, [self.image]), 0)
        save_annotation(self.model, self.image, paths, 400, 200)      # a person checked it
        self.assertFalse(is_suggestion(self.model, self.image))
        self.assertEqual(label_count(self.model, self.image), 1)

    def test_txt_without_json_loads_as_corners(self):
        (self.model.labels_dir).mkdir(parents=True)
        (self.model.labels_dir / "photo.txt").write_text("0 0.5 0.5 0.5 0.5\n")
        paths, reviewed = load_annotation(self.model, self.image, 400, 200)
        self.assertTrue(reviewed)
        self.assertEqual((paths[0].anchors[0].x, paths[0].anchors[0].y), (100, 50))


if __name__ == "__main__":
    unittest.main()
