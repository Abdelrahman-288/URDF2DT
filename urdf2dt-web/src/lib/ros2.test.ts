import { expect, it } from "vitest";
import { rosTrajectory } from "./ros2";

it("writes a joint trajectory message", () => {
  const text = rosTrajectory(["a", "b"], { t: [0, 1.9999999999], q: [[0, 0.5], [1, -1e-9]], qd: [[0, 0], [0, 0]], qdd: [[1, 2], [3, 4]] });
  expect(text).toBe(`joint_names: ["a", "b"]
points:
- positions: [0.0, 0.5]
  velocities: [0.0, 0.0]
  accelerations: [1.0, 2.0]
  time_from_start: {sec: 0, nanosec: 0}
- positions: [1.0, -1e-9]
  velocities: [0.0, 0.0]
  accelerations: [3.0, 4.0]
  time_from_start: {sec: 2, nanosec: 0}
`);
});
