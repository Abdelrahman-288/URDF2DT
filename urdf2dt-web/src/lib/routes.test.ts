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

  it("has the four menu groups, and only the 1.0 screens are linked (Reports is one of them)", () => {
    expect(MENU.map((g) => g.name)).toEqual(["Model", "Simulate", "Verify", "Share"]);
    const linked = MENU.flatMap((g) => g.items.filter((i) => i.route).map((i) => i.route));
    expect(linked.sort()).toEqual(["analysis", "dynamics", "kinematics", "reports", "structure", "workspace"]);
    expect(Object.keys(ROUTES)).toHaveLength(8);
  });
});
