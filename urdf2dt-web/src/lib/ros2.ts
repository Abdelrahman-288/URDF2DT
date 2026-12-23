/** A motion as a trajectory_msgs/JointTrajectory message in YAML, the form the ros2 command line reads. */
export function rosTrajectory(names: readonly string[], m: { t: number[]; q: number[][]; qd: number[][]; qdd: number[][] }): string {
  const list = (values: number[]) => `[${values.map((v) => (Number.isInteger(v) ? v.toFixed(1) : String(v))).join(", ")}]`;
  const points = m.t.map((t, i) => {
    let sec = Math.floor(t);
    let nanosec = Math.round((t - sec) * 1e9);
    if (nanosec === 1e9) [sec, nanosec] = [sec + 1, 0];
    return `- positions: ${list(m.q[i])}\n  velocities: ${list(m.qd[i])}\n  accelerations: ${list(m.qdd[i])}\n  time_from_start: {sec: ${sec}, nanosec: ${nanosec}}`;
  });
  return `joint_names: [${names.map((n) => JSON.stringify(n)).join(", ")}]\npoints:\n${points.join("\n")}\n`;
}
