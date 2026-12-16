"""Pure logic: no Qt, no file access. Everything here is unit-tested.

Every shape is a polygon in normalized image coordinates (0..1). A box is a 4-point polygon.
Labels are written in YOLO segmentation format, which detection training also reads
(Ultralytics converts polygon rows to boxes when it loads them).
"""
from dataclasses import dataclass, field


@dataclass
class Shape:
    cls: int
    points: list = field(default_factory=list)  # [(x, y), ...] normalized
    kind: str = "polygon"                         # "box" | "polygon" (UI hint only, not saved)


def box_points(x1, y1, x2, y2):
    """Corners in any order → clamped clockwise 4 points, or None if degenerate."""
    x1, x2 = sorted((clamp01(x1), clamp01(x2)))
    y1, y2 = sorted((clamp01(y1), clamp01(y2)))
    if x2 - x1 <= 0 or y2 - y1 <= 0:
        return None
    return [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]


def is_box(points):
    """True when 4 points form an axis-aligned rectangle (so the UI can edit it as a box)."""
    if len(points) != 4:
        return False
    xs, ys = {round(p[0], 6) for p in points}, {round(p[1], 6) for p in points}
    return len(xs) == 2 and len(ys) == 2


def clamp01(v):
    return min(max(v, 0.0), 1.0)


def to_yolo_text(shapes):
    lines = []
    for s in shapes:
        if len(s.points) >= 3:
            coords = " ".join(f"{clamp01(x):.6f} {clamp01(y):.6f}" for x, y in s.points)
            lines.append(f"{s.cls} {coords}\n")
    return "".join(lines)


def parse_yolo_text(text):
    """Reads polygon rows; also accepts old 5-value box rows and turns them into 4 points."""
    shapes = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) == 5:
            _, cx, cy, w, h = map(float, parts)
            pts = box_points(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
            if pts:
                shapes.append(Shape(int(parts[0]), pts, "box"))
        elif len(parts) >= 7 and len(parts) % 2 == 1:
            vals = list(map(float, parts[1:]))
            pts = list(zip(vals[0::2], vals[1::2]))
            shapes.append(Shape(int(parts[0]), pts, "box" if is_box(pts) else "polygon"))
    return shapes


def simplify(points, epsilon):
    """Ramer-Douglas-Peucker: drop points closer than epsilon to the line between their neighbours."""
    if len(points) < 3:
        return list(points)
    (x1, y1), (x2, y2) = points[0], points[-1]
    dx, dy = x2 - x1, y2 - y1
    norm = (dx * dx + dy * dy) ** 0.5
    best_i, best_d = 0, -1.0
    for i in range(1, len(points) - 1):
        px, py = points[i]
        d = abs(dy * px - dx * py + x2 * y1 - y2 * x1) / norm if norm else ((px - x1) ** 2 + (py - y1) ** 2) ** 0.5
        if d > best_d:
            best_i, best_d = i, d
    if best_d <= epsilon:
        return [points[0], points[-1]]
    return simplify(points[:best_i + 1], epsilon)[:-1] + simplify(points[best_i:], epsilon)
