"""Decides when auto save takes a photo: the scene must be still, and new. Pure numpy, unit-tested.

Where it sits
-------------
    collector.py frame ─▶ small_gray (160 px, blurred) ─▶ SettleDetector.update(gray, seconds) ─▶ True = save

Why "settled": you drop ash (or move the board) and pull your hand away; once the picture has been still for
still_s seconds and differs from the last saved photo, it is saved once. Each new setup gives exactly one sharp
photo with no hand in it.
"""
import cv2
import numpy as np

PIXEL_DELTA = 25    # grey levels: sensor noise after the blur stays below this, a dark speck on wood does not
SMALL_WIDTH = 160   # compare tiny copies: under 1 ms per frame, and the blur hides sensor noise


def small_gray(frame):
    """BGR frame → small blurred grey copy, the only thing the detector looks at."""
    h, w = frame.shape[:2]
    small = cv2.resize(frame, (SMALL_WIDTH, max(1, round(h * SMALL_WIDTH / w))), interpolation=cv2.INTER_AREA)
    return cv2.GaussianBlur(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY), (3, 3), 0)


def change_fraction(a, b):
    """Share of pixels (0..1) that differ by more than PIXEL_DELTA.
    A share, not a mean difference: a few dark specks barely move the mean but do flip pixels."""
    diff = np.abs(a.astype(np.int16) - b.astype(np.int16))
    return float(np.count_nonzero(diff > PIXEL_DELTA)) / a.size


class SettleDetector:
    """Settled = frame-to-frame change stayed at or below `motion` for `still_s` seconds, and the frame differs
    from the last saved one by at least `min_change`. The three numbers are calibration knobs: real light
    flickers and real sensors add noise, so they are tuned on the desk."""

    def __init__(self, still_s=1.0, min_change=0.001, motion=0.01):
        self.still_s, self.min_change, self.motion = still_s, min_change, motion
        self.previous = self.last_saved = None
        self.still_since = 0.0
        self.motion_now = self.change_now = self.progress = 0.0   # live readings for the panel

    def update(self, gray, now):
        """Feed one grey frame taken at `now` seconds. → True if this frame should be saved."""
        self.motion_now = change_fraction(gray, self.previous) if self.previous is not None else 1.0
        self.previous = gray
        if self.motion_now > self.motion:
            self.still_since, self.progress = now, 0.0
            return False
        self.change_now = change_fraction(gray, self.last_saved) if self.last_saved is not None else 1.0
        self.progress = min((now - self.still_since) / self.still_s, 1.0)
        if self.progress < 1 or self.change_now < self.min_change:
            return False
        self.last_saved = gray
        return True

    def mark_saved(self, gray):
        """A manual save counts too, so auto save does not save the same scene again."""
        self.last_saved = gray

    def reset(self):
        """Forget everything (new camera or purpose): the next still scene counts as new."""
        self.previous = self.last_saved = None
        self.still_since = 0.0
        self.motion_now = self.change_now = self.progress = 0.0
