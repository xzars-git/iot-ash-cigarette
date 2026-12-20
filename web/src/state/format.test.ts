import { describe, expect, it } from "vitest";
import { duration, fitWithin } from "./format";

describe("duration", () => {
  it("reads like a person would say it", () => {
    expect(duration(14.2)).toBe("14 s");
    expect(duration(125)).toBe("2 min 05 s");
    expect(duration(3780)).toBe("1 h 03 min");
    expect(duration(-3)).toBe("0 s"); // clocks disagree by a moment: never a negative time
  });
});

describe("fitWithin", () => {
  it("shrinks a phone photo so its longer side fits, keeping the shape", () => {
    expect(fitWithin(4000, 3000, 1920)).toEqual({ width: 1920, height: 1440 });
    expect(fitWithin(3000, 4000, 1920)).toEqual({ width: 1440, height: 1920 }); // held upright
  });

  it("never makes a small picture bigger", () => {
    expect(fitWithin(800, 600, 1920)).toEqual({ width: 800, height: 600 });
  });
});
