import { describe, expect, it } from "vitest";
import { initialState, reduce } from "../state/live";
import { demoJob } from "./script";

describe("demo job", () => {
  it("runs a job like the mission (rules.py) and leaves the desk clean", () => {
    const items = demoJob(1);
    const state = items.reduce((s, item) => reduce(s, { kind: "event", event: item.event, at: item.atMs }), initialState);
    expect(state.mission?.phase).toBe("IDLE");
    expect(state.jobs[0]).toMatchObject({ id: 1, result: "done", reason: "desk clean" });
    expect(state.ash.every((point) => point.cleaned)).toBe(true);
    const first = items.find((item) => item.event.type === "state" && item.event.phase === "DRIVING");
    // the ash is 23.6 cm away; the robot stops with it 12 cm ahead (just past the dustpan), then sweeps
    expect(first?.event).toMatchObject({ reason: "turn -133°, drive 11.6 cm" });
    expect(items.at(-1)!.atMs / 1000).toBeCloseTo(10.8, 0);
    expect(items.map((item) => item.atMs)).toEqual([...items.map((item) => item.atMs)].sort((a, b) => a - b));
  });
});
