// @vitest-environment jsdom
import { describe, expect, it } from "vitest";
import { loadPoses, poseMatrix, sampleAt, savePoses } from "./pose";

describe("poses", () => {
  it("builds the URDF rotation Rz(yaw) Ry(pitch) Rx(roll)", () => {
    const m = poseMatrix([1, 2, 3, Math.PI / 2, 0, Math.PI / 2]);
    // The tool's y axis: roll takes it to z, yaw leaves it there.
    expect([m[0][1], m[1][1], m[2][1]].map((v) => Math.round(v * 1e9) / 1e9 + 0)).toEqual([0, 0, 1]);
    expect(m.map((r) => r[3])).toEqual([1, 2, 3, 1]);
  });

  it("interpolates between samples and holds the ends", () => {
    expect(sampleAt([0, 1, 2], [[0], [10], [30]], 1.5)).toEqual([20]);
    expect(sampleAt([0, 1, 2], [[0], [10], [30]], 9)).toEqual([30]);
    expect(sampleAt([0, 1, 2], [[0], [10], [30]], 0)).toEqual([0]);
  });

  it("keeps poses per robot and drops those that no longer fit", () => {
    const robot = { source_path: "/a.urdf", name: "a", tip_link: "t", dof: 2 };
    savePoses(window.localStorage, robot, [{ name: "home", q: [0, 1] }]);
    expect(loadPoses(window.localStorage, robot)).toEqual([{ name: "home", q: [0, 1] }]);
    expect(loadPoses(window.localStorage, { ...robot, dof: 3 })).toEqual([]);
    expect(loadPoses(window.localStorage, { ...robot, tip_link: "other" })).toEqual([]);
  });
});
