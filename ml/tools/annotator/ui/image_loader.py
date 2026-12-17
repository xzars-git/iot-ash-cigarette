"""Decode photos on a background thread so the window never freezes.

Why: a 3072 x 4096 JPEG takes ~100-200 ms to decode. On the UI thread that is a visible stall on every
photo change (rule: never block the UI thread with heavy I/O). QImage is safe to create on any thread;
only QPixmap must be made on the UI thread, so the worker returns a QImage and the window converts it.

Flow
----
    window.request(path) ──▶ QThreadPool worker: QImageReader.read() ──signal──▶ window (UI thread)
                                                                       (queued across threads by Qt)

Each request gets an id. If you press Enter twice quickly, the result of the older request arrives late
and is ignored because its id is no longer the latest; without this, an old photo could replace a newer one.

A tiny LRU cache keeps the next photo decoded ahead of time (prefetch), so Enter usually shows the next
photo instantly. Each decoded photo is ~50 MB in RAM (3072 x 4096 x 4 bytes), so the cache holds 3 at most.
"""
from collections import OrderedDict

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal
from PySide6.QtGui import QImageReader

CACHE_SIZE = 3


class _Decode(QRunnable):
    """One decode job. Runs on a pool thread; reports back through the loader's signal."""

    def __init__(self, loader, request_id, path):
        super().__init__()
        self.loader, self.request_id, self.path = loader, request_id, path

    def run(self):
        reader = QImageReader(str(self.path))
        reader.setAutoTransform(True)   # honour EXIF rotation, as Ultralytics does when training
        image = reader.read()
        try:
            self.loader._done.emit(self.request_id, str(self.path), image, reader.errorString())
        except RuntimeError:
            pass   # the window closed while we were decoding (e.g. a prefetch); nobody needs the result


class ImageLoader(QObject):
    """Decodes photos on a thread pool; only the newest request's image is emitted."""
    loaded = Signal(str, object)          # (str(path), QImage) for the latest request only
    failed = Signal(str, str)             # (str(path), error message)
    _done = Signal(int, str, object, str) # internal: worker → loader, delivered on the UI thread

    def __init__(self, parent=None):
        super().__init__(parent)
        self.pool = QThreadPool.globalInstance()
        self.cache = OrderedDict()         # str(path) → QImage, most recent last
        self.latest = 0                    # id of the request the window is waiting for
        self.next_id = 0
        self._done.connect(self._on_done)

    def request(self, path):
        """Ask for a photo to show. Served from cache at once if it was prefetched."""
        self.next_id += 1
        self.latest = self.next_id
        key = str(path)
        if key in self.cache:
            self.cache.move_to_end(key)
            self.loaded.emit(key, self.cache[key])
            return
        self.pool.start(_Decode(self, self.latest, path))

    def prefetch(self, path):
        """Decode a photo we will probably need next, without showing it."""
        if str(path) not in self.cache:
            self.next_id += 1
            self.pool.start(_Decode(self, self.next_id, path))

    def _on_done(self, request_id, key, image, error):
        if image.isNull():
            if request_id == self.latest:
                self.failed.emit(key, error)
            return
        self.cache[key] = image
        self.cache.move_to_end(key)
        while len(self.cache) > CACHE_SIZE:
            self.cache.popitem(last=False)   # drop the least recently used photo to cap RAM
        if request_id == self.latest:
            self.loaded.emit(key, image)
