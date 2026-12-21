"""Gas clips: the wire format check (pure), the Store, and the three /api/clips routes with a temporary database."""
import struct
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

from ashserver import clips
from ashserver.api import routes
from ashserver.clips import ClipError, check_clip
from ashserver.config import Settings
from ashserver.main import create_app
from ashserver.store.db import Store

SOI, EOI = bytes.fromhex("ffd8"), bytes.fromhex("ffd9")   # a JPEG starts with FFD8 and ends with FFD9


def jpeg(fill=b"x"):
    return SOI + fill * 10 + EOI


def clip(*frames):
    """The wire format: each frame as a 4-byte little-endian length, then the JPEG bytes."""
    return b"".join(struct.pack("<I", len(frame)) + frame for frame in frames)


class CheckClipTest(unittest.TestCase):
    def test_counts_the_frames_of_a_good_clip(self):
        self.assertEqual(check_clip(clip(jpeg(b"a"), jpeg(b"b"), jpeg(b"c"))), 3)

    def test_refuses_what_is_not_a_clip_and_says_why(self):
        bad = {
            "no frames": b"",
            "truncated header": b"\x01\x00",
            "runs past the end": struct.pack("<I", 500) + jpeg(),
            "not a JPEG": clip(b"hello world!"),
            "no end marker": clip(SOI + b"x" * 10),
            "too small to be a JPEG": clip(b"\xff"),
        }
        for name, body in bad.items():
            with self.subTest(name):
                with self.assertRaises(ClipError):
                    check_clip(body)

    def test_a_clip_with_too_many_frames_is_refused(self):
        with mock.patch.object(clips, "MAX_FRAMES", 2):
            with self.assertRaises(ClipError):
                check_clip(clip(jpeg(), jpeg(), jpeg()))


class ClipStoreTest(unittest.TestCase):
    def setUp(self):
        self.store = Store(":memory:")

    def tearDown(self):
        self.store.close()

    def test_a_clip_is_stored_listed_without_its_data_and_read_back(self):
        body = clip(jpeg(), jpeg())
        clip_id = self.store.add_clip("a1b2c3", 100.0, 10.0, 2, 1, 612, body)
        (row,) = self.store.clips()
        self.assertEqual(row, {"id": clip_id, "robot_id": "a1b2c3", "ts": 100.0, "fps": 10.0, "frames": 2,
                               "trigger_frame": 1, "gas_raw": 612, "size": len(body)})
        self.assertEqual(self.store.clip_data(clip_id), body)
        self.assertIsNone(self.store.clip_data(clip_id + 1))

    def test_only_the_newest_clips_are_kept(self):
        for index in range(5):
            self.store.add_clip("n", float(index), 10.0, 1, 0, None, clip(jpeg()), keep=3)
        self.assertEqual([c["ts"] for c in self.store.clips()], [4.0, 3.0, 2.0])   # newest first


class ClipRouteTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.app = create_app(Settings(db_path=Path(self.tmp.name) / "test.db", api_token="secret"))
        self.client = TestClient(self.app)
        self.auth = {"Authorization": "Bearer secret"}
        self.query = "node=a1b2c3d4e5f6&fps=10&trigger_frame=1&gas=612"

    def tearDown(self):
        self.app.state.store.close()
        self.tmp.cleanup()

    def post(self, body, query=None, headers=None):
        return self.client.post(f"/api/clips?{query or self.query}", content=body, headers=self.auth if headers is None else headers)

    def test_a_clip_can_be_sent_listed_and_downloaded(self):
        body = clip(jpeg(b"a"), jpeg(b"b"), jpeg(b"c"))
        reply = self.post(body)
        self.assertEqual(reply.status_code, 201)
        clip_id = reply.json()["id"]
        listing = self.client.get("/api/clips", headers=self.auth).json()["clips"]
        self.assertEqual([(c["id"], c["frames"], c["trigger_frame"], c["gas_raw"]) for c in listing], [(clip_id, 3, 1, 612)])
        data = self.client.get(f"/api/clips/{clip_id}/data", headers=self.auth)
        self.assertEqual((data.status_code, data.content), (200, body))

    def test_a_clip_raises_an_alert_that_points_to_the_replay(self):
        self.post(clip(jpeg(), jpeg()))
        (alert,) = self.client.get("/api/alerts", headers=self.auth).json()["alerts"]
        self.assertIn("Replay #1", alert["text"])          # the gas alarm itself was announced when it happened (mqtt alarm)
        self.assertIn("a1b2c3d4e5f6", alert["text"])
        self.assertNotIn("Gas detected", alert["text"])

    def test_bad_clips_and_bad_parameters_are_refused(self):
        self.assertEqual(self.post(b"not a clip").status_code, 400)
        self.assertEqual(self.post(clip(jpeg(), jpeg()), "node=a1&fps=10&trigger_frame=5").status_code, 400)   # past the last frame
        self.assertEqual(self.post(clip(jpeg()), "node=A1&fps=10&trigger_frame=0").status_code, 422)            # not a valid node id
        self.assertEqual(self.post(clip(jpeg()), "node=a1&fps=0&trigger_frame=0").status_code, 422)
        self.assertEqual(self.client.get("/api/clips/99/data", headers=self.auth).status_code, 404)

    def test_the_token_is_required(self):
        self.assertEqual(self.post(clip(jpeg()), headers={}).status_code, 401)

    def test_a_clip_over_the_size_cap_is_refused_as_it_arrives(self):
        with mock.patch.object(routes, "MAX_CLIP_BYTES", 50):
            self.assertEqual(self.post(clip(jpeg(b"y" * 40))).status_code, 413)


if __name__ == "__main__":
    unittest.main()
