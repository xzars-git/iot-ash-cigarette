"""Make the two sheets Phase 5 needs on paper: a chessboard (lens calibration) and ArUco marker ID 7 (robot roof).

Where it sits
-------------
    print_targets.py ─▶ print/chessboard_A4.pdf  ─▶ printed, taped flat ─▶ ~20 webcam photos ─▶ lens calibration
                    └▶ print/aruco_id7_A4.pdf   ─▶ printed, cut out, on the robot's roof ─▶ solvePnP (robot pose)

Why sizes in millimetres matter: calibration and solvePnP turn pixels into centimetres using the printed size.
If the printer scales the page ("fit to page"), every distance the robot measures is off by the same factor.
So each sheet carries a 100 mm check line: measure it with a ruler after printing; it must read 100 mm.

Usage (from the repo root):  python localization/print_targets.py      (writes PDF + PNG preview per sheet)
"""
from pathlib import Path

import cv2
import matplotlib

matplotlib.use("Agg")   # files only, no window
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

OUT = Path(__file__).parent / "print"
MM_PER_INCH = 25.4
A4 = (297, 210)   # landscape, mm

# Chessboard: 10 x 7 squares = 9 x 6 inner corners (OpenCV finds the inner corners). 25 mm squares fill most of
# an A4 page but leave a white margin, which findChessboardCorners needs to see the outer corners.
SQUARES = (10, 7)
SQUARE_MM = 25

# ArUco: the plan says ID 7, 8 x 8 cm. DICT_4X4_50: big 4x4 cells stay readable from the webcam ~1 m away,
# and 50 IDs are plenty for one robot.
ARUCO_DICT = cv2.aruco.DICT_4X4_50
ARUCO_ID = 7
ARUCO_MM = 80
QUIET_MM = 10   # white border around the marker: the detector needs it to find the black outline


def new_page(size_mm):
    """A page whose axes are in millimetres from the bottom-left corner, edge to edge."""
    w, h = size_mm
    fig = plt.figure(figsize=(w / MM_PER_INCH, h / MM_PER_INCH))
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_xlim(0, w)
    ax.set_ylim(0, h)
    ax.set_aspect("equal")
    ax.axis("off")
    return fig, ax


def check_line(ax, x, y):
    """A 100 mm line with end ticks: measure it after printing to prove the printer did not scale."""
    ax.plot([x, x + 100], [y, y], color="black", linewidth=0.8)
    for end in (x, x + 100):
        ax.plot([end, end], [y - 2, y + 2], color="black", linewidth=0.8)
    ax.text(x + 50, y + 3, "this line must measure 100 mm", ha="center", va="bottom", fontsize=8)


def chessboard():
    """Landscape A4 with a 10 x 7 board of 25 mm squares, centred, plus the check line and a short note."""
    fig, ax = new_page(A4)
    cols, rows = SQUARES
    board_w, board_h = cols * SQUARE_MM, rows * SQUARE_MM
    x0, y0 = (A4[0] - board_w) / 2, (A4[1] - board_h) / 2 + 6   # nudged up to leave room for the note
    for r in range(rows):
        for c in range(cols):
            if (r + c) % 2 == 0:
                ax.add_patch(Rectangle((x0 + c * SQUARE_MM, y0 + r * SQUARE_MM), SQUARE_MM, SQUARE_MM,
                                       facecolor="black", edgecolor="none"))
    ax.text(x0, y0 - 6, f"Chessboard {cols} x {rows} squares, {SQUARE_MM} mm, inner corners {cols - 1} x {rows - 1}"
            "   |   print at 100 % (actual size), tape flat on cardboard", fontsize=8, va="top")
    check_line(ax, A4[0] - 23 - 100, 8)
    return fig


def aruco():
    """Portrait A4: the marker with its white border, a cut line, the label and the check line."""
    size = (A4[1], A4[0])   # portrait
    fig, ax = new_page(size)
    pixels = 400   # drawn as a sharp image; 4x4 cells + border = 6 cells, so 400 px is plenty
    marker = cv2.aruco.generateImageMarker(cv2.aruco.getPredefinedDictionary(ARUCO_DICT), ARUCO_ID, pixels)
    x0, y0 = (size[0] - ARUCO_MM) / 2, size[1] - 40 - ARUCO_MM
    ax.imshow(marker, cmap="gray", vmin=0, vmax=255, interpolation="nearest",
              extent=(x0, x0 + ARUCO_MM, y0, y0 + ARUCO_MM))
    cut = ARUCO_MM + 2 * QUIET_MM
    ax.add_patch(Rectangle((x0 - QUIET_MM, y0 - QUIET_MM), cut, cut, fill=False, linestyle=(0, (3, 3)),
                           linewidth=0.6, edgecolor="#888888"))
    ax.text(size[0] / 2, y0 - QUIET_MM - 5, f"cut on the dashed line ({cut} mm): keep the {QUIET_MM} mm white border",
            ha="center", va="top", fontsize=8)
    ax.text(size[0] / 2, y0 + ARUCO_MM + QUIET_MM + 5, f"ArUco DICT_4X4_50  ID {ARUCO_ID}  black square = {ARUCO_MM} mm",
            ha="center", va="bottom", fontsize=9)
    ax.text(size[0] / 2, y0 - QUIET_MM - 12, "matte paper, glue flat on the robot roof, arrow side = robot front",
            ha="center", va="top", fontsize=8)
    ax.annotate("", xy=(size[0] / 2, y0 + ARUCO_MM + QUIET_MM + 18), xytext=(size[0] / 2, y0 + ARUCO_MM + QUIET_MM + 10),
                arrowprops={"arrowstyle": "->", "linewidth": 0.8})
    check_line(ax, (size[0] - 100) / 2, 20)
    return fig


def main():
    """Write both sheets as PDF (to print) and PNG at 300 dpi (to preview and to check sizes)."""
    OUT.mkdir(exist_ok=True)
    for name, make in (("chessboard_A4", chessboard), ("aruco_id7_A4", aruco)):
        fig = make()
        fig.savefig(OUT / f"{name}.pdf")
        fig.savefig(OUT / f"{name}.png", dpi=300)
        plt.close(fig)
        print(f"wrote {OUT / name}.pdf and .png")


if __name__ == "__main__":
    main()
