"""Main window: model picker, tool rail, canvas, side panel, film strip, the sweep."""
import ctypes
import random
import sys
from datetime import datetime

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, QSize, Qt, QVariantAnimation, Signal
from PySide6.QtGui import (QColor, QIcon, QImageReader, QKeySequence, QPainter, QPainterPath, QPen, QPixmap,
                           QPolygonF, QShortcut, QUndoCommand, QUndoStack)
from PySide6.QtWidgets import (QApplication, QButtonGroup, QComboBox, QDialog, QGridLayout, QHBoxLayout, QLabel,
                               QListWidget, QListWidgetItem, QMainWindow, QPushButton, QToolButton, QToolTip,
                               QVBoxLayout, QWidget)

from . import theme
from .canvas import TOOLS, Canvas
from .store import kept_images, label_path, list_models, load_labels, save_labels

TOOL_KEYS = [("select", "V", "Select"), ("box", "B", "Box"), ("pen", "P", "Pen"),
             ("lasso", "L", "Lasso"), ("pan", "H", "Pan")]
SWEEP_MS, FADE_MS = 480, 120

SHORTCUTS = [
    ("V  B  P  L  H", "Select, box, pen, lasso, pan"),
    ("1 - 9", "Pick class (changes the selected shape too)"),
    ("Enter", "Close the pen shape"), ("Backspace", "Remove the last pen point"),
    ("Esc", "Cancel the pen shape, or deselect"),
    ("Delete", "Delete the selected shape"),
    ("Double-click edge", "Add a point (select tool)"), ("Alt + click point", "Remove a point"),
    ("Space + drag", "Pan in any tool (right or middle drag too)"),
    ("Wheel", "Zoom at the pointer"), ("F", "Fit photo to window"),
    ("Ctrl+Z  /  Ctrl+Shift+Z", "Undo  /  redo"),
    ("N", "Mark reviewed and sweep to the next photo"),
    ("←  →", "Browse photos without marking them"),
    ("?", "This sheet"),
]


def reduced_motion():
    """Windows 'Show animations' off → no sweep, only a short fade."""
    if sys.platform != "win32":
        return False
    flag = ctypes.c_bool(True)
    ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(flag), 0)  # SPI_GETCLIENTAREAANIMATION
    return not flag.value


def tool_icon(tool, key):
    """Small line icons drawn with QPainter so they follow the palette; key letter in the corner."""
    size, dpr = 40, 2
    pm = QPixmap(size * dpr, size * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(theme.INK), 1.6)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    if tool == "select":
        p.drawPolygon(QPolygonF([QPointF(13, 10), QPointF(13, 27), QPointF(17.5, 22.5),
                                 QPointF(21, 29), QPointF(23.5, 28), QPointF(20, 21.5), QPointF(26, 21.5)]))
    elif tool == "box":
        p.drawRect(QRectF(11, 12, 17, 15))
        p.setBrush(QColor(theme.INK))
        for x, y in ((11, 12), (28, 12), (28, 27), (11, 27)):
            p.drawRect(QRectF(x - 1.8, y - 1.8, 3.6, 3.6))
    elif tool == "pen":
        pts = [QPointF(12, 22), QPointF(17, 11), QPointF(28, 14), QPointF(26, 27), QPointF(16, 28)]
        p.drawPolygon(QPolygonF(pts))
        p.setBrush(QColor(theme.GROUND))
        for q in pts:
            p.drawEllipse(q, 2.2, 2.2)
    elif tool == "lasso":
        path = QPainterPath(QPointF(17, 27))
        path.cubicTo(8, 25, 9, 12, 19, 11)
        path.cubicTo(30, 10, 31, 22, 22, 24)
        path.cubicTo(18, 25, 16, 27, 18, 31)
        p.drawPath(path)
    elif tool == "pan":
        c = QPointF(19.5, 19.5)
        for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
            tip = c + QPointF(dx * 9, dy * 9)
            p.drawLine(c + QPointF(dx * 3, dy * 3), tip)
            p.drawLine(tip, tip + QPointF(-dx * 3 + dy * 3, -dy * 3 + dx * 3))
            p.drawLine(tip, tip + QPointF(-dx * 3 - dy * 3, -dy * 3 - dx * 3))
    p.setPen(QColor(theme.MUTED))
    p.setFont(theme.mono_font(9))
    p.drawText(QRectF(26, 28, 12, 10), Qt.AlignmentFlag.AlignRight, key)
    p.end()
    return QIcon(pm)


def swatch(cls):
    pm = QPixmap(24, 24)
    pm.setDevicePixelRatio(2)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(theme.class_color(cls))
    p.drawRoundedRect(QRectF(1, 1, 10, 10), 2, 2)
    p.end()
    return QIcon(pm)


class SnapshotCommand(QUndoCommand):
    """Undo step = the photo's whole shape list before and after one edit."""

    def __init__(self, window, before, after):
        super().__init__()
        self.window, self.before, self.after, self.first = window, before, after, True

    def redo(self):
        if self.first:          # the canvas already shows `after`
            self.first = False
        else:
            self.window.canvas.set_shapes(self.after)
        self.window.save()

    def undo(self):
        self.window.canvas.set_shapes(self.before)
        self.window.save()


class FilmStrip(QWidget):
    """One cell per photo: todo, clean (reviewed, no shapes), or labeled. Click to jump."""
    jump = Signal(int)

    def __init__(self):
        super().__init__()
        self.states, self.names, self.current = [], [], -1
        self.setFixedHeight(30)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_data(self, names, states, current):
        self.names, self.states, self.current = names, states, current
        self.update()

    def _index_at(self, x):
        n = len(self.states)
        return min(n - 1, max(0, int(x / self.width() * n))) if n else -1

    def paintEvent(self, _):
        n = len(self.states)
        if not n:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cw = self.width() / n
        gap = 1 if cw > 3 else 0
        colors = {None: QColor(theme.LINE_SOLID), 0: QColor(theme.MUTED)}
        for i, s in enumerate(self.states):
            color = colors.get(s, QColor(theme.ACCENT)) if s in (None, 0) else QColor(theme.ACCENT)
            p.fillRect(QRectF(i * cw, 8, max(1, cw - gap), 16), color)
        if 0 <= self.current < n:
            x = self.current * cw + cw / 2
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(theme.INK))
            p.drawPolygon(QPolygonF([QPointF(x - 4, 0), QPointF(x + 4, 0), QPointF(x, 5)]))
            p.fillRect(QRectF(self.current * cw, 25, max(2, cw - gap), 2), QColor(theme.INK))
        p.end()

    def mousePressEvent(self, e):
        if self.states:
            self.jump.emit(self._index_at(e.position().x()))

    def mouseMoveEvent(self, e):
        i = self._index_at(e.position().x())
        if i >= 0:
            s = self.states[i]
            state = "not reviewed" if s is None else ("clean" if s == 0 else f"{s} shapes")
            QToolTip.showText(e.globalPosition().toPoint(), f"{i + 1}. {self.names[i]}  ·  {state}", self)


class SweepOverlay(QWidget):
    """The signature: the old photo leaves under a bristle-edged wipe, left to right."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.old, self.t, self.fade = None, 1.0, False
        rng = random.Random(7)  # fixed seed: the same broom every time
        self.bristles = [rng.uniform(0, 1) for _ in range(200)]
        self.anim = QVariantAnimation(self)
        self.anim.setStartValue(0.0)
        self.anim.setEndValue(1.0)
        self.anim.valueChanged.connect(self._step)
        self.anim.finished.connect(self.hide)
        self.hide()

    def start(self, pixmap):
        self.fade = reduced_motion()
        self.old = pixmap
        self.setGeometry(self.parent().rect())
        self.anim.setDuration(FADE_MS if self.fade else SWEEP_MS)
        self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.t = 0.0
        self.show()
        self.raise_()
        self.anim.start()

    def _step(self, v):
        self.t = v
        self.update()

    def paintEvent(self, _):
        if self.old is None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        if self.fade:
            p.setOpacity(1 - self.t)
            p.drawPixmap(0, 0, self.old)
            return
        depth = 36  # bristle length in px
        edge = -depth + self.t * (w + 2 * depth)
        step = max(8, h / len(self.bristles))
        tips = [QPointF(edge + self.bristles[i % len(self.bristles)] * depth, i * step)
                for i in range(int(h / step) + 2)]
        region = QPainterPath(QPointF(w, 0))
        for q in tips:
            region.lineTo(q)
        region.lineTo(w, h)
        region.closeSubpath()
        p.setClipPath(region)
        p.drawPixmap(0, 0, self.old)
        p.setClipping(False)
        bristle = QPainterPath(tips[0])
        for q in tips[1:]:
            bristle.lineTo(q)
        p.setPen(QPen(QColor(theme.ACCENT), 1.2))
        p.setOpacity(0.7 * (1 - self.t))
        p.drawPath(bristle)


class ShortcutSheet(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Shortcuts")
        grid = QGridLayout(self)
        grid.setContentsMargins(24, 20, 24, 20)
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(8)
        for r, (keys, what) in enumerate(SHORTCUTS):
            k = QLabel(keys)
            k.setObjectName("mono")
            grid.addWidget(k, r, 0)
            grid.addWidget(QLabel(what), r, 1)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.models = list_models()
        if not self.models:
            raise SystemExit("No ml/*/model.json found")
        self.model, self.images, self.states, self.idx = None, [], [], -1
        self.undo = QUndoStack(self)
        self.setWindowTitle("Ash Sweeper · Annotator")
        self.resize(1440, 900)
        self.setMinimumSize(1100, 680)
        self._build()
        self._shortcuts()
        first = next((i for i, m in enumerate(self.models) if m.manifest.exists()), 0)
        self.model_box.setCurrentIndex(first)
        self.load_model(first)

    # ---------- layout ----------
    def _build(self):
        root = QWidget(objectName="root")
        col = QVBoxLayout(root)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)
        self.setCentralWidget(root)

        top = QWidget(objectName="topbar")
        top.setFixedHeight(52)
        row = QHBoxLayout(top)
        row.setContentsMargins(16, 0, 16, 0)
        row.setSpacing(12)
        mark = QLabel("Ash Sweeper", objectName="wordmark")
        sub = QLabel("annotator", objectName="monoMuted")
        self.model_box = QComboBox()
        self.model_box.addItems([m.name for m in self.models])
        self.model_box.setToolTip("Model to label")
        self.model_box.activated.connect(self.load_model)
        self.purpose = QLabel(objectName="muted")
        self.progress = QLabel(objectName="mono")
        self.save_state = QLabel(objectName="monoMuted")
        for w in (mark, sub):
            row.addWidget(w)
        row.addSpacing(16)
        row.addWidget(self.model_box)
        row.addWidget(self.purpose, 1)
        row.addWidget(self.progress)
        row.addSpacing(16)
        row.addWidget(self.save_state)
        col.addWidget(top)

        mid = QHBoxLayout()
        mid.setSpacing(0)
        col.addLayout(mid, 1)

        rail = QWidget(objectName="rail")
        rail.setFixedWidth(60)
        rcol = QVBoxLayout(rail)
        rcol.setContentsMargins(9, 12, 9, 12)
        rcol.setSpacing(6)
        self.tool_group = QButtonGroup(self)
        self.tool_buttons = {}
        for tool, key, name in TOOL_KEYS:
            b = QToolButton(objectName="tool")
            b.setCheckable(True)
            b.setIcon(tool_icon(tool, key))
            b.setIconSize(QSize(40, 40))
            b.setFixedSize(42, 42)
            b.setToolTip(f"{name}  ({key})")
            b.setAccessibleName(f"{name} tool")
            b.clicked.connect(lambda _=False, t=tool: self.canvas.set_tool(t))
            self.tool_group.addButton(b)
            self.tool_buttons[tool] = b
            rcol.addWidget(b)
        rcol.addStretch(1)
        help_btn = QToolButton(objectName="tool", text="?")
        help_btn.setFixedSize(42, 42)
        help_btn.setToolTip("Shortcuts  (?)")
        help_btn.clicked.connect(self.show_shortcuts)
        rcol.addWidget(help_btn)
        mid.addWidget(rail)

        self.canvas = Canvas()
        self.canvas.edited.connect(lambda b, a: self.undo.push(SnapshotCommand(self, b, a)))
        self.canvas.selection_changed.connect(self._on_selection)
        self.canvas.cursor_moved.connect(self._on_cursor)
        self.canvas.zoom_changed.connect(lambda z: self.zoom_label.setText(f"{z * 100:.0f}%"))
        self.canvas.tool_changed.connect(self._on_tool)
        self.sweep = SweepOverlay(self.canvas.viewport())
        mid.addWidget(self.canvas, 1)

        side = QWidget(objectName="side")
        side.setFixedWidth(280)
        scol = QVBoxLayout(side)
        scol.setContentsMargins(0, 0, 0, 0)
        scol.setSpacing(0)
        scol.addWidget(QLabel("Classes", objectName="heading"))
        self.class_list = QListWidget()
        self.class_list.setFixedHeight(120)
        self.class_list.currentRowChanged.connect(lambda r: r >= 0 and self.canvas.set_class(r))
        scol.addWidget(self.class_list)
        self.shapes_heading = QLabel("Shapes", objectName="heading")
        scol.addWidget(self.shapes_heading)
        self.shape_list = QListWidget()
        self.shape_list.currentRowChanged.connect(self._on_shape_row)
        scol.addWidget(self.shape_list, 1)
        self.hint = QLabel(objectName="hint")
        self.hint.setWordWrap(True)
        scol.addWidget(self.hint)
        done = QPushButton("Mark reviewed, next photo   N", objectName="primary")
        done.clicked.connect(self.review_and_next)
        wrap = QWidget()
        wl = QVBoxLayout(wrap)
        wl.setContentsMargins(14, 4, 14, 14)
        wl.addWidget(done)
        scol.addWidget(wrap)
        mid.addWidget(side)

        footer = QWidget(objectName="footer")
        fcol = QVBoxLayout(footer)
        fcol.setContentsMargins(16, 6, 16, 8)
        fcol.setSpacing(4)
        self.strip = FilmStrip()
        self.strip.jump.connect(self.open_image)
        fcol.addWidget(self.strip)
        info = QHBoxLayout()
        self.pos_label = QLabel(objectName="mono")
        self.file_label = QLabel(objectName="monoMuted")
        self.size_label = QLabel(objectName="monoMuted")
        self.cursor_label = QLabel(objectName="monoMuted")
        self.zoom_label = QLabel(objectName="mono")
        legend = QLabel("<span style='color:%s'>■</span> labeled &nbsp; <span style='color:%s'>■</span> clean"
                        " &nbsp; <span style='color:%s'>■</span> to do" % (theme.ACCENT, theme.MUTED, theme.LINE_SOLID),
                        objectName="monoMuted")
        for w in (self.pos_label, self.file_label, self.size_label):
            info.addWidget(w)
            info.addSpacing(14)
        info.addStretch(1)
        for w in (legend, self.cursor_label, self.zoom_label):
            info.addSpacing(14)
            info.addWidget(w)
        fcol.addLayout(info)
        col.addWidget(footer)

    def _shortcuts(self):
        keys = {"V": "select", "B": "box", "P": "pen", "L": "lasso", "H": "pan"}
        for key, tool in keys.items():
            QShortcut(QKeySequence(key), self, lambda t=tool: self.canvas.set_tool(t))
        for i in range(9):
            QShortcut(QKeySequence(str(i + 1)), self, lambda i=i: self._pick_class(i))
        QShortcut(QKeySequence("F"), self, self.canvas.fit)
        QShortcut(QKeySequence("N"), self, self.review_and_next)
        QShortcut(QKeySequence(Qt.Key.Key_Right), self, lambda: self.open_image(self.idx + 1))
        QShortcut(QKeySequence(Qt.Key.Key_Left), self, lambda: self.open_image(self.idx - 1))
        QShortcut(QKeySequence.StandardKey.Undo, self, self.undo.undo)
        QShortcut(QKeySequence("Ctrl+Shift+Z"), self, self.undo.redo)
        QShortcut(QKeySequence("Ctrl+Y"), self, self.undo.redo)
        QShortcut(QKeySequence("?"), self, self.show_shortcuts)
        QShortcut(QKeySequence("Shift+/"), self, self.show_shortcuts)

    # ---------- model / photos ----------
    def load_model(self, i):
        self.model = self.models[i]
        self.purpose.setText(self.model.purpose)
        self.images = kept_images(self.model)
        self.states = []
        for p in self.images:
            labels = load_labels(label_path(self.model, p))
            self.states.append(None if labels is None else len(labels))
        self.class_list.clear()
        for c, name in enumerate(self.model.classes[:9]):
            self.class_list.addItem(QListWidgetItem(swatch(c), f"{c + 1}   {name}"))
        self.class_list.setFixedHeight(len(self.model.classes[:9]) * 38 + 6)
        self.class_list.setCurrentRow(0)
        self.idx = -1
        self.canvas.set_tool("select")
        if self.images:
            self.open_image(next((k for k, s in enumerate(self.states) if s is None), 0))
        else:
            self.canvas.scene().clear()
            self.file_label.setText("No photos yet. Run: python dedupe.py " + self.model.name)
            self._refresh_progress()

    def open_image(self, i, sweep=False):
        if not 0 <= i < len(self.images) or i == self.idx:
            return
        if sweep:
            self.sweep.start(self.canvas.viewport().grab())
        path = self.images[i]
        reader = QImageReader(str(path))
        reader.setAutoTransform(True)  # honour EXIF orientation, like Ultralytics does
        img = reader.read()
        if img.isNull():
            self._status(f"Could not open {path.name}: {reader.errorString()}", error=True)
            return
        self.idx = i
        self.canvas.set_image(QPixmap.fromImage(img))
        labels = load_labels(label_path(self.model, path))
        self.canvas.set_shapes(labels or [])
        self.undo.clear()
        self.pos_label.setText(f"{i + 1} / {len(self.images)}")
        self.file_label.setText(path.name)
        self.size_label.setText(f"{img.width()} × {img.height()}")
        self._status("Not reviewed yet" if labels is None else "Reviewed")
        self._refresh_shapes()
        self._refresh_progress()
        self.canvas.setFocus()

    def save(self):
        path = self.images[self.idx]
        shapes = self.canvas.shapes()
        try:
            save_labels(label_path(self.model, path), shapes)
        except OSError as e:
            self._status(f"Save failed: {e}", error=True)
            return
        self.states[self.idx] = len(shapes)
        self._status(f"Saved {datetime.now():%H:%M:%S}")
        self._refresh_shapes()
        self._refresh_progress()

    def review_and_next(self):
        if self.idx < 0:
            return
        self.save()
        if self.idx + 1 < len(self.images):
            self.open_image(self.idx + 1, sweep=True)
        else:
            self._status(f"Last photo saved. {self._done()} of {len(self.images)} reviewed.")

    # ---------- panels ----------
    def _done(self):
        return sum(s is not None for s in self.states)

    def _refresh_progress(self):
        self.progress.setText(f"Swept {self._done()} / {len(self.images)}")
        self.strip.set_data([p.name for p in self.images], self.states, self.idx)

    def _refresh_shapes(self):
        shapes = self.canvas.shapes()
        self.shapes_heading.setText(f"Shapes on this photo  ·  {len(shapes)}")
        self.shape_list.blockSignals(True)
        self.shape_list.clear()
        for n, s in enumerate(shapes):
            name = self.model.classes[s.cls] if s.cls < len(self.model.classes) else f"class {s.cls}"
            kind = "Box" if s.kind == "box" else f"Polygon · {len(s.points)} points"
            self.shape_list.addItem(QListWidgetItem(swatch(s.cls), f"#{n + 1}   {name}   {kind}"))
        self.shape_list.setCurrentRow(self.canvas.sel)
        self.shape_list.blockSignals(False)

    def _status(self, text, error=False):
        self.save_state.setText(text)
        self.save_state.setStyleSheet(f"color: {theme.DANGER};" if error else "")

    def _pick_class(self, i):
        if self.model and i < len(self.model.classes):
            self.class_list.setCurrentRow(i)

    def _on_selection(self, i):
        self.shape_list.blockSignals(True)
        self.shape_list.setCurrentRow(i)
        self.shape_list.blockSignals(False)
        if i >= 0:
            self.class_list.blockSignals(True)
            self.class_list.setCurrentRow(self.canvas.items_[i].cls)
            self.canvas.cls = self.canvas.items_[i].cls
            self.class_list.blockSignals(False)

    def _on_shape_row(self, r):
        self.canvas.select_index(r)
        self.canvas.setFocus()

    def _on_tool(self, tool):
        self.tool_buttons[tool].setChecked(True)
        self.hint.setText(TOOLS[tool])

    def _on_cursor(self, x, y):
        inside = 0 <= x < self.canvas.img_w and 0 <= y < self.canvas.img_h
        self.cursor_label.setText(f"x {x:5.0f}  y {y:5.0f}" if inside else "")

    def show_shortcuts(self):
        ShortcutSheet(self).exec()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.sweep.isVisible():
            self.sweep.setGeometry(self.canvas.viewport().rect())


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    theme.load_fonts()
    app.setFont(theme.ui_font())
    app.setStyleSheet(theme.STYLESHEET)
    win = MainWindow()
    win.show()
    win.canvas.fit()
    sys.exit(app.exec())
