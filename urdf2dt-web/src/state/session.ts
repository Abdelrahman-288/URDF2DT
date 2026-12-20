import { History } from "./history";
import { RobotInfo } from "../lib/api";
import { DEFAULT_SETTINGS, Settings } from "../lib/settings";

/**
 * The one working state of the app: the open robot, its joint values (with undo and redo) and the
 * settings. Views subscribe and re-render when it changes.
 */
export class Session {
  robot: RobotInfo | null = null;
  settings: Settings = { ...DEFAULT_SETTINGS };
  private pose: History<number[]> = new History<number[]>([]);
  private listeners = new Set<() => void>();

  get q(): number[] {
    return this.pose.value;
  }

  get canUndo(): boolean {
    return this.pose.canUndo;
  }

  get canRedo(): boolean {
    return this.pose.canRedo;
  }

  subscribe(listener: () => void): () => void {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }

  emit(): void {
    for (const listener of this.listeners) listener();
  }

  /** Open a robot; its pose starts at the saved pose or at zero. */
  open(robot: RobotInfo): void {
    this.robot = robot;
    this.pose = new History<number[]>(robot.q ?? new Array<number>(robot.dof).fill(0));
    this.emit();
  }

  close(): void {
    this.robot = null;
    this.pose = new History<number[]>([]);
    this.emit();
  }

  /** Set joint values (SI). A value identical to the current pose is not recorded. */
  setPose(q: number[]): void {
    if (!this.robot) return;
    if (q.length !== this.robot.dof) throw new RangeError(`pose needs ${this.robot.dof} values`);
    if (q.every((v, i) => v === this.pose.value[i])) return;
    this.pose.push(q.slice());
    this.emit();
  }

  setJoint(index: number, value: number): void {
    const next = this.q.slice();
    next[index] = value;
    this.setPose(next);
  }

  undo(): boolean {
    const changed = this.pose.undo() !== undefined;
    if (changed) this.emit();
    return changed;
  }

  redo(): boolean {
    const changed = this.pose.redo() !== undefined;
    if (changed) this.emit();
    return changed;
  }

  setSettings(next: Settings): void {
    this.settings = { ...next };
    this.emit();
  }
}
