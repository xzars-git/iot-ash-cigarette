// Unit tests for modes.js: each mode must save into its own folder with its own file name.
// Run from ml/tools/capture-web:  npm test
import { test } from "node:test";
import assert from "node:assert/strict";
import { MODES, isValidSpot, photoTarget } from "../js/modes.js";

const rawDirs = { live: "D/Live", clean: "D/Clean" };
const STAMP = "20261219_150000";
const where = (mode, options) => photoTarget(MODES[mode], { rawDirs, ...options }, STAMP);

test("ash: session folder as CAP_, clean desk to the clean folder as LIVE_ (what dedupe.py expects)", () => {
  assert.deepEqual(where("ash", { session: "day-01" }), { path: "D/Live/day-01", name: "CAP_20261219_150000.jpg" });
  assert.deepEqual(where("ash", { session: "day-01", clean: true }), { path: "D/Clean", name: "LIVE_20261219_150000.jpg" });
});

test("ash: a clean photo in a val- or test- session stays in that session, so it stays in that split", () => {
  for (const session of ["val-evening", "test-night"]) {
    assert.deepEqual(where("ash", { session, clean: true }), { path: `D/Live/${session}`, name: "CAP_20261219_150000.jpg" });
  }
});

test("chessboard and aruco never use the ash folders, even with clean on", () => {
  assert.deepEqual(where("chessboard", { session: "c615-1080p", clean: true, spot: "x1" }),
    { path: "Dataset Cigarattes Ash/Layouting Chessboard/c615-1080p", name: "CHESS_20261219_150000.jpg" });
  assert.equal(where("aruco", { session: "desk-01", clean: true }).path, "Dataset Cigarattes Ash/ArUco Webcam/desk-01");
});

test("aruco: the spot goes into the file name", () => {
  assert.equal(where("aruco", { session: "desk-01", spot: "x30-y20" }).name, "ARUCO_20261219_150000_x30-y20.jpg");
  assert.equal(where("aruco", { session: "desk-01" }).name, "ARUCO_20261219_150000.jpg");
});

test("spot: only letters, digits, - and _ (it becomes part of a file name)", () => {
  assert.ok(isValidSpot("") && isValidSpot("x30-y20"));
  assert.ok(!isValidSpot("x30 y20") && !isValidSpot("../x"));
});

test("calibration modes ask for exactly 1080p, ash for the largest size", () => {
  assert.equal(MODES.ash.size, "largest");
  assert.deepEqual(MODES.chessboard.size, { width: 1920, height: 1080 });
  assert.deepEqual(MODES.aruco.size, { width: 1920, height: 1080 });
});
