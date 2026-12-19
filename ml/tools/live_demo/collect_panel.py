"""Layout of the Collect page (Ash photos, Chessboard, ArUco) in the side panel. No behaviour here.

collector.py connects these widgets to the settle detector and the photo writer; panels.py puts this page in
the side panel's stack, under the shared Camera section. Flow and layout: DESIGN.md.
"""
from types import SimpleNamespace

from PySide6.QtWidgets import (QButtonGroup, QDoubleSpinBox, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QProgressBar, QPushButton, QVBoxLayout, QWidget)

from .widgets import padded, padded_widget, segment

SPLITS = (("train", "Training"), ("val", "Validation"), ("test", "Test"))
# settle knobs: (name, attribute, low, high, step, decimals, tooltip). Real light flickers and sensors add
# noise, so these stay adjustable on the desk.
KNOBS = (("still s", "still_s", 0.2, 10.0, 0.1, 1, "Seconds the picture must stay still before it saves"),
         ("motion", "motion", 0.0, 1.0, 0.002, 3, "Change between frames above this counts as moving (a hand)"),
         ("new from", "min_change", 0.0, 1.0, 0.0005, 4, "How different from the last photo a scene must be"))


def build_collect_page():
    """→ (widget, ui namespace): Session, Stillness, Saved."""
    page = QWidget()
    col = QVBoxLayout(page)
    col.setContentsMargins(0, 0, 0, 0)
    col.setSpacing(6)
    ui = SimpleNamespace(session=QLineEdit(), session_note=QLabel(objectName="body"),
                         sessions=QLabel(objectName="bodyMuted"), split_group=QButtonGroup(page), spot=QLineEdit(),
                         auto=segment("Auto save     A"), clean=segment("Clean desk     C"),
                         still=QProgressBar(objectName="still"), motion_now=QLabel("–", objectName="mono"),
                         change_now=QLabel("–", objectName="mono"), knobs={},
                         save=QPushButton("Save now     Space", objectName="primary"),
                         hint=QLabel(objectName="body"), saved_text=QLabel(objectName="body"),
                         open_button=QPushButton("Open folder"))
    for widget in (ui.session_note, ui.sessions, ui.hint, ui.saved_text):
        widget.setWordWrap(True)
    _session_rows(col, ui)
    _stillness_rows(col, ui)
    col.addWidget(QLabel("Saved", objectName="heading"))
    col.addWidget(ui.saved_text)
    col.addLayout(padded(ui.open_button))
    col.addStretch(1)
    return page, ui


def _session_rows(col, ui):
    """Name, its note, existing sessions, split (Ash), spot (ArUco), Auto save and Clean desk."""
    ui.session.setPlaceholderText("Session name, e.g. day-04")
    ui.session.setToolTip("Becomes the folder name: letters, digits, - and _")
    ui.spot.setPlaceholderText("Spot, e.g. x30-y20 (cm)")
    ui.spot.setToolTip("Where the marker lies: x30-y20 = 30 cm right, 20 cm forward of your zero mark")
    splits = QHBoxLayout()
    for split, text in SPLITS:   # val- and test- prefixes on the session name lock its split
        button = segment(text)
        button.setProperty("split", split)
        ui.split_group.addButton(button)
        splits.addWidget(button)
    ui.split_row, ui.spot_row = padded_widget(splits), padded_widget(ui.spot)
    ui.split_row.setToolTip("Validation and Test lock the whole session there, so the model never trains on it")
    toggles = QHBoxLayout()
    toggles.addWidget(ui.auto)
    toggles.addWidget(ui.clean)
    col.addWidget(QLabel("Session", objectName="heading"))
    col.addLayout(padded(ui.session))
    for widget in (ui.session_note, ui.sessions, ui.split_row, ui.spot_row):
        col.addWidget(widget)
    col.addLayout(padded(toggles))


def _stillness_rows(col, ui):
    """The stillness bar, the live readings over their knobs, Save now and the purpose's hint."""
    ui.still.setRange(0, 100)
    ui.still.setTextVisible(False)
    ui.still.setFixedHeight(6)
    col.addWidget(QLabel("Stillness", objectName="heading"))
    col.addLayout(padded(ui.still))
    col.addLayout(padded(_readings_grid(ui)))
    col.addSpacing(6)
    col.addLayout(padded(ui.save))
    col.addWidget(ui.hint)


def _readings_grid(ui):
    """Live numbers (motion, new vs last) over their knobs, so each reading sits above its threshold."""
    grid = QGridLayout()
    grid.setHorizontalSpacing(8)
    grid.addWidget(ui.motion_now, 0, 1)
    grid.addWidget(ui.change_now, 0, 2)
    for column, (name, attr, low, high, step, decimals, tip) in enumerate(KNOBS):
        knob = QDoubleSpinBox(decimals=decimals, minimum=low, maximum=high, singleStep=step, toolTip=tip)
        knob.setKeyboardTracking(False)
        ui.knobs[attr] = knob
        grid.addWidget(knob, 1, column)
        grid.addWidget(QLabel(name, objectName="statName"), 2, column)
        grid.setColumnStretch(column, 1)
    return grid
