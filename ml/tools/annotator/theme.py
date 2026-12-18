"""Design tokens from DESIGN.md, the Qt stylesheet, and font loading."""
from pathlib import Path

from PySide6.QtGui import QColor, QFont, QFontDatabase

GROUND = "#121211"   # ashtray
PANEL = "#1b1b19"    # soot
RAISED = "#242422"
INK = "#eceae4"      # rolling paper
MUTED = "#8f8c85"    # ash (AA on ground and panel)
LINE = "rgba(236,234,228,0.12)"
LINE_SOLID = "#2e2e2b"
ACCENT = "#e9a23b"   # filter tip
DANGER = "#ef6a4c"

# Class colors: filter tip first, then hues that stay readable on grey ash and brown wood.
CLASS_COLORS = ["#e9a23b", "#5ec8e5", "#e5679a", "#8fd16a", "#b18cf0",
                "#f0e15a", "#f07f4f", "#62e0b5", "#d9d9d9"]

UI_FAMILY = "Host Grotesk"
MONO_FAMILY = "Martian Mono"
FONT_DIR = Path(__file__).parent / "fonts"


def class_color(i, alpha=255):
    c = QColor(CLASS_COLORS[i % len(CLASS_COLORS)])
    c.setAlpha(alpha)
    return c


def load_fonts():
    """Register bundled OFL fonts; fall back to system fonts if a file is missing."""
    for f in ("HostGrotesk.ttf", "MartianMono.ttf"):
        if (FONT_DIR / f).exists():
            QFontDatabase.addApplicationFont(str(FONT_DIR / f))


def ui_font(px=13, weight=QFont.Weight.Normal):
    f = QFont(UI_FAMILY)
    f.setPixelSize(px)
    f.setWeight(weight)
    return f


def mono_font(px=11):
    f = QFont(MONO_FAMILY)
    f.setPixelSize(px)
    f.setStyleHint(QFont.StyleHint.Monospace)
    return f


STYLESHEET = f"""
* {{ font-family: "{UI_FAMILY}", "Segoe UI"; font-size: 13px; color: {INK}; }}
QMainWindow, QWidget#root {{ background: {GROUND}; }}
QWidget#topbar, QWidget#rail, QWidget#side, QWidget#footer {{ background: {PANEL}; }}
QWidget#topbar {{ border-bottom: 1px solid {LINE_SOLID}; }}
QWidget#rail {{ border-right: 1px solid {LINE_SOLID}; }}
QWidget#side {{ border-left: 1px solid {LINE_SOLID}; }}
QWidget#footer {{ border-top: 1px solid {LINE_SOLID}; }}

QLabel#muted {{ color: {MUTED}; }}
QLabel#mono, QLabel#monoMuted {{ font-family: "{MONO_FAMILY}", Consolas; font-size: 11px; }}
QLabel#monoMuted {{ color: {MUTED}; }}
QLabel#heading {{ color: {MUTED}; font-size: 12px; font-weight: 600; padding: 14px 14px 6px 14px; }}
QLabel#wordmark {{ font-weight: 600; font-size: 14px; }}
QLabel#hint {{ color: {MUTED}; font-size: 12px; padding: 12px 14px; border-top: 1px solid {LINE_SOLID}; }}

QComboBox {{ background: {RAISED}; border: 1px solid {LINE_SOLID}; border-radius: 6px; padding: 5px 10px; min-width: 150px; }}
QComboBox:hover {{ border-color: {MUTED}; }}
QComboBox:focus {{ border-color: {ACCENT}; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{ background: {RAISED}; border: 1px solid {LINE_SOLID}; selection-background-color: {ACCENT}; selection-color: {GROUND}; outline: 0; }}

QToolButton#tool {{ background: transparent; border: 1px solid transparent; border-radius: 6px; padding: 0; }}
QToolButton#tool:hover {{ background: {RAISED}; }}
QToolButton#tool:checked {{ background: rgba(233,162,59,0.14); border-color: {ACCENT}; }}
QToolButton#tool:focus {{ border-color: {ACCENT}; }}

QToolButton#segment {{ background: {RAISED}; border: 1px solid {LINE_SOLID}; border-radius: 6px; padding: 5px 10px; font-size: 12px; }}
QToolButton#segment:hover {{ border-color: {MUTED}; }}
QToolButton#segment:checked {{ background: rgba(233,162,59,0.14); color: {ACCENT}; border-color: {ACCENT}; }}
QToolButton#segment:focus {{ border-color: {ACCENT}; }}

QPushButton {{ background: {RAISED}; border: 1px solid {LINE_SOLID}; border-radius: 6px; padding: 6px 12px; }}
QPushButton:hover {{ border-color: {MUTED}; }}
QPushButton:pressed {{ background: {LINE_SOLID}; }}
QPushButton:focus {{ border-color: {ACCENT}; }}
QPushButton#primary {{ background: {ACCENT}; color: {GROUND}; border-color: {ACCENT}; font-weight: 600; }}
QPushButton#primary:hover {{ background: #f2b354; }}
QPushButton#primary:pressed {{ background: #d18f2c; }}

QListWidget {{ background: transparent; border: none; outline: 0; padding: 0 6px; }}
QListWidget::item {{ border-radius: 6px; padding: 6px 8px; margin: 1px 0; }}
QListWidget::item:hover {{ background: {RAISED}; }}
QListWidget::item:selected {{ background: rgba(233,162,59,0.14); color: {INK}; }}

QGraphicsView {{ background: {GROUND}; border: none; }}
QScrollBar:vertical, QScrollBar:horizontal {{ background: transparent; width: 8px; height: 8px; }}
QScrollBar::handle {{ background: {LINE_SOLID}; border-radius: 4px; min-height: 24px; min-width: 24px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QToolTip {{ background: {RAISED}; color: {INK}; border: 1px solid {LINE_SOLID}; padding: 4px 6px; }}
QDialog {{ background: {PANEL}; }}
"""
