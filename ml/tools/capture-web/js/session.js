/**
 * session.js: the Session panel. The name box, the Training/Validation/Test picker, the note under
 * the name and the chips of sessions already in the repo all describe one thing: the folder the
 * next photo goes to.
 *
 * Where it sits:  main.js ─▶ wireSessionPanel(getState) once, refreshSessionPanel() when the repo
 *                 or the photos change  ─▶  storage.js (look at folders, never create) ─▶ ui.js
 *
 * Why it exists: a test shoot was once added to day-01 by accident because nothing showed which
 * sessions existed. Now the existing ones are listed with photo counts, the next free day name is
 * one click, and a name that already has photos is called out before the first save.
 */
import { countPhotos, isValidSession, listSessions, nextDayName, splitOf, withSplit } from "./storage.js";
import * as ui from "./ui.js";

const $ = (id) => document.getElementById(id);
let getState = () => ({});
let checks = 0;     // a newer check makes older answers stale
let typingTimer = 0;

/** The trimmed session name in the box. */
export const sessionName = () => $("session").value.trim();

/** Hook up the name box and the picker. `stateGetter` returns main.js state ({ repo, rawDirs, mode }). */
export function wireSessionPanel(stateGetter) {
  getState = stateGetter;
  const session = $("session");
  session.addEventListener("input", () => {
    session.setAttribute("aria-invalid", String(!isValidSession(sessionName())));
    syncRadios();
    clearTimeout(typingTimer);
    typingTimer = setTimeout(refreshSessionPanel, 250);   // wait for typing to pause
  });
  for (const radio of radios()) {
    radio.addEventListener("change", () => {
      session.value = withSplit(sessionName(), radio.value);
      refreshSessionPanel();
      ui.setStatus(`Photos go to the ${radio.value === "train" ? "training pool" : radio.value + " set"}: folder ${session.value}.`);
    });
  }
  syncRadios();
}

const radios = () => [...document.querySelectorAll('input[name="split"]')];

/** The name's val-/test- prefix IS the split (dataset.py reads the folder name); show it. */
function syncRadios() {
  radios().forEach((radio) => (radio.checked = radio.value === splitOf(sessionName())));
}

/** Put a name in the box as if typed (a chip click). */
function pickSession(name) {
  $("session").value = name;
  $("session").dispatchEvent(new Event("input"));
}

/** Redraw the chips, and the note unless `withNote` is false (after your own saves the folder is
 *  no longer "new", but warning about your own photos would only be noise). */
export async function refreshSessionPanel(withNote = true) {
  const check = ++checks;
  const name = sessionName();
  const { repo, rawDirs, mode } = getState();
  const base = mode.id === "ash" ? rawDirs?.live : mode.folder;   // each mode keeps its sessions in its own folder
  if (!repo || !base) return ui.setSessionNote(name ? `Folder ${name}. Choose the repo folder to check it.` : "Type a name for this session. It becomes the folder name.");
  const sessions = await listSessions(repo, base);
  const count = isValidSession(name) ? await countPhotos(repo, `${base}/${name}`) : 0;
  if (check !== checks) return;
  ui.renderSessions(sessions, nextDayName(sessions.map((s) => s.name)), name, pickSession);
  if (!withNote) return;
  if (!name) ui.setSessionNote("Pick a session below, or type a new name. It becomes the folder name.");
  else if (!isValidSession(name)) ui.setSessionNote("Letters, digits, - and _ only.", true);
  else if (count) ui.setSessionNote(`${name} already has ${count} photos. New photos will be added to it.`, true);
  else ui.setSessionNote(`New session: folder ${name} is created on the first photo.`);
}
