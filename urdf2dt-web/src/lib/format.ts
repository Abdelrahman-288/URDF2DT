/** Number display (plan 4c): chosen precision, degrees or radians, a unit on every value. */

export const DEFAULT_PRECISION = 4;
export const MIN_PRECISION = 0;
export const MAX_PRECISION = 12;
export type AngleUnit = "rad" | "deg";

/** Fixed-point text. A value that rounds to zero never shows a minus sign ("-0.0000" becomes "0.0000"). */
export function formatNumber(value: number, precision: number = DEFAULT_PRECISION): string {
  if (!Number.isInteger(precision) || precision < MIN_PRECISION || precision > MAX_PRECISION) {
    throw new RangeError(`precision must be an integer from ${MIN_PRECISION} to ${MAX_PRECISION}`);
  }
  if (!Number.isFinite(value)) return "—";
  if (Math.abs(value) >= 1e7) return value.toExponential(Math.min(precision, 6));
  const text = value.toFixed(precision);
  return Number(text) === 0 ? (0).toFixed(precision) : text;
}

/** Above this, a singular Jacobian's condition number is just "very large" (plan 4f review). */
export const SINGULAR_CONDITION_CAP = 1e12;

/** Condition number: "∞" when the smallest singular value is zero; a singular value above the cap reads "≥ 1e12 (singular)". */
export function formatCondition(value: number | null, singular: boolean, precision: number = DEFAULT_PRECISION): string {
  if (value === null) return "∞";
  if (singular && value > SINGULAR_CONDITION_CAP) return "≥ 1e12 (singular)";
  return formatNumber(value, precision);
}

/** An angle given in radians, shown in the chosen unit. */
export function formatAngle(valueRad: number, unit: AngleUnit, precision: number = DEFAULT_PRECISION): string {
  return formatNumber(unit === "deg" ? (valueRad * 180) / Math.PI : valueRad, precision);
}

/** Value with its unit, for example "0.3330 m" or "1.5708 rad". */
export function withUnit(text: string, unit: string): string {
  return `${text} ${unit}`;
}

/** Slider and input conversions: the model stores radians (and metres for prismatic joints). */
export function angleToUnit(valueRad: number, unit: AngleUnit): number {
  return unit === "deg" ? (valueRad * 180) / Math.PI : valueRad;
}

export function angleFromUnit(value: number, unit: AngleUnit): number {
  return unit === "deg" ? (value * Math.PI) / 180 : value;
}

/** Unit label of one joint coordinate: rad or deg for revolute joints, m for prismatic ones. */
export function coordinateUnit(prismatic: boolean, angleUnit: AngleUnit): string {
  return prismatic ? "m" : angleUnit;
}
