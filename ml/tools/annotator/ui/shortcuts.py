"""Keyboard shortcuts: one table that drives both the key bindings and the help sheet (?),
so the sheet can never drift out of date with what the keys actually do.

Keys that only matter on the canvas (Enter, which closes a shape or marks the photo reviewed, Esc, Backspace, Delete, Space, Ctrl, Alt) are handled in
canvas/view.py, because they depend on canvas state; they are listed here for the help sheet only.
"""
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QDialog, QGridLayout, QLabel

HELP_ROWS = [
    ("Click", "Add a sharp point"),
    ("Click + drag", "Add a smooth point (pulls out curve handles)"),
    ("Click first point", "Close the shape  (or Enter, or double-click)"),
    ("Right-click / Backspace", "Remove the last point while drawing (Backspace: else delete shape)"),
    ("Esc", "Cancel the shape being drawn, or deselect"),
    ("Click outline / point", "On the selected shape: add a point / remove that point"),
    ("Ctrl + click / drag", "Select a shape; drag points, handles or the whole shape"),
    ("Alt + click point", "Sharp ↔ smooth  (Alt + drag a handle moves it alone)"),
    ("Delete", "Delete the selected shape"),
    ("1 - 9", "Pick class (re-labels the selected shape too)"),
    ("Wheel", "Zoom at the pointer"),
    ("Space + drag", "Pan  (right or middle drag too, when not drawing)"),
    ("F", "Fit photo to window"),
    ("Ctrl+Z  /  Ctrl+Shift+Z", "Undo  /  redo"),
    ("Enter  /  Ctrl + Enter", "Mark reviewed, next photo  (Enter first closes an open shape)"),
    ("←  →", "Browse photos without marking them"),
    ("Ctrl + ←  →", "Jump to the previous / next photo that is not reviewed"),
    ("?", "This sheet"),
]


def bind(window):
    """Window-level shortcuts. `window` must provide the slots used below (see main_window.py)."""
    table = {
        "F": window.canvas.fit,
        "Right": lambda: window.open_photo(window.index + 1),
        "Left": lambda: window.open_photo(window.index - 1),
        "Ctrl+Right": lambda: window.jump_to_todo(1),
        "Ctrl+Left": lambda: window.jump_to_todo(-1),
        "Ctrl+Z": window.undo.undo,
        "Ctrl+Shift+Z": window.undo.redo,
        "Ctrl+Y": window.undo.redo,
        "?": window.show_shortcuts,
        "Shift+/": window.show_shortcuts,   # "?" on keyboards where Qt reports it as Shift+/
    }
    for i in range(9):
        table[str(i + 1)] = lambda i=i: window.pick_class(i)
    for keys, slot in table.items():
        QShortcut(QKeySequence(keys), window, slot)


class ShortcutSheet(QDialog):
    """Modal list of every shortcut (Nielsen heuristic 10: help is one key away)."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Shortcuts")
        grid = QGridLayout(self)
        grid.setContentsMargins(24, 20, 24, 20)
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(8)
        for row, (keys, what) in enumerate(HELP_ROWS):
            key_label = QLabel(keys, objectName="mono")
            grid.addWidget(key_label, row, 0)
            grid.addWidget(QLabel(what), row, 1)
