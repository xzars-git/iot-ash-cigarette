"""Serve the repo for the capture page, telling the browser never to cache.

Why not plain `python -m http.server`: Chrome kept old JavaScript after a `git pull`, so a laptop ran
the new page with old code (the Training/Validation/Test picker showed but did nothing, and a test
shoot landed in day-01). `Cache-Control: no-store` makes every reload fetch the files on disk.

Where it sits:  repo root (served) ─▶ http://localhost:8000/ml/tools/capture-web/ ─▶ the capture page,
                which also reads ml/<model>/model.json, so the root must be the repo, not this folder.

Usage (from anywhere):  python ml/tools/capture-web/serve.py [--port 8000]
"""
import argparse
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]


class NoCacheHandler(SimpleHTTPRequestHandler):
    """Static files with no-store, so a reload always shows the code on disk."""

    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript", ".mjs": "text/javascript"}

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def main():
    """Serve the repo root on localhost until Ctrl+C."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--port", type=int, default=8000)
    port = parser.parse_args().port
    server = ThreadingHTTPServer(("127.0.0.1", port), functools.partial(NoCacheHandler, directory=str(REPO)))
    print(f"Open http://localhost:{port}/ml/tools/capture-web/  (Ctrl+C to stop)")
    server.serve_forever()


if __name__ == "__main__":
    main()
