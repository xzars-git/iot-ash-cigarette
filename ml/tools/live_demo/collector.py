"""Collector: runs the Collect page (Ash photos, Chessboard, ArUco). Decides when to save and writes the photo.

Where it sits
-------------
    window.tick ─▶ Collector.feed(frame) ─▶ settle.SettleDetector ─▶ save() ─▶ writer thread ─▶ JPEG on disk
                                                                         └─▶ saved(text) ─▶ window flash
    collect_panel.py widgets ◀─▶ Collector (session, split, spot, auto, clean, knobs, meters)

Why a writer thread: a 1080p cv2.imwrite takes ~20-40 ms, which would stutter the preview (repo rule: never
block the UI thread). One worker keeps the writes in order. It reports back through a Qt signal, which Qt
delivers on the window's thread, so only that thread touches the widgets.
"""
import time
from concurrent.futures import ThreadPoolExecutor

import cv2
from PySide6.QtCore import QObject, Signal

from ashvision.scene import small_gray

from annotator import theme
from annotator.store import ROOT

from .collect import (base_folder, count_photos, is_valid_session, is_valid_spot, list_sessions, next_day_name,
                      photo_target, split_of, stamp, with_split)
from .settle import SettleDetector


class Collector(QObject):
    """One per window. set_purpose() switches between ash, chessboard and aruco; feed() takes every new frame."""
    saved = Signal(str)            # a save was queued: the window flashes and shows the text
    written = Signal(str, str)     # from the writer thread: (path, error or "")

    def __init__(self, ui, raw_dirs):
        super().__init__()
        self.ui, self.raw_dirs = ui, raw_dirs
        self.purpose, self.blocked, self.count, self.last_name = None, "", 0, None
        self.detector = SettleDetector()
        self.writer = ThreadPoolExecutor(max_workers=1)
        self.written.connect(self._written)
        ui.session.textChanged.connect(self._session_changed)
        ui.split_group.buttonClicked.connect(lambda b: ui.session.setText(with_split(ui.session.text(),
                                                                                      b.property("split"))))
        ui.auto.toggled.connect(self._auto_toggled)
        for attr, knob in ui.knobs.items():
            knob.setValue(getattr(self.detector, attr))
            knob.valueChanged.connect(lambda value, a=attr: setattr(self.detector, a, value))

    # ---- purpose and session ------------------------------------------------------------------------------
    def set_purpose(self, purpose):
        """Switch what is collected. Auto and clean go off, so nothing is saved by surprise."""
        self.purpose = purpose
        self.ui.knobs["min_change"].setValue(purpose.min_change)
        self.stop_auto()
        self.ui.clean.setChecked(False)
        self.ui.split_row.setVisible(purpose.id == "ash")
        self.ui.clean.setVisible(purpose.id == "ash")
        self.ui.spot_row.setVisible(purpose.id == "aruco")
        self.ui.hint.setText(purpose.hint)
        self.refresh_sessions()

    def block(self, reason):
        """Refuse every save with `reason` (the window's camera lacks the needed mode); "" lifts the block."""
        self.blocked = reason
        if reason:
            self.ui.saved_text.setText(reason)

    def _auto_toggled(self, on):
        """Turning auto on never saves the scene already in front of the camera; Save now is for that."""
        if on:
            self.detector.mark_saved(self.detector.previous)

    def stop_auto(self):
        """Auto off and the detector forgotten: after a camera or purpose switch, the scene must settle anew."""
        self.ui.auto.setChecked(False)
        self.detector.reset()

    def refresh_sessions(self):
        """List the sessions in this purpose's folder and suggest the next free day name."""
        sessions = list_sessions(ROOT / base_folder(self.purpose, self.raw_dirs))
        names = [name for name, _ in sessions]
        self.ui.session.setPlaceholderText(f"Session name, e.g. {next_day_name(names)}")
        self.ui.sessions.setText("Existing: " + ", ".join(f"{n} ({c})" for n, c in sessions) if sessions else
                                 "No sessions yet.")
        self._session_changed(self.ui.session.text())

    def _session_changed(self, name):
        """Warn when the folder already has photos, so a new session never mixes into an old one by accident."""
        for button in self.ui.split_group.buttons():
            button.setChecked(button.property("split") == split_of(name))
        if not name:
            self._note("Type a session name. It becomes the folder name.")
        elif not is_valid_session(name):
            self._note("Use only letters, digits, - and _.", warn=True)
        else:
            count = count_photos(ROOT / base_folder(self.purpose, self.raw_dirs) / name)
            self._note(f"{name} already has {count} photos. New ones are added to it." if count else
                       f"New folder {name}.", warn=bool(count))

    def _note(self, text, warn=False):
        self.ui.session_note.setText(text)
        self.ui.session_note.setStyleSheet(f"color: {theme.ACCENT};" if warn else "")

    # ---- frames -------------------------------------------------------------------------------------------
    def feed(self, frame):
        """Update the meters with this frame; save it when auto is on and the scene just settled."""
        gray = small_gray(frame)
        settled = self.detector.update(gray, time.perf_counter())
        d = self.detector
        self.ui.still.setValue(round(d.progress * 100))
        self.ui.motion_now.setText(f"{d.motion_now:.4f}")
        self.ui.change_now.setText(f"{d.change_now:.4f}")
        if settled and self.ui.auto.isChecked():
            self.save(frame, gray)

    def save(self, frame, gray=None):
        """Queue `frame` for writing under this purpose's name. → the status text (also on failure)."""
        session = self.ui.session.text()
        spot = self.ui.spot.text() if self.purpose.id == "aruco" else ""   # the box is hidden elsewhere
        problem = self._refusal(session, spot)
        if problem:
            self.stop_auto()
            return problem
        path = ROOT / photo_target(self.purpose, self.raw_dirs, session, stamp(), self.ui.clean.isChecked(), spot)
        if path == self.last_name or path.exists():
            return "Already saved this second."   # never overwrite a photo
        self.last_name = path
        self.detector.mark_saved(gray if gray is not None else small_gray(frame))
        self.writer.submit(self._write, path, frame)
        self.count += 1
        text = f"{self.count} saved this run. Last:\n{path.parent.name}/\n{path.name}"   # paths do not wrap
        self.ui.saved_text.setText(text)
        self.saved.emit(text)
        return text

    def _refusal(self, session, spot):
        """Why this save must not happen, or "" when it may."""
        if self.blocked:
            return self.blocked
        if not session:
            return "Type a session name first."
        if not is_valid_session(session):
            return "The session name has a character that cannot be in a folder name."
        if not is_valid_spot(spot):
            return "The spot can only have letters, digits, - and _."
        return ""

    def _write(self, path, frame):
        """Writer thread. The camera hands out a new array per frame, so `frame` is never changed under us."""
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            ok = cv2.imwrite(str(path), frame, [cv2.IMWRITE_JPEG_QUALITY, 95])
            self.written.emit(str(path), "" if ok else "OpenCV could not write the file")
        except OSError as error:
            self.written.emit(str(path), str(error))

    def _written(self, path, error):
        if error:
            self.ui.saved_text.setText(f"Not saved: {path}\n{error}")
            self.stop_auto()
        else:
            self._session_changed(self.ui.session.text())   # the photo count in the note grows

    def folder(self):
        """The folder Open folder shows: the session folder if it exists, else the purpose's base folder."""
        base = ROOT / base_folder(self.purpose, self.raw_dirs)
        session = base / self.ui.session.text()
        return session if self.ui.session.text() and session.is_dir() else base

    def close(self):
        """Finish the queued writes before the window goes away, so no photo is cut short."""
        self.writer.shutdown(wait=True)
