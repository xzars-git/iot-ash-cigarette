"""Insights: the numbers behind the Insights page. summarise() is pure (plain dicts in, a dict out); the Store reads
and /api/insights are checked with a temporary in-memory or on-disk database and no broker."""
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from ashserver.config import Settings
from ashserver.main import create_app
from ashserver.store.db import Store
from ashserver.store.insights import build_insights, summarise

DAY = 86400
NOW = 5 * DAY + 12 * 3600          # 1970-01-06 12:00 UTC: "today" in these tests


def job(job_id, started, seconds, result="done", found=3, left=0, sweeps=3, trigger="manual", reason="desk clean",
        robot="sim-1"):
    return {"id": job_id, "robot_id": robot, "trigger": trigger, "started": started, "ended": started + seconds,
            "result": result, "reason": reason, "ash_found": found, "ash_left": left, "sweeps": sweeps}


class SummariseTest(unittest.TestCase):
    def setUp(self):
        self.jobs = [
            job(1, 3 * DAY + 100, 60),                                                        # day 4: cleaned 3 in 60 s
            job(2, 5 * DAY + 100, 90, found=4, left=1, sweeps=6, trigger="phone"),            # today, via the phone
            job(3, 5 * DAY + 400, 20, result="aborted", found=2, left=2, sweeps=0, reason="robot found a desk edge"),
            job(4, 5 * DAY + 700, 10, result="stopped", found=None, left=None, sweeps=0, reason="stop pressed"),
            job(5, 5 * DAY + 900, 5, found=0, left=0, sweeps=0),                              # the desk was already clean
        ]
        self.out = summarise(self.jobs, NOW, days=7, tz=0)

    def test_results_and_success_rate(self):
        self.assertEqual(self.out["jobs"], {"total": 5, "done": 3, "stopped": 1, "aborted": 1, "success_rate": 0.6})

    def test_ash_counts_only_jobs_with_a_good_measurement(self):
        # found 3+4+2+0 = 9, left 0+1+2+0 = 3: the stopped job had no good measurement and counts for neither
        self.assertEqual(self.out["ash"], {"found": 9, "cleaned": 6, "left": 3, "clean_rate": 6 / 9})

    def test_speed_is_per_sweep_over_the_jobs_that_swept(self):
        # jobs 1 and 2 swept: (60 + 90) s over 9 sweeps; the average job time is over done jobs that swept
        self.assertEqual(self.out["speed"], {"s_per_sweep": 150 / 9, "avg_job_s": 75.0})

    def test_where_jobs_came_from_and_why_they_failed(self):
        self.assertEqual(self.out["by_trigger"], {"manual": 4, "phone": 1})
        self.assertEqual(self.out["failures"], [{"reason": "robot found a desk edge", "count": 1}])   # a stop is not a failure

    def test_per_day_is_zero_filled_and_ends_today(self):
        days = self.out["per_day"]
        self.assertEqual(len(days), 7)
        self.assertEqual(days[-1], {"day": "1970-01-06", "jobs": 4, "cleaned": 3})
        self.assertEqual(days[-2], {"day": "1970-01-05", "jobs": 0, "cleaned": 0})
        self.assertEqual(days[-3], {"day": "1970-01-04", "jobs": 1, "cleaned": 3})

    def test_the_viewers_time_zone_moves_the_day_boundary(self):
        late = [job(1, 5 * DAY + 23 * 3600, 30)]                       # 23:00 UTC is already the next day in UTC+2
        now = 5 * DAY + 23 * 3600 + 60                                 # 23:01 UTC
        self.assertEqual(summarise(late, now, 3, tz=0)["per_day"][-1], {"day": "1970-01-06", "jobs": 1, "cleaned": 3})
        self.assertEqual(summarise(late, now, 3, tz=2 * 3600)["per_day"][-1], {"day": "1970-01-07", "jobs": 1, "cleaned": 3})

    def test_no_jobs_gives_none_not_zero_division(self):
        out = summarise([], NOW, days=3, tz=0)
        self.assertEqual(out["jobs"]["success_rate"], None)
        self.assertEqual((out["ash"]["clean_rate"], out["speed"]["s_per_sweep"], out["speed"]["avg_job_s"]), (None, None, None))
        self.assertEqual(out["failures"], [])
        self.assertEqual([d["jobs"] for d in out["per_day"]], [0, 0, 0])

    def test_only_the_five_most_common_failures_are_listed(self):
        many = [job(i, 100 + i, 5, result="aborted", reason=f"reason {i % 7}") for i in range(14)]
        failures = summarise(many, NOW, 3, 0)["failures"]
        self.assertEqual(len(failures), 5)
        self.assertEqual(failures[0]["count"], 2)


class StoreInsightTest(unittest.TestCase):
    def setUp(self):
        self.store = Store(":memory:")

    def tearDown(self):
        self.store.close()

    def finish(self, robot, started, ended, result="done", trigger="manual"):
        job_id = self.store.start_job(robot, started, trigger)
        self.store.end_job(job_id, ended, result, "r", ash_found=1, ash_left=0, sweeps=1)
        return job_id

    def test_finished_jobs_filter_by_source_and_window_and_skip_running_jobs(self):
        self.finish("sim-1", 1000.0, 1050.0)
        self.finish("ashbot-1", 2000.0, 2050.0)
        self.store.start_job("ashbot-1", 3000.0)                          # still running
        ids = lambda source, since=0.0: [j["robot_id"] for j in self.store.finished_jobs(source, since)]
        self.assertEqual(ids("all"), ["sim-1", "ashbot-1"])
        self.assertEqual(ids("sim"), ["sim-1"])
        self.assertEqual(ids("real"), ["ashbot-1"])
        self.assertEqual(ids("all", since=1500.0), ["ashbot-1"])

    def test_battery_drop_is_first_minus_last_reading_of_the_job(self):
        job_id = self.finish("r1", 100.0, 200.0)
        for ts, volts in ((90.0, 4.2), (110.0, 4.00), (150.0, 3.95), (190.0, 3.90), (210.0, 3.5)):
            self.store.add_telemetry("r1", ts, {"battery_v": volts})
        (job_row,) = self.store.finished_jobs("all", 0.0)
        self.assertEqual(job_row["id"], job_id)
        self.assertAlmostEqual(self.store.battery_drops([job_row])[0], 0.10)

    def test_a_job_with_one_reading_has_no_drop(self):
        self.finish("r1", 100.0, 200.0)
        self.store.add_telemetry("r1", 150.0, {"battery_v": 4.0})
        self.assertEqual(self.store.battery_drops(self.store.finished_jobs("all", 0.0)), [])

    def test_air_by_hour_averages_gas_in_the_viewers_hours(self):
        for ts, gas in ((3600 * 10 + 5, 400), (3600 * 10 + 900, 600), (3600 * 13, 300)):   # 10:00 UTC twice, 13:00 once
            self.store.add_telemetry("r1", float(ts), {"battery_v": 4.0, "gas_raw": gas})
        utc = self.store.air_by_hour("all", 0.0, 0)
        self.assertEqual(len(utc), 24)
        self.assertEqual(utc[10], {"hour": 10, "gas": 500.0, "n": 2})
        self.assertEqual(utc[3], {"hour": 3, "gas": None, "n": 0})
        self.assertEqual(self.store.air_by_hour("all", 0.0, 2 * 3600)[12]["gas"], 500.0)   # UTC+2: 10:00 UTC is 12:00

    def test_build_insights_joins_the_parts(self):
        self.finish("sim-1", NOW - 600.0, NOW - 540.0)
        for ts, volts in ((NOW - 590.0, 4.0), (NOW - 550.0, 3.9)):
            self.store.add_telemetry("sim-1", ts, {"battery_v": volts, "gas_raw": 450})
        out = build_insights(self.store, "sim", days=7, tz=0, now=NOW)
        self.assertEqual((out["source"], out["days"], out["jobs"]["total"]), ("sim", 7, 1))
        self.assertEqual(out["battery"]["jobs"], 1)
        self.assertAlmostEqual(out["battery"]["avg_drop_v"], 0.1)
        self.assertEqual(out["air"][11]["gas"], 450.0)           # NOW - 590 s is 11:50 UTC


class InsightsRouteTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.app = create_app(Settings(db_path=Path(self.tmp.name) / "test.db", api_token="secret"))
        self.client = TestClient(self.app)
        self.auth = {"Authorization": "Bearer secret"}

    def tearDown(self):
        self.app.state.store.close()
        self.tmp.cleanup()

    def test_needs_the_token(self):
        self.assertEqual(self.client.get("/api/insights").status_code, 401)

    def test_an_empty_database_answers_with_zeros_and_nulls(self):
        out = self.client.get("/api/insights?source=real&days=3&tz=3600", headers=self.auth).json()
        self.assertEqual((out["source"], out["days"], out["jobs"]["total"], out["jobs"]["success_rate"]), ("real", 3, 0, None))
        self.assertEqual((len(out["per_day"]), len(out["air"]), out["battery"]), (3, 24, {"avg_drop_v": None, "jobs": 0}))

    def test_bad_parameters_are_refused(self):
        for query in ("source=moon", "days=0", "days=999", "tz=999999"):
            self.assertEqual(self.client.get(f"/api/insights?{query}", headers=self.auth).status_code, 422, query)


if __name__ == "__main__":
    unittest.main()
