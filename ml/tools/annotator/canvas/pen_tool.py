"""PenTool: the only drawing tool, modelled on the Adobe Illustrator pen.

What the pointer does depends on the modifier held at the moment of the press:

    no modifier  PEN      click = sharp point, click-drag = smooth point (pulls out mirrored handles)
                          click the first point = close the shape; right-click = remove the last point
                          on the selected shape: click its outline = add a point, click a point = remove it
    Ctrl         DIRECT   drag a point, a handle, or the whole shape; click a shape to select it
    Alt          CONVERT  click a smooth point = make it sharp; drag a sharp point = pull out handles;
                          drag one handle = move it alone (breaks the mirror)

State flow
----------
    idle ──press──▶ drafting (self.draft is an open Path) ──close / Enter / double-click──▶ idle + new shape
      │                                                     └─Esc──▶ idle, draft dropped
      └─ Ctrl / Alt press on the selected shape ──▶ dragging (self.drag) ──release──▶ commit (undo step)

The tool never touches files or undo directly. It edits Path objects owned by the view, asks the view
to redraw them, and calls view.commit(before) once per finished gesture, so one drag = one undo step.
"""
from PySide6.QtCore import Qt

from ..geometry import Anchor, Path, anchor_at, handle_at, insert_anchor, segment_at

HIT_PX = 9            # how close (screen px) the pointer must be to grab a point, handle or outline
DRAG_START_PX = 3     # below this a press-release is a click, not a drag (absorbs hand jitter)
MIN_ANCHORS = 3       # a closed shape needs an area


class PenTool:
    """Turns mouse and key events on the Canvas into shape edits (pen, direct, convert modes)."""
    def __init__(self, view):
        self.view = view
        self.draft = None   # Path being drawn, or None
        self.drag = None    # dict describing the gesture in progress, or None

    # ---------- entry points called by the view ----------
    def press(self, pos, mods):
        """Route a left press by modifier. `pos` is (x, y) in image pixels."""
        if mods & Qt.KeyboardModifier.ControlModifier and not self.draft:
            self._press_direct(pos)
        elif mods & Qt.KeyboardModifier.AltModifier and not self.draft:
            self._press_convert(pos)
        else:
            self._press_pen(pos)

    def move(self, pos, mods):
        if self.drag:
            self._drag_to(pos, mods)
        elif self.draft:
            self.view.show_draft(self.draft, cursor=pos)
        self.view.set_cursor_kind(self.hover_kind(pos, mods))

    def release(self, pos):
        drag, self.drag = self.drag, None
        if drag is None:
            return
        if drag["kind"] == "close":
            self.finish()
        elif drag["kind"] != "new_point":
            self.view.commit(drag["before"])

    def finish(self):
        """Close the draft into a real shape (Enter, double-click, or clicking the first point)."""
        draft, self.draft = self.draft, None
        self.view.clear_draft()
        if draft and len(draft.anchors) >= MIN_ANCHORS:
            self.view.add_path(draft)

    def cancel(self):
        """Esc: drop the draft. Returns True if there was one, so Esc can fall through to deselect."""
        had = self.draft is not None
        self.draft, self.drag = None, None
        self.view.clear_draft()
        return had

    def resume(self, draft):
        """Continue an unfinished shape kept from an earlier visit to this photo."""
        self.draft, self.drag = draft, None
        self.view.show_draft(draft)

    def remove_last_point(self):
        """Backspace while drawing. Returns False when not drawing, so the view can delete the shape."""
        if not self.draft:
            return False
        self.draft.anchors.pop()
        if self.draft.anchors:
            self.view.show_draft(self.draft)
        else:
            self.cancel()
        return True

    # ---------- PEN ----------
    def _press_pen(self, pos):
        radius = self._radius()
        if self.draft:
            first = self.draft.anchors[0]
            if len(self.draft.anchors) >= 2 and anchor_at(Path(0, [first]), pos, radius) is not None:
                self.drag = {"kind": "close", "anchor": first, "start": pos}
                return
            self.draft.anchors.append(Anchor.corner(*pos))
            self.drag = {"kind": "new_point", "anchor": self.draft.anchors[-1], "start": pos}
            self.view.show_draft(self.draft, cursor=pos)
            return
        if self._edit_selected_outline(pos, radius):
            return
        self.draft = Path(self.view.cls, [Anchor.corner(*pos)])
        self.drag = {"kind": "new_point", "anchor": self.draft.anchors[0], "start": pos}
        self.view.show_draft(self.draft, cursor=pos)

    def _edit_selected_outline(self, pos, radius):
        """Adobe add/remove-point behaviour on the selected shape. True if the click was used."""
        path = self.view.selected_path()
        if path is None:
            return False
        i = anchor_at(path, pos, radius)
        if i is not None and len(path.anchors) > MIN_ANCHORS:
            before = self.view.snapshot()
            path.anchors.pop(i)
            self.view.commit(before)
            return True
        hit = segment_at(path, pos, radius)
        if hit is not None:
            before = self.view.snapshot()
            insert_anchor(path, *hit)
            self.view.commit(before)
            return True
        return False

    # ---------- DIRECT (Ctrl) ----------
    def _press_direct(self, pos):
        radius, path = self._radius(), self.view.selected_path()
        before = self.view.snapshot()
        if path is not None:
            handle = handle_at(path, pos, radius)
            if handle:
                self.drag = {"kind": "handle", "anchor": path.anchors[handle[0]], "side": handle[1], "before": before}
                return
            i = anchor_at(path, pos, radius)
            if i is not None:
                self.drag = {"kind": "anchor", "anchor": path.anchors[i], "last": pos, "before": before}
                return
        index = self.view.shape_at(pos)
        self.view.select(index)
        if index >= 0:
            self.drag = {"kind": "shape", "path": self.view.selected_path(), "last": pos, "before": before}

    # ---------- CONVERT (Alt) ----------
    def _press_convert(self, pos):
        radius, path = self._radius(), self.view.selected_path()
        if path is None:
            return
        before = self.view.snapshot()
        handle = handle_at(path, pos, radius)
        if handle:
            path.anchors[handle[0]].smooth = False   # handles now move independently
            self.drag = {"kind": "handle", "anchor": path.anchors[handle[0]], "side": handle[1], "before": before}
            return
        i = anchor_at(path, pos, radius)
        if i is None:
            return
        a = path.anchors[i]
        if a.has_handles():
            path.anchors[i] = Anchor.corner(a.x, a.y)
            self.view.commit(before)
        else:
            self.drag = {"kind": "pull", "anchor": a, "start": pos, "before": before}

    # ---------- dragging ----------
    def _drag_to(self, pos, mods):
        d = self.drag
        kind, a = d["kind"], d.get("anchor")
        if kind in ("new_point", "close", "pull"):
            if self._moved_enough(d["start"], pos):
                a.set_out_mirrored(*pos)
        elif kind == "handle":
            self._move_handle(a, d["side"], pos, independent=bool(mods & Qt.KeyboardModifier.AltModifier))
        elif kind == "anchor":
            a.translate(pos[0] - d["last"][0], pos[1] - d["last"][1])
            d["last"] = pos
        elif kind == "shape":
            for anchor in d["path"].anchors:
                anchor.translate(pos[0] - d["last"][0], pos[1] - d["last"][1])
            d["last"] = pos
        self.view.redraw()

    @staticmethod
    def _move_handle(a, side, pos, independent):
        """Move one handle. On a smooth point the opposite handle rotates to stay collinear but keeps
        its own length (Illustrator behaviour), so dragging one side never flattens the other."""
        hx, hy = pos
        if side == "out":
            a.out_x, a.out_y = hx, hy
        else:
            a.in_x, a.in_y = hx, hy
        if not a.smooth or independent:
            return
        ox, oy = (a.in_x, a.in_y) if side == "out" else (a.out_x, a.out_y)
        other_len = ((ox - a.x) ** 2 + (oy - a.y) ** 2) ** 0.5
        dx, dy = hx - a.x, hy - a.y
        this_len = (dx * dx + dy * dy) ** 0.5 or 1.0
        mx, my = a.x - dx / this_len * other_len, a.y - dy / this_len * other_len
        if side == "out":
            a.in_x, a.in_y = mx, my
        else:
            a.out_x, a.out_y = mx, my

    # ---------- helpers ----------
    def _radius(self):
        """HIT_PX converted to image pixels at the current zoom."""
        return HIT_PX / self.view.zoom()

    def _moved_enough(self, start, pos):
        return max(abs(pos[0] - start[0]), abs(pos[1] - start[1])) * self.view.zoom() >= DRAG_START_PX

    def hover_kind(self, pos, mods):
        """Which cursor to show: tells the user what a click here would do (see cursors.py)."""
        radius, path = self._radius(), self.view.selected_path()
        if self.draft:
            first = Path(0, [self.draft.anchors[0]])
            close = len(self.draft.anchors) >= 2 and anchor_at(first, pos, radius) is not None
            return "pen_close" if close else "pen"
        if mods & Qt.KeyboardModifier.ControlModifier:
            return "direct"
        if mods & Qt.KeyboardModifier.AltModifier:
            return "convert"
        if path is not None:
            if anchor_at(path, pos, radius) is not None and len(path.anchors) > MIN_ANCHORS:
                return "pen_remove"
            if segment_at(path, pos, radius) is not None:
                return "pen_add"
        return "pen_new"
