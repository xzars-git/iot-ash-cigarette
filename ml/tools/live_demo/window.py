"""The live demo window: one app to test the model and to collect every kind of photo.

Where it sits
-------------
    panels.py (layout) ─▶ DemoWindow ─▶ CameraSource (pick camera / mode: preview)
                                     ├─▶ Test model: ModelThread (only while recording) + Report + save_raw (S)
                                     └─▶ Ash photos / Chessboard / ArUco: Collector (settle, save on a worker thread)

Nothing starts by itself (DESIGN.md, Flow): choose a purpose and a camera → check the preview → Start recording
(Test model) or Auto save / Save now (collecting). A QTimer pulls the newest frame and redraws only when the
camera delivered a new one, so the window never waits on the camera, the model or the disk.
"""
import time

import numpy as np
from ashvision.patches import is_almost_black
from PySide6.QtCore import QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QKeySequence, QShortcut
from PySide6.QtWidgets import QHBoxLayout, QMainWindow, QVBoxLayout, QWidget

from . import panels
from .camera import mode_options, pick_mode
from .collect import BY_ID, PURPOSES, TEST, raw_dirs
from .collector import Collector
from .model import draw
from .report import Report, new_report_folder, save_raw
from .widgets import set_state

FLASH_MS = 180   # shutter flash on save: long enough to see, short enough not to cover the picture
STEPS = ("<table align='center' cellspacing='10'>"
         "<tr><td style='color:#e9a23b'>1</td><td>Pick a purpose and a camera on the right</td></tr>"
         "<tr><td style='color:#e9a23b'>2</td><td>Check the picture, then pick a mode with 25+ fps</td></tr>"
         "<tr><td style='color:#e9a23b'>3</td><td>Start recording (Test model) or Auto save (collecting)</td></tr>"
         "</table>")
KEYS = {"test": "R record · S save · Q quit", "collect": "A auto · Space save · C clean"}


class DemoWindow(QMainWindow):
    """Main window. worker is None when no weights were given: then only the collect purposes work."""

    def __init__(self, model, camera, worker, settings, weights_name, device):
        super().__init__()
        self.model, self.camera, self.worker, self.settings = model, camera, worker, settings
        self.report = self.last_zip = self.frame = self.shown = None
        self.frame_id, self.video_fps, self.shown_at, self.modes, self.devices = 0, 0.0, None, [], []
        self.purpose = TEST if worker else BY_ID["ash"]
        self.setWindowTitle("Ash Sweeper live demo")
        self.resize(1440, 900)
        self._build(weights_name, device)
        self.collector = Collector(self.side.collect, raw_dirs(model.dir))
        self._wire()
        self._fill_cameras()
        self.choose_purpose(PURPOSES.index(self.purpose))
        self.timer = QTimer(self, timeout=self.tick)
        self.timer.start(15)
        QTimer(self, timeout=self._refresh, interval=1000).start()

    def _build(self, weights_name, device):
        top, self.top = panels.build_top_bar(weights_name, device)
        stage, self.view = panels.build_stage()
        side, self.side = panels.build_side_panel()
        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        body.addWidget(stage, 1)
        body.addWidget(side)
        root = QWidget(objectName="root")
        col = QVBoxLayout(root)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)
        col.addWidget(top)
        col.addLayout(body, 1)
        self.setCentralWidget(root)
        if self.worker:
            self.side.conf.setValue(self.worker.conf)
            self.side.imgsz_box.setCurrentText(str(self.worker.imgsz))
        else:
            self.side.purpose_group.button(0).setToolTip("Needs a model: start with --run <folder> or "
                                                         "--weights <best.pt>")
        self.view.stage.setText(STEPS)

    def _wire(self):
        s, c = self.side, self.side.collect
        s.purpose_group.idClicked.connect(self.choose_purpose)
        s.camera_box.currentIndexChanged.connect(self._camera_chosen)
        s.mode_box.currentIndexChanged.connect(self._mode_chosen)
        s.conf.valueChanged.connect(self._conf_changed)
        s.imgsz_box.currentTextChanged.connect(self._imgsz_changed)
        s.record_button.clicked.connect(self.toggle_recording)
        s.save_button.clicked.connect(self.save_frame)
        s.open_button.clicked.connect(lambda: self._open(new_report_folder(self.model.dir).parent))
        c.save.clicked.connect(self.save_now)
        c.open_button.clicked.connect(lambda: self._open(self.collector.folder()))
        self.collector.saved.connect(self._flash)
        self.camera.error.connect(lambda message: self._show_message(f"Camera error: {message}"))
        # shortcuts, not keyPressEvent: they work even while a dropdown has focus (text boxes still get letters).
        # Page keys are switched on with their page, so no action has to check which page is showing.
        def shortcut(key, action):
            return QShortcut(QKeySequence(key), self, activated=action)
        self.page_keys = {"test": [shortcut("R", self.toggle_recording), shortcut("S", self.save_frame)],
                          "collect": [shortcut("Space", self.save_now), shortcut("A", c.auto.toggle),
                                      shortcut("C", c.clean.toggle)]}
        shortcut("Q", self.close)
        shortcut("Esc", self.close)
        for i in range(len(PURPOSES)):
            shortcut(f"F{i + 1}", lambda i=i: self.choose_purpose(i))

    # ---- purpose ------------------------------------------------------------------------------------------
    def choose_purpose(self, index):
        """Switch between Test model and the three collect purposes. Not while recording (one setup per report)."""
        purpose = PURPOSES[index]
        if self.report is not None or (purpose is TEST and not self.worker):
            self.side.purpose_group.button(PURPOSES.index(self.purpose)).setChecked(True)
            return
        self.purpose = purpose
        self.side.purpose_group.button(index).setChecked(True)
        page = "test" if purpose is TEST else "collect"
        self.side.stack.setCurrentIndex(int(page == "collect"))
        self.side.keys.setText(KEYS[page])
        for name, shortcuts in self.page_keys.items():
            for key in shortcuts:
                key.setEnabled(name == page)
        if page == "collect":
            self.collector.set_purpose(purpose)
        self._lock_mode()
        self._refresh()

    def _lock_mode(self):
        """Chessboard and ArUco need exactly the calibration size: pick it (the mode box stays locked), or tell
        the collector why it must not save."""
        size = self.purpose.size
        index, missing = pick_mode(self.modes, size)
        self.collector.block(f"This camera has no {size[0]}×{size[1]} mode, so nothing is saved. Pick the webcam "
                             "the server will use." if missing else "")
        if size and not missing and index != self.side.mode_box.currentIndex():
            self.side.mode_box.setCurrentIndex(index)   # reopens the camera through _mode_chosen

    # ---- camera and mode (preview only) ---------------------------------------------------------------------
    def _fill_cameras(self):
        self.devices = self.camera.devices()
        box = self.side.camera_box
        box.blockSignals(True)   # adding items must not open the first camera by itself
        box.addItems([d.description() for d in self.devices])
        box.setCurrentIndex(-1)
        box.blockSignals(False)
        if not self.devices:
            box.setPlaceholderText("No camera found")
            box.setEnabled(False)
            self._show_message("No camera found. Plug in the webcam, then restart the demo.")

    def _camera_chosen(self, index):
        if index < 0:
            return
        device = self.devices[index]
        self.modes = mode_options(device.videoFormats())
        box = self.side.mode_box
        box.blockSignals(True)   # fill quietly, then open once with the mode this purpose wants
        box.clear()
        box.addItems([m.label for m in self.modes])
        box.setCurrentIndex(pick_mode(self.modes, self.purpose.size)[0])
        box.blockSignals(False)
        self._open_camera(device, self.modes[box.currentIndex()] if self.modes else None)
        self._lock_mode()

    def _mode_chosen(self, index):
        if index >= 0:
            self._open_camera(self.devices[self.side.camera_box.currentIndex()], self.modes[index])

    def _open_camera(self, device, mode):
        self.frame = None
        self.collector.stop_auto()   # a new picture must settle before anything is saved
        self._show_message(f"Opening {device.description()}…")
        self.camera.open(device, mode.fmt if mode else None)
        self.settings.update(camera=device.description(), mode=mode.label if mode else "camera default")
        self._refresh()

    # ---- Test model: detection settings and recording --------------------------------------------------------
    def _conf_changed(self, value):
        if self.worker:
            self.worker.conf = self.settings["conf"] = round(value, 2)

    def _imgsz_changed(self, text):
        if self.worker:
            self.worker.imgsz = self.settings["imgsz"] = int(text)

    def toggle_recording(self):
        """Start: new report, model runs, camera locked. Stop: model idles, report zipped, camera unlocked."""
        if self.report is None:
            if self.frame is None:
                return   # nothing to record yet
            self.report = Report(new_report_folder(self.model.dir), self.settings)
            self.worker.report = self.report
        else:
            self.worker.report = None
            self.worker.clear()
            self.last_zip = self.report.close(self.video_fps)
            self.report = None
            self.statusBar().showMessage(f"Report saved: {self.last_zip}  (send this file)", 10000)
        self._refresh()

    def save_frame(self):
        """Test model: raw frame to misses-<date> (to label), annotated snapshot to the report, then the flash."""
        if self.report is None or self.frame is None:
            return
        path = save_raw(self.model, self.frame)
        self.report.snapshot(self.shown, "saved")
        self._flash(f"Saved {path.parent.name}/{path.name}" if path else "Already saved this second")

    def save_now(self):
        """Collecting: save the current frame whether or not the scene has settled."""
        if self.frame is not None:
            self.statusBar().showMessage(self.collector.save(self.frame), 4000)

    def _flash(self, text):
        self.statusBar().showMessage(text, 4000)
        set_state(self.view.stage, "flash", True)
        QTimer.singleShot(FLASH_MS, lambda: set_state(self.view.stage, "flash", False))
        self._refresh()

    def _open(self, folder):
        folder.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    # ---- frames ----------------------------------------------------------------------------------------------
    def tick(self):
        """Draw the newest frame when the camera sent a new one: outlines while recording, settle while collecting."""
        frame_id, frame = self.camera.newest()
        if frame is None or frame_id == self.frame_id:
            return
        first = self.frame is None
        self.frame, self.frame_id = frame, frame_id
        self._count_video_fps()
        self.shown = frame   # preview and collecting: the plain picture, no model
        if self.purpose is not TEST:
            self.collector.feed(frame)
        elif self.report is not None:
            outlines, model_fps = self.worker.newest()
            # "|", not "·": OpenCV's built-in font is ASCII only
            line = f"conf {self.worker.conf:.2f}  |  size {self.worker.imgsz}  |  {len(outlines)} patches"
            self.shown = np.ascontiguousarray(draw(frame, outlines, [line]))
            if self.report.due():
                self.report.snapshot(self.shown, "auto")
            self.side.patches.setText(str(len(outlines)))
            self.side.model_fps.setText(f"{model_fps:.1f}")
        self.side.video_fps.setText(f"{self.video_fps:.1f}")
        panels.show_frame(self.view.stage, self.shown)
        panels.show_note(self.view.note, is_almost_black(frame))
        if first:
            self._refresh()   # the first frame enables Start recording and Save now

    def _count_video_fps(self):
        now = time.perf_counter()
        if self.shown_at is not None:
            self.video_fps = 0.9 * self.video_fps + 0.1 / max(now - self.shown_at, 1e-3)   # smoothed: readable
        self.shown_at = now

    def _show_message(self, text):
        self.view.stage.clear()
        self.view.stage.setText(text)

    # ---- state shown in the panel ----------------------------------------------------------------------------
    def _refresh(self):
        """Make every control match the state: idle, preview, recording, or collecting."""
        s, recording = self.side, self.report is not None
        for button in s.purpose_group.buttons():
            button.setEnabled(not recording and (button.property("purpose") != "test" or bool(self.worker)))
        s.camera_box.setEnabled(bool(self.devices) and not recording)   # one setup per report
        s.mode_box.setEnabled(bool(self.modes) and not recording and self.purpose.size is None)
        s.collect.save.setEnabled(self.frame is not None)
        s.record_button.setEnabled(recording or self.frame is not None)
        s.record_button.setText("Stop recording     R" if recording else "Start recording     R")
        set_state(s.record_button, "recording", recording)
        s.save_button.setEnabled(recording)
        self.top.dot.setVisible(recording)
        set_state(self.top.status, "recording", recording)
        if recording:
            minutes, seconds = divmod(int(self.report.elapsed()), 60)
            self.top.status.setText(f"recording {minutes:02}:{seconds:02}")
            snaps = self.report.snaps
            s.report_text.setText(f"{snaps} snapshot{'s' * (snaps != 1)}  ·  {self.report.predictions:,} predictions\n"
                                  f"{self.report.folder.name}")
        else:
            self.top.status.setText(self.purpose.label.lower() if self.frame is not None else "choose a camera")
            s.patches.setText("–")
            s.model_fps.setText("–")
            s.report_text.setText(f"Last report: {self.last_zip.name}" if self.last_zip else
                                  "Not recording. Start recording runs the model and records a report.")
        if self.frame is None:
            s.video_fps.setText("–")

    # ---- close ------------------------------------------------------------------------------------------------
    def closeEvent(self, event):
        if self.report is not None:
            self.toggle_recording()   # stop: zip the report
            print(f"Report: {self.last_zip}  (send this file)")
        if self.worker:
            self.worker.running = False
            self.worker.join(timeout=5)
        self.collector.close()   # finish queued photo writes
        self.camera.close()
        super().closeEvent(event)
