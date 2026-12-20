import { existsSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { SLIDES } from "./slides";
import { hasEvidence } from "./types";

describe("interview deck", () => {
  it("has unique slide ids (they key the slide and its animation)", () => {
    expect(new Set(SLIDES.map((slide) => slide.id)).size).toBe(SLIDES.length);
  });

  it("gives every slide a figure beside its text, and every choice a reason", () => {
    for (const slide of SLIDES) {
      expect(hasEvidence(slide) || slide.shot, slide.id).toBeTruthy();
      for (const choice of slide.choices ?? []) expect(choice.why.length, choice.pick).toBeGreaterThan(20);
    }
  });

  it("keeps the 3D light: the robot appears on a few slides, not all", () => {
    expect(SLIDES.filter((slide) => slide.shot).length).toBeLessThanOrEqual(5);
  });

  it("points every picture at a committed file (built by ml/tools/deck_figures.py)", () => {
    for (const slide of SLIDES.filter((item) => item.picture)) {
      expect(existsSync(new URL(`../../public/${slide.picture!.src}`, import.meta.url)), slide.id).toBe(true);
    }
  });
});
