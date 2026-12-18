"""Synthetic camera for tests: draws a flat printed target (chessboard, ArUco) as a camera with a known lens and
a known pose would see it. The tests then check that calibration and localization recover those known numbers.

Plane coordinates are millimetres with the texture centred on the origin: x right, y towards the texture's top,
z out of the paper (towards the camera). That is the marker frame used by ashserver.vision.localize.
"""
import cv2
import numpy as np

SIZE = (1280, 720)
K = np.array([[1000.0, 0, 640], [0, 1000.0, 360], [0, 0, 1]])
NO_DISTORTION = np.zeros(5)
# paper facing the camera: plane x → camera x, plane y → camera -y (up in the picture), plane z → towards the camera
FACING = np.diag([1.0, -1.0, -1.0])


def pose(tilt_x_deg=0.0, tilt_y_deg=0.0, spin_deg=0.0, offset_mm=(0.0, 0.0), distance_mm=600.0):
    """(rvec, tvec) of a plane at distance_mm in front of the camera, tilted about its x / y axes and spun
    about its normal, with its centre shifted by offset_mm (camera x right, y down)."""
    tilt, _ = cv2.Rodrigues(np.radians([tilt_x_deg, tilt_y_deg, spin_deg]))
    rvec, _ = cv2.Rodrigues(FACING @ tilt)
    return rvec.ravel(), np.array([offset_mm[0], offset_mm[1], distance_mm], float)


def render(texture, mm_per_px, rvec, tvec, background=150):
    """texture (grey image) drawn on the plane, seen by camera K at pose (rvec, tvec) → grey picture of SIZE."""
    h, w = texture.shape[:2]
    to_plane = np.array([[mm_per_px, 0, -w / 2 * mm_per_px],    # texture pixel → plane mm, image y flips to plane y
                         [0, -mm_per_px, h / 2 * mm_per_px],
                         [0, 0, 1]])
    rotation, _ = cv2.Rodrigues(np.asarray(rvec, float))
    plane_to_image = K @ np.column_stack([rotation[:, 0], rotation[:, 1], tvec])   # homography of the z = 0 plane
    return cv2.warpPerspective(texture, plane_to_image @ to_plane, SIZE, flags=cv2.INTER_AREA,
                               borderValue=background)


def chessboard_texture(squares=(10, 7), square_mm=25, px_per_mm=4, margin_squares=1):
    """The printed calibration board (white margin of one square) as a texture → (image, mm_per_px)."""
    cols, rows = squares[0] + 2 * margin_squares, squares[1] + 2 * margin_squares
    side = square_mm * px_per_mm
    image = np.full((rows * side, cols * side), 255, np.uint8)
    for r in range(squares[1]):
        for c in range(squares[0]):
            if (r + c) % 2 == 0:
                y, x = (r + margin_squares) * side, (c + margin_squares) * side
                image[y:y + side, x:x + side] = 0
    return image, 1 / px_per_mm


def marker_texture(marker_id=7, marker_mm=80, quiet_mm=10, px_per_mm=4):
    """The printed ArUco marker with its white border, as a texture → (image, mm_per_px)."""
    side = marker_mm * px_per_mm
    marker = cv2.aruco.generateImageMarker(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50), marker_id, side)
    return cv2.copyMakeBorder(marker, *[quiet_mm * px_per_mm] * 4, cv2.BORDER_CONSTANT, value=255), 1 / px_per_mm
