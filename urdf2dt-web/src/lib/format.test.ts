import { describe, expect, it } from "vitest";
import { angleFromUnit, angleToUnit, coordinateUnit, formatAngle, formatCondition, formatNumber } from "./format";

describe("formatCondition", () => {
  it("shows a singular condition number above 1e12 as a bound, not 1.24e18", () => {
    expect(formatCondition(1.24203533811281536e18, true)).toBe("≥ 1e12 (singular)");
  });

  it("keeps a large but non-singular value as a number", () => {
    expect(formatCondition(3e5, false)).toBe(formatNumber(3e5));
  });

  it("shows infinity when there is no finite condition number", () => {
    expect(formatCondition(null, true)).toBe("∞");
  });
});

describe("formatNumber", () => {
  it("shows four decimals by default (plan 4c: -0.0825 is not rounded to -0.083)", () => {
    expect(formatNumber(-0.0825)).toBe("-0.0825");
  });

  it("follows the chosen precision", () => {
    expect(formatNumber(0.1234567, 2)).toBe("0.12");
    expect(formatNumber(0.1234567, 0)).toBe("0");
    expect(formatNumber(1, 12)).toBe("1.000000000000");
  });

  it("never shows a minus sign on zero", () => {
    expect(formatNumber(-0.00001)).toBe("0.0000");
    expect(formatNumber(-0)).toBe("0.0000");
  });

  it("uses exponent form for very large values (a condition number near 1e16)", () => {
    expect(formatNumber(1.24203533811281536e16)).toBe("1.2420e+16");
    expect(formatNumber(12_345_678)).toBe("1.2346e+7");
  });

  it("shows a dash for values that are not finite", () => {
    expect(formatNumber(Number.NaN)).toBe("—");
    expect(formatNumber(Infinity)).toBe("—");
  });

  it("refuses precisions outside 0 to 12", () => {
    expect(() => formatNumber(1, 13)).toThrow(RangeError);
    expect(() => formatNumber(1, 1.5)).toThrow(RangeError);
  });
});

describe("angles", () => {
  it("shows pi as 180.0000 degrees (plan 4c: degree toggle)", () => {
    expect(formatAngle(Math.PI, "deg")).toBe("180.0000");
    expect(formatAngle(Math.PI, "rad")).toBe("3.1416");
  });

  it("converts both ways", () => {
    expect(angleToUnit(Math.PI / 2, "deg")).toBeCloseTo(90, 12);
    expect(angleFromUnit(90, "deg")).toBeCloseTo(Math.PI / 2, 12);
    expect(angleToUnit(0.5, "rad")).toBe(0.5);
  });

  it("labels prismatic coordinates in metres", () => {
    expect(coordinateUnit(true, "deg")).toBe("m");
    expect(coordinateUnit(false, "deg")).toBe("deg");
  });
});
