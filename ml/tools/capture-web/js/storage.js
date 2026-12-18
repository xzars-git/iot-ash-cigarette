/**
 * storage.js: where photos go and how they are written, through the browser's folder access
 * (File System Access API, Chrome and Edge).
 *
 * Where it sits:  main.js save ─▶ target(rawDirs, session, clean) ─▶ folderAt(repo, path)
 *                 ─▶ writeNew(folder, name, jpeg)  ─▶  <repo>/<raw folder>/...jpg on disk
 *
 *   normal:  <raw_dirs.live>/<session>/CAP_YYYYMMDD_HHMMSS.jpg   one session = one group (dedupe.py)
 *   clean:   <raw_dirs.clean>/LIVE_YYYYMMDD_HHMMSS.jpg           counted as clean desks by train.py
 *
 * The paths come from ml/<model>/model.json, the same file dedupe.py reads, so the two cannot
 * disagree. You pick the repo folder once; the handle is kept in IndexedDB for the next visit.
 */

const DB_NAME = "capture-web";
const STORE = "handles";

/** Local time as YYYYMMDD_HHMMSS, the name format dedupe.py parses. */
export function stamp(date) {
  const p = (n) => String(n).padStart(2, "0");
  return `${date.getFullYear()}${p(date.getMonth() + 1)}${p(date.getDate())}_` +
    `${p(date.getHours())}${p(date.getMinutes())}${p(date.getSeconds())}`;
}

/** "train", "val" or "test" from a session name: the val- and test- prefixes pin the split
 *  (dataset.py forced_split reads the same prefixes); anything else is split automatically. */
export function splitOf(session) {
  return ["test", "val"].find((s) => session.startsWith(`${s}-`)) ?? "train";
}

/** The session name with the prefix for `split` (and no other split prefix). */
export function withSplit(session, split) {
  const bare = session.replace(/^(test|val)-/, "");
  return split === "train" ? bare : `${split}-${bare}`;
}

/** Folder (repo-relative) and file prefix for the next photo. Clean photos of a val- or test-
 *  session stay in the session folder, so they stay in that split too. */
export function target(rawDirs, session, clean) {
  if (clean && splitOf(session) === "train") return { path: rawDirs.clean, prefix: "LIVE" };
  return { path: `${rawDirs.live}/${session}`, prefix: "CAP" };
}

/** Session names become folder names: letters, digits, - and _ only. */
export const isValidSession = (name) => /^[A-Za-z0-9_-]+$/.test(name);

/** Open the small key-value store that keeps the folder handle between visits. */
function openDb() {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, 1);
    request.onupgradeneeded = () => request.result.createObjectStore(STORE);
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

/** Read (value omitted) or write one key in the handle store. */
async function handleStore(key, value) {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE, value === undefined ? "readonly" : "readwrite");
    const request = value === undefined ? tx.objectStore(STORE).get(key) : tx.objectStore(STORE).put(value, key);
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

/** Ask the user for the repo folder; checks it really is the repo (has ml/ inside). */
export async function pickRepo() {
  const dir = await window.showDirectoryPicker({ id: "ash-repo", mode: "readwrite" });
  try {
    await dir.getDirectoryHandle("ml");
  } catch {
    throw new Error(`"${dir.name}" has no ml folder. Pick the repo folder (iot-ash-cigarette).`);
  }
  await handleStore("repo", dir);
  return dir;
}

/** The folder picked on an earlier visit, or null. */
export async function rememberedRepo() {
  try {
    return (await handleStore("repo")) ?? null;
  } catch {
    return null;   // private window or blocked storage: the user just picks again
  }
}

/** Make sure we may write to `dir`. Asking needs a click, so call this from a click handler. */
export async function canWrite(dir, ask) {
  if ((await dir.queryPermission({ mode: "readwrite" })) === "granted") return true;
  return ask && (await dir.requestPermission({ mode: "readwrite" })) === "granted";
}

/** Walk (and create) a repo-relative folder path. */
export async function folderAt(root, relPath) {
  let dir = root;
  for (const part of relPath.split("/").filter(Boolean)) dir = await dir.getDirectoryHandle(part, { create: true });
  return dir;
}

/** The first day-NN name not used by any session yet (val-/test- prefixes ignored), e.g. "day-02". */
export function nextDayName(names) {
  const used = new Set(names.map((n) => n.replace(/^(test|val)-/, "")));
  for (let day = 1; ; day++) {
    const name = `day-${String(day).padStart(2, "0")}`;
    if (!used.has(name)) return name;
  }
}

/** Session folders under the live raw folder → [{ name, count }], sorted by name. [] if none yet. */
export async function listSessions(root, livePath) {
  let dir = root;
  try {
    for (const part of livePath.split("/").filter(Boolean)) dir = await dir.getDirectoryHandle(part);
  } catch {
    return [];
  }
  const sessions = [];
  for await (const [name, handle] of dir.entries()) {
    if (handle.kind === "directory") sessions.push({ name, count: await countPhotos(dir, name) });
  }
  return sessions.sort((a, b) => a.name.localeCompare(b.name));
}

/** Photos already in a repo-relative folder; 0 if it does not exist. Only looks, never creates. */
export async function countPhotos(root, relPath) {
  let dir = root;
  try {
    for (const part of relPath.split("/").filter(Boolean)) dir = await dir.getDirectoryHandle(part);
  } catch {
    return 0;
  }
  let count = 0;
  for await (const [name, handle] of dir.entries()) if (handle.kind === "file" && /\.jpe?g$/i.test(name)) count++;
  return count;
}

/** Write `blob` as `name` unless that file exists. Returns false if it did. Never overwrites a photo. */
export async function writeNew(dir, name, blob) {
  try {
    await dir.getFileHandle(name);
    return false;
  } catch {
    // NotFoundError: the name is free
  }
  const writable = await (await dir.getFileHandle(name, { create: true })).createWritable();
  await writable.write(blob);
  await writable.close();
  return true;
}
