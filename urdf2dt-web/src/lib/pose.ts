/** Roll, pitch, yaw (rad, fixed axes as in URDF) and a position (m) as a row-major 4x4 matrix. */
export function poseMatrix([x, y, z, roll, pitch, yaw]: number[]): number[][] {
  const [cr, sr, cp, sp, cy, sy] = [Math.cos(roll), Math.sin(roll), Math.cos(pitch), Math.sin(pitch), Math.cos(yaw), Math.sin(yaw)];
  return [
    [cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr, x],
    [sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr, y],
    [-sp, cp * sr, cp * cr, z],
    [0, 0, 0, 1],
  ];
}

export interface SavedPose { name: string; q: number[] }

const key = (robot: { source_path: string | null; name: string; tip_link: string }) => `urdf2dt.poses.${robot.source_path ?? robot.name}|${robot.tip_link}`;

/** Poses kept on this computer for one robot file and tip. */
export function loadPoses(storage: Storage, robot: { source_path: string | null; name: string; tip_link: string; dof: number }): SavedPose[] {
  try {
    const found = JSON.parse(storage.getItem(key(robot)) ?? "[]") as SavedPose[];
    return found.filter((p) => Array.isArray(p.q) && p.q.length === robot.dof && p.q.every(Number.isFinite));
  } catch {
    return [];
  }
}

export function savePoses(storage: Storage, robot: { source_path: string | null; name: string; tip_link: string }, poses: SavedPose[]): void {
  storage.setItem(key(robot), JSON.stringify(poses));
}

/** Joint values at time ``t`` between the samples of a motion. */
export function sampleAt(times: number[], q: number[][], t: number): number[] {
  let i = times.findIndex((v) => v >= t);
  if (i === 0) return q[0];
  if (i < 0) i = times.length - 1;
  const u = Math.min(1, (t - times[i - 1]) / Math.max(1e-12, times[i] - times[i - 1]));
  return q[i].map((v, j) => q[i - 1][j] + u * (v - q[i - 1][j]));
}
