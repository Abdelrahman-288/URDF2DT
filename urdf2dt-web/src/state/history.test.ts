import { describe, expect, it } from "vitest";
import { History } from "./history";

describe("History", () => {
  it("undoes and redoes in order", () => {
    const h = new History([0, 0]);
    h.push([1, 0]);
    h.push([1, 2]);
    expect(h.undo()).toEqual([1, 0]);
    expect(h.undo()).toEqual([0, 0]);
    expect(h.undo()).toBeUndefined();
    expect(h.redo()).toEqual([1, 0]);
    expect(h.value).toEqual([1, 0]);
  });

  it("clears the redo branch on a new edit", () => {
    const h = new History(0);
    h.push(1);
    h.undo();
    h.push(2);
    expect(h.canRedo).toBe(false);
    expect(h.value).toBe(2);
  });

  it("ignores a push of the same object", () => {
    const state = { q: [0] };
    const h = new History(state);
    h.push(state);
    expect(h.canUndo).toBe(false);
  });

  it("keeps at most the limit of undo steps", () => {
    const h = new History(0, 3);
    for (let i = 1; i <= 10; i++) h.push(i);
    let steps = 0;
    while (h.undo() !== undefined) steps++;
    expect(steps).toBe(3);
    expect(h.value).toBe(7);
  });
});
