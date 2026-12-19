"""Unit tests for live_demo.camera: the mode list, the default mode, QImage → BGR (no camera needed)."""
import unittest

import numpy as np
from PySide6.QtGui import QImage
from PySide6.QtMultimedia import QVideoFrameFormat

from live_demo.camera import default_mode, mode_index, mode_options, pick_mode, to_bgr

Pixel = QVideoFrameFormat.PixelFormat


class FakeSize:
    def __init__(self, w, h):
        self.w, self.h = w, h

    def width(self):
        return self.w

    def height(self):
        return self.h


class FakeFormat:
    """Stands in for QCameraFormat: only the three getters mode_options reads."""

    def __init__(self, w, h, fps, pixel):
        self.size, self.fps, self.pixel = FakeSize(w, h), fps, pixel

    def resolution(self):
        return self.size

    def maxFrameRate(self):
        return self.fps

    def pixelFormat(self):
        return self.pixel


class ModeTest(unittest.TestCase):
    def test_keeps_mjpeg_over_yuy2_and_sorts_biggest_first(self):
        modes = mode_options([FakeFormat(1920, 1080, 5, Pixel.Format_YUYV), FakeFormat(640, 480, 30, Pixel.Format_YUYV),
                              FakeFormat(1920, 1080, 30, Pixel.Format_YUYV), FakeFormat(1920, 1080, 30.0, Pixel.Format_Jpeg)])
        self.assertEqual([m.label for m in modes],
                         ["1920×1080 · 30 fps · MJPEG", "1920×1080 · 5 fps · YUY2", "640×480 · 30 fps · YUY2"])

    def test_default_is_largest_smooth_mode_up_to_1080p(self):
        modes = mode_options([FakeFormat(3840, 2160, 30, Pixel.Format_Jpeg), FakeFormat(1920, 1080, 5, Pixel.Format_YUYV),
                              FakeFormat(1280, 720, 30, Pixel.Format_Jpeg)])
        self.assertEqual(modes[default_mode(modes)].label, "1280×720 · 30 fps · MJPEG")

    def test_default_falls_back_when_nothing_is_smooth(self):
        modes = mode_options([FakeFormat(1920, 1080, 5, Pixel.Format_YUYV), FakeFormat(640, 480, 15, Pixel.Format_YUYV)])
        self.assertEqual(modes[default_mode(modes)].width, 1920)

    def test_mode_index_finds_the_fastest_exact_size(self):
        modes = mode_options([FakeFormat(1920, 1080, 5, Pixel.Format_YUYV), FakeFormat(1920, 1080, 30, Pixel.Format_Jpeg),
                              FakeFormat(1280, 720, 30, Pixel.Format_Jpeg)])
        self.assertEqual(modes[mode_index(modes, (1920, 1080))].fps, 30)
        self.assertIsNone(mode_index(modes, (3840, 2160)))

    def test_pick_mode_locks_the_size_or_says_it_is_missing(self):
        modes = mode_options([FakeFormat(1920, 1080, 30, Pixel.Format_Jpeg), FakeFormat(1280, 720, 30, Pixel.Format_Jpeg)])
        self.assertEqual(pick_mode(modes, (1280, 720)), (1, False))
        self.assertEqual(pick_mode(modes, (3840, 2160)), (default_mode(modes), True))   # preview still opens
        self.assertEqual(pick_mode(modes), (default_mode(modes), False))
        self.assertEqual(pick_mode([], (1920, 1080)), (-1, False))


class ToBgrTest(unittest.TestCase):
    def test_odd_width_keeps_pixels_and_channel_order(self):
        image = QImage(5, 2, QImage.Format.Format_RGB32)   # 5 px wide: BGR888 rows get padded to 16 bytes
        image.fill(0xFF102030)                             # ARGB: R=0x10 G=0x20 B=0x30
        frame = to_bgr(image)
        self.assertEqual(frame.shape, (2, 5, 3))
        self.assertTrue((frame == np.array([0x30, 0x20, 0x10], np.uint8)).all())


if __name__ == "__main__":
    unittest.main()
