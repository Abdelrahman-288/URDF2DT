import { describe, expect, it } from "vitest";
import { AUTOSAVE_KEY, markClean, pendingRecovery, writeAutosave } from "./recovery";

function memory() {
  const data = new Map<string, string>();
  return { getItem: (k: string) => data.get(k) ?? null, setItem: (k: string, v: string) => void data.set(k, v), data };
}

const state = { robotId: "r1", source: "robots/ur5/ur5_serial.urdf", q: [0.1, -0.2], savedAt: "2026-12-20T10:00:00Z" };

describe("autosave and recovery", () => {
  it("offers nothing when there is no save", () => {
    expect(pendingRecovery(memory())).toBeNull();
  });

  it("offers the pose after a session that did not exit cleanly", () => {
    const store = memory();
    writeAutosave(store, state);
    expect(pendingRecovery(store)).toEqual(state);
  });

  it("offers nothing after a clean exit", () => {
    const store = memory();
    writeAutosave(store, state);
    markClean(store);
    expect(pendingRecovery(store)).toBeNull();
  });

  it("ignores damaged saves instead of crashing", () => {
    const store = memory();
    store.setItem(AUTOSAVE_KEY, "{broken");
    expect(pendingRecovery(store)).toBeNull();
    store.setItem(AUTOSAVE_KEY, JSON.stringify({ clean: false, state: { q: ["x"] } }));
    expect(pendingRecovery(store)).toBeNull();
  });
});
