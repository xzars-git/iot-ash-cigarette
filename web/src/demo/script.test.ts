import { describe, expect, it } from "vitest";
import { initialState, reduce } from "../state/live";
import { demoJob } from "./script";

describe("demo job", () => {
  it("replays like the real Job 1 and leaves the desk clean", () => {
    const items = demoJob(1);
    const state = items.reduce((s, item) => reduce(s, { kind: "event", event: item.event, at: item.atMs }), initialState);
    expect(state.mission?.phase).toBe("IDLE");
    expect(state.jobs[0]).toMatchObject({ id: 1, result: "done", reason: "desk clean" });
    expect(state.ash.every((point) => point.cleaned)).toBe(true);
    const first = items.find((item) => item.event.type === "state" && item.event.phase === "DRIVING");
    expect(first?.event).toMatchObject({ reason: "turn -133°, drive 15.0 cm" }); // the real job's first step
    expect(items.at(-1)!.atMs / 1000).toBeCloseTo(14, 0); // the real job took 14 s
    expect(items.map((item) => item.atMs)).toEqual([...items.map((item) => item.atMs)].sort((a, b) => a - b));
  });
});
