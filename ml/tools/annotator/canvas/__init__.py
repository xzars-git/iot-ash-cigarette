"""Canvas package: the drawing surface.

    view.py       Canvas (QGraphicsView): photo, shape list, zoom/pan, routes input to the pen
    pen_tool.py   PenTool: Adobe-style pen state machine (draw, add/remove points, Ctrl/Alt edits)
    path_item.py  PathItem: paints one shape with its anchors, handles and number tag
    cursors.py    pointer cursors that show what the next click will do
"""
from .view import Canvas

__all__ = ["Canvas"]
