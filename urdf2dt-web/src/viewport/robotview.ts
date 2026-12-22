import type { Api, RobotInfo } from "../lib/api";
import type { Viewport } from "./scene";

/** The open robot in 3D: loads its shapes once and follows the pose it is given. */
export interface RobotView {
  viewport: Viewport;
  status: string;
  show(q: number[], dhFrames: boolean): void;
  dispose(): void;
}

export async function createRobotView(host: HTMLElement, api: Api, robot: RobotInfo, q: number[], dhFrames: boolean,
  onError: (error: unknown) => void, cancelled: () => boolean): Promise<RobotView | null> {
  // three.js is loaded when a robot is shown, so the start page and the other screens stay small.
  const [{ visuals }, first, { createViewport }] = await Promise.all([api.visuals(robot.id), api.frames(robot.id, q), import("./scene")]);
  if (cancelled()) return null;
  const viewport = createViewport(host);
  viewport.setFrames(first, dhFrames);
  viewport.fitView();
  const loaded = await viewport.setVisuals(visuals, (url) => url);
  if (cancelled()) {
    viewport.dispose();
    return null;
  }
  viewport.fitView();

  let busy = false;
  let disposed = false;
  let next: { q: number[]; dh: boolean } | null = null;
  /** One pose request at a time; while one is out, later poses are merged into a single follow-up. */
  async function run(): Promise<void> {
    if (busy) return;
    busy = true;
    while (next && !disposed) {
      const wanted: { q: number[]; dh: boolean } = next;
      next = null;
      try {
        const frames = await api.frames(robot.id, wanted.q);
        if (!disposed) viewport.setFrames(frames, wanted.dh);
      } catch (error) {
        onError(error);
      }
    }
    busy = false;
  }
  return {
    viewport,
    status: `${loaded.meshes} meshes${loaded.simplified ? `, ${loaded.simplified} simplified` : ""}`,
    show(pose, dh) {
      next = { q: pose.slice(), dh };
      void run();
    },
    dispose() {
      disposed = true;
      viewport.dispose();
    },
  };
}
