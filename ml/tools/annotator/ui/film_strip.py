"""FilmStrip: one thin cell per photo across the bottom of the window. Click a cell to jump there.

Cell colours (legend shown in the footer):
    filter tip (accent)  labeled: reviewed, has shapes
    ash (muted)          clean:   reviewed, no ash (empty label file)
    line                 to do:   not reviewed yet
A small marker above the strip shows the current photo. This gives the whole job's progress at a
glance (Nielsen heuristic 1: visibility of system status).
"""
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPolygonF
from PySide6.QtWidgets import QToolTip, QWidget

from .. import theme

STRIP_H = 30


class FilmStrip(QWidget):
    """Progress strip: one coloured cell per photo; a click emits `jump(index)`."""
    jump = Signal(int)   # photo index the user clicked

    def __init__(self):
        super().__init__()
        self.names, self.states, self.current = [], [], -1
        self.setFixedHeight(STRIP_H)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_data(self, names, states, current):
        """states[i]: None = to do, 0 = clean, n > 0 = n shapes."""
        self.names, self.states, self.current = names, states, current
        self.update()

    def _index_at(self, x):
        n = len(self.states)
        return min(n - 1, max(0, int(x / self.width() * n))) if n else -1

    @staticmethod
    def _color(state):
        if state is None:
            return QColor(theme.LINE_SOLID)
        return QColor(theme.MUTED) if state == 0 else QColor(theme.ACCENT)

    def paintEvent(self, _):
        n = len(self.states)
        if not n:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cell = self.width() / n
        gap = 1 if cell > 3 else 0   # gaps only when cells are wide enough to keep them visible
        for i, state in enumerate(self.states):
            p.fillRect(QRectF(i * cell, 8, max(1, cell - gap), 16), self._color(state))
        if 0 <= self.current < n:
            x = self.current * cell + cell / 2
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(theme.INK))
            p.drawPolygon(QPolygonF([QPointF(x - 4, 0), QPointF(x + 4, 0), QPointF(x, 5)]))
            p.fillRect(QRectF(self.current * cell, 25, max(2, cell - gap), 2), QColor(theme.INK))
        p.end()

    def mousePressEvent(self, e):
        if self.states:
            self.jump.emit(self._index_at(e.position().x()))

    def mouseMoveEvent(self, e):
        i = self._index_at(e.position().x())
        if i >= 0:
            state = self.states[i]
            text = "not reviewed" if state is None else ("clean" if state == 0 else f"{state} shapes")
            QToolTip.showText(e.globalPosition().toPoint(), f"{i + 1}. {self.names[i]}  ·  {text}", self)
