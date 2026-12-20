"""REST API and /ws with a temporary database and no broker (TestClient outside `with` skips the lifespan;
inside `with`, the runner runs and the MQTT link keeps retrying a broker that is not there)."""
import base64
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from ashserver.config import Settings
from ashserver.main import create_app
from ashserver.vision.photo import PhotoCheck, PhotoError


class ApiTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.app = create_app(Settings(db_path=Path(self.tmp.name) / "test.db", api_token="secret"))
        self.client = TestClient(self.app)
        self.auth = {"Authorization": "Bearer secret"}

    def tearDown(self):
        self.app.state.store.close()   # a second close (after the lifespan's) is harmless in sqlite3
        self.tmp.cleanup()

    def test_token_is_required(self):
        self.assertEqual(self.client.get("/api/status").status_code, 401)
        self.assertEqual(self.client.get("/api/status", headers={"Authorization": "Bearer wrong"}).status_code, 401)

    def test_status_and_telemetry(self):
        self.app.state.store.add_telemetry("r1", 50.0, {"battery_v": 3.8})
        status = self.client.get("/api/status", headers=self.auth).json()
        self.assertFalse(status["broker"]["connected"])
        self.assertEqual(status["vision"], {"ok": False, "reason": "off (start the server with ASH_VISION=1)"})
        self.assertEqual(status["robots"][0]["telemetry"]["battery_v"], 3.8)
        rows = self.client.get("/api/telemetry", params={"robot": "r1", "since": 0}, headers=self.auth).json()["rows"]
        self.assertEqual([r["ts"] for r in rows], [50.0])
        self.assertEqual(status["mission"]["phase"], "IDLE")
        self.assertIsNone(status["patrol"])   # off by default

    def test_status_says_when_the_patrol_is_on(self):
        app = create_app(Settings(db_path=Path(self.tmp.name) / "patrol.db", api_token="secret", patrol_minutes=15))
        try:
            patrol = TestClient(app).get("/api/status", headers=self.auth).json()["patrol"]
        finally:
            app.state.store.close()
        self.assertEqual(patrol, {"minutes": 15.0, "clean": True, "next_ts": None, "last": None})

    def test_the_built_web_app_is_served_at_the_root(self):
        dist = Path(self.tmp.name) / "dist"
        dist.mkdir()
        (dist / "index.html").write_text("<h1>Ash Sweeper</h1>", encoding="utf-8")
        app = create_app(Settings(db_path=Path(self.tmp.name) / "web.db", web_dist=dist))
        client = TestClient(app)
        self.assertIn("Ash Sweeper", client.get("/").text)
        self.assertEqual(client.get("/api/status").status_code, 200)   # the API still wins over the static files
        app.state.store.close()

    def test_commands_say_why_they_cannot_run(self):
        self.assertIn("vision not ready", self.client.post("/api/jobs", headers=self.auth).json()["detail"])
        self.assertEqual(self.client.post("/api/stop", headers=self.auth).json()["detail"], "no robot online")
        self.assertEqual(self.client.get("/api/map", headers=self.auth).json(), {"sim": False})
        self.assertEqual(self.client.post("/api/sim/reset", headers=self.auth).status_code, 409)

    def test_a_job_photo_is_served_or_404(self):
        store = self.app.state.store
        job_id = store.start_job("r1", 10.0)
        store.set_job_photo(job_id, b"\xff\xd8 jpeg")
        reply = self.client.get(f"/api/jobs/{job_id}/photo.jpg", headers=self.auth)
        self.assertEqual((reply.status_code, reply.headers["content-type"], reply.content),
                         (200, "image/jpeg", b"\xff\xd8 jpeg"))
        self.assertTrue(self.client.get("/api/jobs", headers=self.auth).json()["jobs"][0]["has_photo"])
        self.assertEqual(self.client.get(f"/api/jobs/{job_id + 1}/photo.jpg", headers=self.auth).status_code, 404)

    def test_frame_is_the_newest_picture_or_why_not(self):
        self.assertIn("vision not ready", self.client.get("/api/frame.jpg", headers=self.auth).json()["detail"])
        vision = self.app.state.vision
        vision.problem = ""
        picture = np.zeros((48, 64, 3), np.uint8)
        vision.camera = SimpleNamespace(error="", newest=lambda: (1, picture))
        vision.service = SimpleNamespace(last_patches=[([(5, 5), (20, 5), (20, 20)], 0.9)])
        reply = self.client.get("/api/frame.jpg", headers=self.auth)
        self.assertEqual((reply.status_code, reply.headers["content-type"]), (200, "image/jpeg"))
        self.assertTrue(reply.content.startswith(bytes([0xFF, 0xD8])))   # a JPEG
        self.assertFalse(picture.any())   # the outline went on a copy, never on the camera's own frame
        small = self.client.get("/api/frame.jpg", params={"width": 160}, headers=self.auth)
        self.assertEqual(small.status_code, 200)   # 160 is wider than the 64 px picture: sent as it is
        self.assertEqual(self.client.get("/api/frame.jpg", params={"width": 10}, headers=self.auth).status_code, 422)

    def test_camera_gives_the_lens_and_marker_pose_or_why_not(self):
        self.assertIn("vision not ready", self.client.get("/api/camera", headers=self.auth).json()["detail"])
        vision = self.app.state.vision
        vision.problem = ""
        vision.camera = SimpleNamespace(error="")
        pose = None

        async def marker_pose_async():
            return pose

        calibration = SimpleNamespace(camera_matrix=np.array([[1400, 0, 960], [0, 1400, 540], [0, 0, 1.0]]),
                                      image_size=(1920, 1080))
        vision.service = SimpleNamespace(marker_pose_async=marker_pose_async, finder=SimpleNamespace(calibration=calibration))
        self.assertEqual(self.client.get("/api/camera", headers=self.auth).json()["detail"], "marker not seen yet")
        pose = SimpleNamespace(rvec=np.zeros(3), tvec=np.array([0.0, 0.0, 600.0]))
        view = self.client.get("/api/camera", headers=self.auth).json()
        self.assertEqual(view, {"size": [1920, 1080], "k": [1400.0, 1400.0, 960.0, 540.0],
                                "rotation": [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0], "tvec": [0.0, 0.0, 600.0],
                                "roof_mm": 0.0})

    def test_check_says_why_it_cannot_run_and_checks_a_photo_when_it_can(self):
        photo = {"Authorization": "Bearer secret", "Content-Type": "image/jpeg"}
        self.assertIn("vision not ready", self.client.post("/api/check", content=b"x", headers=photo).json()["detail"])
        vision = self.app.state.vision
        vision.problem = ""
        vision.camera = SimpleNamespace(error="")
        seen = []

        async def check_photo_async(data):
            seen.append(data)
            if data == b"bad":
                raise PhotoError(400, "not a readable photo")
            return PhotoCheck(2, 0.91, b"jpeg-bytes")

        vision.service = SimpleNamespace(check_photo_async=check_photo_async)
        reply = self.client.post("/api/check", content=b"a photo", headers=photo).json()
        self.assertEqual((reply["ash"], reply["patches"], reply["best_conf"]), (True, 2, 0.91))
        self.assertEqual(base64.b64decode(reply["photo"]), b"jpeg-bytes")
        self.assertEqual(seen, [b"a photo"])
        refused = self.client.post("/api/check", content=b"bad", headers=photo)
        self.assertEqual((refused.status_code, refused.json()["detail"]), (400, "not a readable photo"))
        self.assertEqual(self.client.post("/api/check", content=b"", headers=photo).status_code, 400)   # nothing sent
        self.assertEqual(self.client.post("/api/check", content=b"x", headers={"Content-Type": "image/jpeg"}).status_code, 401)

    def test_check_waits_for_a_running_job_and_a_clean_desk_is_not_an_error(self):
        photo = {"Authorization": "Bearer secret", "Content-Type": "image/jpeg"}
        vision = self.app.state.vision
        vision.problem, vision.camera = "", SimpleNamespace(error="")

        async def clean_desk(data):
            return PhotoCheck(0, None, b"jpeg")

        vision.service = SimpleNamespace(check_photo_async=clean_desk)
        reply = self.client.post("/api/check", content=b"p", headers=photo).json()
        self.assertEqual((reply["ash"], reply["patches"], reply["best_conf"]), (False, 0, None))
        self.app.state.runner.mission = replace(self.app.state.runner.mission, phase="DRIVING")
        busy = self.client.post("/api/check", content=b"p", headers=photo)
        self.assertEqual((busy.status_code, busy.json()["detail"]), (409, "a job is running: check again when it ends"))

    def test_the_size_cap_counts_what_arrives_not_what_the_header_says(self):
        photo = {"Authorization": "Bearer secret", "Content-Type": "image/jpeg"}
        vision = self.app.state.vision
        vision.problem, vision.camera = "", SimpleNamespace(error="")
        called = []

        async def check_photo_async(data):
            called.append(len(data))
            return PhotoCheck(0, None, b"jpeg")

        vision.service = SimpleNamespace(check_photo_async=check_photo_async)
        chunked = (b"x" * 1024 for _ in range(9 * 1024))   # 9 MB with no Content-Length: sent in pieces
        reply = self.client.post("/api/check", content=chunked, headers=photo)
        self.assertEqual((reply.status_code, reply.json()["detail"]), (413, "photo is too big"))
        self.assertEqual(self.client.post("/api/check", content=bytes(9 * 1024 * 1024), headers=photo).status_code, 413)
        self.assertEqual(called, [])   # the model never saw either

    def test_one_photo_is_checked_at_a_time_and_clean_now_waits_for_it(self):
        photo = {"Authorization": "Bearer secret", "Content-Type": "image/jpeg"}
        state = self.app.state
        state.vision.problem, state.vision.camera = "", SimpleNamespace(error="")
        state.link.connected = True
        during = {}

        async def check_photo_async(data):
            if during:   # a nested call that was let through: stop here, so a broken guard fails the test instead of looping
                return PhotoCheck(0, None, b"jpeg")
            during["checking"] = state.checking
            during["clean_now"] = self.client.post("/api/jobs", headers=self.auth).json()["detail"]   # a tap while the model works
            during["second_check"] = self.client.post("/api/check", content=b"x", headers=photo).json()["detail"]
            raise PhotoError(400, "not a readable photo")

        state.vision.service = SimpleNamespace(check_photo_async=check_photo_async)
        self.assertEqual(self.client.post("/api/check", content=b"x", headers=photo).status_code, 400)
        self.assertEqual(during, {"checking": True, "clean_now": "a photo is being checked: try again in a moment",
                                  "second_check": "another photo is being checked: try again in a moment"})
        self.assertFalse(state.checking)   # released, even though the check failed

    def test_a_job_started_from_the_phone_is_recorded_as_such(self):
        self.app.state.vision.problem = ""
        self.app.state.link.connected = True
        self.assertEqual(self.client.post("/api/jobs?trigger=bogus", headers=self.auth).status_code, 422)
        self.assertEqual(self.client.post("/api/jobs?trigger=phone", headers=self.auth).json()["detail"], "no robot online")

    def test_clean_now_needs_the_broker(self):
        self.app.state.vision.problem = ""   # vision fine: the next check is the broker
        self.assertEqual(self.client.post("/api/jobs", headers=self.auth).json()["detail"], "broker not connected")

    def test_ws_needs_the_token(self):
        with self.assertRaises(WebSocketDisconnect):
            with self.client.websocket_connect("/ws?token=wrong") as ws:
                ws.receive_json()

    def test_ws_streams_what_the_mission_does(self):
        self.app.state.store.update_robot("r1", 50.0, online=True)
        with self.client, self.client.websocket_connect("/ws?token=secret") as ws:
            self.assertEqual(ws.receive_json()["type"], "hello")
            self.assertEqual(self.client.post("/api/stop", headers=self.auth).status_code, 202)
            event = ws.receive_json()
            while event["type"] != "flow":   # the broker link may report first
                event = ws.receive_json()
            self.assertEqual((event["source"], event["target"], event["label"]), ("mission", "mqtt", "cmd/stop"))


if __name__ == "__main__":
    unittest.main()
