"""Application entry point: create the Qt app, apply the theme, open the main window.

Run from ml/tools:  python -m annotator   (see ml/tools/README.md for setup)
"""
import sys

from PySide6.QtWidgets import QApplication

from . import theme
from .ui.main_window import MainWindow


def main():
    """Start Qt, load the theme and fonts, show MainWindow, run until the window closes."""
    app = QApplication(sys.argv)
    app.setStyle("Fusion")          # same look on every OS; our stylesheet builds on it
    theme.load_fonts()
    app.setFont(theme.ui_font())
    app.setStyleSheet(theme.STYLESHEET)
    window = MainWindow()
    window.show()
    window.canvas.fit()             # fit again now that the window has its real size
    sys.exit(app.exec())
