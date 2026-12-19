"""Layout of the Collect page (Ash photos, Chessboard, ArUco) in the side panel. No behaviour here.

collector.py connects these widgets to the settle detector and the photo writer; panels.py puts this page in
the side panel's stack, under the shared Camera section. Flow and layout: DESIGN.md.
"""
from types import SimpleNamespace

from PySide6.QtWidgets import (QButtonGroup, QDoubleSpinBox, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QProgressBar, QPushButton, QSizePolicy, QToolButton, QVBoxLayout, QWidget)

SPLITS = (("train", "Training"), ("val", "Validation"), ("test", "Test"))
# settle knobs: (name, attribute, low, high, step, decimals, tooltip). Real light flickers and sensors add
# noise, so these stay adjustable on the desk.
KNOBS = (("still s", "still_s", 0.2, 10.0, 0.1, 1, "Seconds the picture must stay still before it saves"),
         ("motion", "motion", 0.0, 1.0, 0.002, 3, "Change between frames above this counts as moving (a hand)"),
         ("new from", "min_change", 0.0, 1.0, 0.0005, 4, "How different from the last photo a scene must be"))


def segment(text, checkable=True):
    """A toggle button in the annotator's segment style (accent outline when on)."""
    button = QToolButton(objectName="segment", text=text, checkable=checkable)
    button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)   # equal widths in a row
    return button


def build_collect_page(padded):
    """→ (widget, ui namespace). `padded` is panels.padded (passed in to avoid a circular import)."""
    page = QWidget()
    col = QVBoxLayout(page)
    col.setContentsMargins(0, 0, 0, 0)
    col.setSpacing(6)
    ui = SimpleNamespace(session=QLineEdit(), session_note=QLabel(objectName="body"), sessions=QLabel(objectName="bodyMuted"),
                         split_group=QButtonGroup(page), split_row=QWidget(), spot=QLineEdit(), spot_row=QWidget(),
                         auto=segment("Auto save     A"), clean=segment("Clean desk     C"),
                         still=QProgressBar(objectName="still"), motion_now=QLabel("–", objectName="mono"),
                         change_now=QLabel("–", objectName="mono"), knobs={},
                         save=QPushButton("Save now     Space", objectName="primary"),
                         hint=QLabel(objectName="body"), saved_text=QLabel(objectName="body"),
                         open_button=QPushButton("Open folder"))
    ui.session.setPlaceholderText("Session name, e.g. day-04")
    ui.session.setToolTip("Becomes the folder name: letters, digits, - and _")
    for widget in (ui.session_note, ui.sessions, ui.hint, ui.saved_text):
        widget.setWordWrap(True)
    col.addWidget(QLabel("Session", objectName="heading"))
    col.addLayout(padded(ui.session))
    col.addWidget(ui.session_note)
    col.addWidget(ui.sessions)
    col.addWidget(_split_row(ui, padded))
    col.addWidget(_spot_row(ui, padded))
    toggles = QHBoxLayout()
    toggles.addWidget(ui.auto)
    toggles.addWidget(ui.clean)
    col.addLayout(padded(toggles))
    col.addWidget(QLabel("Stillness", objectName="heading"))
    ui.still.setRange(0, 100)
    ui.still.setTextVisible(False)
    ui.still.setFixedHeight(6)
    col.addLayout(padded(ui.still))
    col.addLayout(padded(_readings_grid(ui)))
    col.addSpacing(6)
    col.addLayout(padded(ui.save))
    col.addWidget(ui.hint)
    col.addWidget(QLabel("Saved", objectName="heading"))
    col.addWidget(ui.saved_text)
    col.addLayout(padded(ui.open_button))
    col.addStretch(1)
    return page, ui


def _split_row(ui, padded):
    """Training / Validation / Test: the val- and test- prefixes on the session name lock its split."""
    row = QHBoxLayout()
    for split, text in SPLITS:
        button = segment(text)
        button.setProperty("split", split)
        ui.split_group.addButton(button)
        row.addWidget(button)
    ui.split_group.buttons()[0].setChecked(True)
    ui.split_row.setToolTip("Validation and Test lock the whole session there, so the model never trains on it")
    box = QVBoxLayout(ui.split_row)
    box.setContentsMargins(0, 0, 0, 0)
    box.addLayout(padded(row))
    return ui.split_row


def _spot_row(ui, padded):
    """ArUco only: where the marker lies, in cm from the zero mark on the desk; it goes into the file name."""
    ui.spot.setPlaceholderText("Spot, e.g. x30-y20 (cm)")
    ui.spot.setToolTip("x30-y20 = 30 cm right, 20 cm forward of your zero mark. Letters, digits, - and _")
    box = QVBoxLayout(ui.spot_row)
    box.setContentsMargins(0, 0, 0, 0)
    box.addLayout(padded(ui.spot))
    return ui.spot_row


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

