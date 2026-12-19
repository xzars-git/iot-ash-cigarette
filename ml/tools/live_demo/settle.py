"""Decides when auto save takes a photo: the scene must be still, and new. Pure, unit-tested.
The pixel maths (small_gray, change_fraction) lives in ashvision.scene, shared with the server.

Where it sits
-------------
    collector.py frame ─▶ ashvision.scene.small_gray (160 px, blurred) ─▶ SettleDetector.update(gray, seconds)
                                                                         ─▶ True = save

Why "settled": you drop ash (or move the board) and pull your hand away; once the picture has been still for
still_s seconds and differs from the last saved photo, it is saved once. Each new setup gives exactly one sharp
photo with no hand in it.
"""
from ashvision.scene import change_fraction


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
