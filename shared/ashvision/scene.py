"""Is the picture still, and is it new? Pure numpy + OpenCV, no camera.

Where it sits
-------------
    live demo: collector.py ─▶ small_gray ─▶ settle.SettleDetector (uses change_fraction)
    server:    vision/service.py measure() ─▶ small_gray on two frames 0.5 s apart ─▶ change_fraction ─▶ still?
"""
import cv2
import numpy as np

PIXEL_DELTA = 25    # grey levels: sensor noise after the blur stays below this, a dark speck on wood does not
SMALL_WIDTH = 160   # compare tiny copies: under 1 ms per frame, and the blur hides sensor noise


def small_gray(frame):
    """BGR frame → small blurred grey copy, the only thing the change checks look at."""
    h, w = frame.shape[:2]
    small = cv2.resize(frame, (SMALL_WIDTH, max(1, round(h * SMALL_WIDTH / w))), interpolation=cv2.INTER_AREA)
    return cv2.GaussianBlur(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY), (3, 3), 0)


def change_fraction(a, b):
    """Share of pixels (0..1) that differ by more than PIXEL_DELTA.
    A share, not a mean difference: a few dark specks barely move the mean but do flip pixels."""
    diff = np.abs(a.astype(np.int16) - b.astype(np.int16))
    return float(np.count_nonzero(diff > PIXEL_DELTA)) / a.size
