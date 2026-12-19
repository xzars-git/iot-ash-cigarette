"""REST API with a temporary database and no broker (TestClient outside `with` skips the lifespan)."""
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from ashserver.config import Settings
from ashserver.main import create_app


class ApiTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.app = create_app(Settings(db_path=Path(self.tmp.name) / "test.db", api_token="secret"))
        self.client = TestClient(self.app)
        self.auth = {"Authorization": "Bearer secret"}

    def tearDown(self):
        self.app.state.store.close()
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


if __name__ == "__main__":
    unittest.main()
