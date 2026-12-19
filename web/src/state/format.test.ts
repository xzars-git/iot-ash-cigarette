import { describe, expect, it } from "vitest";
import { duration } from "./format";

describe("duration", () => {
  it("reads like a person would say it", () => {
    expect(duration(14.2)).toBe("14 s");
    expect(duration(125)).toBe("2 min 05 s");
    expect(duration(3780)).toBe("1 h 03 min");
    expect(duration(-3)).toBe("0 s"); // clocks disagree by a moment: never a negative time
  });
});
