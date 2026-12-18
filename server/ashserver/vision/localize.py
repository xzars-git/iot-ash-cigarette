"""Localization: where is the ash relative to the robot? The robot is the reference (plan, section 1a).

Where it sits
-------------
    webcam frame ──▶ MarkerFinder.find ──▶ MarkerPose (marker on the robot's roof, in camera coordinates)
    ash pixel    ──▶ desk_point(pixel, pose) ──▶ (forward_mm, left_mm) from the robot ──▶ steer ──▶ cmd/goto

How: the marker's printed size is known, so solvePnP gives its position and tilt from any camera position;
no markers on the desk and no re-measuring when the webcam moves. The marker lies flat on the roof, so the
desk is the marker's plane moved down by the roof height. A pixel is a ray from the camera; where that ray
meets the desk plane is the point on the desk.

Marker frame (as printed, arrow side = robot front): x to the marker's right, y to its top = robot forward,
z up out of the paper. So robot left = -x. Units: millimetres inside, centimetres only in steer().
"""
import json
import math
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

MARKER_ID = 7
MARKER_MM = 80.0
DICTIONARY = cv2.aruco.DICT_4X4_50


@dataclass(frozen=True)
class Calibration:
    """The webcam's lens, from tools/calibrate.py. Valid only for frames of image_size (width, height)."""
    camera_matrix: np.ndarray
    dist_coeffs: np.ndarray
    image_size: tuple

    @classmethod
    def load(cls, path):
        """Read server/calibration/<name>.json."""
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(np.array(data["camera_matrix"]), np.array(data["dist_coeffs"]), tuple(data["image_size"]))

    def check(self, frame):
        """Raise when the frame's size differs from the calibration's: the lens numbers would silently be wrong."""
        size = (frame.shape[1], frame.shape[0])
        if size != self.image_size:
            raise ValueError(f"frame is {size}, calibration is for {self.image_size}: calibrate this resolution")


@dataclass(frozen=True)
class MarkerPose:
    """Marker frame → camera frame: a point p in the marker frame is at R @ p + tvec in the camera frame (mm)."""
    rvec: np.ndarray
    tvec: np.ndarray


class MarkerFinder:
    """Finds the robot's marker in a frame and measures its pose."""

    def __init__(self, calibration, marker_id=MARKER_ID, marker_mm=MARKER_MM):
        self.calibration, self.marker_id = calibration, marker_id
        half = marker_mm / 2
        # ArUco corner order: top-left, top-right, bottom-right, bottom-left (as printed); the order IPPE_SQUARE needs
        self.corners_mm = np.array([[-half, half, 0], [half, half, 0], [half, -half, 0], [-half, -half, 0]],
                                   np.float32)
        params = cv2.aruco.DetectorParameters()
        params.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX   # sub-pixel corners: steadier pose
        self.detector = cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(DICTIONARY), params)

    def find(self, frame):
        """→ MarkerPose of our marker, or None when it is not in the frame (hidden, blurred, out of view)."""
        self.calibration.check(frame)
        gray = frame if frame.ndim == 2 else cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        corners, ids, _ = self.detector.detectMarkers(gray)
        if ids is None or self.marker_id not in ids.ravel():
            return None
        found = corners[list(ids.ravel()).index(self.marker_id)].reshape(4, 2)
        ok, rvec, tvec = cv2.solvePnP(self.corners_mm, found, self.calibration.camera_matrix,
                                      self.calibration.dist_coeffs, flags=cv2.SOLVEPNP_IPPE_SQUARE)
        return MarkerPose(rvec.ravel(), tvec.ravel()) if ok else None


def desk_point(pixel, pose, calibration, roof_height_mm, marker_offset_mm=(0.0, 0.0)):
    """Where a pixel (e.g. the bottom centre of an ash box) lies on the desk, from the robot.
    roof_height_mm: marker height above the desk. marker_offset_mm: (forward, left) of the marker from the
    robot's turning centre, a calibration knob measured on the real robot.
    → (forward_mm, left_mm), or None when the pixel's ray never reaches the desk (above the horizon)."""
    normalized = cv2.undistortPoints(np.array([[pixel]], np.float64), calibration.camera_matrix,
                                     calibration.dist_coeffs).reshape(2)
    rotation, _ = cv2.Rodrigues(pose.rvec)
    camera_in_marker = -rotation.T @ pose.tvec                      # camera position in the marker frame
    ray = rotation.T @ np.array([normalized[0], normalized[1], 1.0])
    if abs(ray[2]) < 1e-9:
        return None
    reach = (-roof_height_mm - camera_in_marker[2]) / ray[2]        # how far along the ray the desk plane is
    if reach <= 0:
        return None
    x, y, _ = camera_in_marker + reach * ray
    return float(y - marker_offset_mm[0]), float(-x - marker_offset_mm[1])


def steer(forward_mm, left_mm):
    """Turn-then-drive for a point on the desk → (turn_deg, dist_cm). turn_deg > 0 turns left (counter-clockwise
    seen from above), as in the cmd/goto contract."""
    return math.degrees(math.atan2(left_mm, forward_mm)), math.hypot(forward_mm, left_mm) / 10
