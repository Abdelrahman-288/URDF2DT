import { describe, expect, it, vi } from "vitest";
import { Command, DEFAULT_SHORTCUTS, filterCommands, shortcutOf } from "./commands";

const cmd = (id: string, title: string, group = "Model"): Command => ({ id, title, group, run: vi.fn() });
const list = [cmd("ws", "Go to Workspace"), cmd("kin", "Go to Kinematics"), cmd("undo", "Undo", "Edit"), cmd("deg", "Show angles in degrees", "Settings")];

describe("filterCommands", () => {
  it("returns everything for an empty query", () => {
    expect(filterCommands(list, "  ")).toHaveLength(4);
  });

  it("matches subsequences and ranks tighter matches first", () => {
    expect(filterCommands(list, "undo")[0].id).toBe("undo");
    expect(filterCommands(list, "kine").map((c) => c.id)).toEqual(["kin"]);
    expect(filterCommands(list, "zzz")).toEqual([]);
  });

  it("matches the group name too", () => {
    expect(filterCommands(list, "edit").map((c) => c.id)).toContain("undo");
  });
});

describe("shortcutOf", () => {
  const base = { ctrlKey: false, metaKey: false, shiftKey: false, altKey: false };
  it("writes modifiers in a fixed order", () => {
    expect(shortcutOf({ ...base, key: "z", ctrlKey: true, shiftKey: true })).toBe("Ctrl+Shift+Z");
    expect(shortcutOf({ ...base, key: "1", altKey: true })).toBe("Alt+1");
    expect(shortcutOf({ ...base, key: "Shift", shiftKey: true })).toBe("Shift");
  });

  it("maps Cmd to Ctrl so one table serves Windows, Linux and macOS", () => {
    expect(shortcutOf({ ...base, key: "k", metaKey: true })).toBe("Ctrl+K");
  });

  it("has a shortcut for every screen and for undo and redo", () => {
    expect(Object.values(DEFAULT_SHORTCUTS)).toEqual(expect.arrayContaining(["Ctrl+K", "Ctrl+Z", "Ctrl+Shift+Z", "Alt+1", "Alt+7"]));
  });
});
