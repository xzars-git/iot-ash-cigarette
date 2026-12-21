"""MQTT topic names and payload models: the Python side of contracts/asyncapi.yaml.

Where it sits
-------------
    robot ──MQTT──▶ mqtt_link ──parse_topic + model_validate──▶ store
    mission (later) ──model──▶ mqtt_link ──MQTT──▶ robot

contracts/asyncapi.yaml is the source of truth (the firmware is C++ and cannot import this file).
tests/test_contracts.py fails when this file and the YAML disagree, so the two cannot drift apart quietly.
Design: docs/backend-blueprint.md, section 6.
"""
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

PREFIX = "ashbot"
ROBOT_ID = re.compile(r"^[a-z0-9-]{1,32}$")   # from the robot's MAC; anything else is not one of ours
SERVER_HEARTBEAT = f"{PREFIX}/server/heartbeat"
SERVER_ONLINE = f"{PREFIX}/server/online"


class Payload(BaseModel):
    """Base for every payload. Unknown fields are ignored, so newer firmware can add a field without
    breaking an older server."""
    model_config = ConfigDict(extra="ignore")


# ---- robot → server ------------------------------------------------------------------------------------
class Telemetry(Payload):
    battery_v: float | None = None   # a node without a battery monitor (firmware/iot-ash) leaves it out
    temp_c: float | None = None
    humidity: float | None = None
    gas_raw: int | None = None   # the smoothed ADC counts the board's alarm works on
    gas_adc: int | None = None   # the newest single ADC reading, not smoothed: the raw truth
    gas_base: int | None = None  # the clean-air counts the board measured after its warm-up
    gas_ppm: float | None = None   # an ESTIMATE from the MQ-135 CO2 curve: rough and relative, not a lab number


class State(Payload):
    state: Literal["IDLE", "TURNING", "DRIVING", "SWEEPING", "DONE", "ERROR"]
    ts: int | None = None


class Online(Payload):
    online: bool
    ip: str | None = None
    fw: str | None = None


class Event(Payload):
    type: Literal["edge", "lifted", "tipped"]
    sensor: str | None = None


class Alarm(Payload):
    """Something a sensor node wants the owner to know at once: a gas alarm, or a part of the node that stopped working."""
    kind: Literal["gas", "camera_fault", "sensor_fault", "wifi_fault", "server_fault"]
    reading: int | None = None   # the gas reading (kind "gas"), or the reading that made the sensor look broken (kind "sensor_fault")
    seconds: int | None = None   # how long the part was down (a wifi_fault or server_fault is told after it came back)


class Health(Payload):
    """A sensor node's status: sent when it starts, at once when a part's state or the gas alarm changes, and every 30 s otherwise."""
    uptime_s: int
    gas_ok: bool       # the gas sensor gives a believable reading
    camera_ok: bool    # the camera delivers pictures
    gas_alarm: bool = False   # the gas alarm is on right now: the board decides (its own threshold), the web page only shows it
    wifi_dbm: int | None = None   # the Wi-Fi signal strength
    gas_fault: str | None = None  # why the gas sensor is not working: "below_min" or "above_max" (left out while it works)


class Ack(Payload):
    cmd_id: int
    result: Literal["done", "edge", "blocked", "timeout"]


# ---- server → robot ------------------------------------------------------------------------------------
class Goto(Payload):
    cmd_id: int
    turn_deg: float = Field(ge=-180, le=180)
    dist_cm: float = Field(ge=0, le=15)   # one stop-and-go step (0 = turn in place); the firmware caps it too


class Sweep(Payload):
    cmd_id: int


class Stop(Payload):
    cmd_id: int
    reason: str


class Heartbeat(Payload):
    ts: int


class ServerOnline(Payload):
    online: bool


# topic suffix after ashbot/{id}/ → payload model
ROBOT_TO_SERVER = {"telemetry": Telemetry, "state": State, "online": Online, "event": Event, "ack": Ack, "alarm": Alarm,
                   "health": Health}
SERVER_TO_ROBOT = {"cmd/goto": Goto, "cmd/sweep": Sweep, "cmd/stop": Stop}


def robot_topic(robot_id, suffix):
    """ashbot/{robot_id}/{suffix}, e.g. robot_topic("a1b2", "cmd/goto")."""
    return f"{PREFIX}/{robot_id}/{suffix}"


def parse_topic(topic):
    """"ashbot/a1b2/telemetry" → ("a1b2", "telemetry"); None for anything that is not a robot → server topic."""
    parts = topic.split("/", 2)
    # "server" is reserved: the server's own ashbot/server/online also matches the ashbot/+/online subscription
    if (len(parts) != 3 or parts[0] != PREFIX or parts[1] == "server" or not ROBOT_ID.match(parts[1])
            or parts[2] not in ROBOT_TO_SERVER):
        return None
    return parts[1], parts[2]
