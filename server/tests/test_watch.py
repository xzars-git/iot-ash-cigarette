"""tools/watch.py: each /ws event becomes one readable sentence; the frequent pose events are not printed."""
import unittest

from tools.watch import story


class StoryTest(unittest.TestCase):
    def test_events_read_as_sentences(self):
        goto = {"type": "flow", "source": "mission", "target": "mqtt", "label": "cmd/goto",
                "payload": {"cmd_id": 1, "turn_deg": -19.0, "dist_cm": 15.0}}
        self.assertEqual(story(goto), 'mission → mqtt: cmd/goto {"cmd_id": 1, "turn_deg": -19.0, "dist_cm": 15.0}')
        state = {"type": "state", "previous": "LOCATING", "phase": "DRIVING", "reason": "turn -19°, drive 15.0 cm"}
        self.assertEqual(story(state), "MISSION LOCATING → DRIVING: turn -19°, drive 15.0 cm")
        seen = {"type": "observation", "patches": 2, "reason": "", "targets": [{"dist_cm": 31.6, "turn_deg": 18.4}]}
        self.assertEqual(story(seen), "SEEN 2 ash patches, targets [31.6 cm at +18°]")

    def test_pose_is_too_frequent_to_print(self):
        self.assertIsNone(story({"type": "pose", "x": 1.0}))


if __name__ == "__main__":
    unittest.main()
