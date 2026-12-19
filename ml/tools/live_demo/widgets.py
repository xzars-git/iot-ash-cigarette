"""Small layout helpers shared by both side-panel pages (panels.py: Test, collect_panel.py: Collect).

They live here, not in either page, so the two pages import one common module instead of each other.
"""
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSizePolicy, QToolButton, QWidget

SIDE_MARGIN = 14   # the panel's text inset; every row lines up on it


def padded(item):
    """Wrap a widget or layout with the panel's side margins. → layout."""
    row = QHBoxLayout()
    row.setContentsMargins(SIDE_MARGIN, 0, SIDE_MARGIN, 0)
    if isinstance(item, QWidget):
        row.addWidget(item)
    else:
        row.addLayout(item)
    return row


def padded_widget(item):
    """Like padded(), but as a widget, so the whole row can be hidden with setVisible."""
    box = QWidget()
    row = padded(item)
    box.setLayout(row)
    return box


def labeled(name, widget):
    """A row: muted name on the left, then the widget filling the rest."""
    row = QHBoxLayout()
    label = QLabel(name, objectName="muted")
    label.setFixedWidth(84)
    row.addWidget(label)
    row.addWidget(widget, 1)
    return row


def segment(text):
    """A checkable button in the annotator's segment style (accent outline when on), equal width in its row."""
    button = QToolButton(objectName="segment", text=text, checkable=True)
    button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
    return button


def set_state(widget, name, value):
    """Set a stylesheet property (like recording="true") and re-apply the style, so the look follows the state."""
    widget.setProperty(name, value)
    widget.style().unpolish(widget)
    widget.style().polish(widget)
