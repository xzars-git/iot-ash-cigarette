import { describe, expect, it } from "vitest";
import type { Clip } from "../api/types";
import { clipTitle, framePhase, splitClip } from "./clip";

/** A tiny stand-in JPEG: FFD8, one byte that tells frames apart, FFD9. */
const frame = (tag: number) => new Uint8Array([0xff, 0xd8, tag, 0xff, 0xd9]);

/** The wire format: each frame as a 4-byte little-endian length, then its bytes. */
function wire(...frames: Uint8Array[]): Uint8Array {
  const out = new Uint8Array(frames.reduce((sum, f) => sum + 4 + f.length, 0));
  let at = 0;
  for (const f of frames) {
    new DataView(out.buffer).setUint32(at, f.length, true);
    out.set(f, at + 4);
    at += 4 + f.length;
  }
  return out;
}

const clip = (fields: Partial<Clip> = {}): Clip => ({
  id: 3, robot_id: "a1b2c3d4e5f6", ts: 100, fps: 10, frames: 50, trigger_frame: 29, gas_raw: 612, size: 1_500_000, ...fields,
});

describe("splitClip", () => {
  it("cuts the bytes into the frames, in order", () => {
    expect(splitClip(wire(frame(1), frame(2), frame(3)))).toEqual([frame(1), frame(2), frame(3)]);
  });

  it("returns nothing for an empty clip", () => {
    expect(splitClip(new Uint8Array())).toEqual([]);
  });

  it("keeps the good frames when the end is cut off, and never reads past the bytes", () => {
    const full = wire(frame(1), frame(2));
    expect(splitClip(full.slice(0, full.length - 2))).toEqual([frame(1)]);   // the second frame is incomplete
    expect(splitClip(full.slice(0, 2))).toEqual([]);                          // even the length is cut
  });

  it("stops at a length that cannot be real instead of allocating for it", () => {
    const lie = new Uint8Array([0xff, 0xff, 0xff, 0x7f, 1, 2, 3]);   // claims 2 GB
    expect(splitClip(lie)).toEqual([]);
  });
});

describe("framePhase", () => {
  it("says whether the picture is from before, at, or after the alarm, with the distance in seconds", () => {
    expect(framePhase(0, 29, 10)).toBe("2.9 s before the alarm");
    expect(framePhase(29, 29, 10)).toBe("Gas alarm");
    expect(framePhase(39, 29, 10)).toBe("1.0 s after the alarm");
  });
});

describe("clipTitle", () => {
  const at = (ts: number) => `t${ts}`; // stands in for the clock, which depends on the time zone

  it("names when it was recorded, the reading and how long it is", () => {
    expect(clipTitle(clip(), at)).toBe("t100 · reading 612 · 5.0 s");
  });

  it("leaves out a reading the node did not send", () => {
    expect(clipTitle(clip({ gas_raw: null }), at)).toBe("t100 · 5.0 s");
  });
});
