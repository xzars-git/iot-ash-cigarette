import { describe, expect, it } from "vitest";
import { BLUEPRINT, FRAME } from "./blueprint";
import { liftOf, LOOKS, postSpan, toScene } from "./blueprint3d";

const lowerTop = FRAME.lowerPlate.z + FRAME.lowerPlate.thickness;
const upperTop = FRAME.upperPlate.z + FRAME.upperPlate.thickness;
const EPS = 0.01;

describe("the 3D looks", () => {
  it("has a look for every part and no look for a part that does not exist", () => {
    expect(Object.keys(LOOKS).sort()).toEqual(BLUEPRINT.map((part) => part.id).sort());
  });

  it("puts each part on the level it belongs to", () => {
    for (const part of BLUEPRINT) {
      const { z, height } = LOOKS[part.id];
      const overPlate = Math.hypot(...part.at[0]) <= FRAME.plateRadius;
      if (part.view === "upper") expect(z, part.id).toBeGreaterThanOrEqual(upperTop - EPS);
      if (part.view === "lower") {
        expect(z, part.id).toBeGreaterThanOrEqual(lowerTop - EPS);
        expect(z + height, part.id).toBeLessThanOrEqual(FRAME.upperPlate.z + EPS); // under the upper plate
      }
      // under the base and inside the plate's circle: it must fit below the lower plate (the dustpan and servo are ahead of it)
      if (part.view === "under" && overPlate) expect(z + height, part.id).toBeLessThanOrEqual(FRAME.lowerPlate.z + EPS);
    }
  });

  it("gives every part a positive height", () => {
    expect(Object.values(LOOKS).every((look) => look.height > 0)).toBe(true);
  });
});

describe("pulling apart", () => {
  it("moves nothing when the robot is together", () => {
    expect(liftOf("upper", 0)).toBe(0);
    expect(postSpan(0)).toEqual({ bottom: lowerTop, top: FRAME.upperPlate.z });
  });

  it("raises the decks and lowers the base, and the posts stretch to follow", () => {
    expect(liftOf("under", 1)).toBeLessThan(0);
    expect(liftOf("upper", 1)).toBeGreaterThan(liftOf("lower", 1));
    const together = postSpan(0);
    const apart = postSpan(1);
    expect(apart.top - apart.bottom).toBeGreaterThan(together.top - together.bottom);
  });
});

describe("toScene", () => {
  it("keeps forward as X, turns up into Y, and sends the robot's left to -Z (right-handed)", () => {
    expect(toScene([100, 50, 20])).toEqual([10, 2, -5]);
  });
});
