"""vision/camera.py: the start checks refuse a wrong size, a slow camera and a black picture, with the reason."""
import time
import unittest
from unittest import mock

import numpy as np

from ashserver.vision import camera as camera_module
from ashserver.vision.camera import Camera, CameraError

SIZE = (1920, 1080)


class FakeCapture:
    """Stands in for cv2.VideoCapture: frames of a given size and brightness, delivered at a given rate."""

    def __init__(self, size=SIZE, fps=1000.0, brightness=120, ok=True, frozen=False):
        self.frame = np.full((size[1], size[0], 3), brightness, np.uint8)
        self.delay, self.ok, self.frozen, self.released = 1 / fps, ok, frozen, False

    def read(self):
        time.sleep(self.delay)
        if not self.frozen:   # a real sensor: every frame differs a little (noise)
            self.frame = self.frame.copy()
            self.frame[0, 0, 0] += 1
        return self.ok, self.frame

    def release(self):
        self.released = True


def start(**fake):
    capture = FakeCapture(**fake)
    camera = Camera(0, SIZE, opener=lambda index, size: capture)
    return camera, capture


@mock.patch.object(camera_module, "WARMUP_FRAMES", 1)
@mock.patch.object(camera_module, "TIMED_FRAMES", 4)   # the real 35 frames at 8 fps would take 4 s
class CameraTest(unittest.TestCase):
    def test_good_camera_starts_and_hands_out_frames(self):
        camera, _ = start()
        camera.start()
        frame_id, frame = camera.newest()
        camera.stop()
        self.assertGreater(frame_id, 0)
        self.assertEqual(frame.shape, (1080, 1920, 3))
        self.assertEqual(camera.error, "")

    def test_refusals_say_why_and_release_the_camera(self):
        for fake, words in (({"size": (1280, 720)}, "1280x720"), ({"fps": 8}, "fps"),
                            ({"brightness": 3}, "black"), ({"ok": False}, "no picture"),
                            ({"frozen": True}, "never changes")):   # OBS Virtual Camera: a still placeholder
            with self.subTest(words=words):
                camera, capture = start(**fake)
                with self.assertRaises(CameraError) as caught:
                    camera.start()
                self.assertIn(words, str(caught.exception))
                self.assertIn(words, camera.error)
                self.assertTrue(capture.released)



class PickIndexTest(unittest.TestCase):
    NAMES = ["Integrated Webcam", "OBS Virtual Camera", "Logitech HD Webcam C615"]

    def test_the_named_camera_wins_whatever_its_index(self):
        self.assertEqual(camera_module.pick_index("c615", self.NAMES), 2)   # case does not matter

    def test_a_missing_camera_names_what_is_there(self):
        with self.assertRaises(CameraError) as caught:
            camera_module.pick_index("C615", self.NAMES[:2])
        self.assertIn("Integrated Webcam", str(caught.exception))


class ProbeTest(unittest.TestCase):
    def test_a_wrong_answer_is_asked_again(self):
        from ashserver.vision.__main__ import pick_number
        answers = iter(["", "9", "x", "2"])
        self.assertEqual(pick_number(3, ask=lambda prompt: next(answers)), 2)

if __name__ == "__main__":
    unittest.main()
