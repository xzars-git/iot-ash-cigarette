"""The live demo window: connects the camera, the model thread and the report to the panels.

Where it sits
-------------
    panels.py (layout) ─▶ DemoWindow ─▶ CameraSource (pick camera / mode: preview)
                                     ├─▶ ModelThread (runs only while recording; conf, model size)
                                     └─▶ Report (one per recording) + save_raw (S)

Three steps, nothing starts by itself (DESIGN.md, Flow): choose a camera → check the preview → Start recording.
A QTimer pulls the newest frame and redraws only when the camera delivered a new one, so the window never
waits on the camera or the model, and "video fps" is the camera's real rate.
"""
import time

import numpy as np
from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QImage, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import QHBoxLayout, QMainWindow, QVBoxLayout, QWidget

from . import panels
from .camera import default_mode, mode_options
from .model import draw, is_almost_black
from .report import Report, new_report_folder, save_raw

FLASH_MS = 180   # shutter flash on save: long enough to see, short enough not to cover the picture
# a table: the block sits in the middle, its lines stay left-aligned so the step numbers line up
STEPS = ("<table align='center' cellspacing='10'>"
         "<tr><td style='color:#e9a23b'>1</td><td>Choose a camera on the right</td></tr>"
         "<tr><td style='color:#e9a23b'>2</td><td>Check the picture, then pick a mode with 25+ fps</td></tr>"
         "<tr><td style='color:#e9a23b'>3</td><td>Start recording to run the model and record a report</td></tr>"
         "</table>")


class DemoWindow(QMainWindow):
    """Main window. settings: what every report's summary starts with (weights, device)."""

    def __init__(self, model, camera, worker, settings, weights_name, device):
        super().__init__()
        self.model, self.camera, self.worker, self.settings = model, camera, worker, settings
        self.report = self.last_zip = self.frame = self.shown = None
        self.frame_id, self.video_fps, self.shown_at, self.modes, self.devices = 0, 0.0, None, [], []
        self.setWindowTitle("Ash Sweeper live demo")
        self.resize(1440, 860)
        self._build(weights_name, device)
        self._wire()
        self._fill_cameras()
        self._refresh()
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
        self.side.conf.setValue(self.worker.conf)
        self.side.imgsz_box.setCurrentText(str(self.worker.imgsz))
        self.view.stage.setText(STEPS)

    def _wire(self):
        s = self.side
        s.camera_box.currentIndexChanged.connect(self._camera_chosen)
        s.mode_box.currentIndexChanged.connect(self._mode_chosen)
        s.conf.valueChanged.connect(self._conf_changed)
        s.imgsz_box.currentTextChanged.connect(self._imgsz_changed)
        s.record_button.clicked.connect(self.toggle_recording)
        s.save_button.clicked.connect(self.save_frame)
        s.open_button.clicked.connect(self._open_folder)
        self.camera.error.connect(lambda message: self._show_message(f"Camera error: {message}"))
        # shortcuts, not keyPressEvent: they work even while a dropdown has focus
        for key, action in (("R", self.toggle_recording), ("S", self.save_frame), ("Q", self.close),
                            ("Esc", self.close)):
            QShortcut(QKeySequence(key), self, activated=action)

    # ---- step 1 and 2: camera and mode (preview only) ----------------------------------------------------------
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
        box.blockSignals(True)   # fill quietly, then open once with the default mode
        box.clear()
        box.addItems([m.label for m in self.modes])
        box.setCurrentIndex(default_mode(self.modes) if self.modes else -1)
        box.blockSignals(False)
        self._open(device, self.modes[box.currentIndex()] if self.modes else None)

    def _mode_chosen(self, index):
        if index >= 0:
            self._open(self.devices[self.side.camera_box.currentIndex()], self.modes[index])

    def _open(self, device, mode):
        self.frame = None
        self._show_message(f"Opening {device.description()}…")
        self.camera.open(device, mode.fmt if mode else None)
        self.settings.update(camera=device.description(), mode=mode.label if mode else "camera default")
        self._refresh()

    # ---- detection settings (apply live, also while recording) -------------------------------------------------
    def _conf_changed(self, value):
        self.worker.conf = round(value, 2)
        self.settings["conf"] = self.worker.conf

    def _imgsz_changed(self, text):
        self.worker.imgsz = int(text)
        self.settings["imgsz"] = self.worker.imgsz

    # ---- step 3: recording -----------------------------------------------------------------------------------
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
        """Raw frame to misses-<date> (to label), annotated snapshot to the report, then the shutter flash."""
        if self.report is None or self.frame is None:
            return
        path = save_raw(self.model, self.frame)
        self.report.snapshot(self.shown, "saved")
        self.statusBar().showMessage(f"Saved {path.parent.name}/{path.name}" if path else "Already saved this second",
                                     3000)
        panels.set_state(self.view.stage, "flash", True)
        QTimer.singleShot(FLASH_MS, lambda: panels.set_state(self.view.stage, "flash", False))
        self._refresh()

    def _open_folder(self):
        folder = new_report_folder(self.model.dir).parent
        folder.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    # ---- frames ----------------------------------------------------------------------------------------------
    def tick(self):
        """Draw the newest frame (with outlines while recording), when the camera sent a new one."""
        frame_id, frame = self.camera.newest()
        if frame is None or frame_id == self.frame_id:
            return
        first = self.frame is None
        self.frame, self.frame_id = frame, frame_id
        self._count_video_fps()
        if self.report is None:
            self.shown = frame   # preview: the plain picture, no model
        else:
            outlines, model_fps = self.worker.newest()
            # "|", not "·": OpenCV's built-in font is ASCII only
            line = f"conf {self.worker.conf:.2f}  |  size {self.worker.imgsz}  |  {len(outlines)} patches"
            self.shown = np.ascontiguousarray(draw(frame, outlines, [line]))
            if self.report.due():
                self.report.snapshot(self.shown, "auto")
            self.side.patches.setText(str(len(outlines)))
            self.side.model_fps.setText(f"{model_fps:.1f}")
        self.side.video_fps.setText(f"{self.video_fps:.1f}")
        self._show_frame(self.shown)
        self._show_note(is_almost_black(frame))
        if first:
            self._refresh()   # the first frame enables Start recording

    def _count_video_fps(self):
        now = time.perf_counter()
        if self.shown_at is not None:
            self.video_fps = 0.9 * self.video_fps + 0.1 / max(now - self.shown_at, 1e-3)   # smoothed: readable
        self.shown_at = now

    def _show_frame(self, shown):
        shown = np.ascontiguousarray(shown)
        image = QImage(shown.data, shown.shape[1], shown.shape[0], shown.strides[0], QImage.Format.Format_BGR888)
        stage = self.view.stage
        stage.setPixmap(QPixmap.fromImage(image).scaled(stage.size(), Qt.AspectRatioMode.KeepAspectRatio,
                                                        Qt.TransformationMode.SmoothTransformation))

    def _show_message(self, text):
        self.view.stage.clear()
        self.view.stage.setText(text)

    def _show_note(self, black):
        if black:
            self.view.note.setText("The picture is almost black: the lens cover may be closed, this may be an IR "
                                   "camera, or the room is dark. Try another camera or mode on the right.")
        self.view.note.setVisible(black)

    # ---- state shown in the panel ----------------------------------------------------------------------------
    def _refresh(self):
        """Make every control match the state: idle, preview, or recording."""
        s, recording = self.side, self.report is not None
        s.camera_box.setEnabled(bool(self.devices) and not recording)   # one setup per report
        s.mode_box.setEnabled(bool(self.modes) and not recording)
        s.record_button.setEnabled(recording or self.frame is not None)
        s.record_button.setText("Stop recording     R" if recording else "Start recording     R")
        panels.set_state(s.record_button, "recording", recording)
        s.save_button.setEnabled(recording)
        self.top.dot.setVisible(recording)
        panels.set_state(self.top.status, "recording", recording)
        if recording:
            minutes, seconds = divmod(int(self.report.elapsed()), 60)
            self.top.status.setText(f"recording {minutes:02}:{seconds:02}")
            snaps = self.report.snaps
            s.report_text.setText(f"{snaps} snapshot{'s' * (snaps != 1)}  ·  {self.report.predictions:,} predictions\n"
                                  f"{self.report.folder.name}")
        else:
            self.top.status.setText("ready" if self.frame is not None else "choose a camera")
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
        self.worker.running = False
        self.worker.join(timeout=5)
        self.camera.close()
        super().closeEvent(event)
