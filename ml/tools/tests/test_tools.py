"""Run from ml/tools: python -m unittest discover -s tests -t ."""
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from annotator.core import Box, Viewport, box_from_corners, parse_yolo_text, to_yolo_text
from annotator.store import load_labels, save_labels
from dedupe import build_rows, parse_name


class CoreTest(unittest.TestCase):
    def test_yolo_roundtrip(self):
        boxes = [Box(0, 0.5, 0.25, 0.1, 0.2), Box(2, 0.1, 0.9, 0.05, 0.05)]
        self.assertEqual(parse_yolo_text(to_yolo_text(boxes)), boxes)
        self.assertEqual(parse_yolo_text(""), [])

    def test_box_from_corners_orders_and_clamps(self):
        b = box_from_corners(0, 0.6, 0.8, -0.2, 0.4)
        self.assertAlmostEqual(b.cx, 0.3)
        self.assertAlmostEqual(b.w, 0.6)
        self.assertAlmostEqual(b.cy, 0.6)
        self.assertIsNone(box_from_corners(0, 0.3, 0.3, 0.3, 0.9))

    def test_move_stays_inside_image(self):
        b = Box(0, 0.5, 0.5, 0.2, 0.2).moved(0.9, -0.9)
        self.assertAlmostEqual(b.cx, 0.9)
        self.assertAlmostEqual(b.cy, 0.1)

    def test_viewport_roundtrip_and_zoom_anchor(self):
        vp = Viewport(3072, 4096)
        vp.fit(800, 600)
        nx, ny = vp.to_norm(*vp.to_canvas(0.3, 0.7))
        self.assertAlmostEqual(nx, 0.3)
        self.assertAlmostEqual(ny, 0.7)
        before = vp.to_norm(400, 300)
        vp.zoom_at(400, 300, 3.0, 0.01, 10)
        after = vp.to_norm(400, 300)
        self.assertAlmostEqual(before[0], after[0])
        self.assertAlmostEqual(before[1], after[1])

    def test_visible_crop_when_zoomed(self):
        vp = Viewport(1000, 1000, scale=2.0, off_x=-500, off_y=-500)
        (l, t, r, b), dest, size = vp.visible_crop(400, 400)
        self.assertEqual((l, t), (250, 250))
        self.assertEqual((r, b), (451, 451))
        self.assertEqual(dest, (0.0, 0.0))
        self.assertIsNone(Viewport(100, 100, 1.0, 500, 0).visible_crop(400, 400))


class StoreTest(unittest.TestCase):
    def test_none_vs_empty_vs_boxes(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "labels" / "a.txt"
            self.assertIsNone(load_labels(p))
            save_labels(p, [])
            self.assertEqual(load_labels(p), [])
            save_labels(p, [Box(0, 0.5, 0.5, 0.1, 0.1)])
            self.assertEqual(len(load_labels(p)), 1)
            self.assertEqual(list(p.parent.glob("*.tmp")), [])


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


if __name__ == "__main__":
    unittest.main()
