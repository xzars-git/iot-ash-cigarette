// Unit tests for settle.js: auto mode must save each new desk scene exactly once.
// Run from ml/tools/capture-web:  node --test tests/
import { test } from "node:test";
import assert from "node:assert/strict";
import { SettleDetector, changeFraction } from "../js/settle.js";

const W = 80, H = 60;
const desk = () => new Uint8Array(W * H).fill(120);

/** Copy of `image` with n dark 2x2 specks, like ash dropped on the desk. */
function withSpecks(image, n) {
  const out = image.slice();
  for (let i = 0; i < n; i++)
    for (const [x, y] of [[10, 10], [11, 10], [10, 11], [11, 11]]) out[(y + 4 * i) * W + x] = 30;
  return out;
}

/** Feed one frame from time start to end (seconds, 0.25 s steps). Returns the number of saves. */
function feed(detector, frame, start, end) {
  let saves = 0;
  for (let t = start; t < end - 1e-9; t += 0.25) saves += detector.update(frame, t) ? 1 : 0;
  return saves;
}

const make = () => new SettleDetector({ stillS: 1.0, minChange: 0.001, motion: 0.01 });

test("changeFraction counts changed pixels", () => {
  assert.equal(changeFraction(desk(), desk()), 0);
  assert.equal(changeFraction(desk(), withSpecks(desk(), 1)), 4 / (W * H));
});

test("saves once after the scene is still", () => {
  const d = make();
  assert.equal(feed(d, desk(), 0, 0.75), 0);
  assert.equal(feed(d, desk(), 0.75, 5), 1);
});

test("motion restarts the still timer", () => {
  const d = make(), hand = desk();
  for (let y = 0; y < H; y++) hand.fill(200, y * W, y * W + 40);
  feed(d, desk(), 0, 0.75);
  feed(d, hand, 0.75, 1.0);
  assert.equal(feed(d, desk(), 1.0, 1.75), 0);
  assert.equal(feed(d, desk(), 1.75, 2.5), 1);
});

test("a new scene is saved but noise is not", () => {
  const d = make();
  feed(d, desk(), 0, 2);
  assert.equal(feed(d, withSpecks(desk(), 1), 2, 4), 0);
  assert.equal(feed(d, withSpecks(desk(), 5), 4, 6), 1);
});

test("progress runs 0 to 1 while still", () => {
  const d = make();
  d.update(desk(), 0);
  d.update(desk(), 0.5);
  assert.equal(d.progress, 0.5);
});

test("photo names and folders match what dedupe.py expects", async () => {
  const { stamp, target, isValidSession } = await import("../js/storage.js");
  assert.equal(stamp(new Date(2026, 11, 18, 9, 5, 7)), "20261218_090507");
  const raw = { live: "D/Live", clean: "D/Clean" };
  assert.deepEqual(target(raw, "day-01", false), { path: "D/Live/day-01", prefix: "CAP" });
  assert.deepEqual(target(raw, "day-01", true), { path: "D/Clean", prefix: "LIVE" });
  assert.deepEqual(target(raw, "test-night", true), { path: "D/Live/test-night", prefix: "CAP" });
  assert.ok(isValidSession("day_01-b") && !isValidSession("a/b") && !isValidSession(""));
});

test("the split picker sets the folder prefix, and the prefix decides the split", async () => {
  const { withSplit, splitOf, target } = await import("../js/storage.js");
  assert.equal(withSplit("day-01", "test"), "test-day-01");
  assert.equal(withSplit("test-day-01", "val"), "val-day-01");
  assert.equal(withSplit("val-day-01", "train"), "day-01");
  assert.equal(withSplit("test-01", "test"), "test-01");          // no double prefix
  assert.deepEqual(["day-01", "val-x", "test-x"].map(splitOf), ["train", "val", "test"]);
  const raw = { live: "D/Live", clean: "D/Clean" };
  assert.deepEqual(target(raw, "val-evening", true), { path: "D/Live/val-evening", prefix: "CAP" });
});

test("the next free day name skips names already used", async () => {
  const { nextDayName } = await import("../js/storage.js");
  assert.equal(nextDayName([]), "day-01");
  assert.equal(nextDayName(["day-01", "test-01"]), "day-02");
  assert.equal(nextDayName(["day-01", "day-03", "val-day-02"]), "day-04");
});
