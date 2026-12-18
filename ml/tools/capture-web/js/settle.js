/**
 * settle.js: decides when auto mode saves a photo. Pure logic, no DOM, unit-tested in node.
 *
 * Where it sits:  camera.js frame ─▶ main.js draws it small + blurred ─▶ toGray ─▶
 *                 SettleDetector.update(gray, seconds) ─▶ true = save the full-size frame.
 *
 * Why "settled": you drop ash and pull your hand away; once the picture has been still for
 * stillS seconds and differs from the last saved photo, it is saved once. Each new desk setup
 * gives exactly one sharp photo with no hand in it.
 */

/** Grey levels. Sensor noise after the blur stays below this; a dark speck on wood does not. */
export const PIXEL_DELTA = 25;

/**
 * Share of pixels (0..1) that differ by more than PIXEL_DELTA between two grey images.
 * A share, not a mean difference: a few dark specks barely move the mean but do flip pixels.
 */
export function changeFraction(a, b) {
  let changed = 0;
  for (let i = 0; i < a.length; i++) if (Math.abs(a[i] - b[i]) > PIXEL_DELTA) changed++;
  return changed / a.length;
}

/** RGBA bytes (ImageData.data) → one grey byte per pixel, using the Rec. 601 luma weights. */
export function toGray(rgba) {
  const gray = new Uint8Array(rgba.length / 4);
  for (let i = 0, p = 0; p < gray.length; i += 4, p++)
    gray[p] = (rgba[i] * 77 + rgba[i + 1] * 150 + rgba[i + 2] * 29) >> 8;   // weights sum to 256
  return gray;
}

/**
 * Settled = frame-to-frame change stayed at or below `motion` for `stillS` seconds, and the
 * frame differs from the last saved one by at least `minChange`. Change above `motion` means
 * something is moving (a hand) and restarts the still timer. The three numbers are calibration
 * knobs: real light flickers and real sensors add noise, so they are tuned on the desk.
 */
export class SettleDetector {
  constructor({ stillS, minChange, motion }) {
    Object.assign(this, { stillS, minChange, motion });
    this.previous = this.lastSaved = null;
    this.stillSince = 0;
    this.motionNow = this.changeNow = this.progress = 0;   // live readings for the meters
  }

  /** Feed one grey frame taken at `now` seconds. Returns true if this frame should be saved. */
  update(gray, now) {
    this.motionNow = this.previous ? changeFraction(gray, this.previous) : 1;
    this.previous = gray;
    if (this.motionNow > this.motion) {
      this.stillSince = now;
      this.progress = 0;
      return false;
    }
    this.changeNow = this.lastSaved ? changeFraction(gray, this.lastSaved) : 1;
    this.progress = Math.min((now - this.stillSince) / this.stillS, 1);
    if (this.progress < 1 || this.changeNow < this.minChange) return false;
    this.lastSaved = gray;
    return true;
  }

  /** A manual save counts too, so auto mode does not save the same scene again. */
  markSaved(gray) {
    this.lastSaved = gray;
  }
}
