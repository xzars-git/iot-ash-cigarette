"""Pointer cursors that tell you what a click will do, like Adobe's pen cursors.

    pen_new     ✱  click starts a new shape
    pen         ·  click adds the next point
    pen_close   ○  click closes the shape
    pen_add     +  click adds a point on the selected outline
    pen_remove  −  click removes that point
    direct      ▸  Ctrl held: drag points, handles or the whole shape
    convert     ^  Alt held: toggle a point between sharp and smooth

Showing the outcome before the click is Nielsen heuristic 1 (visibility of system status) and
removes most "why did it do that" moments. Cursors are drawn once with QPainter and cached.
"""
from functools import lru_cache

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QCursor, QPainter, QPainterPath, QPen, QPixmap, QPolygonF

from .. import theme

SIZE = 32
TIP = QPointF(4, 4)   # hotspot = the nib tip, top-left of the drawing


def _pen_body(p):
    """A fountain-pen nib pointing to the top-left, outlined so it reads on light and dark photos."""
    nib = QPolygonF([TIP, QPointF(14, 8), QPointF(20, 14), QPointF(17, 17), QPointF(8, 14)])
    outline = QPainterPath()
    outline.addPolygon(nib)
    outline.closeSubpath()
    p.setPen(QPen(QColor(theme.GROUND), 3))
    p.drawPath(outline)
    p.setPen(QPen(QColor(theme.INK), 1.2))
    p.setBrush(QColor(theme.INK))
    p.drawPath(outline)
    p.setPen(QPen(QColor(theme.GROUND), 1.2))
    p.drawLine(TIP, QPointF(11, 11))


def _badge(p, kind):
    """The small symbol after the nib that names the action."""
    # Drawn twice: a thick dark stroke first as a halo, then the accent stroke on top,
    # so the badge stays readable over both bright and dark parts of the photo.
    for pen_color in (theme.GROUND, theme.ACCENT):
        p.setPen(QPen(QColor(pen_color), 4 if pen_color == theme.GROUND else 1.6))
        p.setBrush(Qt.BrushStyle.NoBrush)
        if kind == "pen_close":
            p.drawEllipse(QPointF(24, 24), 3.5, 3.5)
        elif kind in ("pen_add", "pen_new"):
            p.drawLine(QPointF(20, 24), QPointF(28, 24))
            p.drawLine(QPointF(24, 20), QPointF(24, 28))
            if kind == "pen_new":
                p.drawLine(QPointF(21, 21), QPointF(27, 27))
                p.drawLine(QPointF(27, 21), QPointF(21, 27))
        elif kind == "pen_remove":
            p.drawLine(QPointF(20, 24), QPointF(28, 24))
        elif kind == "convert":
            p.drawPolyline(QPolygonF([QPointF(19, 27), QPointF(24, 20), QPointF(29, 27)]))


def _arrow(p):
    """Solid arrow for direct selection (Ctrl)."""
    arrow = QPolygonF([TIP, QPointF(4, 22), QPointF(9, 17), QPointF(13, 25), QPointF(16, 24),
                       QPointF(12, 16), QPointF(19, 16)])
    p.setPen(QPen(QColor(theme.GROUND), 1.4))
    p.setBrush(QColor(theme.INK))
    p.drawPolygon(arrow)


@lru_cache(maxsize=None)
def cursor(kind):
    """QCursor for one of the kinds listed in the module docstring."""
    dpr = 2
    pm = QPixmap(SIZE * dpr, SIZE * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    if kind == "direct":
        _arrow(p)
    else:
        _pen_body(p)
        if kind != "pen":
            _badge(p, kind)
    p.end()
    return QCursor(pm, int(TIP.x()), int(TIP.y()))

