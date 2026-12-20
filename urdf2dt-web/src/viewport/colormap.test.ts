import { describe, expect, it } from "vitest";
import { colourAt, legendGradient } from "./colormap";

describe("manipulability colour scale", () => {
  it("runs from the first stop to the last and clamps outside [0, 1]", () => {
    expect(colourAt(0)[0]).toBeCloseTo(0x44 / 255);
    expect(colourAt(1)[0]).toBeCloseTo(0xfd / 255);
    expect(colourAt(-3)).toEqual(colourAt(0));
    expect(colourAt(7)).toEqual(colourAt(1));
    expect(colourAt(Number.NaN)).toEqual(colourAt(0));
  });

  it("gives a legend gradient with the same stops", () => {
    expect(legendGradient()).toMatch(/^linear-gradient\(to right, rgb\(68, 1, 84\)/);
  });
});
