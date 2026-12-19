"""Entry point: python -m live_demo <model> [--run NAME | --weights PATH] [--conf X] [--imgsz N]

Opens the window; with --run or --weights it also loads the model, so Test model works. Without them it opens
at once (no torch import) for collecting photos only. Nothing runs yet: the user picks a purpose and a camera.
--conf and --imgsz only set the starting values; both can be changed in the window.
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
from .window import DemoWindow


def parse_args():
    """Command-line options. --run on the training PC, --weights on a laptop with a copied best.pt, neither to
    only collect photos."""
    parser = argparse.ArgumentParser(prog="python -m live_demo", description="Run the ash model on the webcam.")
    parser.add_argument("model")
    source = parser.add_mutually_exclusive_group()   # neither: collect photos only, no model
    source.add_argument("--run", help="run folder in ml/<model>/runs/ (on the training PC)")
    source.add_argument("--weights", help="path to a copied best.pt (on another laptop; runs/ is git-ignored)")
    parser.add_argument("--conf", type=float, default=0.25)   # tune_conf.py: lower finds almost nothing more
    parser.add_argument("--imgsz", type=int, default=1280, choices=panels.IMGSZ_CHOICES)   # trained at 1280
    return parser.parse_args()


def load_weights(model, args):
    """→ (YOLO, weights path, device name), or (None, None, "no model") when no weights were asked for."""
    if not (args.run or args.weights):
        return None, None, "no model"
    weights = Path(args.weights) if args.weights else model.dir / "runs" / args.run / "weights" / "best.pt"
    if not weights.exists():
        raise SystemExit(f"No weights at {weights}")
    from ultralytics import YOLO   # slow import (torch): only when a model is wanted, after the cheap checks
    return YOLO(str(weights)), weights, device_name()


def main():
    """Load the model (if asked), start the model thread, show the window until it closes."""
    args = parse_args()
    model = next(m for m in list_models() if m.name == args.model)
    yolo, weights, device = load_weights(model, args)
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    theme.load_fonts()
    app.setFont(theme.ui_font())
    app.setStyleSheet(theme.STYLESHEET + panels.EXTRA_STYLE)
    camera = CameraSource()
    worker = None
    if yolo is not None:
        worker = ModelThread(yolo, camera, args.conf, args.imgsz)   # idles until Start recording
        worker.start()
    settings = {"weights": weights, "device": device, "conf": args.conf, "imgsz": args.imgsz}
    window = DemoWindow(model, camera, worker, settings, weights.name if weights else "collect only", device)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
