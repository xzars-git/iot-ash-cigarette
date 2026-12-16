"""YOLO label text: the training-facing export format. Pure functions, unit-tested.

Format written (YOLO segmentation, one object per line, coordinates normalized 0..1):

    <class> x1 y1 x2 y2 ... xn yn

Why segmentation rows even for a detection model: Ultralytics turns polygon rows into boxes when it
loads a detection dataset (`ultralytics/data/utils.py`, v8.4.41, lines 220-223, `segments2boxes`).
So one label file serves both `yolo detect` and `yolo segment`.

Why never mix in 5-value box rows: that same loader treats a file as polygons if ANY row is longer
than 6 values, and would then read a box row `cx cy w h` as two points. Old box rows are therefore
only read here (for labels made with the first Tkinter tool), never written.
"""


def to_yolo_text(polygons):
    """polygons: [(class_id, [(x, y), ...]), ...] in 0..1 → file text. Shapes with < 3 points are
    skipped because a polygon needs an area; writing them would create invalid training rows."""
    lines = []
    for cls, points in polygons:
        if len(points) >= 3:
            coords = " ".join(f"{_clamp01(x):.6f} {_clamp01(y):.6f}" for x, y in points)
            lines.append(f"{cls} {coords}\n")
    return "".join(lines)


def parse_yolo_text(text):
    """File text → [(class_id, [(x, y), ...]), ...]. Accepts polygon rows and legacy box rows."""
    polygons = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) == 5:
            polygons.append((int(parts[0]), _box_row_to_corners(*map(float, parts[1:]))))
        elif len(parts) >= 7 and len(parts) % 2 == 1:
            values = list(map(float, parts[1:]))
            polygons.append((int(parts[0]), list(zip(values[0::2], values[1::2]))))
    return polygons


def _box_row_to_corners(cx, cy, w, h):
    """YOLO box (center, size) → 4 corners, clockwise from top-left."""
    x1, y1, x2, y2 = cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2
    return [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]


def _clamp01(v):
    """Labels must stay inside the image; a dragged handle can push a curve slightly outside."""
    return min(max(v, 0.0), 1.0)
