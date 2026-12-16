"""Pure geometry for annotation shapes. No Qt, no files, fully unit-tested.

Where this sits
---------------
    store.py  ──loads/saves──▶  Path objects  ◀──edits──  canvas/ (Qt)
                                    │
                                    └─ flatten() ─▶ polygon points ─▶ yolo.py ─▶ labels/*.txt

A shape is a closed cubic Bezier path, the same model Adobe Illustrator and Figma use:
each Anchor is a point on the outline plus two handles. A corner anchor has its handles sitting
on the anchor itself, so the segments next to it are straight lines. YOLO can only store straight
polygons, so flatten() turns curves into points before saving.

The functions are unit-agnostic: the canvas passes image pixels, so tolerances like `tol` are in px.
"""
import copy
import math
from dataclasses import dataclass, field


@dataclass
class Anchor:
    """One point on a path outline.

    `in_*` is the handle that shapes the segment coming INTO this anchor, `out_*` the one going OUT.
    Handles are absolute coordinates (not offsets) so moving a handle is a plain assignment.
    `smooth=True` means the two handles mirror each other (Adobe "smooth point"); the editor keeps
    them collinear while you drag. A corner point has `smooth=False`.
    """
    x: float
    y: float
    in_x: float
    in_y: float
    out_x: float
    out_y: float
    smooth: bool = False

    @classmethod
    def corner(cls, x, y):
        """Anchor with no handles: both neighbouring segments are straight."""
        return cls(x, y, x, y, x, y, False)

    def has_handles(self):
        return (self.in_x, self.in_y, self.out_x, self.out_y) != (self.x, self.y, self.x, self.y)

    def translate(self, dx, dy):
        """Move the anchor together with its handles, so the curve shape around it is kept."""
        self.x, self.y = self.x + dx, self.y + dy
        self.in_x, self.in_y = self.in_x + dx, self.in_y + dy
        self.out_x, self.out_y = self.out_x + dx, self.out_y + dy

    def set_out_mirrored(self, hx, hy):
        """Set the out handle and mirror it to the in handle (what a click-drag with the pen does)."""
        self.out_x, self.out_y = hx, hy
        self.in_x, self.in_y = 2 * self.x - hx, 2 * self.y - hy
        self.smooth = True


@dataclass
class Path:
    """A labeled closed outline. `cls` is the class index from model.json."""
    cls: int
    anchors: list = field(default_factory=list)

    def copy(self):
        return copy.deepcopy(self)


def segment(path, i):
    """The 4 control points of segment i (anchor i → anchor i+1, wrapping to close the path)."""
    a, b = path.anchors[i], path.anchors[(i + 1) % len(path.anchors)]
    return (a.x, a.y), (a.out_x, a.out_y), (b.in_x, b.in_y), (b.x, b.y)


def cubic_point(p0, p1, p2, p3, t):
    """Bernstein form of a cubic Bezier at parameter t in [0, 1]."""
    u = 1 - t
    a, b, c, d = u * u * u, 3 * u * u * t, 3 * u * t * t, t * t * t
    return (a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0],
            a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1])


def _lerp(p, q, t):
    return (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)


def split_cubic(p0, p1, p2, p3, t):
    """De Casteljau split at t. Returns (left, right) control points; together they draw the
    exact same curve, which is why inserting an anchor never changes the shape."""
    a, b, c = _lerp(p0, p1, t), _lerp(p1, p2, t), _lerp(p2, p3, t)
    d, e = _lerp(a, b, t), _lerp(b, c, t)
    m = _lerp(d, e, t)
    return (p0, a, d, m), (m, e, c, p3)


def insert_anchor(path, i, t):
    """Add an anchor on segment i at parameter t without changing the outline (Adobe "add anchor")."""
    left, right = split_cubic(*segment(path, i), t)
    a, b = path.anchors[i], path.anchors[(i + 1) % len(path.anchors)]
    a.out_x, a.out_y = left[1]
    b.in_x, b.in_y = right[2]
    mid = Anchor(left[3][0], left[3][1], left[2][0], left[2][1], right[1][0], right[1][1],
                 smooth=(left[2] != left[3]))
    path.anchors.insert(i + 1, mid)
    return i + 1


def closest_on_segment(path, i, q, samples=24):
    """(t, distance) of the point on segment i nearest to q. Sampling + one refinement pass is
    plenty for hit-testing at screen precision and avoids solving a 5th-degree polynomial."""
    seg = segment(path, i)
    best_t = min((k / samples for k in range(samples + 1)), key=lambda t: _dist(cubic_point(*seg, t), q))
    lo, hi = max(0.0, best_t - 1 / samples), min(1.0, best_t + 1 / samples)
    best_t = min((lo + (hi - lo) * k / 16 for k in range(17)), key=lambda t: _dist(cubic_point(*seg, t), q))
    return best_t, _dist(cubic_point(*seg, best_t), q)


def _dist(p, q):
    return math.hypot(p[0] - q[0], p[1] - q[1])


def flatten(path, tol=0.75):
    """Closed path → polygon points. Each curved segment is sampled densely, then RDP removes
    points that sit within `tol` of a straight line, so straight runs stay cheap and curves keep
    their shape. Straight segments add only their start point."""
    pts = []
    for i in range(len(path.anchors)):
        seg = segment(path, i)
        if seg[0] == seg[1] and seg[2] == seg[3]:
            pts.append(seg[0])
            continue
        hull = _dist(seg[0], seg[1]) + _dist(seg[1], seg[2]) + _dist(seg[2], seg[3])
        n = max(2, min(64, math.ceil(hull / 4)))  # ~1 sample per 4 px of control-polygon length
        pts.extend(cubic_point(*seg, k / n) for k in range(n))
    if len(pts) < 3:
        return pts
    closed = simplify(pts + [pts[0]], tol)
    return closed[:-1] if len(closed) > 3 else pts


def simplify(points, epsilon):
    """Ramer-Douglas-Peucker: drop points closer than epsilon to the line between kept neighbours.
    Iterative (explicit stack) so long outlines cannot hit Python's recursion limit."""
    if len(points) < 3:
        return list(points)
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        lo, hi = stack.pop()
        idx, far = _farthest(points, lo, hi)
        if far > epsilon:
            keep[idx] = True
            stack += [(lo, idx), (idx, hi)]
    return [p for p, k in zip(points, keep) if k]


def _farthest(points, lo, hi):
    """Index and distance of the point between lo and hi farthest from the chord lo→hi."""
    (x1, y1), (x2, y2) = points[lo], points[hi]
    dx, dy = x2 - x1, y2 - y1
    norm = math.hypot(dx, dy)
    best, best_d = lo, -1.0
    for i in range(lo + 1, hi):
        px, py = points[i]
        d = abs(dy * px - dx * py + x2 * y1 - y2 * x1) / norm if norm else math.hypot(px - x1, py - y1)
        if d > best_d:
            best, best_d = i, d
    return best, best_d


# ---------- hit-testing ----------
# The canvas only scales and pans (never rotates), so a screen distance is just a scene distance
# times the zoom. The view passes `radius` = HIT_PX / zoom, which keeps these functions Qt-free.

def anchor_at(path, q, radius):
    """Index of the anchor within `radius` of q (last one wins, matching paint order), or None."""
    hits = [i for i, a in enumerate(path.anchors) if _dist((a.x, a.y), q) <= radius]
    return hits[-1] if hits else None


def handle_at(path, q, radius):
    """(anchor index, "in" | "out") of a visible handle within `radius` of q, or None.
    Handles that sit on their anchor are invisible, so they are skipped."""
    for i, a in enumerate(path.anchors):
        for side, h in (("out", (a.out_x, a.out_y)), ("in", (a.in_x, a.in_y))):
            if h != (a.x, a.y) and _dist(h, q) <= radius:
                return i, side
    return None


def segment_at(path, q, radius):
    """(segment index, t) of the outline point nearest to q if within `radius`, else None."""
    best = None
    for i in range(len(path.anchors)):
        t, d = closest_on_segment(path, i, q)
        if d <= radius and (best is None or d < best[2]):
            best = (i, t, d)
    return best[:2] if best else None


def scaled(path, sx, sy):
    """Copy of the path with every coordinate scaled. Used to go between image pixels (canvas)
    and normalized 0..1 coordinates (files). A non-uniform scale is affine, and Bezier curves
    stay exact under affine maps, so no shape is lost."""
    out = path.copy()
    for a in out.anchors:
        a.x, a.in_x, a.out_x = a.x * sx, a.in_x * sx, a.out_x * sx
        a.y, a.in_y, a.out_y = a.y * sy, a.in_y * sy, a.out_y * sy
    return out
