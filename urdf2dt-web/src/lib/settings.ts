import { AngleUnit, DEFAULT_PRECISION, MAX_PRECISION, MIN_PRECISION } from "./format";

export type Theme = "night" | "light";

export interface Settings {
  precision: number;
  angleUnit: AngleUnit;
  theme: Theme;
}

export const DEFAULT_SETTINGS: Settings = { precision: DEFAULT_PRECISION, angleUnit: "rad", theme: "night" };
export const SETTINGS_KEY = "urdf2dt.settings";

/** Accepts only known values; anything else falls back to the default for that field. */
export function sanitizeSettings(value: unknown): Settings {
  const raw = (typeof value === "object" && value !== null ? value : {}) as Record<string, unknown>;
  const precision = Number.isInteger(raw.precision) ? (raw.precision as number) : DEFAULT_SETTINGS.precision;
  return {
    precision: Math.min(MAX_PRECISION, Math.max(MIN_PRECISION, precision)),
    angleUnit: raw.angleUnit === "deg" ? "deg" : "rad",
    theme: raw.theme === "light" ? "light" : "night",
  };
}

export function loadSettings(storage: Pick<Storage, "getItem">): Settings {
  try {
    const text = storage.getItem(SETTINGS_KEY);
    return sanitizeSettings(text === null ? {} : JSON.parse(text));
  } catch {
    return { ...DEFAULT_SETTINGS };
  }
}

export function saveSettings(storage: Pick<Storage, "setItem">, settings: Settings): void {
  storage.setItem(SETTINGS_KEY, JSON.stringify(sanitizeSettings(settings)));
}
