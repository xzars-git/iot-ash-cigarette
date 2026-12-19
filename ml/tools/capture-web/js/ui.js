/**
 * ui.js: everything that touches the page's elements. No camera or file logic here.
 *
 * Where it sits:  main.js (state + loop) ─▶ these render functions ─▶ DOM in index.html
 *                 DOM clicks ─▶ callbacks passed in by main.js
 *
 * Motion verb: settle, then snap. The ring fills smoothly with the stillness progress; a save is a
 * short shutter flash plus the photo dropping into the contact strip. Reduced motion keeps the
 * state changes and drops the movement.
 */

const $ = (id) => document.getElementById(id);
const reducedMotion = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
const STRIP_MAX = 12;   // thumbnails kept on screen; older object URLs are released

/** Camera buttons, one per device. The chosen one is aria-pressed. */
export function renderCameras(cameras, selectedId, onPick) {
  const list = $("camera-list");
  list.replaceChildren(...cameras.map((camera, i) => {
    const item = document.createElement("li");
    const button = document.createElement("button");
    button.type = "button";
    button.className = "camera";
    button.setAttribute("aria-pressed", String(camera.deviceId === selectedId));
    const name = camera.label || `Camera ${i + 1}`;
    const kind = /integrated|built-in|facetime|internal/i.test(name) ? "Built into the laptop" : "External or USB";
    button.innerHTML = `<span class="camera-name"></span><span class="camera-kind">${kind}</span>`;
    button.querySelector(".camera-name").textContent = name;
    button.addEventListener("click", () => onPick(camera.deviceId));
    item.append(button);
    return item;
  }));
  $("find-cameras").textContent = cameras.length ? "Refresh list" : "Find cameras";
}

/** Fill the facts list; `facts` keys match the data-fact attributes. */
export function renderFacts(facts) {
  for (const [key, value] of Object.entries(facts)) {
    const cell = document.querySelector(`[data-fact="${key}"]`);
    if (cell) cell.textContent = value;
  }
}

/** One meter: the fill is the live value, the mark is the threshold. The scale is 3x the
 *  threshold, so the mark always sits at one third and small noise is still visible. */
function renderMeter(name, value, threshold) {
  const scale = threshold * 3 || 1;
  $(`${name}-fill`).style.scale = `${Math.min(value / scale, 1)} 1`;
  $(`${name}-mark`).style.left = "33.3%";
  $(`${name}-value`).textContent = value.toFixed(4);
}

/** Meters and the stillness ring from the detector's live readings. */
export function renderReadings(detector) {
  renderMeter("motion", detector.motionNow, detector.motion);
  renderMeter("change", detector.changeNow, detector.minChange);
  $("ring-fill").style.strokeDashoffset = String(1 - detector.progress);
}

/** The status line under the controls. tone: "saved", "error" or undefined. */
export function setStatus(text, tone) {
  const status = $("status");
  status.textContent = text;
  if (tone) status.dataset.tone = tone;
  else delete status.dataset.tone;
}

/** The note under the session name: what will happen to that folder. warn = it already has photos. */
export function setSessionNote(text, warn) {
  const note = $("session-note");
  note.textContent = text;
  if (warn) note.dataset.tone = "warn";
  else delete note.dataset.tone;
}

/** Chips for the sessions already in the repo, plus one for the next free day name. Each chip shows
 *  the photo count and, for val/test, the split, so you can see "day 1 vs day 2" at a glance. */
export function renderSessions(sessions, nextName, current, onPick) {
  const chip = (name, text, extra) => {   // textContent, not innerHTML: folder names come from disk
    const button = document.createElement("button");
    button.type = "button";
    button.className = `chip ${extra}`;
    button.setAttribute("aria-pressed", String(name === current));
    button.textContent = text;
    const split = name.match(/^(test|val)-/);
    if (split && !extra) {
      const tag = document.createElement("span");
      tag.className = "chip-split";
      tag.textContent = ` ${split[1]}`;
      button.append(tag);
    }
    button.addEventListener("click", () => onPick(name));
    return button;
  };
  $("sessions").replaceChildren(
    ...sessions.map((s) => chip(s.name, `${s.name} · ${s.count}`, "")),
    chip(nextName, `+ ${nextName}`, "chip--new"),
  );
}

/** Folder label in the header. */
export function setFolder(text, ok) {
  $("folder-label").innerHTML = ok ? "Saving into <strong></strong>" : "";
  if (ok) $("folder-label").querySelector("strong").textContent = text;
  else $("folder-label").textContent = text;
}

/** Toggle buttons use aria-pressed, which the CSS also styles. */
export function setPressed(id, on) {
  $(id).setAttribute("aria-pressed", String(on));
}

/** Show the controls of one mode (modes.js): the split picker, Clean desk and its help only in ash
 *  mode, the Spot box only in ArUco mode, and the mode's hint under the shutter. */
export function setMode(mode) {
  for (const id of ["splits", "split-help", "clean"]) $(id).hidden = mode.id !== "ash";
  $("spot-field").hidden = mode.id !== "aruco";
  $("shutter-hint").textContent = mode.hint;
}

/** Show or hide the "pick a camera" note over the stage. */
export function setStageEmpty(empty) {
  $("stage-empty").hidden = !empty;
}

/** The shutter snap: a quick flash over the picture and the shutter core closing. */
export function snap() {
  const shutter = $("shutter");
  shutter.dataset.snap = "";
  setTimeout(() => delete shutter.dataset.snap, 180);
  if (!reducedMotion()) {
    $("flash").animate([{ opacity: 0.55 }, { opacity: 0 }], { duration: 220, easing: "ease-out" });
  }
}

/** Put a saved photo at the front of the contact strip. */
export function addThumb(blob, name, clean, count) {
  const item = document.createElement("li");
  if (clean) item.className = "is-clean";
  const img = document.createElement("img");
  img.src = URL.createObjectURL(blob);
  img.alt = `${clean ? "Clean desk" : "Desk"} photo ${name}`;
  item.append(img);
  const strip = $("strip");
  strip.prepend(item);
  while (strip.children.length > STRIP_MAX) {
    URL.revokeObjectURL(strip.lastElementChild.querySelector("img").src);   // free the JPEG in memory
    strip.lastElementChild.remove();
  }
  $("count").textContent = String(count);
  if (!reducedMotion()) {
    item.animate([{ translate: "0 -28px", scale: "0.85", opacity: 0 }, { translate: "0 0", scale: "1", opacity: 1 }],
      { duration: 320, easing: "cubic-bezier(0.2, 0.7, 0.1, 1)" });
  }
}
