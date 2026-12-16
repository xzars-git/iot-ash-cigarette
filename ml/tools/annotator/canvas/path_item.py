"""PathItem: draws one annotation Path on the canvas. Display only, no editing logic.

How it draws
------------
- The outline is a QPainterPath built from the anchors: moveTo(first anchor), then one cubicTo per
  segment (out handle of anchor i, in handle of anchor i+1, anchor i+1), closed for finished shapes.
- Decorations that must stay the same size on screen at any zoom (number tag, anchor squares,
  handle dots) are child items with ItemIgnoresTransformations. The handle *lines* are drawn in
  scene coordinates with a cosmetic pen (1 px wide whatever the zoom) so they still connect the
  anchor to the dot exactly.
- A draft (path still being drawn with the pen) is drawn open, dashed, with a rubber-band segment
  to the pointer so you can see the next segment before you click.
"""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QPainterPath, QPen
from PySide6.QtWidgets import (QGraphicsEllipseItem, QGraphicsItem, QGraphicsLineItem, QGraphicsPathItem,
                               QGraphicsRectItem, QGraphicsSimpleTextItem)

from .. import theme

ANCHOR_PX = 7     # anchor square size on screen
HANDLE_PX = 7     # handle dot size on screen
TAG_W, TAG_H = 22, 16


def cosmetic_pen(color, width, style=Qt.PenStyle.SolidLine):
    """A pen whose width is in screen pixels, not scene pixels, so lines do not thicken when zooming in."""
    pen = QPen(QColor(color), width, style)
    pen.setCosmetic(True)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    return pen


def build_outline(path, closed=True, cursor=None):
    """geometry.Path → QPainterPath. `cursor` adds the rubber-band segment used while drawing."""
    anchors = path.anchors
    out = QPainterPath(QPointF(anchors[0].x, anchors[0].y))
    pairs = list(zip(anchors, anchors[1:] + ([anchors[0]] if closed else [])))
    for a, b in pairs:
        out.cubicTo(QPointF(a.out_x, a.out_y), QPointF(b.in_x, b.in_y), QPointF(b.x, b.y))
    if cursor is not None:
        last = anchors[-1]
        out.cubicTo(QPointF(last.out_x, last.out_y), cursor, cursor)
    if closed:
        out.closeSubpath()
    return out


class PathItem(QGraphicsPathItem):
    """One shape on the canvas. Call render_path() after every change to the underlying Path."""

    def __init__(self):
        super().__init__()
        self.setZValue(1)

    def render_path(self, path, index, selected, draft=False, cursor=None, active_anchor=None):
        """Redraw everything for `path`. Children are rebuilt each time: a shape has tens of anchors
        at most, so this is cheap and much simpler than syncing child items one by one."""
        self._clear_children()
        color = theme.class_color(path.cls)
        self.setPath(build_outline(path, closed=not draft, cursor=cursor))
        style = Qt.PenStyle.DashLine if draft else Qt.PenStyle.SolidLine
        self.setPen(cosmetic_pen(color, 3 if selected else 2, style))
        self.setBrush(QBrush(theme.class_color(path.cls, 70 if selected else 38)))
        if not draft:
            self._add_tag(index, color)
        if selected or draft:
            self._add_handles(path, color)
            self._add_anchors(path, color, active_anchor)

    def _clear_children(self):
        for child in self.childItems():
            child.setParentItem(None)
            if child.scene():
                child.scene().removeItem(child)

    def _screen_sized(self, item, pos):
        """Make a child keep its pixel size on screen and place it at a scene position."""
        item.setParentItem(self)
        item.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations)
        item.setPos(pos)
        item.setZValue(3)
        return item

    def _add_tag(self, index, color):
        """Number badge at the top-left of the shape; matches the #n in the side panel list."""
        tag = self._screen_sized(QGraphicsRectItem(0, -TAG_H - 2, TAG_W, TAG_H), self.path().boundingRect().topLeft())
        tag.setBrush(color)
        tag.setPen(Qt.PenStyle.NoPen)
        text = QGraphicsSimpleTextItem(str(index + 1), tag)
        text.setFont(theme.mono_font(10))
        text.setBrush(QColor(theme.GROUND))
        text.setPos((TAG_W - text.boundingRect().width()) / 2, -TAG_H - 1)

    def _add_handles(self, path, color):
        """Line from each anchor to each of its handles, plus a round dot at the handle end."""
        for a in path.anchors:
            for hx, hy in ((a.in_x, a.in_y), (a.out_x, a.out_y)):
                if (hx, hy) == (a.x, a.y):
                    continue   # handle sits on the anchor: nothing to show
                line = QGraphicsLineItem(a.x, a.y, hx, hy, self)
                line.setPen(cosmetic_pen(theme.INK, 1))
                line.setZValue(2)
                dot = self._screen_sized(QGraphicsEllipseItem(-HANDLE_PX / 2, -HANDLE_PX / 2, HANDLE_PX, HANDLE_PX),
                                         QPointF(hx, hy))
                dot.setBrush(QColor(theme.INK))
                dot.setPen(cosmetic_pen(color, 1))

    def _add_anchors(self, path, color, active):
        """Hollow squares for anchors; the one being edited (or the first, while drawing) is filled."""
        half = ANCHOR_PX / 2
        for i, a in enumerate(path.anchors):
            box = self._screen_sized(QGraphicsRectItem(QRectF(-half, -half, ANCHOR_PX, ANCHOR_PX)), QPointF(a.x, a.y))
            box.setBrush(color if i == active else QColor(theme.GROUND))
            box.setPen(cosmetic_pen(color, 1.5))
