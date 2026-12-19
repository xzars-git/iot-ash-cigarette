import { describe, expect, it } from "vitest";
import { deskToWorld, PARENT, pointOnRoute, routeOf } from "./layout";

describe("scene layout", () => {
  it("routes robot messages through the broker, and nothing else", () => {
    expect(routeOf("mqtt", "robot")).toEqual(["mqtt", "broker", "robot"]);
    expect(routeOf("robot", "mqtt")).toEqual(["robot", "broker", "mqtt"]);
    expect(routeOf("mission", "vision")).toEqual(["mission", "vision"]);
  });

  it("moves along the stops, ending exactly on the last one", () => {
    const stops: [number, number, number][] = [[0, 0, 0], [10, 0, 0], [10, 0, 10]];
    expect(pointOnRoute(stops, 0)).toEqual([0, 0, 0]);
    expect(pointOnRoute(stops, 0.5)).toEqual([10, 0, 0]); // the middle stop, no lift at a stop
    expect(pointOnRoute(stops, 1)).toEqual([10, 0, 10]);
    expect(pointOnRoute(stops, 0.25)[1]).toBeGreaterThan(0); // arcs up mid-hop
  });

  it("puts desk y (left) on world -z", () => {
    expect(deskToWorld(20, 10)).toEqual([2, 0, -1]);
  });

  it("every focus leads back to the world", () => {
    for (const focus of Object.keys(PARENT) as (keyof typeof PARENT)[]) {
      let at: keyof typeof PARENT | null = focus;
      for (let i = 0; at && at !== "world"; i++) { expect(i).toBeLessThan(3); at = PARENT[at]; }
      expect(at).toBe("world");
    }
  });
});
