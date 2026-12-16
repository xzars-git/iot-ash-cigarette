"""Run from ml/tools: python -m unittest discover -s tests -t ."""
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from annotator.core import Shape, box_points, is_box, parse_yolo_text, simplify, to_yolo_text
from annotator.store import load_labels, save_labels
from dedupe import build_rows, parse_name


class CoreTest(unittest.TestCase):
    def test_polygon_roundtrip(self):
        shapes = [Shape(0, [(0.1, 0.1), (0.5, 0.2), (0.3, 0.6)]),
                  Shape(1, box_points(0.2, 0.2, 0.4, 0.5), "box")]
        back = parse_yolo_text(to_yolo_text(shapes))
        self.assertEqual([s.cls for s in back], [0, 1])
        self.assertEqual([s.kind for s in back], ["polygon", "box"])
        for a, b in zip(shapes, back):
            for p, q in zip(a.points, b.points):
                self.assertAlmostEqual(p[0], q[0], places=6)
                self.assertAlmostEqual(p[1], q[1], places=6)

    def test_rows_are_polygons_never_5_values(self):
        text = to_yolo_text([Shape(0, box_points(0.1, 0.1, 0.3, 0.3), "box")])
        self.assertEqual(len(text.split()), 9)  # class + 4 points, so Ultralytics reads it as a segment

    def test_old_box_rows_still_load(self):
        (s,) = parse_yolo_text("0 0.5 0.5 0.2 0.4\n")
        self.assertEqual(s.kind, "box")
        self.assertEqual(s.points[0], (0.4, 0.3))

    def test_box_points_orders_clamps_and_rejects_flat(self):
        self.assertEqual(box_points(0.6, 0.8, -0.2, 0.4), [(0.0, 0.4), (0.6, 0.4), (0.6, 0.8), (0.0, 0.8)])
        self.assertIsNone(box_points(0.3, 0.1, 0.3, 0.9))
        self.assertTrue(is_box(box_points(0.1, 0.1, 0.2, 0.2)))
        self.assertFalse(is_box([(0, 0), (1, 0), (1, 1), (0.5, 1)]))

    def test_degenerate_shapes_are_not_written(self):
        self.assertEqual(to_yolo_text([Shape(0, [(0.1, 0.1), (0.2, 0.2)])]), "")

    def test_simplify_drops_collinear_points(self):
        line = [(x / 10, 0.0) for x in range(11)]
        self.assertEqual(simplify(line, 0.01), [(0.0, 0.0), (1.0, 0.0)])
        corner = [(0, 0), (0.5, 0.001), (1, 0), (1, 1)]
        self.assertEqual(simplify(corner, 0.01), [(0, 0), (1, 0), (1, 1)])


class StoreTest(unittest.TestCase):
    def test_none_vs_empty_vs_shapes(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "labels" / "a.txt"
            self.assertIsNone(load_labels(p))
            save_labels(p, [])
            self.assertEqual(load_labels(p), [])
            save_labels(p, [Shape(0, [(0.1, 0.1), (0.5, 0.2), (0.3, 0.6)])])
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
