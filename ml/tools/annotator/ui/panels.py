"""Layout builders for the static parts of the window: top bar, side panel, footer.

These functions only create and arrange widgets and return them; they hold no behaviour.
main_window.py connects them to logic. Keeping layout apart from behaviour keeps both files short
and lets you restyle the window without touching the labeling flow.

    ┌ top bar: wordmark · model picker · set picker · purpose ·· progress · save status · ? ┐
    │                                              │ side: classes · shapes · hint · Enter btn│
    │                 canvas                       │                                          │
    ├ footer: film strip ─────────────────────────────────────────────────────────────────────┤
    └ footer: index · file · size ······················· legend · cursor xy · zoom ─────────┘
"""
from types import SimpleNamespace

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (QButtonGroup, QComboBox, QHBoxLayout, QLabel, QListWidget, QPushButton, QSizePolicy,
                               QToolButton, QVBoxLayout, QWidget)

from .. import theme
from ..sets import SETS, TITLES
from .film_strip import FilmStrip

SIDE_W = 280
TOP_H = 52
PEN_HINT = ("Click to add sharp points, click and drag for curves. Click the first point to close. "
            "Right-click undoes the last point.\n"
            "Ctrl: select and move points or handles.  Alt: sharp ↔ smooth.  Space: pan.  ? for all keys.")


def class_swatch(cls):
    """Small rounded square in the class colour, used as the icon in the class and shape lists."""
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


def build_set_picker():
    """Toggle buttons All · Training · Validation · Test (one checked at a time).
    → (widget, {set name: button}). MainWindow writes the reviewed/total counts into the labels."""
    box = QWidget()
    row = QHBoxLayout(box)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(4)
    group = QButtonGroup(box)   # parented to box, so it lives as long as the buttons
    buttons = {}
    for name in SETS:
        button = QToolButton(objectName="segment", text=TITLES[name], checkable=True)
        # never narrower than its text: the long purpose label next to it gets clipped instead
        button.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        button.setToolTip(f"Show only {TITLES[name].lower()} photos" if name != "all" else "Show every photo")
        group.addButton(button)
        row.addWidget(button)
        buttons[name] = button
    buttons["all"].setChecked(True)
    return box, buttons


def build_top_bar(model_names):
    bar = QWidget(objectName="topbar")
    bar.setFixedHeight(TOP_H)
    row = QHBoxLayout(bar)
    row.setContentsMargins(16, 0, 16, 0)
    row.setSpacing(12)
    picker, set_buttons = build_set_picker()
    ui = SimpleNamespace(model_box=QComboBox(), purpose=QLabel(objectName="muted"), set_buttons=set_buttons,
                         progress=QLabel(objectName="mono"), save_state=QLabel(objectName="monoMuted"),
                         help_button=QToolButton(objectName="tool", text="?"))
    ui.model_box.addItems(model_names)
    ui.model_box.setToolTip("Model to label")
    ui.help_button.setFixedSize(32, 32)
    ui.help_button.setToolTip("All shortcuts  (?)")
    row.addWidget(QLabel("Ash Sweeper", objectName="wordmark"))
    row.addWidget(QLabel("annotator", objectName="monoMuted"))
    row.addSpacing(16)
    row.addWidget(ui.model_box)
    row.addWidget(picker)
    ui.purpose.setMinimumWidth(0)
    ui.purpose.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)   # shrinks first
    row.addWidget(ui.purpose, 1)
    for widget in (ui.progress, ui.save_state, ui.help_button):
        row.addSpacing(12)
        row.addWidget(widget)
    return bar, ui


def build_side_panel():
    side = QWidget(objectName="side")
    side.setFixedWidth(SIDE_W)
    col = QVBoxLayout(side)
    col.setContentsMargins(0, 0, 0, 0)
    col.setSpacing(0)
    ui = SimpleNamespace(class_list=QListWidget(), shapes_heading=QLabel("Shapes", objectName="heading"),
                         shape_list=QListWidget(), hint=QLabel(PEN_HINT, objectName="hint"),
                         done_button=QPushButton("Mark reviewed, next photo   Enter", objectName="primary"))
    ui.hint.setWordWrap(True)
    col.addWidget(QLabel("Classes", objectName="heading"))
    col.addWidget(ui.class_list)
    col.addWidget(ui.shapes_heading)
    col.addWidget(ui.shape_list, 1)
    col.addWidget(ui.hint)
    wrap = QWidget()
    wrap_layout = QVBoxLayout(wrap)
    wrap_layout.setContentsMargins(14, 4, 14, 14)
    wrap_layout.addWidget(ui.done_button)
    col.addWidget(wrap)
    return side, ui


def build_footer():
    footer = QWidget(objectName="footer")
    col = QVBoxLayout(footer)
    col.setContentsMargins(16, 6, 16, 8)
    col.setSpacing(4)
    ui = SimpleNamespace(strip=FilmStrip(), position=QLabel(objectName="mono"),
                         file=QLabel(objectName="monoMuted"), size=QLabel(objectName="monoMuted"),
                         cursor=QLabel(objectName="monoMuted"), zoom=QLabel(objectName="mono"))
    legend = QLabel("<span style='color:%s'>■</span> labeled &nbsp; <span style='color:%s'>■</span> clean &nbsp; "
                    "<span style='color:%s'>■</span> to do" % (theme.ACCENT, theme.MUTED, theme.LINE_SOLID),
                    objectName="monoMuted")
    col.addWidget(ui.strip)
    info = QHBoxLayout()
    for widget in (ui.position, ui.file, ui.size):
        info.addWidget(widget)
        info.addSpacing(14)
    info.addStretch(1)
    for widget in (legend, ui.cursor, ui.zoom):
        info.addSpacing(14)
        info.addWidget(widget)
    col.addLayout(info)
    return footer, ui
