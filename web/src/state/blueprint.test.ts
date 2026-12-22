import { describe, expect, it } from "vitest";
import { BLUEPRINT, numberOf, pinTable, rectOf, VIEWS } from "./blueprint";

// docs/pin-map.md section 1: camera, PSRAM, USB, UART0, strapping pins and the on-board LED
const OFF_LIMITS = new Set([4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 15, 16, 17, 18, 35, 36, 37, 19, 20, 43, 44, 0, 45, 46, 48]);
const PLATE_RADIUS = 67.5;
const I2C_PINS = new Set([38, 39]);

describe("the blueprint's wiring", () => {
  it("never uses a pin that is off limits", () => {
    const bad = pinTable().filter((row) => OFF_LIMITS.has(row.gpio));
    expect(bad).toEqual([]);
  });

  it("gives every GPIO to one part, except the shared I2C pair", () => {
    const owners = new Map<number, Set<string>>();
    for (const row of pinTable()) owners.set(row.gpio, (owners.get(row.gpio) ?? new Set()).add(row.part));
    const shared = [...owners].filter(([gpio, parts]) => parts.size > 1 && !I2C_PINS.has(gpio)).map(([gpio]) => gpio);
    expect(shared).toEqual([]);
  });

  it("puts the three I2C modules (INA219, MPU6050, AHT20) on GPIO38 and GPIO39", () => {
    for (const gpio of I2C_PINS) {
      const parts = pinTable().filter((row) => row.gpio === gpio).map((row) => row.part);
      expect(parts).toHaveLength(3);
    }
  });

  it("sorts the pin table by GPIO number", () => {
    const numbers = pinTable().map((row) => row.gpio);
    expect(numbers).toEqual([...numbers].sort((a, b) => a - b));
  });
});

describe("the blueprint's places", () => {
  it("has unique ids and a view for each part", () => {
    expect(new Set(BLUEPRINT.map((part) => part.id)).size).toBe(BLUEPRINT.length);
    const views = new Set(VIEWS.map((view) => view.value));
    expect(BLUEPRINT.every((part) => views.has(part.view))).toBe(true);
  });

  it("keeps every part on the plates, except the dustpan and servo that reach past the front", () => {
    for (const part of BLUEPRINT) {
      for (const [x, y] of part.at) {
        const offPlate = Math.hypot(x, y) > PLATE_RADIUS;
        const reachesAhead = x > 60 && part.view === "under";
        expect(offPlate && !reachesAhead, `${part.id} at ${x}, ${y}`).toBe(false);
      }
    }
  });

  it("draws forward as up and the robot's left as the page's left", () => {
    // a 10 x 14 mm sensor 45 mm ahead and 48 mm to the left: its top-left corner is 55 left of centre, 50 above
    expect(rectOf([45, 48], [10, 14])).toEqual({ x: -55, y: -50, width: 14, height: 10 });
  });

  it("numbers parts from 1 in list order, and returns 0 for an unknown id", () => {
    expect(numberOf(BLUEPRINT[0].id)).toBe(1);
    expect(numberOf(BLUEPRINT.at(-1)!.id)).toBe(BLUEPRINT.length);
    expect(numberOf("nothing")).toBe(0);
  });
});
