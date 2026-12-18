"""Layout builders for the live demo window: top bar, picture stage, side panel. No behaviour here.

window.py connects these widgets to the camera, the model and the report. Same split as the annotator's
ui/panels.py: restyle here without touching the flow. Layout and the three-step flow: DESIGN.md.
"""
from pathlib import Path
from types import SimpleNamespace

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QDoubleSpinBox, QGridLayout, QHBoxLayout, QLabel, QPushButton,
                               QSizePolicy, QVBoxLayout, QWidget)

from annotator import theme

SIDE_W = 300
TOP_H = 52
IMGSZ_CHOICES = (640, 960, 1280)   # 1280 = trained size; 640 is ~4x faster on a CPU but can miss specks
CONF_RANGE = (0.05, 0.90)          # below 0.05 is noise; above 0.90 hides almost every real patch
ARROW = (Path(__file__).parent / "arrow.svg").as_posix()   # Qt stylesheets want forward slashes

EXTRA_STYLE = f"""
QComboBox {{ min-width: 0; }}
QComboBox::down-arrow {{ image: url("{ARROW}"); width: 10px; height: 6px; }}
QComboBox:disabled, QDoubleSpinBox:disabled {{ color: {theme.MUTED}; }}
QDoubleSpinBox {{ background: {theme.RAISED}; border: 1px solid {theme.LINE_SOLID}; border-radius: 6px;
                  padding: 5px 10px; font-family: "{theme.MONO_FAMILY}", Consolas; font-size: 12px; }}
QDoubleSpinBox:hover {{ border-color: {theme.MUTED}; }}
QDoubleSpinBox:focus {{ border-color: {theme.ACCENT}; }}
QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{ width: 0; border: none; }}
QPushButton#primary:disabled, QPushButton:disabled {{ background: {theme.RAISED}; color: {theme.MUTED};
                                                      border-color: {theme.LINE_SOLID}; }}
QPushButton#primary[recording="true"] {{ background: {theme.DANGER}; border-color: {theme.DANGER}; color: {theme.GROUND}; }}
QPushButton#primary[recording="true"]:hover {{ background: #f2856b; }}
QLabel#dot {{ background: {theme.DANGER}; border-radius: 4px; }}
QLabel#status {{ color: {theme.MUTED}; }}
QLabel#status[recording="true"] {{ color: {theme.DANGER}; }}
QLabel#stage {{ background: {theme.GROUND}; color: {theme.MUTED}; font-size: 15px; border: 3px solid transparent; }}
QLabel#stage[flash="true"] {{ border-color: {theme.ACCENT}; }}
QLabel#note {{ background: rgba(239,106,76,0.12); color: {theme.INK}; padding: 8px 16px;
               border-top: 1px solid {theme.DANGER}; }}
QLabel#stat {{ font-family: "{theme.MONO_FAMILY}", Consolas; font-size: 20px; color: {theme.INK}; }}
QLabel#statAccent {{ font-family: "{theme.MONO_FAMILY}", Consolas; font-size: 20px; color: {theme.ACCENT}; }}
QLabel#statName {{ color: {theme.MUTED}; font-size: 11px; }}
QLabel#body {{ color: {theme.INK}; padding: 0 14px; }}
QStatusBar {{ background: {theme.PANEL}; color: {theme.MUTED}; border-top: 1px solid {theme.LINE_SOLID};
              font-family: "{theme.MONO_FAMILY}", Consolas; font-size: 11px; }}
"""


def build_top_bar(weights_name, device):
    """Wordmark, what is loaded (weights, device), and the status on the right (Ready / recording mm:ss)."""
    bar = QWidget(objectName="topbar")
    bar.setFixedHeight(TOP_H)
    row = QHBoxLayout(bar)
    row.setContentsMargins(16, 0, 16, 0)
    row.setSpacing(12)
    ui = SimpleNamespace(dot=QLabel(objectName="dot"), status=QLabel(objectName="status"))
    row.addWidget(QLabel("Ash Sweeper", objectName="wordmark"))
    row.addWidget(QLabel("live demo", objectName="monoMuted"))
    row.addSpacing(16)
    row.addWidget(QLabel(f"{weights_name}  ·  {device}", objectName="muted"))
    row.addStretch(1)
    ui.dot.setFixedSize(8, 8)   # a drawn dot: the UI fonts have no ● glyph
    row.addWidget(ui.dot)
    row.addWidget(ui.status)
    return bar, ui


def build_stage():
    """The picture (gets all spare space) and the note bar under it, hidden until the picture looks wrong."""
    box = QWidget()
    col = QVBoxLayout(box)
    col.setContentsMargins(0, 0, 0, 0)
    col.setSpacing(0)
    ui = SimpleNamespace(stage=QLabel(objectName="stage"), note=QLabel(objectName="note"))
    ui.stage.setAlignment(Qt.AlignmentFlag.AlignCenter)
    ui.stage.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)   # the pixmap never pushes the panel
    ui.stage.setWordWrap(True)
    ui.note.setWordWrap(True)
    ui.note.hide()
    col.addWidget(ui.stage, 1)
    col.addWidget(ui.note)
    return box, ui


def build_side_panel():
    """Camera, Detection, Live numbers, Start/Stop and Save, Report. → (widget, ui namespace)."""
    side = QWidget(objectName="side")
    side.setFixedWidth(SIDE_W)
    col = QVBoxLayout(side)
    col.setContentsMargins(0, 0, 0, 14)
    col.setSpacing(6)
    ui = SimpleNamespace(camera_box=QComboBox(), mode_box=QComboBox(), conf=QDoubleSpinBox(), imgsz_box=QComboBox(),
                         patches=QLabel(objectName="statAccent"), model_fps=QLabel(objectName="stat"),
                         video_fps=QLabel(objectName="stat"),
                         record_button=QPushButton(objectName="primary"), save_button=QPushButton("Save frame     S"),
                         report_text=QLabel(objectName="body"), open_button=QPushButton("Open folder"))
    ui.camera_box.setPlaceholderText("Choose a camera")
    ui.camera_box.setToolTip("Camera, by the name Windows gives it")
    ui.mode_box.setPlaceholderText("Mode")
    ui.mode_box.setToolTip("Size, frames per second and format. MJPEG modes stay fast at full size")
    ui.conf.setRange(*CONF_RANGE)
    ui.conf.setSingleStep(0.05)   # arrow keys and the wheel step by 0.05; typing takes any 2-decimal value
    ui.conf.setDecimals(2)
    ui.conf.setKeyboardTracking(False)   # apply on Enter or leaving the box, not on every typed digit
    ui.conf.setToolTip("Type a value from 0.05 to 0.90. Lower finds more but adds false alarms; "
                       "0.25 was the best on val (tune_conf.py)")
    ui.imgsz_box.addItems([str(size) for size in IMGSZ_CHOICES])
    ui.imgsz_box.setToolTip("1280 = the size the model learned at. 640 is ~4x faster but can miss small specks")
    ui.report_text.setWordWrap(True)
    ui.save_button.setToolTip("Save this frame to label later (misses-<date> folder) and snapshot it in the report")
    col.addWidget(QLabel("Camera", objectName="heading"))
    col.addLayout(padded(ui.camera_box))
    col.addLayout(padded(ui.mode_box))
    col.addWidget(QLabel("Detection", objectName="heading"))
    col.addLayout(padded(labeled("Confidence", ui.conf)))
    col.addLayout(padded(labeled("Model size", ui.imgsz_box)))
    col.addWidget(QLabel("Live", objectName="heading"))
    col.addLayout(padded(stats_grid(ui)))
    col.addSpacing(8)
    col.addLayout(padded(ui.record_button))
    col.addLayout(padded(ui.save_button))
    col.addWidget(QLabel("Report", objectName="heading"))
    col.addWidget(ui.report_text)
    col.addLayout(padded(ui.open_button))
    col.addStretch(1)
    col.addWidget(QLabel("R record · S save · Q quit", objectName="monoMuted"), 0, Qt.AlignmentFlag.AlignHCenter)
    return side, ui


def stats_grid(ui):
    """Three big numbers with small names under them: patches, model fps, video fps."""
    grid = QGridLayout()
    grid.setHorizontalSpacing(12)
    for column, (value, name) in enumerate(((ui.patches, "ash patches"), (ui.model_fps, "model fps"),
                                            (ui.video_fps, "video fps"))):
        grid.addWidget(value, 0, column)
        grid.addWidget(QLabel(name, objectName="statName"), 1, column)
        grid.setColumnStretch(column, 1)   # equal columns: a 3-digit fps cannot run into its neighbour
    return grid


def labeled(name, widget):
    """A row: muted name on the left, then the widget filling the rest."""
    row = QHBoxLayout()
    label = QLabel(name, objectName="muted")
    label.setFixedWidth(84)
    row.addWidget(label)
    row.addWidget(widget, 1)
    return row


def padded(item):
    """Wrap a widget or layout with the panel's 14 px side margins."""
    row = QHBoxLayout()
    row.setContentsMargins(14, 0, 14, 0)
    if isinstance(item, QWidget):
        row.addWidget(item)
    else:
        row.addLayout(item)
    return row


def set_state(widget, name, value):
    """Set a stylesheet property (like recording="true") and re-apply the style, so the look follows the state."""
    widget.setProperty(name, value)
    widget.style().unpolish(widget)
    widget.style().polish(widget)
