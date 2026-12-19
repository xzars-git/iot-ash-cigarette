"""mission/runner.py: the shell around the machine must survive failures around it (broker, database)."""
import asyncio
import sqlite3
import unittest

import aiomqtt

from ashserver import contracts
from ashserver.events import Hub
from ashserver.mission.runner import Runner
from ashserver.mqtt_link import Link
from ashserver.store.db import Store


class BrokenClient:
    async def publish(self, *args, **kwargs):
        raise aiomqtt.MqttError("connection lost")


class RecordingLink:
    def __init__(self):
        self.sent = []

    async def send(self, robot_id, suffix, message):
        self.sent.append(suffix)


class FailingStore(Store):
    def start_job(self, *args, **kwargs):
        raise sqlite3.OperationalError("database is locked")


class LinkTest(unittest.IsolatedAsyncioTestCase):
    async def test_a_dropped_broker_is_a_connection_error(self):
        link = Link(Hub(), client=BrokenClient())
        with self.assertRaises(ConnectionError):
            await link.send("r1", "cmd/stop", contracts.Stop(cmd_id=1, reason="test"))


class RunnerSurvivesTest(unittest.IsolatedAsyncioTestCase):
    async def test_a_failed_database_write_does_not_kill_the_runner(self):
        link, store = RecordingLink(), FailingStore(":memory:")
        runner = Runner(store, Hub(), link, measure=None)
        task = asyncio.create_task(runner.run())
        try:
            runner.clean_now("r1")   # start_job raises inside the runner
            runner.stop("r1")        # the stop must still go out
            for _ in range(50):
                await asyncio.sleep(0.01)
                if link.sent:
                    break
            self.assertEqual(link.sent, ["cmd/stop"])
            self.assertFalse(task.done())
        finally:
            task.cancel()
            store.close()


if __name__ == "__main__":
    unittest.main()
