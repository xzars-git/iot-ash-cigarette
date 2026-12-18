"""MainWindow: wires the widgets together and runs the labeling flow. The controller of the app.

Labeling flow
-------------
    load_model (reviewed photos first) ─▶ choose_set (All / Training / Validation / Test filter)
         ─▶ open_photo(first not reviewed in that set) ─▶ ImageLoader ─▶ _show_photo
         ▲                                                                          │
         │        canvas.edited ─▶ undo.push(SnapshotCommand) ─▶ save() ─▶ store ◀──┘ (each edit)
         │                                                                          │
         └──────────── review_and_next (Enter): save() even with no shapes, sweep to the next photo

Saving on every edit means nothing is lost on a crash. Only Enter marks an untouched photo reviewed,
so browsing with the arrow keys or the film strip never creates a false "no ash" label, which would
teach the model that ash is background.
"""
from datetime import datetime
from pathlib import Path

from PySide6.QtGui import QPixmap, QUndoStack
from PySide6.QtWidgets import QHBoxLayout, QListWidgetItem, QMainWindow, QVBoxLayout, QWidget

from .. import theme
from ..canvas import Canvas
from ..sets import TITLES, photo_sets, set_counts, set_indices
from ..store import (clear_annotation, kept_images, label_count, list_models, load_annotation,
                     is_suggestion, remove_empty_leftovers, save_annotation)
from . import panels, shortcuts
from .image_loader import ImageLoader
from .sweep import SweepOverlay
from .undo import SnapshotCommand


class MainWindow(QMainWindow):
    """The app window and controller: loads photos, saves every edit, moves to the next photo."""
    def __init__(self):
        super().__init__()
        self.models = list_models()
        if not self.models:
            raise SystemExit("No ml/*/model.json found")
        self.model, self.photos, self.states, self.index = None, [], [], -1   # the photos shown (one set)
        self.all_photos, self.all_states, self.sets = [], [], []                 # every photo of the model
        self.view, self.set_choice = [], "all"   # view[i] = position of shown photo i in all_photos
        self.pending = None            # (index, sweep) waiting for the background loader
        self.drafts = {}               # photo path → unfinished shape, kept while you browse away
        self.undo = QUndoStack(self)
        self.loader = ImageLoader(self)
        self.setWindowTitle("Ash Sweeper · Annotator")
        self.resize(1440, 900)
        self.setMinimumSize(1100, 680)
        self._build_layout()
        self._connect()
        shortcuts.bind(self)
        first = next((i for i, m in enumerate(self.models) if m.manifest.exists()), 0)
        self.top.model_box.setCurrentIndex(first)
        self.load_model(first)

    # ---------- setup ----------
    def _build_layout(self):
        root = QWidget(objectName="root")
        column = QVBoxLayout(root)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        top_bar, self.top = panels.build_top_bar([m.name for m in self.models])
        side, self.side = panels.build_side_panel()
        footer, self.footer = panels.build_footer()
        self.canvas = Canvas()
        self.sweep = SweepOverlay(self.canvas.viewport())
        middle = QHBoxLayout()
        middle.setSpacing(0)
        middle.addWidget(self.canvas, 1)
        middle.addWidget(side)
        column.addWidget(top_bar)
        column.addLayout(middle, 1)
        column.addWidget(footer)
        self.setCentralWidget(root)

    def _connect(self):
        self.top.model_box.activated.connect(self.load_model)
        self.top.help_button.clicked.connect(self.show_shortcuts)
        for name, button in self.top.set_buttons.items():
            button.clicked.connect(lambda _=False, n=name: self.choose_set(n))
        self.side.class_list.currentRowChanged.connect(lambda row: row >= 0 and self.canvas.set_class(row))
        self.side.shape_list.currentRowChanged.connect(self._on_shape_row)
        self.side.done_button.clicked.connect(self.review_and_next)
        self.footer.strip.jump.connect(self.open_photo)
        self.canvas.edited.connect(lambda before, after: self.undo.push(
            SnapshotCommand(self.canvas, self.save, before, after)))
        self.canvas.selection_changed.connect(self._on_selection)
        self.canvas.cursor_moved.connect(self._on_cursor)
        self.canvas.review_requested.connect(self.review_and_next)
        self.canvas.zoom_changed.connect(lambda z: self.footer.zoom.setText(f"{z * 100:.0f}%"))
        self.loader.loaded.connect(self._show_photo)
        self.loader.failed.connect(lambda key, err: self._status(f"Could not open {Path(key).name}: {err}", True))

    # ---------- model & photos ----------
    def load_model(self, i):
        self.model = self.models[i]
        self.top.purpose.setText(self.model.purpose)
        self._load_photos_reviewed_first()
        self.side.class_list.clear()
        for cls, name in enumerate(self.model.classes[:9]):
            self.side.class_list.addItem(QListWidgetItem(panels.class_swatch(cls), f"{cls + 1}   {name}"))
        self.side.class_list.setFixedHeight(len(self.model.classes[:9]) * 38 + 6)
        self.side.class_list.setCurrentRow(0)
        self.choose_set(self.set_choice)

    def choose_set(self, name):
        """Show only one set (Training / Validation / Test, or All) and open its first photo to do.
        Enter, the arrows and the film strip then stay inside that set."""
        self._park_draft()
        self.set_choice = name
        self.top.set_buttons[name].setChecked(True)
        self.view = set_indices(self.sets, name)
        self.photos = [self.all_photos[k] for k in self.view]
        self.states = [self.all_states[k] for k in self.view]
        self.index = -1
        if self.photos:
            self.open_photo(next((k for k, s in enumerate(self.states) if s is None), 0))
        else:
            self.canvas.scene().clear()
            self.footer.file.setText(f"No {TITLES[name].lower()} photos yet." if self.all_photos
                                     else f"No photos yet. Run: python dedupe.py {self.model.name}")
            self._refresh_progress()

    def jump_to_todo(self, step):
        """Ctrl+→ / Ctrl+←: go to the next (step=1) or previous (step=-1) photo that is not reviewed,
        skipping reviewed ones, so you never arrow through finished work one photo at a time.
        Wraps around the ends; stays put if every photo is reviewed."""
        n = len(self.photos)
        for k in range(1, n):
            i = (self.index + step * k) % n
            if self.states[i] is None:
                self.open_photo(i)
                return
        self._status(f"All {n} photos are reviewed")

    def _load_photos_reviewed_first(self):
        """Order photos as [reviewed ..., not reviewed ...], each part keeping manifest (time) order.

        Why: if you skip around (say label photos 2-5 but not 1), reopening the app used to start at
        photo 1 and you had to arrow past your finished work. With reviewed photos first, the to-do
        photos form one block and the app opens right where the work continues.
        The order is fixed when the model loads; it does not reshuffle while you label, so a photo
        never jumps away from under you. Display order only: the manifest and label files are unchanged."""
        photos = kept_images(self.model)
        remove_empty_leftovers(self.model, photos)   # empty files not marked clean → to do again
        counts = [label_count(self.model, p) for p in photos]
        order = sorted(range(len(photos)), key=lambda k: counts[k] is None)   # stable sort keeps time order
        self.all_photos = [photos[k] for k in order]
        self.all_states = [counts[k] for k in order]
        self.sets = photo_sets(self.model, self.all_photos)

    def open_photo(self, i, sweep=False):
        """Ask the background loader for photo i; _show_photo runs when it is decoded."""
        if 0 <= i < len(self.photos) and i != self.index:
            self.pending = (i, sweep)
            self.loader.request(self.photos[i])

    def _show_photo(self, key, image):
        if self.pending is None or key != str(self.photos[self.pending[0]]):
            return   # a stale result from a photo the user already moved past
        i, sweep = self.pending
        self.pending = None
        if sweep:
            self.sweep.start(self.canvas.viewport().grab())   # freeze the old frame before swapping
        self._park_draft()
        self.index = i
        self.canvas.set_image(QPixmap.fromImage(image))
        paths, reviewed = load_annotation(self.model, self.photos[i], image.width(), image.height())
        self.canvas.set_paths(paths)
        draft = self.drafts.pop(self.photos[i], None)
        if draft:
            self.canvas.tool.resume(draft)
        self.undo.clear()
        self.footer.position.setText(f"{i + 1} / {len(self.photos)}")
        set_name, group = self.sets[self.view[i]]
        self.footer.file.setText(f"{self.photos[i].name}  ·  {group}  ·  {TITLES[set_name]}")
        self.footer.size.setText(f"{image.width()} × {image.height()}")
        suggested = not reviewed and is_suggestion(self.model, self.photos[i])
        self._status("Reviewed" if reviewed else
                     "Suggested by model: fix it, then Enter" if suggested else "Not reviewed yet")
        self._refresh_shapes()
        self._refresh_progress()
        self.canvas.setFocus()
        if i + 1 < len(self.photos):
            self.loader.prefetch(self.photos[i + 1])   # so Enter shows the next photo without waiting

    def _park_draft(self):
        """Keep the half-drawn shape of the photo we are leaving, so an accidental ← / → does not lose it.
        Memory only: an unfinished shape is not a label yet, so it never goes to disk and is gone on restart."""
        draft = self.canvas.tool.draft
        if self.index >= 0 and draft:
            self.drafts[self.photos[self.index]] = draft.copy()

    def save(self, mark_reviewed=False):
        """Write the current photo's shapes (JSON + YOLO). Called after every edit, and on Enter with
        mark_reviewed=True. An edit that leaves zero shapes clears the files instead, so only Enter can
        record "reviewed, no ash" (see store.clear_annotation)."""
        if self.index < 0:
            return
        photo, paths = self.photos[self.index], self.canvas.paths
        try:
            if paths or mark_reviewed:
                save_annotation(self.model, photo, paths, self.canvas.img_w, self.canvas.img_h)
            else:
                clear_annotation(self.model, photo)
        except OSError as error:
            self._status(f"Save failed: {error}", error=True)
            return
        self.states[self.index] = len(paths) if (paths or mark_reviewed) else None
        self.all_states[self.view[self.index]] = self.states[self.index]   # keeps the picker counts right
        self._status(f"Saved {datetime.now():%H:%M:%S}")
        self._refresh_shapes()
        self._refresh_progress()

    def review_and_next(self):
        if self.index < 0:
            return
        self.canvas.tool.finish()   # a shape still being drawn is closed, not lost
        self.save(mark_reviewed=True)
        if self.index + 1 < len(self.photos):
            self.open_photo(self.index + 1, sweep=True)
        else:
            self._status(f"Last photo saved. {self._reviewed()} of {len(self.photos)} reviewed.")

    # ---------- panels ----------
    def pick_class(self, i):
        if self.model and i < len(self.model.classes):
            self.side.class_list.setCurrentRow(i)

    def show_shortcuts(self):
        shortcuts.ShortcutSheet(self).exec()

    def _reviewed(self):
        return sum(state is not None for state in self.states)

    def _refresh_progress(self):
        self.top.progress.setText(f"Swept {self._reviewed()} / {len(self.photos)}")
        self.footer.strip.set_data([p.name for p in self.photos], self.states, self.index)
        for name, button in self.top.set_buttons.items():
            done, total = set_counts(self.sets, self.all_states, name)
            button.setText(f"{TITLES[name]}  {done}/{total}")

    def _refresh_shapes(self):
        """Rebuild the shape list; signals blocked so filling the list does not change the selection."""
        lst = self.side.shape_list
        self.side.shapes_heading.setText(f"Shapes on this photo  ·  {len(self.canvas.paths)}")
        lst.blockSignals(True)
        lst.clear()
        for n, path in enumerate(self.canvas.paths):
            name = self.model.classes[path.cls] if path.cls < len(self.model.classes) else f"class {path.cls}"
            curves = sum(a.has_handles() for a in path.anchors)
            detail = f"{len(path.anchors)} points" + (f" · {curves} curved" if curves else "")
            lst.addItem(QListWidgetItem(panels.class_swatch(path.cls), f"#{n + 1}   {name}   {detail}"))
        lst.setCurrentRow(self.canvas.sel)
        lst.blockSignals(False)

    def _status(self, text, error=False):
        self.top.save_state.setText(text)
        self.top.save_state.setStyleSheet(f"color: {theme.DANGER};" if error else "")

    def _on_selection(self, i):
        self.side.shape_list.blockSignals(True)
        self.side.shape_list.setCurrentRow(i)
        self.side.shape_list.blockSignals(False)
        if i >= 0:   # show the selected shape's class without re-labelling it
            self.side.class_list.blockSignals(True)
            self.side.class_list.setCurrentRow(self.canvas.paths[i].cls)
            self.canvas.cls = self.canvas.paths[i].cls
            self.side.class_list.blockSignals(False)

    def _on_shape_row(self, row):
        self.canvas.select(row)
        self.canvas.setFocus()

    def _on_cursor(self, x, y):
        inside = 0 <= x < self.canvas.img_w and 0 <= y < self.canvas.img_h
        self.footer.cursor.setText(f"x {x:5.0f}  y {y:5.0f}" if inside else "")

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.sweep.isVisible():
            self.sweep.setGeometry(self.canvas.viewport().rect())
