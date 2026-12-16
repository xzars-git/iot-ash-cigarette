"""Tkinter shell (humble view): draws state and forwards events. Math lives in core, files in store."""
import tkinter as tk
from tkinter import messagebox, ttk

from PIL import Image, ImageOps, ImageTk

from .core import MIN_BOX_PX, Viewport, box_from_corners
from .store import kept_images, label_path, list_models, load_labels, save_labels

COLORS = ["#ff4d4d", "#4dd2ff", "#ffd24d", "#7dff4d", "#ff4dff", "#ff9f4d", "#4d79ff", "#ffffff", "#a0a0a0"]
MAX_SCALE = 4.0  # 400 % of native pixels
HELP = ("Draw: left-drag   Move box: Ctrl+drag   Pan: right-drag   Zoom: wheel   Fit: F   "
        "Class: 1-9   N: mark reviewed + next   P: prev   Delete last: D   Clear: C   Quit: Q")


class AnnotatorApp:
    def __init__(self, root):
        self.root = root
        self.models = list_models()
        if not self.models:
            raise SystemExit("No ml/*/model.json found")
        self.model = None
        self.images, self.idx = [], -1
        self.img, self.photo, self.vp = None, None, None
        self.boxes, self.cls = [], 0
        self.drag_start, self.temp_rect, self.moving, self.pan_last = None, None, None, None
        self._build_ui()
        self._select_model(next((i for i, m in enumerate(self.models) if m.manifest.exists()), 0))

    # ---------- UI ----------
    def _build_ui(self):
        self.root.title("Ash Sweeper Annotator")
        self.root.geometry("1400x900")
        top = ttk.Frame(self.root, padding=6)
        top.pack(fill="x")
        ttk.Label(top, text="Model:").pack(side="left")
        self.model_var = tk.StringVar()
        combo = ttk.Combobox(top, textvariable=self.model_var, state="readonly", width=18,
                             values=[m.name for m in self.models])
        combo.pack(side="left", padx=4)
        combo.bind("<<ComboboxSelected>>", lambda e: self._select_model(combo.current()))
        self.purpose = ttk.Label(top, foreground="#666")
        self.purpose.pack(side="left", padx=8)
        self.stats = ttk.Label(top)
        self.stats.pack(side="right")
        self.cls_label = ttk.Label(top, font=("Segoe UI", 10, "bold"))
        self.cls_label.pack(side="right", padx=12)

        body = ttk.Frame(self.root)
        body.pack(fill="both", expand=True)
        self.listbox = tk.Listbox(body, width=34, font=("Consolas", 9), activestyle="none", exportselection=False)
        self.listbox.pack(side="left", fill="y")
        self.listbox.bind("<<ListboxSelect>>", lambda e: self.listbox.curselection()
                          and self._open(self.listbox.curselection()[0]))
        self.canvas = tk.Canvas(body, bg="#1e1e1e", highlightthickness=0, cursor="crosshair")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.info = ttk.Label(self.root, padding=4)
        self.info.pack(fill="x")
        ttk.Label(self.root, text=HELP, foreground="#666", padding=(4, 0, 4, 6)).pack(fill="x")

        c = self.canvas
        c.bind("<ButtonPress-1>", self._on_down)
        c.bind("<B1-Motion>", self._on_drag)
        c.bind("<ButtonRelease-1>", self._on_up)
        c.bind("<Control-ButtonPress-1>", self._on_move_start)
        c.bind("<Control-B1-Motion>", self._on_move)
        c.bind("<Control-ButtonRelease-1>", self._on_move_end)
        c.bind("<ButtonPress-3>", lambda e: setattr(self, "pan_last", (e.x, e.y)))
        c.bind("<B3-Motion>", self._on_pan)
        c.bind("<MouseWheel>", self._on_wheel)
        c.bind("<Configure>", lambda e: self._render())
        keys = {"n": self.next, "<Right>": self.next, "p": self.prev, "<Left>": self.prev,
                "d": self.delete_last, "c": self.clear, "f": self.fit, "q": self.quit}
        for key, fn in keys.items():
            self.root.bind(key if key.startswith("<") else f"<{key}>", lambda e, fn=fn: fn())
        for i in range(9):
            self.root.bind(str(i + 1), lambda e, i=i: self._set_class(i))
        self.root.protocol("WM_DELETE_WINDOW", self.quit)

    # ---------- model / image ----------
    # Edits save at once. Only N marks an untouched image as reviewed, so clicking
    # through the list never turns an unchecked photo into a false "no ash" label.
    def _select_model(self, i):
        self.model = self.models[i]
        self.model_var.set(self.model.name)
        self.purpose.config(text=self.model.purpose)
        self.images, self.idx, self.img = kept_images(self.model), -1, None
        self.listbox.delete(0, "end")
        for p in self.images:
            self.listbox.insert("end", self._row_text(p, load_labels(label_path(self.model, p))))
        self._set_class(0)
        self._update_stats()
        if self.images:
            self._open(self._first_unreviewed())
        else:
            self.canvas.delete("all")
            self.info.config(text="No images: run ml/tools/dedupe.py for this model first.")

    def _first_unreviewed(self):
        for i, p in enumerate(self.images):
            if not label_path(self.model, p).exists():
                return i
        return 0

    def _open(self, i):
        if i == self.idx or not 0 <= i < len(self.images):
            return
        self.idx = i
        path = self.images[i]
        self.img = ImageOps.exif_transpose(Image.open(path))
        self.img.load()
        loaded = load_labels(label_path(self.model, path))
        self.boxes = loaded or []
        self.vp = Viewport(*self.img.size)
        self.listbox.selection_clear(0, "end")
        self.listbox.selection_set(i)
        self.listbox.see(i)
        self.root.update_idletasks()
        self.fit()

    def _save(self):
        if self.img is None or self.idx < 0:
            return
        path = self.images[self.idx]
        save_labels(label_path(self.model, path), self.boxes)
        self.listbox.delete(self.idx)
        self.listbox.insert(self.idx, self._row_text(path, self.boxes))
        self.listbox.selection_set(self.idx)
        self._update_stats()

    def _row_text(self, path, boxes):
        icon = "  ." if boxes is None else ("  0" if not boxes else f"{len(boxes):>3}")
        return f"{icon}  {path.stem}"

    def _update_stats(self):
        done = sum(label_path(self.model, p).exists() for p in self.images)
        self.stats.config(text=f"Reviewed {done}/{len(self.images)}")

    def _set_class(self, i):
        if i < len(self.model.classes):
            self.cls = i
            self.cls_label.config(text=f"Class {i + 1}: {self.model.classes[i]}", foreground=COLORS[i])

    # ---------- drawing ----------
    def _render(self):
        c = self.canvas
        c.delete("all")
        if self.img is None:
            return
        crop = self.vp.visible_crop(c.winfo_width(), c.winfo_height())
        if crop:
            box, dest, size = crop
            region = self.img.resize(size, Image.Resampling.BILINEAR, box=box, reducing_gap=2.0)
            self.photo = ImageTk.PhotoImage(region)
            c.create_image(*dest, image=self.photo, anchor="nw")
        for n, b in enumerate(self.boxes):
            x1, y1, x2, y2 = b.corners()
            color = COLORS[b.cls % len(COLORS)]
            c.create_rectangle(*self.vp.to_canvas(x1, y1), *self.vp.to_canvas(x2, y2), outline=color, width=2)
            cx, cy = self.vp.to_canvas(x1, y1)
            c.create_text(cx, cy - 2, text=f"{n + 1}", fill=color, anchor="sw", font=("Segoe UI", 9, "bold"))
        self.info.config(text=f"{self.images[self.idx].name}   {self.idx + 1}/{len(self.images)}   "
                              f"{len(self.boxes)} boxes   zoom {self.vp.scale * 100:.0f}%")

    def fit(self):
        if self.img is not None:
            self.fit_scale = self.vp.fit(self.canvas.winfo_width(), self.canvas.winfo_height())
            self._render()

    # ---------- mouse ----------
    def _on_down(self, e):
        if self.img is not None:
            self.drag_start = (e.x, e.y)

    def _on_drag(self, e):
        if self.drag_start:
            self.canvas.delete("temp")
            self.canvas.create_rectangle(*self.drag_start, e.x, e.y, outline="#00ff00", dash=(4, 3), tags="temp")

    def _on_up(self, e):
        start, self.drag_start = self.drag_start, None
        self.canvas.delete("temp")
        if not start or abs(e.x - start[0]) < MIN_BOX_PX or abs(e.y - start[1]) < MIN_BOX_PX:
            return
        box = box_from_corners(self.cls, *self.vp.to_norm(*start), *self.vp.to_norm(e.x, e.y))
        if box:
            self.boxes.append(box)
            self._save()
            self._render()

    def _on_move_start(self, e):
        self.moving = None
        if self.vp is None:
            return
        nx, ny = self.vp.to_norm(e.x, e.y)
        for i in reversed(range(len(self.boxes))):
            if self.boxes[i].contains(nx, ny):
                self.moving = (i, nx, ny)
                return

    def _on_move(self, e):
        if self.moving:
            i, lx, ly = self.moving
            nx, ny = self.vp.to_norm(e.x, e.y)
            self.boxes[i] = self.boxes[i].moved(nx - lx, ny - ly)
            self.moving = (i, nx, ny)
            self._render()

    def _on_move_end(self, e):
        if self.moving:
            self.moving = None
            self._save()

    def _on_pan(self, e):
        if self.pan_last and self.vp:
            self.vp.pan(e.x - self.pan_last[0], e.y - self.pan_last[1])
            self.pan_last = (e.x, e.y)
            self._render()

    def _on_wheel(self, e):
        if self.vp:
            self.vp.zoom_at(e.x, e.y, 1.2 if e.delta > 0 else 1 / 1.2, self.fit_scale * 0.5, MAX_SCALE)
            self._render()

    # ---------- commands ----------
    def next(self):
        self._save()
        self._open(self.idx + 1)

    def prev(self):
        self._open(self.idx - 1)

    def delete_last(self):
        if self.boxes:
            self.boxes.pop()
            self._save()
            self._render()

    def clear(self):
        if self.boxes and messagebox.askyesno("Clear", "Delete all boxes on this image?"):
            self.boxes = []
            self._save()
            self._render()

    def quit(self):
        self.root.destroy()


def main():
    root = tk.Tk()
    AnnotatorApp(root)
    root.mainloop()
