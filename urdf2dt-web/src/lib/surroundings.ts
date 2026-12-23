import type { Obstacle } from "./api";

/** What stands around one robot: kept on this computer and used by the checks, Motion and the 3D view. */
export interface Surroundings { floor: boolean; obstacles: Obstacle[] }

type RobotKey = { source_path: string | null; name: string };
const key = (robot: RobotKey) => `urdf2dt.surroundings.${robot.source_path ?? robot.name}`;
export const SIZE_LABELS: Record<Obstacle["kind"], string[]> = {
  box: ["Length x", "Width y", "Height z"], cylinder: ["Radius", "Height"], sphere: ["Radius"],
};

/** Ready-made pieces; each is moved and resized afterwards. */
export const PRESETS: Record<string, Omit<Obstacle, "name">> = {
  Table: { kind: "box", size_m: [0.8, 1.2, 0.04], xyz_m: [0.7, 0, -0.02], rpy_rad: [0, 0, 0] },
  Wall: { kind: "box", size_m: [0.1, 2, 2], xyz_m: [-0.6, 0, 1], rpy_rad: [0, 0, 0] },
  Box: { kind: "box", size_m: [0.3, 0.3, 0.3], xyz_m: [0.5, 0.3, 0.15], rpy_rad: [0, 0, 0] },
  Post: { kind: "cylinder", size_m: [0.05, 1.5], xyz_m: [0.5, -0.3, 0.75], rpy_rad: [0, 0, 0] },
  Ball: { kind: "sphere", size_m: [0.1], xyz_m: [0.5, 0, 0.5], rpy_rad: [0, 0, 0] },
};

export function validObstacle(o: Obstacle): boolean {
  const all = (values: unknown, count: number) => Array.isArray(values) && values.length === count && values.every(Number.isFinite);
  return typeof o?.name === "string" && o.name !== "" && o.kind in SIZE_LABELS && all(o.size_m, SIZE_LABELS[o.kind].length)
    && o.size_m.every((v) => v > 0) && all(o.xyz_m, 3) && all(o.rpy_rad, 3);
}

export function loadSurroundings(storage: Pick<Storage, "getItem">, robot: RobotKey): Surroundings {
  try {
    const raw = JSON.parse(storage.getItem(key(robot)) ?? "{}") as Partial<Surroundings>;
    return { floor: raw.floor === true, obstacles: (raw.obstacles ?? []).filter(validObstacle) };
  } catch {
    return { floor: false, obstacles: [] };
  }
}

export function saveSurroundings(storage: Pick<Storage, "setItem">, robot: RobotKey, value: Surroundings): void {
  storage.setItem(key(robot), JSON.stringify(value));
}

/** "Box", then "Box 2", "Box 3": the engine needs every name once. */
export function freeName(wanted: string, others: readonly Obstacle[]): string {
  const taken = new Set(others.map((o) => o.name));
  let name = wanted;
  for (let i = 2; taken.has(name); i++) name = `${wanted} ${i}`;
  return name;
}
