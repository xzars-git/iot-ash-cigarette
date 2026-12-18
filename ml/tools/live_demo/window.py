"""The live demo window: connects the camera, the model thread and the report to the panels.

Where it sits
-------------
    panels.py (layout) ─▶ DemoWindow ─▶ CameraSource (pick camera / mode)
                                     ├─▶ ModelThread (conf, model size)
                                     └─▶ Report (snapshots, export) + save_raw (S)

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
from .report import save_raw

FLASH_MS = 180   # shutter flash on save: long enough to see, short enough not to cover the picture


class DemoWindow(QMainWindow):
    """Main window. settings: the Report's settings dict, updated as the user changes things."""

    def __init__(self, model, camera, worker, report, weights_name, device):
        super().__init__()
        self.model, self.camera, self.worker, self.report = model, camera, worker, report
        self.frame = self.shown = None
        self.frame_id, self.video_fps, self.shown_at, self.modes = 0, 0.0, None, []
        self.setWindowTitle("Ash Sweeper live demo")
        self.resize(1440, 860)
        self._build(weights_name, device)
        self._wire()
        self._fill_cameras()
        self.timer = QTimer(self, timeout=self.tick)
        self.timer.start(15)
        self.clock = QTimer(self, timeout=self._refresh_report_text)
        self.clock.start(1000)
        self._refresh_report_text()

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
        self.side.conf.setValue(round(self.worker.conf * 100))
        self.side.conf_value.setText(f"{self.worker.conf:.2f}")
        self.side.imgsz_box.setCurrentText(str(self.worker.imgsz))

    def _wire(self):
        s = self.side
        s.camera_box.currentIndexChanged.connect(self._camera_chosen)
        s.mode_box.currentIndexChanged.connect(self._mode_chosen)
        s.conf.valueChanged.connect(self._conf_changed)
        s.imgsz_box.currentTextChanged.connect(self._imgsz_changed)
        s.save_button.clicked.connect(self.save_frame)
        s.export_button.clicked.connect(self.export_report)
        s.open_button.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.report.folder.parent))))
        self.camera.error.connect(lambda message: self._show_message(f"Camera error: {message}"))
        # shortcuts, not keyPressEvent: they work even while a dropdown or the slider has focus
        for keys, action in ((("S",), self.save_frame), (("Q", "Esc"), self.close)):
            for key in keys:
                QShortcut(QKeySequence(key), self, activated=action)

    # ---- camera and mode -------------------------------------------------------------------------------------
    def _fill_cameras(self):
        devices = self.camera.devices()
        self.devices = devices
        self.side.camera_box.addItems([d.description() for d in devices])
        if not devices:
            self.side.camera_box.setPlaceholderText("No camera found")
            self.side.camera_box.setEnabled(False)
            self.side.mode_box.setEnabled(False)
            self.side.save_button.setEnabled(False)
            self._show_message("No camera found. Plug in the webcam, then restart the demo.")

    def select_camera(self, index):
        """Pick a camera by its position in the list (the --camera option)."""
        if 0 <= index < len(self.devices):
            self.side.camera_box.setCurrentIndex(index)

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
        self.worker.clear()
        self.frame = None
        self._show_message(f"Opening {device.description()}…")
        self.camera.open(device, mode.fmt if mode else None)
        self.report.settings.update(camera=device.description(), mode=mode.label if mode else "camera default")

    # ---- detection settings ----------------------------------------------------------------------------------
    def _conf_changed(self, value):
        self.worker.conf = value / 100
        self.side.conf_value.setText(f"{self.worker.conf:.2f}")
        self.report.settings["conf"] = self.worker.conf

    def _imgsz_changed(self, text):
        self.worker.imgsz = int(text)
        self.report.settings["imgsz"] = self.worker.imgsz

    # ---- frames ----------------------------------------------------------------------------------------------
    def tick(self):
        """Draw the newest frame with the newest outlines, when the camera sent a new one."""
        frame_id, frame = self.camera.newest()
        if frame is None or frame_id == self.frame_id:
            return
        self.frame, self.frame_id = frame, frame_id
        outlines, model_fps = self.worker.newest()
        self._count_video_fps()
        # "|", not "·": OpenCV's built-in font is ASCII only
        line = f"conf {self.worker.conf:.2f}  |  size {self.worker.imgsz}  |  {len(outlines)} patches"
        self.shown = np.ascontiguousarray(draw(frame, outlines, [line]))
        if self.report.due():
            self.report.snapshot(self.shown, "auto")
        self._show_frame(self.shown)
        self.side.patches.setText(str(len(outlines)))
        self.side.model_fps.setText(f"{model_fps:.1f}")
        self.side.video_fps.setText(f"{self.video_fps:.1f}")
        self._show_note(is_almost_black(frame))

    def _count_video_fps(self):
        now = time.perf_counter()
        if self.shown_at is not None:
            self.video_fps = 0.9 * self.video_fps + 0.1 / max(now - self.shown_at, 1e-3)   # smoothed: readable
        self.shown_at = now

    def _show_frame(self, shown):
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

    # ---- save and report -------------------------------------------------------------------------------------
    def save_frame(self):
        """Raw frame to misses-<date> (to label), annotated snapshot to the report, then the shutter flash."""
        if self.frame is None:
            return
        path = save_raw(self.model, self.frame)
        self.report.snapshot(self.shown, "saved")
        self.statusBar().showMessage(f"Saved {path.parent.name}/{path.name}" if path else "Already saved this second",
                                     3000)
        self._flash(True)
        QTimer.singleShot(FLASH_MS, lambda: self._flash(False))
        self._refresh_report_text()

    def _flash(self, on):
        stage = self.view.stage
        stage.setProperty("flash", on)
        stage.style().unpolish(stage)   # re-read the stylesheet for the new property
        stage.style().polish(stage)

    def export_report(self):
        zipped = self.report.export(self.video_fps)
        self.statusBar().showMessage(f"Report zipped: {zipped}  (send this file)", 8000)

    def _refresh_report_text(self):
        r = self.report
        minutes, seconds = divmod(int(r.elapsed()), 60)
        self.top.recording.setText(f"recording {minutes:02}:{seconds:02}")
        self.side.report_text.setText(f"{r.snaps} snapshots  ·  {r.predictions:,} predictions\n{r.folder.name}")

    # ---- close ------------------------------------------------------------------------------------------------
    def closeEvent(self, event):
        self.worker.running = False
        self.worker.join(timeout=5)   # let the last prediction land in the log
        self.camera.close()
        print(f"Report: {self.report.close(self.video_fps)}  (send this file)")
        super().closeEvent(event)
