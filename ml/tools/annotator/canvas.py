"""The drawing surface: photo + shapes, five tools, zoom and pan.

Scene coordinates are image pixels. Shapes leave this module normalized (0..1) through
shapes() and the `edited(before, after)` signal; the window turns that into undo + save.
"""
from PySide6.QtCore import QLineF, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import (QGraphicsEllipseItem, QGraphicsItem, QGraphicsPathItem, QGraphicsPixmapItem,
                               QGraphicsPolygonItem, QGraphicsRectItem, QGraphicsScene, QGraphicsSimpleTextItem,
                               QGraphicsView)

from . import theme
from .core import Shape, box_points, simplify

HANDLE_PX = 8        # vertex handle size on screen
HIT_PX = 9           # how close the pointer must be to grab a vertex, an edge, or close the pen path
MIN_DRAG_PX = 4      # smaller drags are clicks
LASSO_STEP_PX = 2    # lasso samples the pointer every 2 screen px
LASSO_EPS_PX = 1.5   # then drops points closer than this to the outline (RDP)
MAX_ZOOM = 4.0       # 400 % of native pixels

TOOLS = {
    "select": "Click a shape to select it. Drag it to move. Drag a corner to reshape. "
              "Double-click an edge to add a point. Alt+click a point to remove it.",
    "box": "Drag to draw a box around the ash.",
    "pen": "Click to place points. Click the first point or press Enter to close. "
           "Backspace removes the last point. Esc cancels.",
    "lasso": "Hold and trace around the ash. Release to close the shape.",
    "pan": "Drag to move the photo. Hold Space in any tool to pan.",
}


def _cosmetic(color, width, style=Qt.PenStyle.SolidLine):
    pen = QPen(QColor(color), width, style)
    pen.setCosmetic(True)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return pen


class ShapeItem(QGraphicsPolygonItem):
    """One label. Number tag and vertex handles are screen-sized children."""

    def __init__(self, polygon, cls, kind):
        super().__init__(polygon)
        self.cls, self.kind, self.index, self.selected = cls, kind, 0, False
        self.setZValue(1)

    def refresh(self):
        for child in self.childItems():
            child.setParentItem(None)
            if child.scene():
                child.scene().removeItem(child)
        color = theme.class_color(self.cls)
        self.setPen(_cosmetic(color, 3 if self.selected else 2))
        self.setBrush(QBrush(theme.class_color(self.cls, 70 if self.selected else 38)))

        rect = self.polygon().boundingRect()
        tag = QGraphicsRectItem(0, -18, 22, 16, self)
        tag.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations)
        tag.setPos(rect.topLeft())
        tag.setBrush(color)
        tag.setPen(Qt.PenStyle.NoPen)
        text = QGraphicsSimpleTextItem(str(self.index + 1), tag)
        text.setFont(theme.mono_font(10))
        text.setBrush(QColor(theme.GROUND))
        text.setPos((22 - text.boundingRect().width()) / 2, -17)

        if self.selected:
            half = HANDLE_PX / 2
            for p in self.polygon():
                h = QGraphicsRectItem(-half, -half, HANDLE_PX, HANDLE_PX, self)
                h.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations)
                h.setPos(p)
                h.setBrush(QColor(theme.GROUND))
                h.setPen(_cosmetic(color, 1.5))


class Canvas(QGraphicsView):
    edited = Signal(list, list)          # shapes before, shapes after (normalized)
    selection_changed = Signal(int)      # shape index or -1
    cursor_moved = Signal(float, float)  # image px
    zoom_changed = Signal(float)         # 1.0 = 100 %
    tool_changed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setScene(QGraphicsScene(self))
        self.scene().setItemIndexMethod(QGraphicsScene.ItemIndexMethod.NoIndex)
        self.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.img_w = self.img_h = 1
        self.items_, self.sel, self.cls, self.tool = [], -1, 0, "select"
        self.drag, self.pen_pts, self.pan_last, self.space_pan = None, [], None, False
        self.fit_scale = 1.0
        self.preview = self.first_dot = None

    # ---------- content ----------
    def set_image(self, pixmap):
        self.scene().clear()
        self.items_, self.sel, self.pen_pts, self.drag = [], -1, [], None
        self.preview = self.first_dot = None
        self.scene().addItem(QGraphicsPixmapItem(pixmap))
        self.img_w, self.img_h = pixmap.width(), pixmap.height()
        w, h = self.img_w, self.img_h
        self.setSceneRect(QRectF(-w * 2, -h * 2, w * 5, h * 5))  # room to pan past the edges
        self.fit()

    def set_shapes(self, shapes):
        for it in self.items_:
            self.scene().removeItem(it)
        self.items_ = []
        for s in shapes:
            poly = QPolygonF([QPointF(x * self.img_w, y * self.img_h) for x, y in s.points])
            item = ShapeItem(poly, s.cls, s.kind)
            self.scene().addItem(item)
            self.items_.append(item)
        self.sel = -1
        self._reindex()
        self.selection_changed.emit(-1)

    def shapes(self):
        return [Shape(it.cls, [(p.x() / self.img_w, p.y() / self.img_h) for p in it.polygon()], it.kind)
                for it in self.items_]

    def _reindex(self):
        for i, it in enumerate(self.items_):
            it.index, it.selected = i, i == self.sel
            it.refresh()

    def select_index(self, i):
        self.sel = i if 0 <= i < len(self.items_) else -1
        self._reindex()
        self.selection_changed.emit(self.sel)

    def _add(self, points_px, kind):
        before = self.shapes()
        item = ShapeItem(QPolygonF(points_px), self.cls, kind)
        self.scene().addItem(item)
        self.items_.append(item)
        self.select_index(len(self.items_) - 1)
        self.edited.emit(before, self.shapes())

    def delete_selected(self):
        if self.sel < 0:
            return
        before = self.shapes()
        self.scene().removeItem(self.items_.pop(self.sel))
        self.select_index(-1)
        self.edited.emit(before, self.shapes())

    def set_class(self, cls):
        self.cls = cls
        if self.sel >= 0 and self.items_[self.sel].cls != cls:
            before = self.shapes()
            self.items_[self.sel].cls = cls
            self._reindex()
            self.edited.emit(before, self.shapes())

    # ---------- view ----------
    def fit(self):
        self.resetTransform()
        vw, vh = self.viewport().width(), self.viewport().height()
        self.fit_scale = min(vw / self.img_w, vh / self.img_h) * 0.96
        self.scale(self.fit_scale, self.fit_scale)
        self.centerOn(self.img_w / 2, self.img_h / 2)
        self.zoom_changed.emit(self.fit_scale)

    def zoom_by(self, factor):
        cur = self.transform().m11()
        new = min(max(cur * factor, self.fit_scale * 0.5), MAX_ZOOM)
        self.scale(new / cur, new / cur)
        self.zoom_changed.emit(new)

    def wheelEvent(self, e):
        self.zoom_by(1.2 ** (e.angleDelta().y() / 120))

    def _px(self):
        """Scene units per screen pixel."""
        return 1 / self.transform().m11()

    def set_tool(self, tool):
        self._cancel_pen()
        self.tool = tool
        self._set_cursor()
        self.tool_changed.emit(tool)

    def _set_cursor(self, shape=None):
        if self.space_pan or self.tool == "pan":
            shape = Qt.CursorShape.ClosedHandCursor if self.pan_last else Qt.CursorShape.OpenHandCursor
        elif shape is None:
            shape = Qt.CursorShape.ArrowCursor if self.tool == "select" else Qt.CursorShape.CrossCursor
        self.viewport().setCursor(shape)

    # ---------- geometry helpers ----------
    def _box_px(self, a, b):
        """Box corners in scene px from two points, via the normalized core helper. None if flat."""
        pts = box_points(a.x() / self.img_w, a.y() / self.img_h, b.x() / self.img_w, b.y() / self.img_h)
        return None if pts is None else [QPointF(x * self.img_w, y * self.img_h) for x, y in pts]

    def _clamp(self, p):
        return QPointF(min(max(p.x(), 0), self.img_w), min(max(p.y(), 0), self.img_h))

    def _screen_dist(self, a, b):
        return QLineF(self.mapFromScene(a).toPointF(), self.mapFromScene(b).toPointF()).length()

    def _vertex_at(self, pos):
        if self.sel < 0:
            return None
        for i, p in enumerate(self.items_[self.sel].polygon()):
            if self._screen_dist(p, pos) <= HIT_PX:
                return i
        return None

    def _item_at(self, pos):
        for i in reversed(range(len(self.items_))):
            if self.items_[i].polygon().containsPoint(pos, Qt.FillRule.OddEvenFill):
                return i
        return -1

    def _edge_at(self, pos):
        """Index of the edge (i → i+1) under the pointer on the selected shape, or None."""
        if self.sel < 0:
            return None
        poly = list(self.items_[self.sel].polygon())
        sp = self.mapFromScene(pos).toPointF()
        for i in range(len(poly)):
            a = self.mapFromScene(poly[i]).toPointF()
            b = self.mapFromScene(poly[(i + 1) % len(poly)]).toPointF()
            ab, ap = b - a, sp - a
            denom = ab.x() ** 2 + ab.y() ** 2
            t = 0 if denom == 0 else max(0, min(1, (ap.x() * ab.x() + ap.y() * ab.y()) / denom))
            if QLineF(sp, a + ab * t).length() <= HIT_PX:
                return i
        return None

    # ---------- previews ----------
    def _set_preview(self, path, dashed=False):
        if self.preview is None:
            self.preview = QGraphicsPathItem()
            self.preview.setZValue(5)
            self.scene().addItem(self.preview)
        style = Qt.PenStyle.DashLine if dashed else Qt.PenStyle.SolidLine
        self.preview.setPen(_cosmetic(theme.class_color(self.cls), 2, style))
        self.preview.setBrush(QBrush(theme.class_color(self.cls, 30)))
        self.preview.setPath(path)

    def _clear_preview(self):
        for it in (self.preview, self.first_dot):
            if it is not None:
                self.scene().removeItem(it)
        self.preview = self.first_dot = None

    def _pen_preview(self, cursor):
        path = QPainterPath(self.pen_pts[0])
        for p in self.pen_pts[1:]:
            path.lineTo(p)
        path.lineTo(cursor)
        self._set_preview(path, dashed=True)
        if self.first_dot is None:
            self.first_dot = QGraphicsEllipseItem(-6, -6, 12, 12)
            self.first_dot.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations)
            self.first_dot.setZValue(6)
            self.scene().addItem(self.first_dot)
        near = len(self.pen_pts) >= 3 and self._screen_dist(self.pen_pts[0], cursor) <= HIT_PX
        self.first_dot.setPos(self.pen_pts[0])
        self.first_dot.setPen(_cosmetic(theme.class_color(self.cls), 2))
        self.first_dot.setBrush(theme.class_color(self.cls) if near else QColor(theme.GROUND))

    def _finish_pen(self):
        pts = self.pen_pts
        self._cancel_pen()
        if len(pts) >= 3:
            self._add(pts, "polygon")

    def _cancel_pen(self):
        self.pen_pts = []
        self._clear_preview()

    # ---------- mouse ----------
    def mousePressEvent(self, e):
        pos = self.mapToScene(e.position().toPoint())
        b = e.button()
        if b in (Qt.MouseButton.MiddleButton, Qt.MouseButton.RightButton) or (
                b == Qt.MouseButton.LeftButton and (self.tool == "pan" or self.space_pan)):
            self.pan_last = e.position()
            self._set_cursor()
            return
        if b != Qt.MouseButton.LeftButton:
            return
        if self.tool == "select":
            v = self._vertex_at(pos)
            if v is not None:
                item = self.items_[self.sel]
                if e.modifiers() & Qt.KeyboardModifier.AltModifier:
                    if item.kind == "polygon" and len(item.polygon()) > 3:
                        before = self.shapes()
                        poly = item.polygon()
                        poly.remove(v)
                        item.setPolygon(poly)
                        item.refresh()
                        self.edited.emit(before, self.shapes())
                    return
                self.drag = {"type": "vertex", "i": v, "before": self.shapes()}
                return
            idx = self._item_at(pos)
            self.select_index(idx)
            if idx >= 0:
                self.drag = {"type": "move", "start": pos, "orig": QPolygonF(self.items_[idx].polygon()),
                             "before": self.shapes()}
        elif self.tool == "box":
            self.drag = {"type": "box", "start": self._clamp(pos)}
        elif self.tool == "lasso":
            self.drag = {"type": "lasso", "pts": [self._clamp(pos)], "last": e.position()}
        elif self.tool == "pen":
            p = self._clamp(pos)
            if len(self.pen_pts) >= 3 and self._screen_dist(self.pen_pts[0], pos) <= HIT_PX:
                self._finish_pen()
                return
            self.pen_pts.append(p)
            self._pen_preview(p)

    def mouseMoveEvent(self, e):
        pos = self.mapToScene(e.position().toPoint())
        self.cursor_moved.emit(pos.x(), pos.y())
        if self.pan_last is not None:
            d = e.position() - self.pan_last
            self.pan_last = e.position()
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - round(d.x()))
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - round(d.y()))
            return
        drag = self.drag
        if drag is None:
            if self.tool == "pen" and self.pen_pts:
                self._pen_preview(self._clamp(pos))
            elif self.tool == "select":
                if self._vertex_at(pos) is not None:
                    self._set_cursor(Qt.CursorShape.CrossCursor)
                elif self._item_at(pos) >= 0:
                    self._set_cursor(Qt.CursorShape.SizeAllCursor)
                else:
                    self._set_cursor()
            return
        if drag["type"] == "vertex":
            item = self.items_[self.sel]
            p = self._clamp(pos)
            poly = item.polygon()
            if item.kind == "box":
                pts = self._box_px(poly[(drag["i"] + 2) % 4], p)
                if pts:
                    poly = QPolygonF(pts)
                    drag["i"] = min(range(4), key=lambda k: QLineF(poly[k], p).length())
            else:
                poly[drag["i"]] = p
            item.setPolygon(poly)
            item.refresh()
        elif drag["type"] == "move":
            r = drag["orig"].boundingRect()
            d = pos - drag["start"]
            dx = min(max(d.x(), -r.left()), self.img_w - r.right())
            dy = min(max(d.y(), -r.top()), self.img_h - r.bottom())
            item = self.items_[self.sel]
            item.setPolygon(drag["orig"].translated(dx, dy))
            item.refresh()
        elif drag["type"] == "box":
            path = QPainterPath()
            path.addRect(QRectF(drag["start"], self._clamp(pos)).normalized())
            self._set_preview(path)
        elif drag["type"] == "lasso":
            if QLineF(drag["last"], e.position()).length() >= LASSO_STEP_PX:
                drag["last"] = e.position()
                drag["pts"].append(self._clamp(pos))
                path = QPainterPath(drag["pts"][0])
                for p in drag["pts"][1:]:
                    path.lineTo(p)
                self._set_preview(path)

    def mouseReleaseEvent(self, e):
        if self.pan_last is not None:
            self.pan_last = None
            self._set_cursor()
            return
        drag, self.drag = self.drag, None
        if drag is None:
            return
        pos = self.mapToScene(e.position().toPoint())
        if drag["type"] in ("vertex", "move"):
            after = self.shapes()
            if after != drag["before"]:
                self.edited.emit(drag["before"], after)
        elif drag["type"] == "box":
            self._clear_preview()
            end = self._clamp(pos)
            a, b = self.mapFromScene(drag["start"]), self.mapFromScene(end)
            pts = self._box_px(drag["start"], end)
            if pts and abs(a.x() - b.x()) >= MIN_DRAG_PX and abs(a.y() - b.y()) >= MIN_DRAG_PX:
                self._add(pts, "box")
        elif drag["type"] == "lasso":
            self._clear_preview()
            raw = [(p.x(), p.y()) for p in drag["pts"]]
            pts = simplify(raw, LASSO_EPS_PX * self._px())
            if len(pts) > 3 and pts[0] == pts[-1]:
                pts = pts[:-1]
            if len(pts) >= 3:
                self._add([QPointF(x, y) for x, y in pts], "polygon")

    def mouseDoubleClickEvent(self, e):
        pos = self.mapToScene(e.position().toPoint())
        if self.tool == "pen":
            self._finish_pen()
        elif self.tool == "select" and self.sel >= 0:
            i = self._edge_at(pos)
            if i is not None:
                before = self.shapes()
                item = self.items_[self.sel]
                poly = item.polygon()
                poly.insert(i + 1, self._clamp(pos))
                item.setPolygon(poly)
                item.kind = "polygon"
                item.refresh()
                self.edited.emit(before, self.shapes())

    # ---------- keys ----------
    def keyPressEvent(self, e):
        k = e.key()
        if k == Qt.Key.Key_Space and not e.isAutoRepeat():
            self.space_pan = True
            self._set_cursor()
        elif self.tool == "pen" and self.pen_pts and k in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._finish_pen()
        elif self.tool == "pen" and self.pen_pts and k == Qt.Key.Key_Backspace:
            self.pen_pts.pop()
            if self.pen_pts:
                self._pen_preview(self._clamp(self.mapToScene(self.mapFromGlobal(self.cursor().pos()))))
            else:
                self._cancel_pen()
        elif k == Qt.Key.Key_Escape:
            if self.pen_pts:
                self._cancel_pen()
            else:
                self.select_index(-1)
        elif k in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self.delete_selected()
        else:
            super().keyPressEvent(e)

    def keyReleaseEvent(self, e):
        if e.key() == Qt.Key.Key_Space and not e.isAutoRepeat():
            self.space_pan = False
            self._set_cursor()
        else:
            super().keyReleaseEvent(e)
