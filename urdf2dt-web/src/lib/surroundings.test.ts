import { expect, it } from "vitest";
import { freeName, loadSurroundings, PRESETS, saveSurroundings, validObstacle } from "./surroundings";

it("keeps obstacles per robot and leaves out what cannot be used", () => {
  const data = new Map<string, string>();
  const storage = { getItem: (k: string) => data.get(k) ?? null, setItem: (k: string, v: string) => void data.set(k, v) };
  const robot = { source_path: "a.urdf", name: "a" };
  const table = { name: "Table", ...PRESETS.Table };
  saveSurroundings(storage, robot, { floor: true, obstacles: [table, { ...table, name: "bad", size_m: [1, -1, 1] }] });
  expect(loadSurroundings(storage, robot)).toEqual({ floor: true, obstacles: [table] });
  expect(loadSurroundings(storage, { source_path: "b.urdf", name: "b" })).toEqual({ floor: false, obstacles: [] });
  expect(freeName("Table", [table, { ...table, name: "Table 2" }])).toBe("Table 3");
  expect(Object.values(PRESETS).every((p) => validObstacle({ name: "x", ...p }))).toBe(true);
});
