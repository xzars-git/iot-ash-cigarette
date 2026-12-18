"""FilmStrip: one thin cell per photo across the bottom of the window. Click a cell to jump there.

Cell colours (legend shown in the footer):
    filter tip (accent)  labeled: reviewed, has shapes
    ash (muted)          clean:   reviewed, no ash (empty label file)
    line                 to do:   not reviewed yet
A small marker above the strip shows the current photo. This gives the whole job's progress at a
glance (Nielsen heuristic 1: visibility of system status).

Folding: a run of FOLD_MIN or more reviewed photos shrinks into one small "N done" block, so the
photos still to do get the width. The run opens again by itself as soon as the current photo is
inside it (arrow into it, or click the block), and folds back when you leave. Ctrl+arrows skip
reviewed photos, so they never open a fold.

Data flow:  MainWindow.states + index ─▶ set_data ─▶ segments() ─▶ _layout() (pixel spans)
            ─▶ paintEvent draws them;  click ─▶ _index_at via the same layout ─▶ jump(index)
"""
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPolygonF
from PySide6.QtWidgets import QToolTip, QWidget

from .. import theme

STRIP_H = 30
FOLD_MIN = 10   # shorter runs stay open: folding 3 photos saves no space worth the surprise
FOLD_W = 72     # px: room for "999 done"


def segments(states, current, fold_min=FOLD_MIN):
    """states (None = to do) + current index → [(first, last, folded)] covering every photo in order.
    A run of >= fold_min reviewed photos not containing `current` is one folded segment; every other
    photo is its own segment. Pure, so the folding rule is unit-tested without Qt."""
    out, i, n = [], 0, len(states)
    while i < n:
        end = i
        while end + 1 < n and states[i] is not None and states[end + 1] is not None:
            end += 1
        if states[i] is not None and end - i + 1 >= fold_min and not i <= current <= end:
            out.append((i, end, True))
        else:
            out.extend((k, k, False) for k in range(i, end + 1))
        i = end + 1
    return out


class FilmStrip(QWidget):
    """Progress strip: one coloured cell per photo, long reviewed runs folded; a click emits `jump(index)`."""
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

    def _layout(self):
        """→ [(x, width, first, last, folded)]: folds get FOLD_W px, single photos share the rest."""
        parts = segments(self.states, self.current)
        folds = sum(folded for *_, folded in parts)
        cell = max(self.width() - folds * FOLD_W, 0) / max(len(parts) - folds, 1)
        out, x = [], 0.0
        for first, last, folded in parts:
            width = FOLD_W if folded else cell
            out.append((x, width, first, last, folded))
            x += width
        return out

    def _index_at(self, x):
        """Photo under pixel x. A fold answers with its last photo, nearest the work still to do."""
        for left, width, first, last, folded in self._layout():
            if x < left + width:
                return last if folded else first
        return len(self.states) - 1

    @staticmethod
    def _color(state):
        if state is None:
            return QColor(theme.LINE_SOLID)
        return QColor(theme.MUTED) if state == 0 else QColor(theme.ACCENT)

    def paintEvent(self, _):
        if not self.states:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        for x, width, first, last, folded in self._layout():
            gap = 1 if width > 3 else 0   # gaps only when cells are wide enough to keep them visible
            if folded:
                self._paint_fold(p, QRectF(x, 8, width - 2, 16), last - first + 1)
            else:
                p.fillRect(QRectF(x, 8, max(1, width - gap), 16), self._color(self.states[first]))
            if first == self.current and not folded:
                self._paint_marker(p, x, width, gap)
        p.end()

    @staticmethod
    def _paint_fold(p, rect, count):
        """The folded block: a muted bar that says how many reviewed photos it holds."""
        p.fillRect(rect, QColor(theme.MUTED))
        p.setPen(QColor(theme.INK))
        font = p.font()
        font.setPointSizeF(8.5)
        p.setFont(font)
        p.drawText(rect, Qt.AlignmentFlag.AlignCenter, f"{count} done")

    @staticmethod
    def _paint_marker(p, x, width, gap):
        """Triangle above and underline below the current photo's cell."""
        mid = x + width / 2
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(theme.INK))
        p.drawPolygon(QPolygonF([QPointF(mid - 4, 0), QPointF(mid + 4, 0), QPointF(mid, 5)]))
        p.fillRect(QRectF(x, 25, max(2, width - gap), 2), QColor(theme.INK))

    def mousePressEvent(self, e):
        if self.states:
            self.jump.emit(self._index_at(e.position().x()))

    def mouseMoveEvent(self, e):
        for left, width, first, last, folded in self._layout():
            if e.position().x() < left + width:
                break
        else:
            return
        if folded:
            text = f"{first + 1}–{last + 1}: {last - first + 1} reviewed photos, folded. Click or arrow in to open"
        else:
            state = self.states[first]
            done = "not reviewed" if state is None else ("clean" if state == 0 else f"{state} shapes")
            text = f"{first + 1}. {self.names[first]}  ·  {done}"
        QToolTip.showText(e.globalPosition().toPoint(), text, self)
