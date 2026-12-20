"""vision/camera.py: the start checks refuse a wrong size, a slow camera and a black picture, with the reason."""
import time
import unittest
from unittest import mock

import cv2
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



@mock.patch.object(camera_module, "WARMUP_FRAMES", 1)
@mock.patch.object(camera_module, "TIMED_FRAMES", 4)
class SleepTest(unittest.TestCase):
    """An idle camera is released (the webcam's light goes off, the USB and the CPU rest); the next picture wakes it."""

    def make(self, *captures):
        self.opened = list(captures)
        self.used = []

        def opener(index, size):
            self.used.append(self.opened.pop(0))
            return self.used[-1]
        return Camera(0, SIZE, opener=opener)

    def idle_for(self, camera, seconds):
        camera.last_used -= seconds   # pretend the last picture was asked for this long ago

    def test_an_idle_camera_is_released_and_the_next_picture_wakes_it(self):
        camera = self.make(FakeCapture(), FakeCapture())
        camera.start()
        self.idle_for(camera, 600)
        camera.tend(idle_s=300)
        self.assertTrue(self.used[0].released)
        self.assertTrue(camera.sleeping)
        self.assertEqual(camera.error, "")          # asleep is not a fault: the status stays green
        frame_id, frame = camera.newest()           # asking for a picture wakes it
        self.assertEqual(len(self.used), 2)
        self.assertIsNotNone(frame)
        self.assertFalse(camera.sleeping)
        camera.stop()

    def test_a_camera_that_was_asked_for_lately_stays_awake(self):
        camera = self.make(FakeCapture())
        camera.start()
        camera.newest()
        camera.tend(idle_s=300)
        self.assertFalse(camera.sleeping)
        self.assertEqual(len(self.used), 1)
        camera.stop()

    def test_idle_zero_never_sleeps(self):
        camera = self.make(FakeCapture())
        camera.start()
        self.idle_for(camera, 10_000)
        camera.tend(idle_s=0)
        self.assertFalse(camera.sleeping)
        camera.stop()

    def test_no_stale_picture_is_served_while_asleep_or_after_a_failed_wake(self):
        camera = self.make(FakeCapture(), FakeCapture(ok=False))
        camera.start()
        self.idle_for(camera, 600)
        camera.tend(idle_s=300)
        frame_id, frame = camera.newest()           # the wake fails: the picture from before the sleep must not come back
        self.assertIsNone(frame)
        self.assertIn("no picture", camera.error)
        self.assertTrue(camera.sleeping)

    def test_a_failed_wake_is_tried_again_by_the_next_tend_until_it_works(self):
        camera = self.make(FakeCapture(), FakeCapture(ok=False), FakeCapture())
        camera.start()
        self.idle_for(camera, 600)
        camera.tend(idle_s=300)
        camera.newest()                             # fails, error set
        camera.tend(idle_s=300)                     # the third camera works: the fault heals by itself
        self.assertEqual(camera.error, "")
        self.assertFalse(camera.sleeping)
        self.assertIsNotNone(camera.newest()[1])
        camera.stop()

    def test_a_reader_that_died_is_restarted(self):
        first = FakeCapture()
        camera = self.make(first, FakeCapture())
        camera.start()
        first.ok = False                            # unplugged, or another app took the camera
        camera.thread.join(2)
        self.assertIn("stopped giving pictures", camera.error)
        camera.tend(idle_s=300)
        self.assertEqual(camera.error, "")
        self.assertEqual(len(self.used), 2)
        camera.stop()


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


class PickyDevice:
    """A DirectShow camera that takes MJPEG only when it is asked for after the size (like some drivers)."""
    opened = []

    def __init__(self, index, backend):
        self.calls, self.released = [], False
        PickyDevice.opened.append(self)

    def set(self, prop, value):
        self.calls.append(prop)
        return True

    def get(self, prop):
        mjpeg_last = self.calls[-1:] == [cv2.CAP_PROP_FOURCC] and cv2.CAP_PROP_FRAME_WIDTH in self.calls
        return cv2.VideoWriter_fourcc(*("MJPG" if mjpeg_last else "YUY2"))

    def release(self):
        self.released = True


class OpenCaptureTest(unittest.TestCase):
    def test_tries_recipes_until_the_camera_takes_mjpeg(self):
        PickyDevice.opened = []
        tried = []
        capture = camera_module.open_capture(1, SIZE, tried, video_capture=PickyDevice)
        self.assertEqual(camera_module.mode_of(capture), "MJPG")
        self.assertEqual([mode for _, mode in tried], ["YUY2", "MJPG"])   # the first recipe failed, the second won
        self.assertTrue(PickyDevice.opened[0].released)                   # the failed attempt let the camera go

if __name__ == "__main__":
    unittest.main()
