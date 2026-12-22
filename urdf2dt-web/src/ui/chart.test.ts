// @vitest-environment jsdom
import { describe, expect, it } from "vitest";
import { jointCharts, lineChart, ticks } from "./chart";

describe("charts", () => {
  it("uses round ticks", () => {
    expect(ticks(-1.05, 1.05)).toEqual([-1, -0.5, 0, 0.5, 1]);
    expect(ticks(0, 10, 5)).toEqual([0, 2, 4, 6, 8, 10]);
  });

  it("never draws more lines than there are colours, and says which were kept", () => {
    const host = document.createElement("div");
    lineChart(host, "Position", "rad", [0, 1], Array.from({ length: 10 }, (_, i) => ({ name: `j${i}`, values: [0, i] })));
    expect(host.querySelectorAll("polyline")).toHaveLength(8);
    expect(host.textContent).toContain("8 of 10");
    expect(host.textContent).not.toContain("j0");
  });

  it("keeps angles and lengths on separate axes, and shows values at the cursor", () => {
    const host = document.createElement("div");
    const chart = jointCharts(host, "Position", ["rad", "m"], [0, 1], ["turn", "slide"], ["revolute", "prismatic"], [[0, 0.1], [2, 0.3]]);
    expect([...host.querySelectorAll("figcaption .muted")].map((e) => e.textContent)).toEqual(["rad", "m"]);
    chart.cursor(1);
    expect([...host.querySelectorAll("[data-value]")].map((e) => e.textContent)).toEqual(["2", "0.3"]);
  });
});
