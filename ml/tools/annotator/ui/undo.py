"""Undo/redo for shape edits, built on Qt's QUndoStack.

One undo step = the photo's whole shape list before and after one gesture (snapshot pattern).
Why snapshots instead of per-operation commands: a gesture can add, move, split or delete points in
many ways; storing before/after lists makes every one of them undoable with one small class.
The lists are tiny (a few shapes, tens of anchors), so memory is not a concern.

The stack is cleared when the photo changes: undo is per photo, like Ctrl+Z in an image editor tab.
"""
from PySide6.QtGui import QUndoCommand


class SnapshotCommand(QUndoCommand):
    """One undo step: the shape list before and after a gesture; undo/redo restore and save it."""
    def __init__(self, canvas, save, before, after):
        """`save` is called after every undo/redo so the label files always match the screen."""
        super().__init__()
        self.canvas, self.save, self.before, self.after = canvas, save, before, after
        self.first_redo = True

    def redo(self):
        # QUndoStack.push() calls redo() immediately. The canvas already shows `after` at that point
        # (the user just drew it), so the first call only saves; later redos restore `after`.
        if self.first_redo:
            self.first_redo = False
        else:
            self.canvas.set_paths(self.after)
        self.save()

    def undo(self):
        self.canvas.set_paths(self.before)
        self.save()
