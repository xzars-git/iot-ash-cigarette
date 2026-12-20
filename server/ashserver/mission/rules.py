"""Mission safety numbers and the one steering decision: from the nearest ash target, what is the next command?

Where it sits: machine.py (pure) calls next_command(); these constants are the knobs the safety tests pin down.
The firmware keeps its own 15 cm cap and 3 s heartbeat failsafe: these limits are a convenience, not the safety.
"""
import math

STEP_CM = 15.0        # one stop-and-go step, then re-measure: the webcam corrects the robot's drift each time
# Distances are from the turning centre (between the wheels), where the pose is measured. The round robot's
# dustpan lip is 11.2 cm ahead of that centre (models/robot/sweeper.py): the ash must end up just past the lip.
SWEEP_AT_CM = 12.0    # where the brush clears ash: the robot stops with the ash this far ahead (knob: the real build)
REACH_CM = 12.5       # the ash counts as reached within this distance. Farther ash is driven to first, however short the
                      # drive; closer ash is swept as it is, as the robot cannot reverse (ponytail: ash under the chassis
                      # is missed; a reverse command if that matters)
FACE_DEG = 5.0        # ...and within this angle of straight ahead; otherwise turn in place first
BRUSH_RADIUS_CM = 5.0 # the brush clears a circle this big around the spot SWEEP_AT_CM ahead (knob: measure the real brush)
# A sweep lands off the planned spot by the ash's distance past the brush spot (radial) and by the turn left over
# (sideways); the coverage grid (vision/coverage.py) is spaced so that error still leaves every point of a patch swept.
LANDING_ERROR_CM = math.hypot(REACH_CM - SWEEP_AT_CM, SWEEP_AT_CM * math.radians(FACE_DEG))
COVER_SPACING_CM = round(math.sqrt(2) * (BRUSH_RADIUS_CM - LANDING_ERROR_CM), 1)   # a square grid: node to point <= s / sqrt 2
MIN_REACH_CM = SWEEP_AT_CM - BRUSH_RADIUS_CM   # ash nearer than this is under the chassis: the brush cannot reach it
NUDGE_CM = 2.0        # after a drive this short (or a turn in place) the ash is at the dustpan: the sweep follows the ack at once,
                      # with no new measurement (saves ~1 s a spot). It trusts two things the old measure-first step checked:
                      # the turn (the gyro stops it: "done" means the heading was reached; the grid spacing assumes it is within
                      # FACE_DEG) and the scene (a hand that enters during the turn is not seen before the brush runs: the
                      # firmware's own guards cover that). 0 turns the shortcut off
MAX_STEPS = 200       # commands per job: a 25 x 20 cm patch is ~40 spots at ~2 commands each, so two big patches fit
MAX_FAILURES = 2      # failed steps (blocked / timeout) in a row before the job aborts
ACK_TIMEOUT_S = 10.0  # a goto of 15 cm plus a half turn takes ~6 s on the robot
PAUSE_LIMIT_S = 30.0  # marker lost or a hand in view for longer than this: abort instead of waiting forever
RETRY_S = 1.0         # wait between measurements while paused


def next_command(target):
    """→ ("sweep",) when the ash is reached and ahead, else ("goto", turn_deg, dist_cm).
    Drives at most STEP_CM and stops with the ash SWEEP_AT_CM ahead; dist 0 means turn in place to face the ash."""
    if target.dist_cm <= REACH_CM:
        return ("sweep",) if abs(target.turn_deg) <= FACE_DEG else ("goto", round(target.turn_deg, 1), 0.0)
    drive = min(STEP_CM, target.dist_cm - SWEEP_AT_CM)
    return ("goto", round(target.turn_deg, 1), round(drive, 1))
