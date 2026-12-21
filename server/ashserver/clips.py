"""Gas clips: a few seconds of video that a sensor node records around a gas alarm, so you can replay who was there.

Where it sits
-------------
    firmware/iot-ash (camera ring buffer) ──HTTP POST /api/clips──▶ api/routes ──▶ check_clip ──▶ Store.add_clip (SQLite)
    web app (Records, "Gas replays") ──GET /api/clips, /api/clips/{id}/data──▶ the player in the browser

The wire format (the same bytes are stored and served, the server never decodes the pictures): a sequence of frames, each
    [4 bytes, little-endian: length of the JPEG] [the JPEG bytes, from FFD8 to FFD9]
The board sends JPEG frames straight from its camera, at a fixed rate (`fps`), oldest first. `trigger_frame` is the index of the
frame in which the gas alarm went off: the frames before it show what happened just before the sensor reacted, which is the point.
Why not a video file: a browser cannot play a motion-JPEG container, and turning the frames into H.264 needs a transcoder the
server does not have. The browser draws the frames itself (web/src/components/ClipPlayer.tsx), which also gives pause and scrubbing.
"""
MAX_FRAMES = 200                   # a 5 s clip at 10 fps is 50 frames; this is the limit for a mistake or an attack
MAX_CLIP_BYTES = 12 * 1024 * 1024  # 50 VGA frames are about 1.5 MB: 12 MB is a very generous cap
KEEP_CLIPS = 50                    # the newest clips kept in the database (about 2 MB each): older ones are deleted


class ClipError(ValueError):
    """The body is not a clip; the message says why (it goes back to the board as the HTTP error)."""


def check_clip(body):
    """Validate the wire format of a clip → its number of frames. Raises ClipError. Only the framing and the JPEG
    start and end markers are checked, not that every picture decodes: that is the browser's job, and a bad frame
    there only skips one picture."""
    position, frames = 0, 0
    while position < len(body):
        if position + 4 > len(body):
            raise ClipError(f"frame {frames}: the length is cut off")
        size = int.from_bytes(body[position:position + 4], "little")
        position += 4
        if size < 4 or position + size > len(body):
            raise ClipError(f"frame {frames}: its length ({size}) does not fit in the body")
        frame = body[position:position + size]
        if frame[:2] != b"\xff\xd8" or frame[-2:] != b"\xff\xd9":
            raise ClipError(f"frame {frames} is not a JPEG (it must start with FFD8 and end with FFD9)")
        position += size
        frames += 1
        if frames > MAX_FRAMES:
            raise ClipError(f"more than {MAX_FRAMES} frames")
    if frames == 0:
        raise ClipError("no frames")
    return frames
