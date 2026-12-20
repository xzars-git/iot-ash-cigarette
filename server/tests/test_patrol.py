"""Patrol: every N minutes the desk is checked on its own; what it does with what it sees is decided by plan() (pure)
and carried out by Patrol.check_once (checked here with a real in-memory Store and plain fakes for the rest)."""
import asyncio
import unittest
from types import SimpleNamespace

from ashserver.config import Settings
from ashserver.patrol import Patrol, plan
from ashserver.store.db import Store


def seen(targets=1, reason=""):
    return SimpleNamespace(reason=reason, targets=[object()] * targets)


class PlanTest(unittest.TestCase):
    def test_ash_with_the_robot_free_and_the_last_job_fine_means_clean(self):
        for last in (None, "done"):
            self.assertEqual(plan(seen(), last, clean=True), ("clean", ""))

    def test_an_owners_stop_or_a_failed_job_means_an_alert_not_a_robot_on_the_move(self):
        for last in ("stopped", "aborted"):
            action, why = plan(seen(), last, clean=True)
            self.assertEqual(action, "alert")
            self.assertIn(last, why)

    def test_alert_only_mode_never_cleans(self):
        self.assertEqual(plan(seen(), "done", clean=False)[0], "alert")

    def test_nothing_to_do_when_the_desk_is_clean_or_the_view_is_unusable(self):
        self.assertEqual(plan(seen(targets=0), "done", clean=True)[0], "skip")
        self.assertEqual(plan(seen(targets=2, reason="marker not seen"), "done", clean=True), ("skip", "marker not seen"))


class FakeRunner:
    def __init__(self, phase="IDLE"):
        self.mission, self.started = SimpleNamespace(phase=phase), []

    def clean_now(self, robot_id, trigger):
        self.started.append((robot_id, trigger))


class CheckOnceTest(unittest.TestCase):
    def setUp(self):
        self.store = Store(":memory:")
        self.store.update_robot("r1", 100.0, online=True)
        self.measured = 0
        self.observation = seen()

    def tearDown(self):
        self.store.close()

    def patrol(self, phase="IDLE", clean=True, vision_reason="", connected=True, checking=False):
        self.runner = FakeRunner(phase)
        published = self.published = []
        state = SimpleNamespace(
            store=self.store, runner=self.runner, link=SimpleNamespace(connected=connected), checking=checking,
            vision=SimpleNamespace(reason=vision_reason), hub=SimpleNamespace(publish=lambda kind, **f: published.append((kind, f))))

        async def measure():
            self.measured += 1
            return self.observation
        return Patrol(Settings(patrol_minutes=15, patrol_clean=clean), state, measure)

    def run_once(self, patrol):
        return asyncio.run(patrol.check_once())

    def test_ash_on_the_desk_starts_a_job_with_the_auto_trigger(self):
        patrol = self.patrol()
        self.assertEqual(self.run_once(patrol), "clean")
        self.assertEqual(self.runner.started, [("r1", "auto")])

    def test_alert_only_mode_writes_an_alert_and_starts_nothing(self):
        patrol = self.patrol(clean=False)
        self.assertEqual(self.run_once(patrol), "alert")
        self.assertEqual(self.runner.started, [])
        (alert,) = self.store.alerts()
        self.assertIn("Patrol", alert["text"])
        self.assertEqual(self.published[0][0], "alert")

    def test_the_same_ash_does_not_raise_the_same_alert_every_check(self):
        patrol = self.patrol(clean=False)
        for _ in range(3):
            self.assertEqual(self.run_once(patrol), "alert")
        self.assertEqual(len(self.store.alerts()), 1)       # ash that stays is not news after the first alert
        self.observation = seen(targets=0)                   # someone cleaned it by hand: the desk is clean again
        self.run_once(patrol)
        self.observation = seen()                            # new ash is news again
        self.run_once(patrol)
        self.assertEqual(len(self.store.alerts()), 2)
        job = self.store.start_job("r1", 300.0)              # a job ran in between: a fresh alert is allowed too
        self.store.end_job(job, 310.0, "done", "desk clean")
        self.run_once(patrol)
        self.assertEqual(len(self.store.alerts()), 3)

    def test_after_a_stop_the_robot_is_left_alone(self):
        job = self.store.start_job("r1", 200.0)
        self.store.end_job(job, 210.0, "stopped", "stop pressed")
        self.assertEqual(self.run_once(self.patrol()), "alert")
        self.assertEqual(self.runner.started, [])

    def test_it_does_not_even_measure_when_something_else_is_using_the_camera_or_robot(self):
        cases = {"a job runs": dict(phase="DRIVING"), "vision is off": dict(vision_reason="off"),
                 "no broker": dict(connected=False), "a phone photo is being checked": dict(checking=True)}
        for name, fields in cases.items():
            with self.subTest(name):
                patrol = self.patrol(**fields)
                self.assertEqual(self.run_once(patrol), "busy")
        self.assertEqual(self.measured, 0)

    def test_no_robot_online_means_no_measurement_either(self):
        self.store.update_robot("r1", 101.0, online=False)
        self.assertEqual(self.run_once(self.patrol()), "busy")
        self.assertEqual(self.measured, 0)

    def test_a_job_that_started_during_the_measurement_wins(self):
        patrol = self.patrol()

        async def measure_and_meanwhile_a_job_starts():
            self.runner.mission = SimpleNamespace(phase="LOCATING")   # the owner pressed Clean now
            return self.observation
        patrol.measure = measure_and_meanwhile_a_job_starts
        self.assertEqual(self.run_once(patrol), "busy")
        self.assertEqual(self.runner.started, [])

    def test_a_clean_desk_or_a_bad_view_does_nothing(self):
        self.observation = seen(targets=0)
        self.assertEqual(self.run_once(self.patrol()), "skip")
        self.observation = seen(reason="scene moving")
        self.assertEqual(self.run_once(self.patrol()), "skip")
        self.assertEqual(self.store.alerts(), [])

    def test_info_is_what_status_shows_and_none_when_patrol_is_off(self):
        patrol = self.patrol()
        self.assertEqual(patrol.info(), {"minutes": 15, "clean": True, "next_ts": None, "last": None})
        self.run_once(patrol)
        self.assertEqual(patrol.info()["last"]["action"], "clean")
        self.assertIsNone(Patrol(Settings(), SimpleNamespace(), None).info())


if __name__ == "__main__":
    unittest.main()
