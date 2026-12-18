"""Unit tests for film_strip.segments: long runs of reviewed photos fold away, unless you are in one."""
import unittest

from annotator.ui.film_strip import segments

DONE, TODO = 1, None


class SegmentsTest(unittest.TestCase):
    def test_long_reviewed_run_folds_into_one_segment(self):
        states = [DONE] * 12 + [TODO] * 3
        self.assertEqual(segments(states, current=13, fold_min=10),
                         [(0, 11, True), (12, 12, False), (13, 13, False), (14, 14, False)])

    def test_run_opens_when_the_current_photo_is_inside_it(self):
        states = [DONE] * 12 + [TODO] * 3
        self.assertTrue(all(not folded for _, _, folded in segments(states, current=11, fold_min=10)))

    def test_short_runs_and_clean_photos(self):
        states = [0, 2, DONE] + [TODO] + [0] * 10   # clean (0) counts as reviewed too
        self.assertEqual(segments(states, current=3, fold_min=10)[-1], (4, 13, True))
        self.assertFalse(any(folded for first, _, folded in segments(states, current=3, fold_min=10) if first < 4))


if __name__ == "__main__":
    unittest.main()
