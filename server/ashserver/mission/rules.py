"""Mission safety numbers and the one steering decision: from the nearest ash target, what is the next command?

Where it sits: machine.py (pure) calls next_command(); these constants are the knobs the safety tests pin down.
The firmware keeps its own 15 cm cap and 3 s heartbeat failsafe: these limits are a convenience, not the safety.
"""
STEP_CM = 15.0        # one stop-and-go step, then re-measure: the webcam corrects the robot's drift each time
# Distances are from the turning centre (between the wheels), where the pose is measured. The robot is 21 cm long
# and its dustpan lip is 12.5 cm ahead of that centre (models/robot), so the ash must end up just past the lip.
SWEEP_AT_CM = 14.0    # where the brush clears ash: the robot stops with the ash this far ahead (knob: the real build)
REACH_CM = 17.0       # the ash counts as reached within this distance; closer ash is swept too, as the robot
                      # cannot reverse (ponytail: ash under the chassis is missed; a reverse command if that matters)
FACE_DEG = 15.0       # ...and within this angle of straight ahead; otherwise turn in place first
MAX_STEPS = 40        # commands per job: a job that needs more is lost, not cleaning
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
