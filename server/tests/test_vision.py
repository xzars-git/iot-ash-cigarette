"""vision/service.py: one measurement turns a frame pair into ash targets in cm from the robot.

The frame is the synthetic camera's picture of the marker; a fake detector puts one ash patch at a known desk
point, so the target must come back at that point. No webcam, no model.
"""
import io
import struct
import unittest
import zlib
from unittest import mock

from PIL import Image

import cv2
import numpy as np

from ashserver.vision import service as service_module
from ashserver.vision.localize import Calibration, MarkerFinder
from ashserver.vision.photo import PhotoError, annotated_jpeg, decode_photo
from ashserver.vision.service import VisionService
from tests import synthetic

CALIBRATION = Calibration(synthetic.K, synthetic.NO_DISTORTION, synthetic.SIZE)
TRUE_POSE = synthetic.pose(tilt_x_deg=45, spin_deg=30, offset_mm=(-150, 60), distance_mm=900)
ASH_FORWARD_MM, ASH_LEFT_MM = 200.0, 100.0   # where the fake ash lies, from the marker (roof height 0: on the desk)


def marker_frame():
    texture, mm_per_px = synthetic.marker_texture()
    grey = synthetic.render(texture, mm_per_px, *TRUE_POSE)
    return cv2.cvtColor(grey, cv2.COLOR_GRAY2BGR)


def ash_outline():
    """A small square around the pixel where the known desk point appears (marker frame: x = -left, y = forward)."""
    pixel, _ = cv2.projectPoints(np.array([[-ASH_LEFT_MM, ASH_FORWARD_MM, 0.0]]), *TRUE_POSE, synthetic.K,
                                 synthetic.NO_DISTORTION)
    x, y = pixel.ravel()
    return np.array([[x - 6, y - 6], [x + 6, y - 6], [x + 6, y + 6], [x - 6, y + 6]], np.float32)


class FakeDetector:
    def __init__(self, patches):
        self.patches = patches

    def predict(self, frame):
        return self.patches


def service_with(patches, newest=None):
    return VisionService(newest, FakeDetector(patches), MarkerFinder(CALIBRATION), roof_height_mm=0.0)


def measure(frame_a, frame_b, patches):
    return service_with(patches).observe(frame_a, frame_b)


class ObserveTest(unittest.TestCase):
    def test_target_comes_back_at_the_known_desk_point(self):
        frame = marker_frame()
        seen = measure(frame, frame, [(ash_outline(), 0.8)])
        self.assertEqual(seen.reason, "")
        self.assertTrue(seen.marker_seen and seen.still)
        (target,) = seen.targets
        self.assertAlmostEqual(target.forward_cm, ASH_FORWARD_MM / 10, delta=1.0)
        self.assertAlmostEqual(target.left_cm, ASH_LEFT_MM / 10, delta=1.0)
        self.assertAlmostEqual(target.conf, 0.8)

    def test_nearest_target_first(self):
        far = ash_outline() + np.float32([0, -80])   # higher in the picture = farther from the camera and robot
        seen = measure(marker_frame(), marker_frame(), [(far, 0.9), (ash_outline(), 0.5)])
        self.assertLess(seen.targets[0].dist_cm, seen.targets[1].dist_cm)

    def test_a_wide_patch_is_one_target_with_several_spots_to_sweep(self):
        wide = np.float32([[0, 0], [150, 0], [150, 150], [0, 150]]) + ash_outline().min(axis=0) - 70
        (target,) = measure(marker_frame(), marker_frame(), [(wide, 0.8)]).targets
        self.assertGreater(len(target.cover), 1)
        self.assertIn((target.forward_cm, target.left_cm), target.cover)   # the target is one of its own spots

    def test_no_marker_keeps_the_patches_but_gives_no_targets(self):
        blank = np.full_like(marker_frame(), 150)
        seen = measure(blank, blank, [(ash_outline(), 0.8)])
        self.assertFalse(seen.marker_seen)
        self.assertEqual(seen.targets, ())
        self.assertEqual(len(seen.patches_px), 1)
        self.assertEqual(seen.reason, "marker not seen")

    def test_moving_scene_is_not_still(self):
        frame = marker_frame()
        hand = frame.copy()
        hand[:, :400] = 230   # a bright hand over a third of the picture
        seen = measure(hand, frame, [])
        self.assertFalse(seen.still)
        self.assertEqual(seen.reason, "scene moving")


@mock.patch.object(service_module, "STILL_GAP_S", 0)
class MeasureTest(unittest.TestCase):
    def test_refuses_a_camera_that_gives_nothing_new(self):
        frame = marker_frame()
        for newest in (lambda: (0, None), lambda: (7, frame)):   # before the first frame; a stalled camera
            with self.subTest(newest=newest):
                self.assertEqual(service_with([], newest).measure().reason, "no new camera frame")

    def test_new_frames_are_measured(self):
        ids = iter(range(1, 3))
        frame = marker_frame()
        seen = service_with([(ash_outline(), 0.7)], lambda: (next(ids), frame)).measure()
        self.assertEqual(len(seen.targets), 1)


class MarkerPoseTest(unittest.TestCase):
    def test_newest_picture_first_then_the_last_measured_pose(self):
        frame, blank = marker_frame(), np.full_like(marker_frame(), 150)
        newest = [frame]
        service = service_with([], lambda: (1, newest[0]))
        self.assertIsNone(service_with([], lambda: (1, blank)).marker_pose())   # never seen: nothing to draw from
        found = service.marker_pose()
        self.assertTrue(np.allclose(found.tvec, TRUE_POSE[1].ravel(), atol=15))   # mm, from the newest picture
        service.observe(frame, frame)                                             # a measurement saw it
        newest[0] = blank                                                         # a hand now covers the marker
        self.assertIs(service.marker_pose(), service.last_pose)


if __name__ == "__main__":
    unittest.main()


def photo_jpeg(width=640, height=480):
    ok, jpeg = cv2.imencode(".jpg", np.full((height, width, 3), 200, np.uint8))
    return jpeg.tobytes()


class CheckPhotoTest(unittest.TestCase):
    """A phone photo is checked for ash with the same model: no marker, no robot, no effect on the live view."""

    def test_counts_the_ash_and_returns_the_photo_with_it_outlined(self):
        service = service_with([(np.float32([[10, 10], [100, 10], [100, 100]]), 0.9),
                                (np.float32([[200, 200], [250, 200], [250, 260]]), 0.6)])
        result = service.check_photo(photo_jpeg())
        self.assertEqual((result.patches, result.best_conf), (2, 0.9))
        drawn = cv2.imdecode(np.frombuffer(result.jpeg, np.uint8), cv2.IMREAD_COLOR)
        self.assertEqual(drawn.shape[:2], (480, 640))
        self.assertGreater(int(np.abs(drawn.astype(int) - 200).sum()), 0)   # something was drawn on the grey photo
        self.assertEqual(service.last_patches, ())   # the live picture's outlines are the webcam's, not the phone's

    def test_a_clean_desk_has_no_patches_and_no_best_confidence(self):
        result = service_with([]).check_photo(photo_jpeg())
        self.assertEqual((result.patches, result.best_conf), (0, None))

    def test_a_big_photo_comes_back_shrunk_to_a_size_a_phone_can_show(self):
        result = service_with([]).check_photo(photo_jpeg(width=3000, height=2000))
        self.assertEqual(cv2.imdecode(np.frombuffer(result.jpeg, np.uint8), 1).shape[1], 960)

    def test_unreadable_and_tiny_and_huge_photos_are_refused_with_a_reason(self):
        service = service_with([])
        for name, data, status in (("junk", b"not a picture", 400), ("tiny", photo_jpeg(100, 80), 400),
                                   ("huge", bytes([0xFF, 0xD8]) + bytes(9 * 1024 * 1024), 413)):
            with self.subTest(name), self.assertRaises(PhotoError) as raised:
                service.check_photo(data)
            self.assertEqual(raised.exception.status, status)


def png_header_only(width, height):
    """The first bytes of a PNG that claims width x height: about 60 bytes, no pixels. What a decompression bomb looks like."""
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    header = chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
    return bytes.fromhex("89504e470d0a1a0a") + header + chunk(b"IDAT", zlib.compress(b"")) + chunk(b"IEND", b"")


class DecodePhotoTest(unittest.TestCase):
    def test_a_photo_that_claims_too_many_pixels_is_refused_before_it_is_decoded(self):
        for name, data in (("72 MP", png_header_only(12000, 6000)), ("400 MP bomb", png_header_only(20000, 20000))):
            with self.subTest(name), mock.patch.object(cv2, "imdecode", side_effect=AssertionError("decoded")):
                with self.assertRaises(PhotoError) as raised:
                    decode_photo(data)
                self.assertEqual(raised.exception.status, 413)

    def test_a_small_claimed_size_is_refused_from_the_header_too(self):
        with mock.patch.object(cv2, "imdecode", side_effect=AssertionError("decoded")):
            with self.assertRaises(PhotoError) as raised:
                decode_photo(png_header_only(200, 150))
        self.assertEqual(raised.exception.status, 400)

    def test_a_png_is_read_like_a_jpeg(self):
        ok, png = cv2.imencode(".png", np.full((480, 640, 3), 120, np.uint8))
        self.assertEqual(decode_photo(png.tobytes()).shape, (480, 640, 3))

    def test_a_photo_taken_with_the_phone_on_its_side_comes_out_upright(self):
        exif = Image.Exif()
        exif[0x0112] = 6   # EXIF Orientation 6: "rotate 90 degrees clockwise to show it right"
        buffer = io.BytesIO()
        Image.new("RGB", (640, 480), (200, 200, 200)).save(buffer, "JPEG", exif=exif)
        self.assertEqual(decode_photo(buffer.getvalue()).shape[:2], (640, 480))   # stored 640 wide, shown 480 wide

    def test_drawing_the_outlines_leaves_the_original_picture_alone(self):
        frame = np.full((480, 640, 3), 200, np.uint8)
        annotated_jpeg(frame, [(np.float32([[10, 10], [100, 10], [100, 100]]), 0.9)], width=320)
        self.assertTrue((frame == 200).all())
