import { describe, expect, it } from "vitest";
import { addRecent, keepExisting, readRecent, RECENT_KEY, RECENT_LIMIT, RecentItem } from "./recent";

const a: RecentItem = { path: "/x/a.urdf", name: "a", openedAt: "1" };
const b: RecentItem = { path: "/x/b.urdf", name: "b", openedAt: "2" };
const gone: RecentItem = { path: "D:/other-computer/gone.urdf", name: "gone", openedAt: "3" };

describe("recent items", () => {
  it("puts the newest first and does not repeat a path", () => {
    expect(addRecent([a, b], { ...a, openedAt: "9" }).map((r) => r.openedAt)).toEqual(["9", "2"]);
  });

  it("caps the list", () => {
    const many = Array.from({ length: RECENT_LIMIT + 3 }, (_, i) => ({ path: `/p${i}`, name: `${i}`, openedAt: "0" }));
    expect(addRecent(many, { path: "/new", name: "new", openedAt: "1" })).toHaveLength(RECENT_LIMIT);
  });

  it("shows only items that exist (plan 4c)", () => {
    expect(keepExisting([a, gone, b], new Set([a.path, b.path]))).toEqual([a, b]);
  });

  it("reads storage defensively", () => {
    const store = { getItem: (k: string) => (k === RECENT_KEY ? JSON.stringify([a, { path: 1 }, "junk"]) : null) };
    expect(readRecent(store)).toEqual([a]);
    expect(readRecent({ getItem: () => "not json" })).toEqual([]);
  });
});
