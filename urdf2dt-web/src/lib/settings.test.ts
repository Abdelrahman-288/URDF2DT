import { describe, expect, it } from "vitest";
import { DEFAULT_SETTINGS, loadSettings, sanitizeSettings, saveSettings, SETTINGS_KEY } from "./settings";

function memory(initial: Record<string, string> = {}) {
  const data = new Map(Object.entries(initial));
  return {
    getItem: (k: string) => data.get(k) ?? null,
    setItem: (k: string, v: string) => void data.set(k, v),
    data,
  };
}

describe("settings", () => {
  it("defaults to four decimals, radians and the night theme", () => {
    expect(loadSettings(memory())).toEqual({ precision: 4, angleUnit: "rad", theme: "night" });
    expect(DEFAULT_SETTINGS.precision).toBe(4);
  });

  it("keeps the stored choices and clamps precision", () => {
    const store = memory({ [SETTINGS_KEY]: JSON.stringify({ precision: 99, angleUnit: "deg", theme: "light" }) });
    expect(loadSettings(store)).toEqual({ precision: 12, angleUnit: "deg", theme: "light" });
  });

  it("falls back to defaults on corrupt storage", () => {
    expect(loadSettings(memory({ [SETTINGS_KEY]: "{not json" }))).toEqual(DEFAULT_SETTINGS);
  });

  it("rejects unknown values field by field", () => {
    expect(sanitizeSettings({ angleUnit: "turns", theme: "blue", precision: 2.5 })).toEqual(DEFAULT_SETTINGS);
  });

  it("round-trips through save and load", () => {
    const store = memory();
    saveSettings(store, { precision: 6, angleUnit: "deg", theme: "light" });
    expect(loadSettings(store)).toEqual({ precision: 6, angleUnit: "deg", theme: "light" });
  });
});
