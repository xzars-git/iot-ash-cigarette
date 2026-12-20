"""Draws the app icons (web/public/icons/*.png) with the web app's own colours: the paper sheet, an ink ring for the
robot seen from above, and one ember dot for the ash. The same two shapes as the AR view's ash ring.

Run from the repo root after changing the artwork: `python web/scripts/make_icons.py`. The SVG (`icon.svg`) is written by
hand to match; the PNGs are what iOS (apple-touch-icon) and Android (192, 512, maskable) need.

Why drawn at 4x and shrunk: OpenCV circles have no anti-aliasing worth the name at small sizes; `INTER_AREA` from a large
canvas gives smooth edges.
"""
from pathlib import Path

import cv2
import numpy as np

OUT = Path(__file__).resolve().parents[1] / "public/icons"
PAPER, INK, EMBER = (241, 244, 244), (19, 20, 20), (14, 83, 217)   # BGR of #f4f4f1, #141413, #d9530e (styles.css tokens)
BIG = 2048
# Everything sits inside the central 60%: a "maskable" icon is cropped to a circle or squircle by the phone, and only
# the middle 80% is guaranteed to stay.
RING_RADIUS, RING_WIDTH, DOT_RADIUS = 0.255, 0.05, 0.085


def artwork() -> np.ndarray:
    """The icon at BIG x BIG pixels: paper, ink ring, ember dot (slightly right of centre: the ash the robot is heading for)."""
    canvas = np.full((BIG, BIG, 3), PAPER, np.uint8)
    centre = (BIG // 2, BIG // 2)
    cv2.circle(canvas, centre, round(RING_RADIUS * BIG), INK, round(RING_WIDTH * BIG), cv2.LINE_AA)
    cv2.circle(canvas, (centre[0] + round(0.03 * BIG), centre[1]), round(DOT_RADIUS * BIG), EMBER, -1, cv2.LINE_AA)
    return canvas


def save(name: str, size: int) -> None:
    cv2.imwrite(str(OUT / name), cv2.resize(artwork(), (size, size), interpolation=cv2.INTER_AREA))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    save("icon-192.png", 192)
    save("icon-512.png", 512)
    save("icon-maskable-512.png", 512)   # same artwork: it is full-bleed paper with the shapes inside the safe zone
    save("apple-touch-icon.png", 180)    # iOS draws no transparency and rounds the corners itself
    print("wrote", ", ".join(sorted(p.name for p in OUT.glob("*.png"))))
