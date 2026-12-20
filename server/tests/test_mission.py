"""mission/machine.py: every safety rule as a plain test. Feed events, check the state and the effects.

No broker, camera or robot: the machine is a pure function (docs/backend-blueprint.md, sections 3 and 9).
"""
import unittest
from dataclasses import replace
from unittest import mock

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


class NudgeTest(unittest.TestCase):
    """After a move of a centimetre or two the ash is already at the dustpan: sweep at once, do not measure again."""

    def nudged(self, **target_fields):
        mission, effects = step(locating(), Measured(observation(1.0, target(**target_fields))))
        suffix, goto = sent(effects)
        return mission, goto

    def test_a_tiny_move_is_followed_by_the_sweep_without_a_new_measurement(self):
        mission, goto = self.nudged(turn_deg=-25, dist_cm=rules.SWEEP_AT_CM + 1.0)   # a 1 cm nudge, turning 25 degrees
        mission, effects = step(mission, Acked(contracts.Ack(cmd_id=goto.cmd_id, result="done"), ts=3.0))
        suffix, sweep = sent(effects)
        self.assertEqual((mission.phase, suffix), ("SWEEPING", "cmd/sweep"))
        self.assertFalse([e for e in effects if isinstance(e, Measure)])
        self.assertEqual((sweep.cmd_id, mission.cmd_id, mission.steps), (3000, 3000, 2))   # its own id, and one more step

    def test_turning_in_place_toward_ash_that_is_already_in_reach_is_followed_by_the_sweep_too(self):
        mission, goto = self.nudged(turn_deg=60, dist_cm=rules.SWEEP_AT_CM)
        self.assertEqual(goto.dist_cm, 0)
        _, effects = step(mission, Acked(contracts.Ack(cmd_id=goto.cmd_id, result="done"), ts=3.0))
        self.assertEqual(sent(effects)[0], "cmd/sweep")

    def test_a_real_drive_is_measured_again_first(self):
        mission, cmd_id = driving()   # a 15 cm step
        _, effects = step(mission, Acked(contracts.Ack(cmd_id=cmd_id, result="done"), ts=4.0))
        self.assertEqual(effects, [Measure()])

    def test_a_nudge_that_did_not_finish_is_not_followed_by_a_sweep(self):
        mission, goto = self.nudged(turn_deg=-25, dist_cm=rules.SWEEP_AT_CM + 1.0)
        mission, effects = step(mission, Acked(contracts.Ack(cmd_id=goto.cmd_id, result="blocked"), ts=3.0))
        self.assertEqual((mission.phase, mission.failures, effects), ("LOCATING", 1, [Measure()]))

    def test_an_edge_or_a_timeout_on_a_nudge_ends_or_retries_it_and_never_sweeps(self):
        for result, phase in (("edge", "IDLE"), ("timeout", "LOCATING")):
            with self.subTest(result):
                mission, goto = self.nudged(turn_deg=-25, dist_cm=rules.SWEEP_AT_CM + 1.0)
                mission, effects = step(mission, Acked(contracts.Ack(cmd_id=goto.cmd_id, result=result), ts=3.0))
                self.assertEqual((mission.phase, mission.sweep_next), (phase, False))
                self.assertFalse([e for e in effects if isinstance(e, Send) and e.suffix == "cmd/sweep"])

    def test_the_flag_is_spent_by_the_sweep_and_a_late_copy_of_the_goto_ack_changes_nothing(self):
        mission, goto = self.nudged(turn_deg=-25, dist_cm=rules.SWEEP_AT_CM + 1.0)
        ack = Acked(contracts.Ack(cmd_id=goto.cmd_id, result="done"), ts=3.0)
        mission, _ = step(mission, ack)
        self.assertFalse(mission.sweep_next)
        self.assertEqual(step(mission, ack), (mission, []))   # a QoS 1 duplicate of the goto ack: a different id, ignored

    def test_the_sweep_never_reuses_the_gotos_command_id_even_in_the_same_millisecond(self):
        mission, goto = self.nudged(turn_deg=-25, dist_cm=rules.SWEEP_AT_CM + 1.0)   # the goto was sent at ts 1.0 → id 1000
        mission, effects = step(mission, Acked(contracts.Ack(cmd_id=goto.cmd_id, result="done"), ts=1.0))   # acked in that same ms
        self.assertGreater(sent(effects)[1].cmd_id, goto.cmd_id)

    def test_stop_or_a_silent_robot_during_a_nudge_leaves_nothing_behind(self):
        mission, goto = self.nudged(turn_deg=-25, dist_cm=rules.SWEEP_AT_CM + 1.0)
        stopped, _ = step(mission, StopPressed(ts=2.0))
        self.assertEqual((stopped.phase, stopped.sweep_next), ("IDLE", False))
        silent, _ = step(mission, Tick(ts=mission.sent_at + rules.ACK_TIMEOUT_S + 1))
        self.assertEqual((silent.phase, silent.sweep_next), ("IDLE", False))

    def test_the_boundary_is_exactly_the_nudge_size(self):
        at_limit, goto = self.nudged(turn_deg=-25, dist_cm=rules.SWEEP_AT_CM + rules.NUDGE_CM)
        self.assertTrue(at_limit.sweep_next)
        above, goto = self.nudged(turn_deg=-25, dist_cm=rules.SWEEP_AT_CM + rules.NUDGE_CM + 0.1)
        self.assertFalse(above.sweep_next)

    def test_a_nudge_size_of_zero_turns_the_shortcut_off_even_for_a_turn_in_place(self):
        with mock.patch.object(rules, "NUDGE_CM", 0):
            mission, goto = self.nudged(turn_deg=60, dist_cm=rules.SWEEP_AT_CM)
            _, effects = step(mission, Acked(contracts.Ack(cmd_id=goto.cmd_id, result="done"), ts=3.0))
        self.assertEqual(effects, [Measure()])

    def test_the_sweep_has_its_own_ack_timeout_and_a_done_nudge_resets_the_failure_count(self):
        mission, goto = self.nudged(turn_deg=-25, dist_cm=rules.SWEEP_AT_CM + 1.0)
        mission = replace(mission, failures=1)   # one step failed before this nudge
        mission, _ = step(mission, Acked(contracts.Ack(cmd_id=goto.cmd_id, result="done"), ts=30.0))
        self.assertEqual((mission.failures, mission.sent_at), (0, 30.0))
        late, _ = step(mission, Tick(ts=30.0 + rules.ACK_TIMEOUT_S + 1))   # counted from the sweep, not from the goto
        self.assertEqual(late.phase, "IDLE")
        early, _ = step(mission, Tick(ts=30.0 + rules.ACK_TIMEOUT_S - 1))
        self.assertEqual(early.phase, "SWEEPING")

    def test_the_step_cap_still_holds_on_the_nudge_path(self):
        mission, goto = self.nudged(turn_deg=-25, dist_cm=rules.SWEEP_AT_CM + 1.0)
        mission = replace(mission, steps=rules.MAX_STEPS)
        mission, effects = step(mission, Acked(contracts.Ack(cmd_id=goto.cmd_id, result="done"), ts=3.0))
        self.assertEqual((mission.phase, effects), ("LOCATING", [Measure()]))   # measure, and the machine ends the job there

    def test_the_sweep_that_follows_is_acked_like_any_other(self):
        mission, goto = self.nudged(turn_deg=-25, dist_cm=rules.SWEEP_AT_CM + 1.0)
        mission, effects = step(mission, Acked(contracts.Ack(cmd_id=goto.cmd_id, result="done"), ts=3.0))
        mission, effects = step(mission, Acked(contracts.Ack(cmd_id=mission.cmd_id, result="done"), ts=7.0))
        self.assertEqual((mission.phase, effects), ("LOCATING", [Measure()]))   # a sweep is always followed by a measurement


if __name__ == "__main__":
    unittest.main()
