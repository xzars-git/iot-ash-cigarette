"""Pictures that are not the live webcam frame: reading an uploaded photo safely, and drawing ash outlines on a picture.

Where it sits
-------------
    phone photo (JPEG bytes) ──▶ decode_photo ──▶ VisionService.check_photo ──▶ the ash model ──▶ annotated_jpeg ──▶ PhotoCheck
    webcam frame + last outlines ──▶ annotated_jpeg ──▶ Vision.frame_jpeg (the Live picture)

Why one drawing function for both: the Live picture and the phone check must show ash in the same colour and line.
Why the checks in decode_photo: the bytes come from the network. A small file can still declare a picture of billions of pixels,
so the size is read from the file header first and the picture is decoded only when it is a sane size. A photo too small to
hold a few centimetres of ash would only give a confident "no ash".
"""
from dataclasses import dataclass
from io import BytesIO

import cv2
import numpy as np
from PIL import Image, UnidentifiedImageError

MAX_BYTES = 8 * 1024 * 1024   # a 12 MP phone JPEG is 3-6 MB; the app sends 1920 px (~0.5 MB)
MAX_PIXELS = 50_000_000       # a 50 MP phone photo decodes to 150 MB (3 bytes a pixel) and is accepted; more is refused unread
MIN_SIDE = 320                # px: smaller than this holds no usable desk
SHOWN_WIDTH = 960             # the picture sent back: a quarter of a 1080p frame, enough to see the outlines on a phone
OUTLINE_BGR = (61, 138, 255)  # the app's ember accent
UNREADABLE = "not a readable JPEG or PNG photo"


class PhotoError(Exception):
    """A photo that cannot be checked, with the HTTP status that says why: 400 unreadable or too small, 413 too big."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


@dataclass(frozen=True)
class PhotoCheck:
    """What a checked photo shows: ash patches found, the best confidence (None when none), the photo with them outlined."""
    patches: int
    best_conf: float | None
    jpeg: bytes


def _size(data):
    """(width, height) from the file header alone: no pixel is decoded, so a decompression bomb costs nothing here."""
    try:
        with Image.open(BytesIO(data)) as picture:
            return picture.size
    except Image.DecompressionBombError:   # Pillow's own limit (about 180 MP): far past ours
        raise PhotoError(413, "photo has too many pixels") from None
    except (UnidentifiedImageError, OSError, ValueError):
        raise PhotoError(400, UNREADABLE) from None


def decode_photo(data):
    """JPEG or PNG bytes → a BGR picture. Raises PhotoError when it is too big, unreadable, or too small.
    OpenCV applies the photo's EXIF rotation, so a phone held upright arrives upright."""
    if len(data) > MAX_BYTES:
        raise PhotoError(413, f"photo is bigger than {MAX_BYTES // (1024 * 1024)} MB")
    width, height = _size(data)
    if min(width, height) < MIN_SIDE:
        raise PhotoError(400, f"photo is too small ({width}x{height}): at least {MIN_SIDE} px on each side")
    if width * height > MAX_PIXELS:
        raise PhotoError(413, f"photo has {width * height // 1_000_000} megapixels: at most {MAX_PIXELS // 1_000_000}")
    frame = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if frame is None:   # a file whose header is fine and whose body is not
        raise PhotoError(400, UNREADABLE)
    return frame


def annotated_jpeg(frame, patches, width=None):
    """A JPEG of the picture with each patch's outline drawn, scaled down to `width` px when that is smaller than the
    picture. Draws on a copy (the camera's reader thread owns the original). None if encoding fails.
    patches: [(outline points in pixels, confidence)]."""
    frame = frame.copy()
    for points, _conf in patches:
        cv2.polylines(frame, [np.int32(points)], True, OUTLINE_BGR, 3)
    if width and width < frame.shape[1]:
        height = round(frame.shape[0] * width / frame.shape[1])
        frame = cv2.resize(frame, (width, height), interpolation=cv2.INTER_AREA)   # AREA: no aliasing
    ok, jpeg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 75])
    return jpeg.tobytes() if ok else None
