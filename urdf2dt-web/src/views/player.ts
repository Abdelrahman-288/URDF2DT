import type { Obstacle, RobotInfo } from "../lib/api";
import { sampleAt } from "../lib/pose";
import type { Chart } from "../ui/chart";
import { button } from "../ui/dom";
import { createRobotView, RobotView } from "../viewport/robotview";
import type { Ctx } from "./context";

/** 3D view with play, pause and a time slider, shared by Motion and Simulation. */
export const PLAYER = `
  <section class="viewport-wrap player" aria-label="3D viewport">
    <div class="viewport" data-role="viewport"></div>
    <div class="viewport-bar">
      ${button("Play", 'data-action="play" disabled')}
      <input type="range" class="slider" data-role="time" min="0" max="1" step="any" value="0" aria-label="Time" disabled />
      <span class="mono small" data-role="clock">0.00 s</span>
    </div>
  </section>`;

export interface Player {
  load(times: number[], q: number[][], charts: Chart[]): void;
  setObstacles(obstacles: readonly Obstacle[]): void;
  dispose(): void;
}

export function startPlayer(root: HTMLElement, ctx: Ctx, robot: RobotInfo): Player {
  const play = root.querySelector<HTMLButtonElement>('[data-action="play"]')!;
  const slider = root.querySelector<HTMLInputElement>('[data-role="time"]')!;
  const clock = root.querySelector<HTMLElement>('[data-role="clock"]')!;
  let view: RobotView | null = null;
  let disposed = false;
  let motion: { t: number[]; q: number[][]; charts: Chart[] } | null = null;
  let at = 0;
  let obstacles: readonly Obstacle[] = [];
  let started: number | null = null;

  createRobotView(root.querySelector<HTMLElement>('[data-role="viewport"]')!, ctx.api, robot, ctx.session.q, false, () => undefined, () => disposed)
    .then((made) => { view = made; view?.viewport.setObstacles(obstacles, new Set()); if (motion) show(); })
    .catch((error: unknown) => ctx.notify(error instanceof Error ? error.message : "Could not show the robot.", "error"));

  function show(): void {
    if (!motion) return;
    slider.value = String(at);
    clock.textContent = `${at.toFixed(2)} s`;
    motion.charts.forEach((c) => c.cursor(at));
    view?.show(sampleAt(motion.t, motion.q, at), false);
  }
  function stop(): void {
    started = null;
    play.textContent = "Play";
  }
  function step(now: number): void {
    if (disposed || started === null || !motion) return;
    const end = motion.t[motion.t.length - 1];
    at = Math.min(end, (now - started) / 1000);
    show();
    if (at >= end) stop();
    else requestAnimationFrame(step);
  }
  play.addEventListener("click", () => {
    if (started !== null || !motion) {
      stop();
      return;
    }
    if (at >= motion.t[motion.t.length - 1]) at = 0;
    started = performance.now() - at * 1000;
    play.textContent = "Pause";
    requestAnimationFrame(step);
  });
  slider.addEventListener("input", () => {
    stop();
    at = Number(slider.value);
    show();
  });

  return {
    load(t, q, charts) {
      stop();
      motion = { t, q, charts };
      at = 0;
      slider.max = String(t[t.length - 1]);
      slider.disabled = play.disabled = false;
      show();
    },
    setObstacles(next) {
      obstacles = next;
      view?.viewport.setObstacles(obstacles, new Set());
    },
    dispose() {
      disposed = true;
      view?.dispose();
    },
  };
}
