"""mission/runner.py: the shell around the machine must survive failures around it (broker, database)."""
import asyncio
import sqlite3
import unittest
from unittest import mock

import aiomqtt

from ashserver import contracts
from ashserver.events import Hub
from ashserver.mission import runner as runner_module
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



class FlakyLink(RecordingLink):
    """The broker is gone for the first send, back for the next."""

    async def send(self, robot_id, suffix, message):
        if not self.sent and not getattr(self, "failed", False):
            self.failed = True
            raise ConnectionError("broker not connected")
        await super().send(robot_id, suffix, message)


class RetryAndTimeoutTest(unittest.IsolatedAsyncioTestCase):
    async def test_a_stop_that_could_not_be_sent_is_sent_again(self):
        link, store = FlakyLink(), Store(":memory:")
        runner = Runner(store, Hub(), link, measure=None)
        with mock.patch.object(runner_module, "TICK_S", 0.01):
            task = asyncio.create_task(runner.run())
            try:
                runner.stop("r1")
                for _ in range(100):
                    await asyncio.sleep(0.01)
                    if link.sent:
                        break
                self.assertEqual(link.sent, ["cmd/stop"])
            finally:
                task.cancel()
                store.close()

    async def test_a_stuck_measurement_becomes_an_unusable_observation(self):
        async def stuck():
            await asyncio.sleep(60)

        runner = Runner(Store(":memory:"), Hub(), RecordingLink(), stuck)
        with mock.patch.object(runner_module, "MEASURE_TIMEOUT_S", 0.01):
            await runner._measure(0)
        measured = runner.queue.get_nowait()
        self.assertIn("timed out", measured.observation.reason)

if __name__ == "__main__":
    unittest.main()


class TriggerTest(unittest.IsolatedAsyncioTestCase):
    async def test_the_job_remembers_what_started_it(self):
        store = Store(":memory:")
        runner = Runner(store, Hub(), RecordingLink(), measure=lambda: asyncio.sleep(3600))
        task = asyncio.create_task(runner.run())
        try:
            runner.clean_now("r1", trigger="phone")
            for _ in range(100):
                await asyncio.sleep(0.01)
                if store.jobs():
                    break
            self.assertEqual(store.jobs()[0]["trigger"], "phone")
        finally:
            task.cancel()
            store.close()
