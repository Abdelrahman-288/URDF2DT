import { describe, expect, it } from "vitest";
import { Session } from "./session";
import type { RobotInfo } from "../lib/api";

const robot = {
  id: "r1", dof: 3, q: undefined, joint_limits: { lower: [null, -1, -2], upper: [null, 1, 2], units: "" },
} as unknown as RobotInfo;

describe("Session", () => {
  it("starts at zero pose and records each change for undo", () => {
    const s = new Session();
    s.open(robot);
    expect(s.q).toEqual([0, 0, 0]);
    s.setJoint(0, 0.5);
    s.setJoint(2, -1);
    expect(s.undo()).toBe(true);
    expect(s.q).toEqual([0.5, 0, 0]);
    expect(s.redo()).toBe(true);
    expect(s.q).toEqual([0.5, 0, -1]);
  });

  it("starts inside the limits when a joint does not allow zero", () => {
    const s = new Session();
    // Panda-like: joint 2 lives in [-3.07, -0.07], joint 3 in [0.5, 3.75].
    s.open({ ...robot, joint_limits: { lower: [null, -3.07, 0.5], upper: [null, -0.07, 3.75], units: "" } });
    expect(s.q).toEqual([0, -0.07, 0.5]);
  });

  it("records one slider drag as one undo step", () => {
    const s = new Session();
    s.open(robot);
    s.setJoint(1, 0.1);
    s.setJoint(1, 0.2, true);
    s.setJoint(1, 0.3, true);
    expect(s.q).toEqual([0, 0.3, 0]);
    expect(s.undo()).toBe(true);
    expect(s.q).toEqual([0, 0, 0]);
    expect(s.redo()).toBe(true);
    expect(s.q).toEqual([0, 0.3, 0]);
  });

  it("does not record an unchanged pose", () => {
    const s = new Session();
    s.open(robot);
    s.setPose([0, 0, 0]);
    expect(s.canUndo).toBe(false);
  });

  it("refuses a pose of the wrong length", () => {
    const s = new Session();
    s.open(robot);
    expect(() => s.setPose([1, 2])).toThrow(RangeError);
  });

  it("notifies subscribers and stops after unsubscribe", () => {
    const s = new Session();
    let count = 0;
    const off = s.subscribe(() => count++);
    s.open(robot);
    off();
    s.setJoint(0, 1);
    expect(count).toBe(1);
  });

  it("starts from the saved pose when the robot carries one", () => {
    const s = new Session();
    s.open({ ...robot, q: [1, 2, 3] } as RobotInfo);
    expect(s.q).toEqual([1, 2, 3]);
  });

  it("records the IK target and reverts it with undo", () => {
    const s = new Session();
    s.open(robot);
    s.setTarget([0.1, 0.2, 0.3]);
    expect(s.target).toEqual([0.1, 0.2, 0.3]);
    s.setJoint(0, 1);
    expect(s.undo()).toBe(true);
    expect(s.target).toEqual([0.1, 0.2, 0.3]);
    expect(s.undo()).toBe(true);
    expect(s.target).toBeNull();
  });

  it("records a settings change and reverts it with undo, keeping the pose", () => {
    const s = new Session();
    s.open(robot);
    s.setJoint(1, 0.5);
    s.setSettings({ precision: 2, angleUnit: "deg", theme: "light" });
    expect(s.settings.precision).toBe(2);
    expect(s.undo()).toBe(true);
    expect(s.settings.precision).toBe(4);
    expect(s.settings.theme).toBe("night");
    expect(s.q).toEqual([0, 0.5, 0]);
  });

  it("stores settings without recording them when no robot is open", () => {
    const s = new Session();
    s.setSettings({ precision: 6, angleUnit: "rad", theme: "night" });
    expect(s.settings.precision).toBe(6);
    expect(s.canUndo).toBe(false);
  });
});
