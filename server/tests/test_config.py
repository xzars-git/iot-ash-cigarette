"""config.Settings.from_env: every ASH_<FIELD> is read and converted to its field's type."""
import os
import unittest
from pathlib import Path
from unittest import mock

from ashserver.config import Settings


class FromEnvTest(unittest.TestCase):
    def test_types_and_defaults(self):
        env = {"ASH_VISION": "1", "ASH_CAMERA_INDEX": "2", "ASH_ROOF_HEIGHT_MM": "92.5", "ASH_WEIGHTS": "w.pt",
               "ASH_BROKER_HOST": "10.0.0.5"}
        with mock.patch.dict(os.environ, env, clear=True):
            settings = Settings.from_env()
        self.assertIs(settings.vision, True)
        self.assertEqual((settings.camera_index, settings.roof_height_mm), (2, 92.5))
        self.assertEqual((settings.weights, settings.broker_host), (Path("w.pt"), "10.0.0.5"))
        self.assertEqual(settings.broker_port, 1883)   # not set: default

    def test_spaces_around_a_value_are_ignored(self):
        # cmd's `set ASH_SIM=1 && python ...` stores "1 " (the space before &&): it must still mean on
        with mock.patch.dict(os.environ, {"ASH_SIM": "1 ", "ASH_CAMERA_INDEX": " 2"}, clear=True):
            settings = Settings.from_env()
        self.assertEqual((settings.sim, settings.camera_index), (True, 2))

    def test_vision_off_unless_asked(self):
        with mock.patch.dict(os.environ, {"ASH_VISION": "0"}, clear=True):
            self.assertIs(Settings.from_env().vision, False)


if __name__ == "__main__":
    unittest.main()
