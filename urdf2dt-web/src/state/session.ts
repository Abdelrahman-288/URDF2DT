import { History } from "./history";
import { RobotInfo } from "../lib/api";
import { DEFAULT_SETTINGS, Settings } from "../lib/settings";

/** Everything undo and redo cover: joint values, the IK target position (metres) and the settings. */
export interface EditState {
  q: number[];
  target: number[] | null;
  settings: Settings;
}

/**
 * The one working state of the app: the open robot, its edits (with undo and redo) and the settings.
 * Views subscribe and re-render when it changes. Settings are part of the undo history, so Ctrl Z
 * also reverts a theme or precision change made after the last pose edit.
 */
export class Session {
  robot: RobotInfo | null = null;
  private edits: History<EditState> = new History<EditState>({ q: [], target: null, settings: { ...DEFAULT_SETTINGS } });
  private listeners = new Set<() => void>();

  get q(): number[] {
    return this.edits.value.q;
  }

  get target(): number[] | null {
    return this.edits.value.target;
  }

  get settings(): Settings {
    return this.edits.value.settings;
  }

  get canUndo(): boolean {
    return this.edits.canUndo;
  }

  get canRedo(): boolean {
    return this.edits.canRedo;
  }

  subscribe(listener: () => void): () => void {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }

  emit(): void {
    for (const listener of this.listeners) listener();
  }

  /** Open a robot; its pose starts at the saved pose or at the home pose, and the history starts afresh. */
  open(robot: RobotInfo): void {
    this.robot = robot;
    this.edits = new History<EditState>({
      q: robot.q ?? homePose(robot),
      target: null,
      settings: this.settings,
    });
    this.emit();
  }

  close(): void {
    this.robot = null;
    this.edits = new History<EditState>({ q: [], target: null, settings: this.settings });
    this.emit();
  }

  /** Set joint values (SI). A value identical to the current pose is not recorded. */
  setPose(q: number[]): void {
    if (!this.robot) return;
    if (q.length !== this.robot.dof) throw new RangeError(`pose needs ${this.robot.dof} values`);
    if (q.every((v, i) => v === this.q[i])) return;
    this.edits.push({ ...this.edits.value, q: q.slice() });
    this.emit();
  }

  /** Set one joint. ``continuing`` (later steps of one slider drag) replaces the last undo step instead of adding one. */
  setJoint(index: number, value: number, continuing = false): void {
    const next = this.q.slice();
    next[index] = value;
    if (!continuing) {
      this.setPose(next);
      return;
    }
    if (!this.robot || next.every((v, i) => v === this.q[i])) return;
    this.edits.replaceCurrent({ ...this.edits.value, q: next });
    this.emit();
  }

  /** The IK target position in metres, or null to follow the current tool position. */
  setTarget(target: number[] | null): void {
    if (!this.robot) return;
    const same = target === null ? this.target === null
      : this.target !== null && target.every((v, i) => v === this.target![i]);
    if (same) return;
    this.edits.push({ ...this.edits.value, target: target === null ? null : target.slice() });
    this.emit();
  }

  /** Settings are recorded for undo only while a robot is open; before that they are just stored. */
  setSettings(next: Settings): void {
    const value = { ...next };
    const current = this.settings;
    if (value.precision === current.precision && value.angleUnit === current.angleUnit && value.theme === current.theme) return;
    if (this.robot) this.edits.push({ ...this.edits.value, settings: value });
    else this.edits.replaceCurrent({ ...this.edits.value, settings: value });
    this.emit();
  }

  undo(): boolean {
    const changed = this.edits.undo() !== undefined;
    if (changed) this.emit();
    return changed;
  }

  redo(): boolean {
    const changed = this.edits.redo() !== undefined;
    if (changed) this.emit();
    return changed;
  }
}

/** Zero for every joint, moved to the nearest limit where zero is not allowed (Panda joint 4, for one). */
export function homePose(robot: RobotInfo): number[] {
  const limits = robot.joint_limits;
  return Array.from({ length: robot.dof }, (_, i) =>
    Math.min(Math.max(0, limits?.lower[i] ?? -Infinity), limits?.upper[i] ?? Infinity));
}
