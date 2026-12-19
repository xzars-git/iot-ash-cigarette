/**
 * main.js: the controller. Holds the state, runs the frame loop and wires the controls.
 *
 * Data flow:
 *   camera.js stream ─▶ <video> ─▶ every video frame: FpsMeter
 *                               └▶ every ANALYSIS_MS: small blurred copy ─▶ toGray ─▶ SettleDetector
 *                                     settled + auto on, or Space / shutter ─▶ save()
 *   save(): full-size frame ─▶ JPEG (q 0.95) ─▶ modes.js photoTarget ─▶ storage.js writeNew ─▶ repo folder on disk
 *   ui.js renders the meters, ring, status and contact strip from this state.
 *
 * Mode (Ash / Chessboard / ArUco, modes.js) decides the folder, the file name, the camera size and the
 * "new scene" default. Everything else (loop, settle check, saving) is the same for all three.
 *
 * The loop runs on the video's own frame clock (requestVideoFrameCallback), so analysis never
 * runs faster than the camera delivers and stops by itself when the camera does.
 */
import { SettleDetector, toGray } from "./settle.js";
import { FpsMeter, closeCamera, describe, listCameras, openCamera } from "./camera.js";
import { canWrite, folderAt, isValidSession, pickRepo, rememberedRepo, stamp, writeNew } from "./storage.js";
import { MODES, isValidSpot, photoTarget } from "./modes.js";
import { refreshSessionPanel, sessionName, wireSessionPanel } from "./session.js";
import * as ui from "./ui.js";

const MODEL = "ash-webcam";
const ANALYSIS_WIDTH = 480;   // a speck (~5-20 px at 1080p+) is still 1-5 px here; far fewer pixels to compare
const ANALYSIS_MS = 100;      // 10 checks a second is plenty to see a hand leave
const JPEG_QUALITY = 0.95;
const READY = "Ready. Press A to start auto save, or Space to save now.";
const $ = (id) => document.getElementById(id);

const state = { rawDirs: null, repo: null, cameras: [], stream: null, cameraId: null, loop: 0, mode: MODES.ash,
  auto: false, clean: false, saving: false, lastName: null, count: 0, lastAnalysis: 0, gray: null };
const detector = new SettleDetector({ stillS: 1.0, minChange: 0.001, motion: 0.01 });
const fps = new FpsMeter();
const small = document.createElement("canvas");
const smallContext = small.getContext("2d", { willReadFrequently: true });

/** Read the model's raw folders from model.json, the same file dedupe.py uses. */
async function loadModel() {
  try {
    const config = await (await fetch(`../../${MODEL}/model.json`)).json();
    state.rawDirs = config.raw_dirs;
  } catch {
    ui.setStatus("Cannot read model.json. Start the server in the repo folder: python -m http.server", "error");
  }
}

/** Choose the repo folder: reconnect the remembered one if possible, otherwise open the picker. */
async function chooseFolder() {
  try {
    const remembered = state.repo ? null : await rememberedRepo();   // "Change folder" always opens the picker
    state.repo = remembered && (await canWrite(remembered, true)) ? remembered : await pickRepo();
    ui.setFolder(state.repo.name, true);
    $("pick-folder").textContent = "Change folder";
    refreshSessionPanel();
    ui.setStatus(state.stream ? READY : "Folder set. Now pick a camera.");
  } catch (error) {
    if (error.name !== "AbortError") ui.setStatus(error.message, "error");
  }
}

/** Ask for camera permission once, list the cameras and reopen the one used last time. */
async function findCameras() {
  try {
    const cameras = (state.cameras = await listCameras());
    const last = localStorageGet("camera");
    const pick = cameras.find((c) => c.deviceId === (state.cameraId ?? last)) ?? cameras[0];
    ui.renderCameras(cameras, pick?.deviceId, selectCamera);
    if (!cameras.length) ui.setStatus("No camera found. Plug the webcam in and press Find cameras.", "error");
    else if (pick.deviceId !== state.cameraId) await selectCamera(pick.deviceId);
  } catch (error) {
    ui.setStatus(`Camera blocked: ${error.message}. Allow the camera in the address bar.`, "error");
  }
}

/** Switch the preview to one camera and restart the frame loop for it. */
async function selectCamera(deviceId) {
  const loop = ++state.loop;   // a newer pick wins: it ends this one and its frame loop
  ui.renderCameras(state.cameras, deviceId, selectCamera);
  setAuto(false, true);
  closeCamera(state.stream);
  state.stream = null;
  try {
    const { stream, track } = await openCamera(deviceId, state.mode.size);
    if (loop !== state.loop) return closeCamera(stream);
    Object.assign(state, { stream, cameraId: deviceId });
    const video = $("video");
    video.srcObject = stream;
    await video.play().catch((error) => {
      if (error.name !== "AbortError") throw error;   // AbortError = a newer pick replaced the source
    });
    if (loop !== state.loop) return;
    ui.renderFacts(describe(track));
    ui.setStageEmpty(false);
    localStorageSet("camera", deviceId);
    ui.setStatus(state.repo ? READY : "Preview on. Choose the repo folder to save photos.");
    video.requestVideoFrameCallback((now) => onFrame(now, loop));
  } catch (error) {
    if (loop !== state.loop) return;
    const { size } = state.mode;
    ui.setStatus(error.name === "OverconstrainedError"
      ? `This camera has no ${size.width} × ${size.height} mode. ${state.mode.label} photos must be at the server's resolution.`
      : `Could not open this camera: ${error.message}. Is another app using it?`, "error");
  }
}

/** Switch what we collect. Like a camera switch, it turns auto off; the camera reopens at the mode's
 *  size, so a calibration photo can never be taken at the wrong resolution. */
async function setMode(id) {
  if (!MODES[id] || state.mode.id === id) return;
  state.mode = MODES[id];
  detector.minChange = state.mode.minChange;
  $("min-change").value = String(state.mode.minChange);
  if (id !== "ash" && state.clean) toggle("clean");
  setAuto(false, true);
  ui.setMode(state.mode);
  localStorageSet("mode", id);
  refreshSessionPanel();
  if (state.cameraId) await selectCamera(state.cameraId);
  else ui.setStatus(`${state.mode.label} mode. Pick a camera to start.`);
}

/** Per video frame: count fps; every ANALYSIS_MS run the settle check. `loop` ends old loops. */
function onFrame(now, loop) {
  if (loop !== state.loop) return;
  const current = fps.tick(now);
  if (now - state.lastAnalysis >= ANALYSIS_MS) {
    state.lastAnalysis = now;
    ui.renderFacts({ fps: current });
    analyse(now / 1000);
  }
  $("video").requestVideoFrameCallback((next) => onFrame(next, loop));
}

/** Small blurred grey copy of the frame → detector; saves when auto is on and the scene settled.
 *  The blur keeps sensor noise from counting as change. */
function analyse(seconds) {
  const video = $("video");
  small.width = ANALYSIS_WIDTH;
  small.height = Math.round((ANALYSIS_WIDTH * video.videoHeight) / video.videoWidth);
  smallContext.filter = "blur(1px)";
  smallContext.drawImage(video, 0, 0, small.width, small.height);
  state.gray = toGray(smallContext.getImageData(0, 0, small.width, small.height).data);
  const settled = detector.update(state.gray, seconds);
  ui.renderReadings(detector);
  if (state.auto && settled) save();
}

/** Save the current full-size frame as a JPEG into the right folder. Never overwrites. */
async function save() {
  const session = sessionName();
  if (!state.stream) return ui.setStatus("Pick a camera first.", "error");
  if (!state.repo) return ui.setStatus("Choose the repo folder first, so photos have somewhere to go.", "error");
  if (!session) return ui.setStatus("Type a session name first, e.g. day-02.", "error");
  if (!isValidSession(session)) return ui.setStatus("Session name: letters, digits, - and _ only.", "error");
  const spot = $("spot").value.trim();
  if (state.mode.id === "aruco" && !isValidSpot(spot)) return ui.setStatus("Spot: letters, digits, - and _ only, e.g. x30-y20.", "error");
  if (state.saving) return;
  const { path, name } = photoTarget(state.mode, { rawDirs: state.rawDirs, session, clean: state.clean, spot }, stamp(new Date()));
  if (name === state.lastName) return ui.setStatus("Skipped: one photo per second.");
  state.saving = true;
  try {
    const blob = await fullFrameJpeg();
    if (!(await writeNew(await folderAt(state.repo, path), name, blob))) return ui.setStatus(`Skipped: ${name} exists.`);
    state.lastName = name;
    state.count += 1;
    detector.markSaved(state.gray);
    ui.snap();
    ui.addThumb(blob, name, state.clean, state.count);
    ui.setStatus(`Saved ${path}/${name}`, "saved");
    refreshSessionPanel(false);   // update the chip counts; keep the note about how the session started
  } catch (error) {
    ui.setStatus(`Save failed: ${error.message}`, "error");
  } finally {
    state.saving = false;
  }
}

/** The video frame at full camera size as a JPEG blob. toBlob encodes off the main thread. */
function fullFrameJpeg() {
  const video = $("video");
  const canvas = document.createElement("canvas");
  canvas.width = video.videoWidth;
  canvas.height = video.videoHeight;
  canvas.getContext("2d").drawImage(video, 0, 0);
  return new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", JPEG_QUALITY));
}

/** Flip auto save or clean mode, on both the state and the button. */
function toggle(key) {
  if (key === "auto") return setAuto(!state.auto);
  if (state.mode.id !== "ash" && !state.clean) return;   // clean desk photos only exist in ash mode
  state.clean = !state.clean;
  ui.setPressed("clean", state.clean);
  ui.setStatus(`Clean desk mode ${state.clean ? "on" : "off"}.`);
}

/** Auto save on or off. It starts off and goes off on every camera switch, so photos only start
 *  when you ask. Turning it on takes the current picture as the baseline, so the first auto photo
 *  is the next new scene, never a sudden shot of what is already there. */
function setAuto(on, quiet = false) {
  state.auto = on;
  ui.setPressed("auto", on);
  if (on && state.gray) detector.markSaved(state.gray);
  if (!quiet) ui.setStatus(on ? "Auto save on. It saves the next new scene once the desk is still." : "Auto save off. Space saves by hand.");
}

/** A camera was plugged in or out. Refresh the list but keep the current camera: switching is
 *  your click. If the camera in use is gone, stop its preview and say so. */
async function onDeviceChange() {
  if (!state.cameras.length) return;   // no permission yet: Find cameras will list them
  const before = new Set(state.cameras.map((c) => c.deviceId));
  state.cameras = await listCameras();
  ui.renderCameras(state.cameras, state.cameraId, selectCamera);
  const added = state.cameras.find((c) => !before.has(c.deviceId));
  if (state.cameraId && !state.cameras.some((c) => c.deviceId === state.cameraId)) {
    state.loop += 1;   // ends the frame loop of the lost camera
    closeCamera(state.stream);
    Object.assign(state, { stream: null, cameraId: null });
    setAuto(false, true);
    ui.setStageEmpty(true);
    ui.setStatus("The camera in use was unplugged. Pick another one in the list.", "error");
  } else if (added) {
    ui.setStatus(`New camera: ${added.label || "unnamed"}. Click it in the list to switch.`);
  }
}

/** Keys: A auto, C clean, Space save. Ignored while typing, and Space on a button stays a click. */
function onKey(event) {
  if (event.target.closest("input, textarea, select, summary")) return;
  const onButton = event.target.closest("button");
  if (event.key === " " && !onButton) {
    event.preventDefault();
    save();
  } else if (event.key.toLowerCase() === "a" && !event.repeat) toggle("auto");
  else if (event.key.toLowerCase() === "c" && !event.repeat) toggle("clean");
  else if (KEY_MODES[event.key] && !event.repeat) pickMode(KEY_MODES[event.key]);
}

const KEY_MODES = { 1: "ash", 2: "chessboard", 3: "aruco" };

/** A mode chosen by key or radio: tick its radio, then switch. */
function pickMode(id) {
  const radio = document.querySelector(`input[name="mode"][value="${id}"]`);
  if (radio) radio.checked = true;
  setMode(id);
}

/** Calibration inputs write straight into the detector, so a change shows on the meters at once. */
function wireCalibration() {
  for (const [id, key] of [["still-s", "stillS"], ["motion", "motion"], ["min-change", "minChange"]]) {
    $(id).addEventListener("input", () => {
      const value = Number($(id).value);
      if (Number.isFinite(value) && value >= 0) detector[key] = value;
    });
  }
}

function localStorageGet(key) {
  try { return localStorage.getItem(`capture-web:${key}`); } catch { return null; }
}

function localStorageSet(key, value) {
  try { localStorage.setItem(`capture-web:${key}`, value); } catch { /* storage blocked: only a convenience */ }
}

/** Wire the page, load the model paths, and resume what can be resumed without a click. */
async function start() {
  if (!window.showDirectoryPicker) ui.setStatus("This browser cannot save to folders. Use Chrome or Edge.", "error");
  $("pick-folder").addEventListener("click", chooseFolder);
  $("find-cameras").addEventListener("click", findCameras);
  $("shutter").addEventListener("click", save);
  $("auto").addEventListener("click", () => toggle("auto"));
  $("clean").addEventListener("click", () => toggle("clean"));
  wireSessionPanel(() => state);
  document.querySelectorAll('input[name="mode"]').forEach((radio) => radio.addEventListener("change", () => setMode(radio.value)));
  pickMode(localStorageGet("mode") ?? "ash");
  document.addEventListener("keydown", onKey);
  navigator.mediaDevices.addEventListener("devicechange", onDeviceChange);
  addEventListener("pagehide", () => closeCamera(state.stream));
  wireCalibration();
  await loadModel();
  const remembered = await rememberedRepo();
  if (remembered) ui.setFolder(`Last folder: ${remembered.name}. Click Choose repo folder to reconnect.`, false);
  const permission = await navigator.permissions?.query({ name: "camera" }).catch(() => null);
  if (permission?.state === "granted") await findCameras();
}

start();
