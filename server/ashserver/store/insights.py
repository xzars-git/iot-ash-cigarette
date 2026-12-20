"""Insights: the history turned into the numbers the Insights page shows (success rate, ash cleaned, speed, days, failures,
battery per job, air by hour of day).

Where it sits
-------------
    api/routes GET /api/insights ──(asyncio.to_thread)──▶ build_insights(store, ...) ──▶ JSON for web/src/pages/Insights.tsx
        build_insights = Store reads (finished jobs, battery drops, air by hour) + summarise() (pure, on plain dicts)

Why two parts: the jobs are few (hundreds), so they are summed in Python by a pure function that a test can feed with
plain dicts. The telemetry is not few (a row every 2 s is 43 000 a day), so it is never pulled into Python: the Store
averages it in SQL. The viewer's time zone (`tz`, seconds east of UTC) comes from the browser: the server's own zone
would put a night job on the wrong day for a phone in another zone.
"""
from collections import Counter
from datetime import datetime, timezone

DAY_S = 86400
TOP_FAILURES = 5


def _ratio(part, whole):
    """part / whole, or None when there is nothing to divide by (an empty history is "no data", not "0 %")."""
    return part / whole if whole else None


def _day(ts, tz):
    """The calendar day of a unix time in the viewer's zone, as "YYYY-MM-DD"."""
    return datetime.fromtimestamp(ts + tz, tz=timezone.utc).strftime("%Y-%m-%d")


def _cleaned(job):
    """Ash patches a job cleaned, or 0 when it had no good measurement (nothing can be said about it)."""
    if job["ash_found"] is None:
        return 0
    left = job["ash_found"] if job["ash_left"] is None else job["ash_left"]
    return job["ash_found"] - left


def summarise(jobs, now, days, tz):
    """Finished jobs (dicts with started, ended, result, reason, trigger, ash_found, ash_left, sweeps) → the job numbers.
    `days` is the length of the per-day series, ending with the day of `now`; days without a job are zeros, so the
    chart keeps a steady axis."""
    done = [j for j in jobs if j["result"] == "done"]
    measured = [j for j in jobs if j["ash_found"] is not None]
    found = sum(j["ash_found"] for j in measured)
    cleaned = sum(_cleaned(j) for j in measured)
    seconds = lambda j: j["ended"] - j["started"]
    swept = [j for j in jobs if j["sweeps"] > 0]
    swept_done = [j for j in done if j["sweeps"] > 0]
    failures = Counter(j["reason"] for j in jobs if j["result"] == "aborted")   # a stop is the owner's choice, not a failure
    return {
        "jobs": {"total": len(jobs), "done": len(done), "stopped": sum(j["result"] == "stopped" for j in jobs),
                 "aborted": sum(j["result"] == "aborted" for j in jobs), "success_rate": _ratio(len(done), len(jobs))},
        "ash": {"found": found, "cleaned": cleaned, "left": found - cleaned, "clean_rate": _ratio(cleaned, found)},
        "speed": {"s_per_sweep": _ratio(sum(map(seconds, swept)), sum(j["sweeps"] for j in swept)),
                  "avg_job_s": _ratio(sum(map(seconds, swept_done)), len(swept_done))},
        "by_trigger": dict(Counter(j["trigger"] for j in jobs)),
        "failures": [{"reason": reason, "count": count} for reason, count in failures.most_common(TOP_FAILURES)],
        "per_day": _per_day(jobs, now, days, tz),
    }


def _per_day(jobs, now, days, tz):
    """[{day, jobs, cleaned}] for the last `days` days, oldest first."""
    series = {_day(now - back * DAY_S, tz): {"jobs": 0, "cleaned": 0} for back in range(days - 1, -1, -1)}
    for job in jobs:
        slot = series.get(_day(job["started"], tz))
        if slot:
            slot["jobs"] += 1
            slot["cleaned"] += _cleaned(job)
    return [{"day": day, **counts} for day, counts in series.items()]


def build_insights(store, source, days, tz, now):
    """Everything the Insights page needs for `source` ("all", "real" or "sim") over the last `days` days. Blocking:
    call it with asyncio.to_thread."""
    since = now - days * DAY_S
    jobs = store.finished_jobs(source, since)
    drops = store.battery_drops(jobs)
    return {
        "source": source, "days": days,
        **summarise(jobs, now, days, tz),
        "battery": {"avg_drop_v": _ratio(sum(drops), len(drops)), "jobs": len(drops)},
        "air": store.air_by_hour(source, since, tz),
    }
