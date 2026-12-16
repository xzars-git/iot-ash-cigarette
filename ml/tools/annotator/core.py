"""Pure logic: no tkinter, no file access. Everything here is unit-tested."""
from dataclasses import dataclass

MIN_BOX_PX = 4  # boxes smaller than this on screen are treated as mis-clicks


@dataclass
class Box:
    """YOLO box: class id + center/size, all normalized to 0..1."""
    cls: int
    cx: float
    cy: float
    w: float
    h: float

    def corners(self):
        return (self.cx - self.w / 2, self.cy - self.h / 2,
                self.cx + self.w / 2, self.cy + self.h / 2)

    def contains(self, nx, ny):
        x1, y1, x2, y2 = self.corners()
        return x1 <= nx <= x2 and y1 <= ny <= y2

    def moved(self, dnx, dny):
        half_w, half_h = self.w / 2, self.h / 2
        cx = min(max(self.cx + dnx, half_w), 1 - half_w)
        cy = min(max(self.cy + dny, half_h), 1 - half_h)
        return Box(self.cls, cx, cy, self.w, self.h)


def box_from_corners(cls, x1, y1, x2, y2):
    """Normalized corners in any order → clamped Box, or None if degenerate."""
    x1, x2 = sorted((min(max(x1, 0.0), 1.0), min(max(x2, 0.0), 1.0)))
    y1, y2 = sorted((min(max(y1, 0.0), 1.0), min(max(y2, 0.0), 1.0)))
    if x2 - x1 <= 0 or y2 - y1 <= 0:
        return None
    return Box(cls, (x1 + x2) / 2, (y1 + y2) / 2, x2 - x1, y2 - y1)


def to_yolo_text(boxes):
    return "".join(f"{b.cls} {b.cx:.6f} {b.cy:.6f} {b.w:.6f} {b.h:.6f}\n" for b in boxes)


def parse_yolo_text(text):
    boxes = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) == 5:
            boxes.append(Box(int(parts[0]), *map(float, parts[1:])))
    return boxes


@dataclass
class Viewport:
    """Maps image pixels to canvas pixels: canvas = offset + image * scale."""
    img_w: int
    img_h: int
    scale: float = 1.0
    off_x: float = 0.0
    off_y: float = 0.0

    def fit(self, canvas_w, canvas_h, margin=0.97):
        self.scale = min(canvas_w / self.img_w, canvas_h / self.img_h) * margin
        self.off_x = (canvas_w - self.img_w * self.scale) / 2
        self.off_y = (canvas_h - self.img_h * self.scale) / 2
        return self.scale

    def to_norm(self, x, y):
        return ((x - self.off_x) / (self.img_w * self.scale),
                (y - self.off_y) / (self.img_h * self.scale))

    def to_canvas(self, nx, ny):
        return (self.off_x + nx * self.img_w * self.scale,
                self.off_y + ny * self.img_h * self.scale)

    def zoom_at(self, x, y, factor, min_scale, max_scale):
        """Zoom keeping canvas point (x, y) over the same image point."""
        new = min(max(self.scale * factor, min_scale), max_scale)
        f = new / self.scale
        self.off_x = x - (x - self.off_x) * f
        self.off_y = y - (y - self.off_y) * f
        self.scale = new

    def pan(self, dx, dy):
        self.off_x += dx
        self.off_y += dy

    def visible_crop(self, canvas_w, canvas_h):
        """Image region on screen → ((left, top, right, bottom), (dest_x, dest_y), (dest_w, dest_h)),
        or None when the image is off screen. Lets the UI resize only what is visible."""
        left = max(0, int(-self.off_x / self.scale))
        top = max(0, int(-self.off_y / self.scale))
        right = min(self.img_w, int((canvas_w - self.off_x) / self.scale) + 1)
        bottom = min(self.img_h, int((canvas_h - self.off_y) / self.scale) + 1)
        if right <= left or bottom <= top:
            return None
        dest_w = max(1, round((right - left) * self.scale))
        dest_h = max(1, round((bottom - top) * self.scale))
        dest = (self.off_x + left * self.scale, self.off_y + top * self.scale)
        return (left, top, right, bottom), dest, (dest_w, dest_h)
