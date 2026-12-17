"""SweepOverlay: the signature transition. Pressing Enter wipes the old photo away like a broom pass.

How: before the next photo is shown, the window grabs a screenshot of the canvas and hands it here.
This overlay sits on top of the canvas and paints that screenshot only to the right of a moving,
jagged "bristle" edge, so the new photo appears from the left as the edge travels across.

Reduced motion: if Windows "Show animations" is off (Settings > Accessibility > Visual effects),
the wipe becomes a 120 ms crossfade. People turn that setting off because motion bothers them.
"""
import ctypes
import random
import sys

from PySide6.QtCore import QEasingCurve, QPointF, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from .. import theme

SWEEP_MS, FADE_MS = 480, 120
BRISTLE_DEPTH = 36    # px: how ragged the broom edge is
BRISTLE_STEP = 8      # px between bristle tips


def reduced_motion():
    """True when the OS asks apps to avoid animation."""
    if sys.platform != "win32":
        return False
    enabled = ctypes.c_bool(True)
    SPI_GETCLIENTAREAANIMATION = 0x1042
    ctypes.windll.user32.SystemParametersInfoW(SPI_GETCLIENTAREAANIMATION, 0, ctypes.byref(enabled), 0)
    return not enabled.value


class SweepOverlay(QWidget):
    """Overlay that wipes the old photo's screenshot away (or crossfades under reduced motion)."""
    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)   # never steal clicks
        self.old, self.t, self.fade = None, 1.0, False
        rng = random.Random(7)   # fixed seed: the same broom shape every time, so it reads as designed
        self.bristles = [rng.uniform(0, 1) for _ in range(400)]
        self.anim = QVariantAnimation(self)
        self.anim.setStartValue(0.0)
        self.anim.setEndValue(1.0)
        self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)   # fast start, soft settle
        self.anim.valueChanged.connect(self._step)
        self.anim.finished.connect(self.hide)
        self.hide()

    def start(self, old_frame):
        """Play the transition away from `old_frame` (a QPixmap of the canvas before the change)."""
        self.fade = reduced_motion()
        self.old, self.t = old_frame, 0.0
        self.setGeometry(self.parent().rect())
        self.anim.setDuration(FADE_MS if self.fade else SWEEP_MS)
        self.show()
        self.raise_()
        self.anim.start()

    def _step(self, value):
        self.t = value
        self.update()

    def paintEvent(self, _):
        if self.old is None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.fade:
            p.setOpacity(1 - self.t)
            p.drawPixmap(0, 0, self.old)
            return
        tips = self._bristle_tips()
        self._paint_old_frame(p, tips)
        self._paint_edge(p, tips)

    def _bristle_tips(self):
        """Points of the jagged edge, top to bottom. The edge starts fully left of the widget
        (-depth) and ends fully right (width + depth), so the wipe begins and ends cleanly."""
        w, h = self.width(), self.height()
        edge = -BRISTLE_DEPTH + self.t * (w + 2 * BRISTLE_DEPTH)
        count = int(h / BRISTLE_STEP) + 2
        return [QPointF(edge + self.bristles[i % len(self.bristles)] * BRISTLE_DEPTH, i * BRISTLE_STEP)
                for i in range(count)]

    def _paint_old_frame(self, p, tips):
        region = QPainterPath(QPointF(self.width(), 0))
        for tip in tips:
            region.lineTo(tip)
        region.lineTo(self.width(), self.height())
        region.closeSubpath()
        p.setClipPath(region)
        p.drawPixmap(0, 0, self.old)
        p.setClipping(False)

    def _paint_edge(self, p, tips):
        """A thin filter-tip line along the bristles, fading out as the sweep finishes."""
        edge = QPainterPath(tips[0])
        for tip in tips[1:]:
            edge.lineTo(tip)
        p.setPen(QPen(QColor(theme.ACCENT), 1.2))
        p.setOpacity(0.7 * (1 - self.t))
        p.drawPath(edge)
