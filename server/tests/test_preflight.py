"""preflight: each check says OK or what to fix; the start steps appear only when everything passed."""
import socket
import unittest
from pathlib import Path

from ashserver import preflight
from ashserver.preflight import Check, check_broker, check_file, check_packages, report


class ChecksTest(unittest.TestCase):
    def test_missing_packages_give_each_install_command_once(self):
        result = check_packages(find=lambda name: None if name in ("fastapi", "websockets") else object())
        self.assertFalse(result.ok)
        self.assertEqual(result.fix, "python -m pip install -r requirements.txt")

    def test_a_closed_port_is_not_mosquitto(self):
        with socket.socket() as probe:   # a port that was free a moment ago: nothing listens there
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        self.assertFalse(check_broker("127.0.0.1", port).ok)

    def test_a_missing_file_says_how_to_get_it(self):
        result = check_file("Model file", Path("no/such/model.pt"), "git pull")
        self.assertEqual((result.ok, result.fix), (False, "git pull"))


class ReportTest(unittest.TestCase):
    def test_start_steps_only_when_all_pass(self):
        good = Check("Mosquitto", True, "answers")
        self.assertIn(preflight.START_STEPS.splitlines()[0], report([good]))
        text = report([good, Check("Webcam", False, "5 fps", "replug it")])
        self.assertIn("[FIX] Webcam", text)
        self.assertIn("-> replug it", text)
        self.assertNotIn("Everything is ready", text)


if __name__ == "__main__":
    unittest.main()
