"""Entry point: python -m live_demo <model> (--run NAME | --weights PATH) [--camera N] [--conf X] [--imgsz N]

Loads the model and opens the window. Everything else (camera, mode, confidence, model size) can be changed
in the window while it runs; the options here only set where it starts.
"""
import argparse
import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from annotator import theme
from annotator.store import list_models

from . import panels
from .camera import CameraSource
from .model import ModelThread, device_name
from .report import Report, new_report_folder
from .window import DemoWindow


def parse_args():
    """Command-line options. --run on the training PC, --weights on a laptop with a copied best.pt."""
    parser = argparse.ArgumentParser(prog="python -m live_demo", description="Run the ash model on the webcam.")
    parser.add_argument("model")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--run", help="run folder in ml/<model>/runs/ (on the training PC)")
    source.add_argument("--weights", help="path to a copied best.pt (on another laptop; runs/ is git-ignored)")
    parser.add_argument("--camera", type=int, default=0, help="start on this camera in the list (0 = first)")
    parser.add_argument("--conf", type=float, default=0.25)   # tune_conf.py: lower finds almost nothing more
    parser.add_argument("--imgsz", type=int, default=1280, choices=panels.IMGSZ_CHOICES)   # trained at 1280
    return parser.parse_args()


def main():
    """Load the model, start the model thread and the report, show the window until it closes."""
    args = parse_args()
    model = next(m for m in list_models() if m.name == args.model)
    weights = Path(args.weights) if args.weights else model.dir / "runs" / args.run / "weights" / "best.pt"
    if not weights.exists():
        raise SystemExit(f"No weights at {weights}")
    from ultralytics import YOLO   # slow import (torch): after the cheap checks above
    yolo = YOLO(str(weights))
    device = device_name()
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    theme.load_fonts()
    app.setFont(theme.ui_font())
    app.setStyleSheet(theme.STYLESHEET + panels.EXTRA_STYLE)
    camera = CameraSource()
    report = Report(new_report_folder(model.dir), {"weights": weights, "device": device, "conf": args.conf,
                                                   "imgsz": args.imgsz})
    worker = ModelThread(yolo, camera, report, args.conf, args.imgsz)
    worker.start()
    window = DemoWindow(model, camera, worker, report, weights.name, device)
    window.select_camera(args.camera)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
