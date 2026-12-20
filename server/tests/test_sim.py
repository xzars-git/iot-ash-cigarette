"""Simulation: the World maths, SimVision's two sim-only rules, and one full job with the real mission runner.

No broker: a FakeLink passes commands straight to the SimRobot and its replies straight to the runner, so the
test exercises the same messages as MQTT would carry. Robot speeds are raised so the job takes milliseconds.
"""
import asyncio
import time
import unittest

from ashserver.events import Hub
from ashserver.mission.runner import Runner
from ashserver.sim.robot import SimRobot
from ashserver.sim.vision import SimVision
from ashserver.sim.world import World
from ashserver.store.db import Store
from ashserver.vision.coverage import Target
from ashserver.vision.service import Observation


class StillCamera:
    """The real measurement as the sim sees it: patches at fixed desk spots (cm from the paper marker). A patch is a
    tuple of spots; a bare (x, y) is a one-spot patch. The first spot stands for the patch's target."""

    def __init__(self, *points):
        self.points = points

    async def measure_async(self):
        patches = [p if isinstance(p[0], tuple) else (p,) for p in self.points]
        targets = tuple(Target(*spots[0], 0.0, 0.0, 0.9, spots) for spots in patches)
        return Observation(time.time(), True, True, targets, (), "")   # the mission clocks acks from ts


class FakeLink:
    def __init__(self, robot):
        self.robot = robot

    async def send(self, robot_id, suffix, message):
        await self.robot.command(suffix, message)


class WorldTest(unittest.TestCase):
    def test_from_robot_turns_desk_points_into_robot_coordinates(self):
        world = World(x=10.0, y=0.0, heading=90.0)   # facing the marker's left
        forward, left = world.from_robot(10.0, 10.0)
        self.assertAlmostEqual(forward, 10.0)
        self.assertAlmostEqual(left, 0.0)

    def test_sweep_clears_the_spot_at_the_dustpan_not_under_the_robot(self):
        world = World()
        world.sweep()
        self.assertTrue(world.is_swept(12.0, 1.0))
        self.assertFalse(world.is_swept(5.0, 0.0))   # under the chassis: the brush cannot reach there

    def test_reset_puts_the_robot_on_the_marker_and_the_ash_back(self):
        world = World(x=12.0, y=-3.0, heading=45.0)
        world.sweep()
        world.reset()
        self.assertEqual((world.x, world.y, world.heading, world.swept), (0.0, 0.0, 0.0, []))


class SimVisionTest(unittest.IsolatedAsyncioTestCase):
    async def test_targets_come_from_the_virtual_robot_and_skip_swept_ash(self):
        world = World(x=16.0)
        vision = SimVision(StillCamera((30.0, 0.0), (0.0, 20.0)), world, Hub())
        first = (await vision.measure_async()).targets[0]
        self.assertAlmostEqual(first.forward_cm, 14.0)
        world.sweep()   # the brush spot is 12 cm ahead of (16, 0): it clears the ash at (30, 0)
        (left_over,) = (await vision.measure_async()).targets
        self.assertAlmostEqual(left_over.dist_cm, (16 ** 2 + 20 ** 2) ** 0.5, places=3)


PATCH = ((30.0, 0.0), (30.0, 7.0), (30.0, -7.0), (37.0, 0.0))   # one wide patch: four spots to sweep


class WidePatchTest(unittest.IsolatedAsyncioTestCase):
    async def test_a_patch_stays_a_target_until_every_spot_is_swept(self):
        world = World()
        vision = SimVision(StillCamera(PATCH), world, Hub())
        for spot in PATCH[:-1]:
            (target,) = (await vision.measure_async()).targets   # still one patch, whatever is swept of it
            world.swept.append(spot)
        (target,) = (await vision.measure_async()).targets
        self.assertEqual((target.forward_cm, target.left_cm), (37.0, 0.0))
        world.swept.append((37.0, 0.0))
        self.assertEqual((await vision.measure_async()).targets, ())

    async def test_the_spots_stay_as_first_planned_until_the_desk_is_reset(self):
        # the real model's outline moves a little between measurements; the simulation keeps its spots, so the counter
        # and the rings stay steady and every spot is swept exactly once
        camera, world = StillCamera(PATCH), World()
        vision = SimVision(camera, world, Hub())
        spots = lambda: sorted((a["x"], a["y"]) for a in vision.snapshot()["ash"])   # noqa: E731
        await vision.measure_async()
        camera.points = (tuple((x + 1.0, y) for x, y in PATCH),)   # the outline drifted a centimetre
        await vision.measure_async()
        self.assertEqual(spots(), sorted(PATCH))
        world.reset()
        await vision.measure_async()
        self.assertEqual(spots(), sorted((x + 1.0, y) for x, y in PATCH))   # a new plan from the new picture

    async def test_ash_poured_later_is_added_to_the_plan_without_a_reset(self):
        # a patch the first picture missed, or new ash poured away from the old patch, must still be cleaned
        camera, world = StillCamera(PATCH), World()
        vision = SimVision(camera, world, Hub())
        await vision.measure_async()
        elsewhere = ((30.0, 40.0), (30.0, 47.0))
        camera.points = (tuple((x + 1.0, y) for x, y in PATCH), elsewhere)   # the old patch (drifted) and a new one
        measured = await vision.measure_async()
        self.assertEqual(len(world.desk), 2)   # the drifted patch is the same patch, the other one is new
        self.assertEqual(len(measured.targets), 2)

    async def test_an_empty_first_picture_plans_nothing_and_the_map_is_empty_after_a_reset(self):
        camera, world = StillCamera(), World()
        vision = SimVision(camera, world, Hub())
        await vision.measure_async()
        self.assertEqual((world.desk, vision.snapshot()["ash"]), ([], []))   # nothing frozen: the next picture plans
        camera.points = (PATCH,)
        await vision.measure_async()
        self.assertEqual(len(vision.snapshot()["ash"]), len(PATCH))
        world.reset()
        self.assertEqual(vision.snapshot()["ash"], [])   # the rings and the map clear with the reset, not at the next measurement

    async def test_the_map_lists_every_spot_with_its_own_cleaned_flag(self):
        world = World()
        world.swept.append((30.0, 0.0))
        vision = SimVision(StillCamera(PATCH), world, Hub())
        await vision.measure_async()
        flags = {(p["x"], p["y"]): p["cleaned"] for p in vision.snapshot()["ash"]}
        self.assertTrue(flags[(30.0, 0.0)])
        self.assertFalse(flags[(37.0, 0.0)])


class FullJobTest(unittest.IsolatedAsyncioTestCase):
    async def run_job(self, *ash):
        """One job against ash from StillCamera, with the real runner → (the stored job, the world, the store)."""
        store, hub, world = Store(":memory:"), Hub(), World()
        robot = SimRobot(world, hub, speed_cm_s=1000, turn_deg_s=10000, sweep_s=0.01, frame_s=0.001)
        async def photo():
            return b"before"

        runner = Runner(store, hub, FakeLink(robot), SimVision(StillCamera(*ash), world, hub).measure_async,
                        photo)

        async def publish(suffix, message):
            runner.on_robot_message(robot.robot_id, suffix, message)

        robot.publish = publish
        task = asyncio.create_task(runner.run())
        try:
            runner.clean_now(robot.robot_id)
            for _ in range(200):
                await asyncio.sleep(0.01)
                if store.jobs() and store.jobs()[0]["result"] and runner.job_id is None:   # cleared after the last event
                    break
            (job,) = store.jobs()
            return job, world, store
        finally:
            task.cancel()



    async def test_a_simulated_job_cleans_the_ash_and_ends_done(self):
        job, world, store = await self.run_job((30.0, 10.0))
        try:
            self.assertEqual((job["result"], job["reason"]), ("done", "desk clean"))
            self.assertTrue(world.is_swept(30.0, 10.0))
            self.assertEqual((job["ash_found"], job["ash_left"], job["sweeps"]), (1, 0, 1))
            self.assertEqual(store.job_photo(job["id"]), b"before")
            phases = [row["to_state"] for row in store.job_events(job["id"])]
            self.assertEqual(phases[0], "LOCATING")
            self.assertIn("SWEEPING", phases)
            self.assertEqual(phases[-1], "IDLE")
        finally:
            store.close()

    async def test_a_wide_patch_is_swept_spot_by_spot_until_all_of_it_is_clean(self):
        job, world, store = await self.run_job(PATCH)
        try:
            self.assertEqual((job["result"], job["ash_found"], job["ash_left"]), ("done", 1, 0))
            self.assertGreaterEqual(job["sweeps"], 3)   # one sweep is no longer enough: the rim has to be swept too
            self.assertTrue(all(world.is_swept(x, y) for x, y in PATCH))
        finally:
            store.close()


if __name__ == "__main__":
    unittest.main()
