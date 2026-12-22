import { describe, expect, it } from "vitest";
import { MENU, parseRoute, ROUTES, routeHash } from "./routes";

describe("routes", () => {
  it("reads the screen from the hash and falls back to Start", () => {
    expect(parseRoute("#/kinematics")).toBe("kinematics");
    expect(parseRoute("#kinematics")).toBe("kinematics");
    expect(parseRoute("")).toBe("start");
    expect(parseRoute("#/nope")).toBe("start");
    expect(parseRoute("#/analysis?x=1")).toBe("analysis");
  });

  it("writes the hash for a screen", () => {
    expect(routeHash("dynamics")).toBe("#/dynamics");
  });

  it("has the four menu groups, and every screen except Start and Settings is in one of them", () => {
    expect(MENU.map((g) => g.name)).toEqual(["Model", "Simulate", "Verify", "Share"]);
    const linked = MENU.flatMap((g) => g.items.map((i) => i.route));
    expect([...linked, "start", "settings"].sort()).toEqual(Object.keys(ROUTES).sort());
  });
});
