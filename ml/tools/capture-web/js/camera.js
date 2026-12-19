/**
 * camera.js: find the cameras, open one at its largest size, and describe it (webcamtests style).
 *
 * Where it sits:  main.js ─▶ listCameras() ─▶ ui.js camera list
 *                 main.js ─▶ openCamera(id) ─▶ <video> preview + describe() ─▶ ui.js facts
 *                 every video frame ─▶ FpsMeter.tick ─▶ measured fps in the facts
 *
 * Why the browser and not OpenCV: the browser names each camera ("Integrated Camera",
 * "Logitech C920"), while OpenCV only numbers them, so on a laptop with two cameras it is a guess.
 */

const REQUEST = { width: { ideal: 3840 }, height: { ideal: 2160 } };   // drivers fall back to their max

/** All video inputs with real names. Names stay empty until the page has camera permission once,
 *  so only then a short probe stream asks for it. Skipping the probe otherwise matters on Windows,
 *  where opening a camera that is already in use can fail. */
export async function listCameras() {
  const videoInputs = async () => (await navigator.mediaDevices.enumerateDevices()).filter((d) => d.kind === "videoinput");
  const cameras = await videoInputs();
  if (cameras.length && cameras.every((c) => c.label)) return cameras;
  const probe = await navigator.mediaDevices.getUserMedia({ video: true });
  probe.getTracks().forEach((track) => track.stop());
  return videoInputs();
}

/** Open one camera. size = "largest" (the largest it supports) or { width, height } (exactly that
 *  size, for the calibration modes; the browser throws OverconstrainedError if the camera has no such
 *  mode, so a calibration photo can never be taken at the wrong size). Returns { stream, track }.
 *  Auto exposure and autofocus stay on, as the robot will run them: locked settings would make nicer
 *  photos than the robot will really see. */
export async function openCamera(deviceId, size = "largest") {
  const dimensions = size === "largest" ? REQUEST : { width: { exact: size.width }, height: { exact: size.height } };
  const stream = await navigator.mediaDevices.getUserMedia({
    video: { deviceId: { exact: deviceId }, ...dimensions },
  });
  return { stream, track: stream.getVideoTracks()[0] };
}

/** Stop every track so the camera light goes off and another camera can open. */
export function closeCamera(stream) {
  stream?.getTracks().forEach((track) => track.stop());
}

/** Facts about the open track: the size in use, the largest size and frame rate the driver
 *  offers, megapixels and aspect ratio. */
export function describe(track) {
  const s = track.getSettings();
  const caps = track.getCapabilities ? track.getCapabilities() : {};
  const gcd = (a, b) => (b ? gcd(b, a % b) : a);
  const d = gcd(s.width, s.height) || 1;
  return {
    size: `${s.width} × ${s.height}`,
    megapixels: ((s.width * s.height) / 1e6).toFixed(1),
    aspect: `${s.width / d}:${s.height / d}`,
    maxSize: caps.width ? `${caps.width.max} × ${caps.height.max}` : "not reported",
    maxFps: caps.frameRate ? Math.round(caps.frameRate.max) : "not reported",
  };
}

/** Frames per second over the last second, counted from real video frames, not the driver's promise. */
export class FpsMeter {
  constructor() {
    this.times = [];
  }

  /** Call once per video frame with a time in ms. Returns the current fps. */
  tick(nowMs) {
    this.times.push(nowMs);
    while (this.times[0] < nowMs - 1000) this.times.shift();
    return this.times.length;
  }
}
