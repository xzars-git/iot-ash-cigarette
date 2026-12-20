"""mission/machine.py: every safety rule as a plain test. Feed events, check the state and the effects.

No broker, camera or robot: the machine is a pure function (docs/backend-blueprint.md, sections 3 and 9).
"""
import unittest

from ashserver import contracts
from ashserver.mission import rules
from ashserver.mission.machine import (Acked, BeginJob, CleanNow, EndJob, Measure, Measured, Mission, RobotProblem,
                                       Send, StopPressed, Tick, step)
from ashserver.vision.coverage import Target
from ashserver.vision.service import Observation


def observation(ts, *targets, reason=""):
    patches = tuple(((0, 0),) for _ in targets)
    return Observation(ts, reason != "scene moving", reason != "marker not seen", tuple(targets), patches, reason)


def target(turn_deg=0.0, dist_cm=30.0):
    return Target(dist_cm, 0.0, turn_deg, dist_cm, 0.9, ((dist_cm, 0.0),))


def sent(effects):
    """The one Send effect → (topic suffix, message)."""
    (send,) = [e for e in effects if isinstance(e, Send)]
    return send.suffix, send.message


def locating():
    mission, _ = step(Mission(), CleanNow(ts=0.0))
    return mission


def driving(ts=1.0):
    """A mission waiting for the ack of one goto sent at ts."""
    mission, effects = step(locating(), Measured(observation(ts, target())))
    return mission, sent(effects)[1].cmd_id


class StartTest(unittest.TestCase):
    def test_clean_now_starts_a_job_with_a_measurement(self):
        mission, effects = step(Mission(), CleanNow(ts=0.0))
        self.assertEqual(mission.phase, "LOCATING")
        self.assertEqual(effects, [BeginJob(), Measure()])

    def test_the_job_remembers_what_asked_for_it_and_a_second_tap_cannot_change_that(self):
        mission, effects = step(Mission(), CleanNow(ts=0.0, trigger="phone"))
        self.assertEqual(effects, [BeginJob("phone"), Measure()])   # the trigger rides in the event, not in shared state
        self.assertEqual(step(mission, CleanNow(ts=1.0, trigger="manual")), (mission, []))

    def test_clean_now_during_a_job_is_ignored(self):
        mission, _ = driving()
        self.assertEqual(step(mission, CleanNow(ts=2.0)), (mission, []))


class SteeringTest(unittest.TestCase):
    def test_far_ash_gets_one_capped_step(self):
        mission, effects = step(locating(), Measured(observation(1.0, target(turn_deg=-19, dist_cm=40))))
        self.assertEqual(mission.phase, "DRIVING")
        suffix, goto = sent(effects)
        self.assertEqual(suffix, "cmd/goto")
        self.assertEqual((goto.turn_deg, goto.dist_cm), (-19, rules.STEP_CM))
        self.assertEqual(goto.cmd_id, 1000)   # the server clock in ms: unique after a restart

    def test_closer_ash_stops_with_it_just_past_the_dustpan(self):
        # distances are from the turning centre; the dustpan lip is 11.2 cm ahead of it (models/robot)
        _, effects = step(locating(), Measured(observation(1.0, target(dist_cm=20))))
        self.assertAlmostEqual(sent(effects)[1].dist_cm, 20 - rules.SWEEP_AT_CM)

    def test_ash_at_the_dustpan_and_facing_sweeps(self):
        mission, effects = step(locating(), Measured(observation(1.0, target(turn_deg=rules.FACE_DEG - 1, dist_cm=rules.REACH_CM))))
        self.assertEqual(mission.phase, "SWEEPING")
        self.assertEqual(sent(effects)[0], "cmd/sweep")

    def test_ash_a_little_past_the_dustpan_is_driven_to_first_so_the_sweep_lands_on_it(self):
        _, effects = step(locating(), Measured(observation(1.0, target(dist_cm=14))))
        suffix, goto = sent(effects)
        self.assertEqual(suffix, "cmd/goto")
        self.assertAlmostEqual(goto.dist_cm, 14 - rules.SWEEP_AT_CM)

    def test_ash_not_yet_at_the_dustpan_drives_on(self):
        _, effects = step(locating(), Measured(observation(1.0, target(dist_cm=19))))
        self.assertEqual(sent(effects)[0], "cmd/goto")

    def test_reached_but_not_facing_turns_in_place(self):
        _, effects = step(locating(), Measured(observation(1.0, target(turn_deg=60, dist_cm=rules.SWEEP_AT_CM))))
        suffix, goto = sent(effects)
        self.assertEqual((suffix, goto.turn_deg, goto.dist_cm), ("cmd/goto", 60, 0))

    def test_nearest_target_goes_first(self):
        _, effects = step(locating(), Measured(observation(1.0, target(turn_deg=10, dist_cm=20),
                                                           target(turn_deg=-80, dist_cm=50))))
        self.assertEqual(sent(effects)[1].turn_deg, 10)

    def test_clean_desk_ends_the_job(self):
        mission, effects = step(locating(), Measured(observation(1.0)))
        self.assertEqual(mission.phase, "IDLE")
        self.assertEqual(effects, [EndJob("done", "desk clean")])

    def test_too_many_steps_aborts(self):
        mission = Mission(phase="LOCATING", steps=rules.MAX_STEPS)
        _, effects = step(mission, Measured(observation(1.0, target())))
        self.assertEqual(effects[-1].result, "aborted")


class AckTest(unittest.TestCase):
    def test_done_measures_again(self):
        mission, cmd_id = driving()
        mission, effects = step(mission, Acked(contracts.Ack(cmd_id=cmd_id, result="done"), ts=4.0))
        self.assertEqual((mission.phase, mission.cmd_id), ("LOCATING", None))
        self.assertEqual(effects, [Measure()])

    def test_ack_for_another_command_is_ignored(self):
        mission, cmd_id = driving()
        self.assertEqual(step(mission, Acked(contracts.Ack(cmd_id=cmd_id + 1, result="done"), ts=4.0)),
                         (mission, []))

    def test_edge_aborts(self):
        mission, cmd_id = driving()
        mission, effects = step(mission, Acked(contracts.Ack(cmd_id=cmd_id, result="edge"), ts=4.0))
        self.assertEqual(mission.phase, "IDLE")
        self.assertEqual(effects[-1].result, "aborted")

    def test_one_failed_step_retries_two_abort(self):
        mission, cmd_id = driving()
        mission, effects = step(mission, Acked(contracts.Ack(cmd_id=cmd_id, result="blocked"), ts=4.0))
        self.assertEqual((mission.phase, effects), ("LOCATING", [Measure()]))
        mission, effects = step(mission, Measured(observation(5.0, target())))
        mission, effects = step(mission, Acked(contracts.Ack(cmd_id=sent(effects)[1].cmd_id, result="timeout"),
                                               ts=9.0))
        self.assertEqual(effects[-1].result, "aborted")


class SafetyTest(unittest.TestCase):
    def test_no_ack_in_time_stops_and_aborts(self):
        mission, _ = driving(ts=1.0)
        self.assertEqual(step(mission, Tick(ts=1.0 + rules.ACK_TIMEOUT_S - 1)), (mission, []))
        mission, effects = step(mission, Tick(ts=1.0 + rules.ACK_TIMEOUT_S + 1))
        self.assertEqual(sent(effects)[0], "cmd/stop")
        self.assertEqual((mission.phase, effects[-1].result), ("IDLE", "aborted"))

    def test_lost_marker_pauses_then_resumes(self):
        mission, effects = step(locating(), Measured(observation(1.0, reason="marker not seen")))
        self.assertEqual(mission.phase, "PAUSED")
        self.assertEqual(effects, [Measure(delay_s=rules.RETRY_S)])
        mission, effects = step(mission, Measured(observation(3.0, target())))
        self.assertEqual((mission.phase, mission.paused_since), ("DRIVING", None))

    def test_long_pause_aborts(self):
        mission, _ = step(locating(), Measured(observation(1.0, reason="scene moving")))
        mission, _ = step(mission, Measured(observation(10.0, reason="scene moving")))
        self.assertEqual(mission.paused_since, 1.0)   # the pause clock does not restart on each retry
        mission, effects = step(mission, Measured(observation(1.0 + rules.PAUSE_LIMIT_S + 1, reason="scene moving")))
        self.assertEqual((mission.phase, effects[-1].result), ("IDLE", "aborted"))

    def test_stop_button_mid_job(self):
        mission, _ = driving()
        mission, effects = step(mission, StopPressed(ts=2.0))
        self.assertEqual(sent(effects)[0], "cmd/stop")
        self.assertEqual((mission.phase, effects[-1]), ("IDLE", EndJob("stopped", "stop pressed")))

    def test_stop_button_when_idle_still_sends_stop(self):
        mission, effects = step(Mission(), StopPressed(ts=2.0))
        self.assertEqual(mission.phase, "IDLE")
        self.assertEqual([type(e) for e in effects], [Send])

    def test_robot_problem_aborts(self):
        for what in ("offline", "edge", "lifted", "tipped"):
            with self.subTest(what=what):
                mission, _ = driving()
                mission, effects = step(mission, RobotProblem(what, ts=2.0))
                self.assertEqual((mission.phase, effects[-1].result), ("IDLE", "aborted"))
                self.assertIn(what, effects[-1].reason)

    def test_robot_problem_when_idle_changes_nothing(self):
        self.assertEqual(step(Mission(), RobotProblem("offline", ts=2.0)), (Mission(), []))


if __name__ == "__main__":
    unittest.main()
