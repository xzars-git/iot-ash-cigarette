"""mqtt_link.apply_message decodes robot messages into the store, and drops anything malformed (no broker)."""
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from ashserver.mqtt_link import apply_message
from ashserver.store.db import Store


def send(store, topic, payload, now=100.0):
    raw = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
    return apply_message(store, topic, raw, now)


class ApplyMessageTest(unittest.TestCase):
    def setUp(self):
        self.store = Store(":memory:")

    def tearDown(self):
        self.store.close()

    def test_telemetry_is_stored_and_robot_created(self):
        robot_id, suffix, message, alert = send(self.store, "ashbot/r1/telemetry", {"battery_v": 3.9, "temp_c": 28.5})
        self.assertEqual((robot_id, suffix, message.battery_v, alert), ("r1", "telemetry", 3.9, None))
        (robot,) = self.store.robots()
        self.assertEqual(robot["id"], "r1")
        self.assertEqual(robot["telemetry"]["battery_v"], 3.9)
        self.assertIsNone(robot["telemetry"]["humidity"])

    def test_a_sensor_node_without_a_battery_reading_is_accepted(self):
        """firmware/iot-ash is a gas-sensor board: no battery monitor, so its telemetry carries only gas_raw."""
        send(self.store, "ashbot/a1b2c3d4e5f6/telemetry", {"gas_raw": 412})
        (node,) = self.store.robots()
        self.assertEqual(node["telemetry"]["gas_raw"], 412)
        self.assertIsNone(node["telemetry"]["battery_v"])

    def test_the_raw_baseline_and_ppm_of_a_gas_reading_are_stored(self):
        send(self.store, "ashbot/a1b2c3/telemetry", {"gas_raw": 41, "gas_adc": 39, "gas_base": 12, "gas_ppm": 530.5})
        row = self.store.robots()[0]["telemetry"]
        self.assertEqual((row["gas_raw"], row["gas_adc"], row["gas_base"], row["gas_ppm"]), (41, 39, 12, 530.5))

    def test_the_reason_a_gas_sensor_is_not_working_is_kept_and_named_in_the_alert(self):
        send(self.store, "ashbot/a1b2c3/health", {"uptime_s": 5, "gas_ok": False, "camera_ok": True, "gas_fault": "below_min"})
        send(self.store, "ashbot/a1b2c3/alarm", {"kind": "sensor_fault", "reading": 3})
        self.assertEqual(self.store.robots()[0]["health"]["gas_fault"], "below_min")
        self.assertIn("(reading 3)", self.store.alerts(1)[0]["text"])

    def test_a_database_from_before_the_raw_columns_gets_them(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "old.db"
            old = sqlite3.connect(path)
            old.execute("CREATE TABLE telemetry (robot_id TEXT NOT NULL, ts REAL NOT NULL, battery_v REAL, temp_c REAL, humidity REAL, gas_raw INTEGER)")
            old.close()
            store = Store(path)
            columns = {row["name"] for row in store.conn.execute("PRAGMA table_info(telemetry)")}
            store.close()
        self.assertTrue({"gas_adc", "gas_base", "gas_ppm"} <= columns)

    def test_a_gas_alarm_becomes_an_alert_that_names_the_node_and_the_reading(self):
        send(self.store, "ashbot/a1b2c3/alarm", {"kind": "gas", "reading": 520})
        (alert,) = self.store.alerts()
        self.assertIn("Gas detected", alert["text"])
        self.assertIn("a1b2c3", alert["text"])
        self.assertIn("520", alert["text"])

    def test_a_part_that_stopped_working_becomes_an_alert_that_says_which(self):
        for kind, words in (("camera_fault", "camera"), ("sensor_fault", "gas sensor"), ("wifi_fault", "Wi-Fi")):
            with self.subTest(kind):
                send(self.store, "ashbot/a1b2c3/alarm", {"kind": kind, "seconds": 90})
                self.assertIn(words, self.store.alerts(1)[0]["text"])

    def test_a_lost_link_to_the_server_becomes_an_alert_with_its_length(self):
        send(self.store, "ashbot/a1b2c3/alarm", {"kind": "server_fault", "seconds": 90})
        text = self.store.alerts(1)[0]["text"]
        self.assertIn("server", text)
        self.assertIn("90 s", text)

    def test_a_node_that_goes_offline_raises_an_alert_once(self):
        send(self.store, "ashbot/a1b2c3/online", {"online": True})
        self.assertEqual(self.store.alerts(), [])
        *_, alert = send(self.store, "ashbot/a1b2c3/online", {"online": False}, now=101.0)   # the broker sends the last will
        self.assertIn("a1b2c3 went offline", alert)
        self.assertEqual([a["text"] for a in self.store.alerts()], [alert])
        send(self.store, "ashbot/a1b2c3/online", {"online": False}, now=102.0)               # a repeat is not a new event
        self.assertEqual(len(self.store.alerts()), 1)

    def test_a_node_first_heard_of_as_offline_is_not_an_alert(self):
        send(self.store, "ashbot/never-seen/online", {"online": False})   # a retained will from before this server knew it
        self.assertEqual(self.store.alerts(), [])

    def test_the_hourly_status_is_kept_with_the_time_it_arrived(self):
        send(self.store, "ashbot/a1b2c3/health", {"uptime_s": 18000, "gas_ok": True, "camera_ok": False, "gas_alarm": True, "wifi_dbm": -52}, now=500.0)
        (node,) = self.store.robots()
        self.assertEqual(node["health"], {"ts": 500.0, "uptime_s": 18000, "gas_ok": True, "camera_ok": False, "gas_alarm": True, "wifi_dbm": -52, "gas_fault": None})
        self.assertEqual(node["last_seen"], 500.0)

    def test_a_status_without_the_alarm_flag_means_no_alarm(self):
        send(self.store, "ashbot/a1b2c3/health", {"uptime_s": 5, "gas_ok": True, "camera_ok": True})   # an older firmware
        self.assertFalse(self.store.robots()[0]["health"]["gas_alarm"])

    def test_a_robot_that_never_sent_a_status_has_none(self):
        send(self.store, "ashbot/r1/telemetry", {"battery_v": 3.9})
        self.assertIsNone(self.store.robots()[0]["health"])

    def test_online_and_state_update_the_robot(self):
        send(self.store, "ashbot/r1/online", {"online": True, "ip": "192.168.1.40", "fw": "0.1.0"})
        send(self.store, "ashbot/r1/state", {"state": "DRIVING"}, now=101.0)
        send(self.store, "ashbot/r1/online", {"online": False}, now=102.0)   # last will: ip / fw stay known
        (robot,) = self.store.robots()
        self.assertEqual((robot["online"], robot["state"], robot["ip"], robot["last_seen"]),
                         (False, "DRIVING", "192.168.1.40", 102.0))

    def test_the_robot_firmwares_first_messages_are_accepted(self):
        """The first robot firmware (git commit ab5b26b, since removed) built these two strings byte for byte, and the robot firmware
        to come must too (the id is the board's MAC, lowercase): the
        server must read them, or the first real robot would never show as online."""
        topic = "ashbot/a1b2c3d4e5f6/online"
        send(self.store, topic, b'{"online":true,"ip":"192.168.1.37","fw":"0.1.0-online"}')
        self.assertEqual(self.store.online_robot_id(), "a1b2c3d4e5f6")
        send(self.store, topic, b'{"online":false}', now=101.0)   # the last will
        self.assertIsNone(self.store.online_robot_id())

    def test_malformed_messages_are_dropped(self):
        cases = [("ashbot/r1/telemetry", b"not json"),
                 ("ashbot/r1/telemetry", {"gas_raw": "lots"}),       # a reading that is not a number
                 ("ashbot/r1/alarm", {"kind": "earthquake"}),         # not a kind the contract knows
                 ("ashbot/r1/health", {"uptime_s": 5}),               # the flags are required
                 ("ashbot/r1/state", {"state": "FLYING"}),
                 ("ashbot/R1/telemetry", {"battery_v": 3.9}),        # not a valid robot id
                 ("ashbot/r1/telemetry", b"\xff\xfe")]
        for topic, payload in cases:
            with self.subTest(topic=topic, payload=payload):
                self.assertIsNone(send(self.store, topic, payload))
        self.assertEqual(self.store.robots(), [])

    def test_a_locked_database_does_not_lose_the_message_or_stop_the_link(self):
        # a robot's ack must still reach the mission when its row cannot be written: no ack means a stop after 10 s
        def locked(*args, **kwargs):
            raise sqlite3.OperationalError("database is locked")

        self.store.update_robot = self.store.add_telemetry = locked
        for topic, payload in (("ashbot/r1/ack", {"cmd_id": 7, "result": "done"}),
                               ("ashbot/r1/telemetry", {"battery_v": 3.9}),
                               ("ashbot/r1/online", {"online": False})):
            with self.subTest(topic=topic):
                decoded = send(self.store, topic, payload)
                self.assertEqual(decoded[:2], (topic.split("/")[1], topic.split("/")[2]))

    def test_telemetry_since_filters_and_orders(self):
        for now in (10.0, 30.0, 20.0):
            send(self.store, "ashbot/r1/telemetry", {"battery_v": now / 10}, now=now)
        self.assertEqual([row["ts"] for row in self.store.telemetry("r1", since=15.0)], [20.0, 30.0])



class JobsTest(unittest.TestCase):
    def test_a_job_left_open_by_a_crash_is_aborted_on_the_next_start(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "jobs.db"
            store = Store(path)
            store.start_job("r1", 10.0)          # the server dies here: the job never ends
            store.close()
            store = Store(path)                   # next start
            (job,) = store.jobs()
            self.assertEqual((job["result"], job["reason"]), ("aborted", "server restarted mid-job"))
            store.close()

    def test_a_job_keeps_its_result_counts_and_photo(self):
        store = Store(":memory:")
        job_id = store.start_job("r1", 10.0)
        store.set_job_photo(job_id, b"jpeg bytes")
        store.end_job(job_id, 70.0, "done", "desk clean", ash_found=3, ash_left=0, sweeps=3)
        (job,) = store.jobs()
        self.assertEqual((job["ash_found"], job["ash_left"], job["sweeps"], job["has_photo"]), (3, 0, 3, True))
        self.assertNotIn("photo", job)   # the list stays JSON: the picture has its own route
        self.assertEqual(store.job_photo(job_id), b"jpeg bytes")
        self.assertIsNone(store.job_photo(job_id + 1))
        store.close()

    def test_a_database_from_before_job_results_gets_the_new_columns(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "old.db"
            old = sqlite3.connect(path)
            old.execute("CREATE TABLE cleaning_jobs (id INTEGER PRIMARY KEY, robot_id TEXT NOT NULL, "
                        "trigger TEXT NOT NULL, started REAL NOT NULL, ended REAL, result TEXT, reason TEXT)")
            old.execute("INSERT INTO cleaning_jobs (robot_id, trigger, started, ended, result) "
                        "VALUES ('r1', 'manual', 1, 2, 'done')")
            old.commit()
            old.close()
            store = Store(path)
            (job,) = store.jobs()
            self.assertEqual((job["ash_found"], job["sweeps"], job["has_photo"]), (None, 0, False))
            store.close()


class LinkAlarmTest(unittest.TestCase):
    def test_an_alert_reaches_the_web_app_at_once_as_an_alert_event(self):
        from ashserver.mqtt_link import Link, apply_message
        store, events = Store(":memory:"), []
        hub = SimpleNamespace(flow=lambda *a, **k: None, publish=lambda kind, **fields: events.append((kind, fields)))
        link = Link(hub)
        link.received(*apply_message(store, "ashbot/n1/alarm", b'{"kind":"gas","reading":612}', 100.0))
        link.received(*apply_message(store, "ashbot/n1/telemetry", b'{"gas_raw":1}', 101.0))   # an ordinary message raises no alert
        self.assertEqual([kind for kind, _ in events], ["alert"])
        self.assertIn("612", events[0][1]["text"])
        store.close()


if __name__ == "__main__":
    unittest.main()
