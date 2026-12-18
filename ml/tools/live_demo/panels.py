"""Layout builders for the live demo window: top bar, picture stage, side panel. No behaviour here.

window.py connects these widgets to the camera, the model and the report. Same split as the annotator's
ui/panels.py: restyle here without touching the flow. Layout drawn in DESIGN.md.
"""
from pathlib import Path
from types import SimpleNamespace

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QGridLayout, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QSlider,
                               QVBoxLayout, QWidget)

from annotator import theme

SIDE_W = 300
TOP_H = 52
IMGSZ_CHOICES = (640, 960, 1280)   # 1280 = trained size; 640 is ~4x faster on a CPU but can miss specks
ARROW = (Path(__file__).parent / "arrow.svg").as_posix()   # Qt stylesheets want forward slashes

EXTRA_STYLE = f"""
QComboBox::down-arrow {{ image: url("{ARROW}"); width: 10px; height: 6px; }}
QComboBox:disabled {{ color: {theme.MUTED}; }}
QPushButton#primary:disabled {{ background: {theme.RAISED}; color: {theme.MUTED}; border-color: {theme.LINE_SOLID}; }}
QLabel#dot {{ background: {theme.DANGER}; border-radius: 4px; }}
QLabel#stage {{ background: {theme.GROUND}; color: {theme.MUTED}; font-size: 15px; border: 3px solid transparent; }}
QLabel#stage[flash="true"] {{ border-color: {theme.ACCENT}; }}
QLabel#note {{ background: rgba(239,106,76,0.12); color: {theme.INK}; padding: 8px 16px;
               border-top: 1px solid {theme.DANGER}; }}
QLabel#stat {{ font-family: "{theme.MONO_FAMILY}", Consolas; font-size: 24px; color: {theme.INK}; }}
QLabel#statAccent {{ font-family: "{theme.MONO_FAMILY}", Consolas; font-size: 24px; color: {theme.ACCENT}; }}
QLabel#statName {{ color: {theme.MUTED}; font-size: 11px; }}
QLabel#body {{ color: {theme.INK}; padding: 0 14px; }}
QLabel#recording {{ color: {theme.DANGER}; }}
QComboBox {{ min-width: 0; }}
QStatusBar {{ background: {theme.PANEL}; color: {theme.MUTED}; border-top: 1px solid {theme.LINE_SOLID};
              font-family: "{theme.MONO_FAMILY}", Consolas; font-size: 11px; }}
QSlider::groove:horizontal {{ height: 4px; background: {theme.LINE_SOLID}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {theme.ACCENT}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {theme.INK}; width: 14px; height: 14px; margin: -5px 0; border-radius: 7px; }}
QSlider::handle:horizontal:hover {{ background: {theme.ACCENT}; }}
QSlider:focus {{ outline: none; }}
"""


def build_top_bar(weights_name, device):
    """Wordmark, what is running (weights, device), and the recording clock on the right."""
    bar = QWidget(objectName="topbar")
    bar.setFixedHeight(TOP_H)
    row = QHBoxLayout(bar)
    row.setContentsMargins(16, 0, 16, 0)
    row.setSpacing(12)
    ui = SimpleNamespace(recording=QLabel(objectName="recording"))
    row.addWidget(QLabel("Ash Sweeper", objectName="wordmark"))
    row.addWidget(QLabel("live demo", objectName="monoMuted"))
    row.addSpacing(16)
    row.addWidget(QLabel(f"{weights_name}  ·  {device}", objectName="muted"))
    row.addStretch(1)
    dot = QLabel(objectName="dot")   # a drawn dot: the UI fonts have no ● glyph
    dot.setFixedSize(8, 8)
    row.addWidget(dot)
    row.addWidget(ui.recording)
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
    """Camera, Detection, Live numbers, Save, Report. → (widget, ui namespace)."""
    side = QWidget(objectName="side")
    side.setFixedWidth(SIDE_W)
    col = QVBoxLayout(side)
    col.setContentsMargins(0, 0, 0, 14)
    col.setSpacing(6)
    ui = SimpleNamespace(camera_box=QComboBox(), mode_box=QComboBox(), conf=QSlider(Qt.Orientation.Horizontal),
                         conf_value=QLabel(objectName="mono"), imgsz_box=QComboBox(),
                         patches=QLabel("0", objectName="statAccent"), model_fps=QLabel("0.0", objectName="stat"),
                         video_fps=QLabel("0.0", objectName="stat"),
                         save_button=QPushButton("Save frame     S", objectName="primary"),
                         report_text=QLabel(objectName="body"), export_button=QPushButton("Export report"),
                         open_button=QPushButton("Open folder"))
    ui.camera_box.setToolTip("Camera, by the name Windows gives it")
    ui.mode_box.setToolTip("Size, frames per second and format. MJPEG modes stay fast at full size")
    ui.conf.setRange(5, 90)   # 0.05 .. 0.90 in steps of 0.01
    ui.conf.setToolTip("Lower finds more but adds false alarms (tune_conf.py: 0.25 is the sweet spot)")
    ui.imgsz_box.addItems([str(size) for size in IMGSZ_CHOICES])
    ui.imgsz_box.setToolTip("1280 = the size the model learned at. 640 is ~4x faster but can miss small specks")
    ui.report_text.setWordWrap(True)
    ui.save_button.setToolTip("Save this frame to label later (misses-<date> folder) and snapshot it in the report")
    ui.export_button.setToolTip("Zip the report now; it keeps recording")
    col.addWidget(QLabel("Camera", objectName="heading"))
    col.addLayout(padded(ui.camera_box))
    col.addLayout(padded(ui.mode_box))
    col.addWidget(QLabel("Detection", objectName="heading"))
    col.addLayout(padded(labeled("Confidence", ui.conf, ui.conf_value)))
    col.addLayout(padded(labeled("Model size", ui.imgsz_box)))
    col.addWidget(QLabel("Live", objectName="heading"))
    col.addLayout(padded(stats_grid(ui)))
    col.addSpacing(8)
    col.addLayout(padded(ui.save_button))
    col.addWidget(QLabel("Report", objectName="heading"))
    col.addWidget(ui.report_text)
    buttons = QHBoxLayout()
    buttons.addWidget(ui.export_button)
    buttons.addWidget(ui.open_button)
    col.addLayout(padded(buttons))
    col.addStretch(1)
    col.addWidget(QLabel("S save frame  ·  Q quit", objectName="monoMuted"), 0, Qt.AlignmentFlag.AlignHCenter)
    return side, ui


def stats_grid(ui):
    """Three big numbers with small names under them: patches, model fps, video fps."""
    grid = QGridLayout()
    grid.setHorizontalSpacing(12)
    for column, (value, name) in enumerate(((ui.patches, "ash patches"), (ui.model_fps, "model fps"),
                                            (ui.video_fps, "video fps"))):
        grid.addWidget(value, 0, column)
        grid.addWidget(QLabel(name, objectName="statName"), 1, column)
    return grid


def labeled(name, *widgets):
    """A row: muted name on the left, then the widgets."""
    row = QHBoxLayout()
    label = QLabel(name, objectName="muted")
    label.setFixedWidth(84)
    row.addWidget(label)
    for widget in widgets:
        row.addWidget(widget, 1 if isinstance(widget, (QSlider, QComboBox)) else 0)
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
