"""contracts.py must match contracts/asyncapi.yaml (the source of truth), and topic parsing must reject junk."""
import unittest
from pathlib import Path

import yaml

from ashserver import contracts

SPEC = yaml.safe_load((Path(__file__).resolve().parents[2] / "contracts" / "asyncapi.yaml").read_text("utf-8"))


def model_for(address):
    """The pydantic model the code uses for a channel address from the YAML."""
    fixed = {contracts.SERVER_HEARTBEAT: contracts.Heartbeat, contracts.SERVER_ONLINE: contracts.ServerOnline}
    if address in fixed:
        return fixed[address]
    suffix = address.removeprefix("ashbot/{robotId}/")
    return {**contracts.ROBOT_TO_SERVER, **contracts.SERVER_TO_ROBOT}[suffix]


class ContractMatchesSpecTest(unittest.TestCase):
    def test_every_channel_has_a_model_with_the_same_fields(self):
        schemas = SPEC["components"]["schemas"]
        for name, channel in SPEC["channels"].items():
            with self.subTest(channel=name):
                model = model_for(channel["address"])
                schema = schemas[model.__name__]
                self.assertEqual(set(schema["properties"]), set(model.model_fields))
                required = {f for f, info in model.model_fields.items() if info.is_required()}
                self.assertEqual(set(schema["required"]), required)

    def test_every_model_has_a_channel(self):
        in_spec = {model_for(c["address"]) for c in SPEC["channels"].values()}
        in_code = {*contracts.ROBOT_TO_SERVER.values(), *contracts.SERVER_TO_ROBOT.values(),
                   contracts.Heartbeat, contracts.ServerOnline}
        self.assertEqual(in_spec, in_code)


class ParseTopicTest(unittest.TestCase):
    def test_robot_topics(self):
        self.assertEqual(contracts.parse_topic("ashbot/a1b2/telemetry"), ("a1b2", "telemetry"))
        self.assertEqual(contracts.parse_topic("ashbot/fake-1/online"), ("fake-1", "online"))

    def test_rejects_other_topics(self):
        # ashbot/server/online matches the subscription ashbot/+/online, so "server" must not count as a robot
        for topic in ("ashbot/a1b2/cmd/goto", "ashbot/server/heartbeat", "ashbot/server/online", "ash/a1b2/state",
                      "ashbot/A1B2/state", "ashbot/a1b2/unknown", "ashbot/a1b2"):
            with self.subTest(topic=topic):
                self.assertIsNone(contracts.parse_topic(topic))

    def test_goto_step_is_capped(self):
        with self.assertRaises(ValueError):
            contracts.Goto(cmd_id=1, turn_deg=0, dist_cm=40)


if __name__ == "__main__":
    unittest.main()
