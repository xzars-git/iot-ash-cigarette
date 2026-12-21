import { describe, expect, it } from "vitest";
import { ago, duration, fitWithin } from "./format";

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

describe("ago", () => {
  it("says how long ago in the biggest fitting unit", () => {
    expect(ago(3.4)).toBe("3 s ago");
    expect(ago(125)).toBe("2 min ago");
    expect(ago(7300)).toBe("2 h ago");
  });

  it("never says a negative time: the browser's clock and the server's may differ by a moment", () => {
    expect(ago(-2)).toBe("0 s ago");
  });
});
