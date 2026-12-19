"""What the ash model found, as plain outlines; and a check that the camera picture is real.

Where it sits
-------------
    YOLO predict ─▶ patches_from_result ─▶ [(points px, confidence)] ─▶ live demo draw() / server desk targets
    any frame    ─▶ is_almost_black ─▶ wrong camera (IR), lens cover, dark room
"""


def patches_from_result(result):
    """One ultralytics segmentation result → [(Nx2 outline points in frame pixels, confidence)].
    masks.xy is already scaled back to the frame, so no resize maths here."""
    if result.masks is None:
        return []
    return list(zip(result.masks.xy, result.boxes.conf.tolist()))


def is_almost_black(frame, limit=12):
    """True when the picture is nearly black (lens cover, IR camera, dark room). Samples every 16th pixel:
    the answer is the same and it costs ~0.1 ms instead of ~5 ms on a 1080p frame."""
    return float(frame[::16, ::16].mean()) < limit
