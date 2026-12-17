"""Canvas: the photo, its shapes, zoom and pan. Owns the shape list; the PenTool edits it.

Coordinates
-----------
Scene units are image pixels: pixel (x, y) of the photo sits at scene point (x, y). The view only
scales and scrolls (never rotates), so `zoom()` alone converts scene px to screen px.

Data flow
---------
    window ──set_image / set_paths──▶ Canvas.paths (list of geometry.Path, image px)
                                          │  PenTool mutates them during a gesture
    window ◀──edited(before, after)── Canvas.commit()   one signal per finished gesture → undo + save

Zoom anchoring (bug fix 2026-12-16)
-----------------------------------
The first version used Qt's AnchorUnderMouse. Qt finds "under mouse" from the position it records
in its own QGraphicsView.mouseMoveEvent, which this class overrides, so the anchor stayed at (0, 0)
and every zoom slid toward the top-left. wheelEvent now anchors by hand: remember the scene point
under the pointer, scale, then scroll so that same point is back under the pointer.
"""
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QGraphicsPixmapItem, QGraphicsScene, QGraphicsView

from .cursors import cursor
from .path_item import PathItem
from .pen_tool import PenTool

MAX_ZOOM = 4.0        # 400 % of native pixels; beyond that you only see JPEG blocks
MIN_ZOOM_OF_FIT = 0.5 # can zoom out to half the fit size, to see the photo's edges with margin
WHEEL_STEP = 1.2      # zoom factor per wheel notch (120 units on Windows)


class Canvas(QGraphicsView):
    """The zoomable photo view that owns the shape list; emits `edited` once per gesture."""
    edited = Signal(list, list)          # paths before, paths after (deep copies, image px)
    selection_changed = Signal(int)      # shape index or -1
    cursor_moved = Signal(float, float)  # pointer in image px
    zoom_changed = Signal(float)         # 1.0 = 100 %
    review_requested = Signal()          # Enter with no open shape, or Ctrl+Enter

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_view()
        self.paths, self.items_, self.sel, self.cls = [], [], -1, 0
        self.img_w = self.img_h = 1
        self.fit_zoom = 1.0
        self.pan_last, self.space_held = None, False
        self.last_pos = (0.0, 0.0)   # pointer in image px, for cursor updates on Ctrl/Alt press
        self.draft_item = None
        self.tool = PenTool(self)

    def _setup_view(self):
        self.setScene(QGraphicsScene(self))
        # NoIndex: a handful of items that change every drag; a BSP index would only add rebuild cost.
        self.scene().setItemIndexMethod(QGraphicsScene.ItemIndexMethod.NoIndex)
        self.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.NoAnchor)   # we anchor zoom ourselves
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    # ---------- content ----------
    def set_image(self, pixmap):
        """Show a new photo. Clears shapes and any half-drawn path."""
        self.tool.cancel()
        self.scene().clear()
        self.paths, self.items_, self.sel, self.draft_item = [], [], -1, None
        self.scene().addItem(QGraphicsPixmapItem(pixmap))
        self.img_w, self.img_h = pixmap.width(), pixmap.height()
        # Scene rect 5x the photo so you can pan the photo's edge to the middle of the screen.
        w, h = self.img_w, self.img_h
        self.setSceneRect(QRectF(-2 * w, -2 * h, 5 * w, 5 * h))
        self.fit()

    def set_paths(self, paths):
        """Replace all shapes (new photo, undo, redo). Takes copies so the caller's list stays untouched."""
        for item in self.items_:
            self.scene().removeItem(item)
        self.paths = [p.copy() for p in paths]
        self.items_ = []
        for _ in self.paths:
            item = PathItem()
            self.scene().addItem(item)
            self.items_.append(item)
        self.sel = -1
        self.redraw()
        self.selection_changed.emit(-1)

    def snapshot(self):
        return [p.copy() for p in self.paths]

    def commit(self, before):
        """End of one gesture: tell the window (undo + save) only if something really changed."""
        self.redraw()
        if before != self.paths:
            self.edited.emit(before, self.snapshot())

    def add_path(self, path):
        before = self.snapshot()
        item = PathItem()
        self.scene().addItem(item)
        self.paths.append(path)
        self.items_.append(item)
        self.select(len(self.paths) - 1)
        self.commit(before)

    def delete_selected(self):
        if self.sel < 0:
            return
        before = self.snapshot()
        self.paths.pop(self.sel)
        self.scene().removeItem(self.items_.pop(self.sel))
        self.select(-1)
        self.commit(before)

    def set_class(self, cls):
        """Pick the class for new shapes; also re-labels the selected shape (Label Studio behaviour)."""
        self.cls = cls
        path = self.selected_path()
        if path is not None and path.cls != cls:
            before = self.snapshot()
            path.cls = cls
            self.commit(before)

    # ---------- selection & drawing ----------
    def selected_path(self):
        return self.paths[self.sel] if self.sel >= 0 else None

    def select(self, index):
        self.sel = index if 0 <= index < len(self.paths) else -1
        self.redraw()
        self.selection_changed.emit(self.sel)

    def shape_at(self, pos):
        """Top-most shape whose filled outline contains pos, or -1."""
        for i in reversed(range(len(self.items_))):
            if self.items_[i].path().contains(QPointF(*pos)):
                return i
        return -1

    def redraw(self):
        for i, (path, item) in enumerate(zip(self.paths, self.items_)):
            item.render_path(path, i, selected=(i == self.sel))

    def show_draft(self, draft, cursor=None):
        """Draw the path being created, with a rubber band from its last point to the pointer."""
        if self.draft_item is None:
            self.draft_item = PathItem()
            self.draft_item.setZValue(5)
            self.scene().addItem(self.draft_item)
        rubber = QPointF(*cursor) if cursor else None
        self.draft_item.render_path(draft, 0, selected=False, draft=True, cursor=rubber, active_anchor=0)

    def clear_draft(self):
        if self.draft_item is not None:
            self.scene().removeItem(self.draft_item)
            self.draft_item = None

    def set_cursor_kind(self, kind):
        if not (self.space_held or self.pan_last):
            self.viewport().setCursor(cursor(kind))

    # ---------- zoom & pan ----------
    def zoom(self):
        return self.transform().m11()

    def fit(self):
        """Whole photo in view with a small margin."""
        self.resetTransform()
        vw, vh = self.viewport().width(), self.viewport().height()
        self.fit_zoom = min(vw / self.img_w, vh / self.img_h) * 0.96
        self.scale(self.fit_zoom, self.fit_zoom)
        self.centerOn(self.img_w / 2, self.img_h / 2)
        self.zoom_changed.emit(self.fit_zoom)

    def zoom_at(self, view_point, factor):
        """Zoom by `factor` keeping the image point under `view_point` (viewport px) fixed on screen."""
        anchor = self.mapToScene(view_point)
        target = min(max(self.zoom() * factor, self.fit_zoom * MIN_ZOOM_OF_FIT), MAX_ZOOM)
        self.scale(target / self.zoom(), target / self.zoom())
        drift = self.mapFromScene(anchor) - view_point          # where the anchor ended up vs. the pointer
        self._scroll_by(drift.x(), drift.y())
        self.zoom_changed.emit(target)

    def _scroll_by(self, dx, dy):
        self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() + round(dx))
        self.verticalScrollBar().setValue(self.verticalScrollBar().value() + round(dy))

    def wheelEvent(self, e):
        self.zoom_at(e.position().toPoint(), WHEEL_STEP ** (e.angleDelta().y() / 120))

    # ---------- mouse & keys → PenTool ----------
    def _scene_pos(self, e):
        p = self.mapToScene(e.position().toPoint())
        return p.x(), p.y()

    def mousePressEvent(self, e):
        b = e.button()
        if b == Qt.MouseButton.RightButton and self.tool.draft:
            self._undo_draft_point(e)
        elif b in (Qt.MouseButton.RightButton, Qt.MouseButton.MiddleButton) or self.space_held:
            self.pan_last = e.position()
            self.viewport().setCursor(Qt.CursorShape.ClosedHandCursor)
        elif b == Qt.MouseButton.LeftButton:
            self.tool.press(self._scene_pos(e), e.modifiers())

    def _undo_draft_point(self, e):
        """Right-click while drawing = step back one point (owner's request, like Backspace).
        Right-drag still pans whenever no shape is being drawn, so nothing is lost outside drawing."""
        self.tool.remove_last_point()
        self.tool.move(self._scene_pos(e), e.modifiers())   # redraw the rubber band to the pointer

    def mouseMoveEvent(self, e):
        x, y = self._scene_pos(e)
        self.last_pos = (x, y)
        self.cursor_moved.emit(x, y)
        if self.pan_last is not None:
            d = e.position() - self.pan_last
            self.pan_last = e.position()
            self._scroll_by(-d.x(), -d.y())
        else:
            self.tool.move((x, y), e.modifiers())

    def mouseReleaseEvent(self, e):
        if self.pan_last is not None:
            self.pan_last = None
            self.viewport().setCursor(Qt.CursorShape.OpenHandCursor if self.space_held else cursor("pen"))
        elif e.button() == Qt.MouseButton.LeftButton:
            self.tool.release(self._scene_pos(e))

    def mouseDoubleClickEvent(self, e):
        # Qt turns the 2nd of two quick clicks into a double-click instead of a press, so a fast
        # right-right must also step back here, or every other right-click would be lost.
        if e.button() == Qt.MouseButton.RightButton and self.tool.draft:
            self._undo_draft_point(e)
        elif e.button() == Qt.MouseButton.LeftButton and self.tool.draft:
            self.tool.finish()

    def keyPressEvent(self, e):
        k = e.key()
        if k == Qt.Key.Key_Space and not e.isAutoRepeat():
            self.space_held = True
            self.viewport().setCursor(Qt.CursorShape.OpenHandCursor)
        elif k in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._enter(e)
        elif k == Qt.Key.Key_Escape:
            if not self.tool.cancel():
                self.select(-1)
        elif k == Qt.Key.Key_Backspace:
            if not self.tool.remove_last_point():
                self.delete_selected()
        elif k == Qt.Key.Key_Delete:
            self.delete_selected()
        elif k in (Qt.Key.Key_Control, Qt.Key.Key_Alt):
            self._refresh_hover(e.modifiers())
        else:
            super().keyPressEvent(e)

    def _enter(self, e):
        """Enter closes the shape being drawn; with no shape open, or with Ctrl held, it asks the
        window to mark the photo reviewed and go next. Both keys sit by the right hand, next to the mouse.
        Auto-repeat is ignored so holding Enter cannot fly through (and mark) many photos."""
        if self.tool.draft and not e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.tool.finish()
        elif not e.isAutoRepeat():
            self.review_requested.emit()

    def keyReleaseEvent(self, e):
        if e.key() == Qt.Key.Key_Space and not e.isAutoRepeat():
            self.space_held = False
            self.viewport().setCursor(cursor("pen"))
        elif e.key() in (Qt.Key.Key_Control, Qt.Key.Key_Alt):
            self._refresh_hover(e.modifiers())
        else:
            super().keyReleaseEvent(e)

    def _refresh_hover(self, mods):
        """Holding or letting go of Ctrl/Alt changes what a click does, so update the cursor right away
        instead of waiting for the next mouse move."""
        self.set_cursor_kind(self.tool.hover_kind(self.last_pos, mods))
