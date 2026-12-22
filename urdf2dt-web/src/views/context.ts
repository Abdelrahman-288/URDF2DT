import type { Api, OpenOptions, RobotInfo } from "../lib/api";
import { ApiError } from "../lib/api";
import type { Route } from "../lib/routes";
import type { Session } from "../state/session";
import { esc, stateBlock } from "../ui/dom";

export interface Ctx {
  api: Api;
  session: Session;
  go(route: Route): void;
  notify(message: string, kind?: "ok" | "error"): void;
}

/** The message a user can act on: the engine's own text for its errors, a plain line otherwise. */
export function errorText(error: unknown): { title: string; body: string } {
  if (error instanceof ApiError) {
    const issues = error.issues.map((i) => `<li><code>${esc(i.code)}</code> ${esc(i.message)}</li>`).join("");
    return {
      title: error.code === "unreachable" ? "The robot engine is not running" : error.status >= 500 ? "The robot engine failed" : "That did not work",
      body: `${esc(error.message)}${issues ? `<ul class="issues">${issues}</ul>` : ""}`,
    };
  }
  return { title: "Something went wrong", body: esc(error instanceof Error ? error.message : String(error)) };
}

export function errorState(error: unknown, retry?: string): string {
  const { title, body } = errorText(error);
  return stateBlock({ kind: "error", title, body, actions: retry ? `<button type="button" class="btn" data-action="retry">${esc(retry)}</button>` : "" });
}

export function needRobot(_ctx: Ctx): string {
  return stateBlock({
    kind: "empty",
    title: "No robot open",
    body: "Open the sample industrial arm or a URDF file to start.",
    actions: `<button type="button" class="btn btn-primary" data-action="go-start">Open a robot</button>`,
  });
}

export function linkCountLine(info: RobotInfo): string {
  return `${info.link_count} links <span class="muted" title="${esc(info.link_count_note)}">(counted from the chain)</span>`;
}

export type Mount = (root: HTMLElement, ctx: Ctx) => void | (() => void);

/** Open the same file again with other options, keeping the pose when it still fits. */
export async function reopen(ctx: Ctx, robot: RobotInfo, changes: OpenOptions): Promise<void> {
  const q = ctx.session.q;
  const info = await ctx.api.openPath(robot.source_path!, {
    tip: robot.tip_link, repair: robot.warnings.some((w) => w.code === "repaired"), estimate_mass: robot.mass_estimated, ...changes,
  });
  const same = info.joint_names.join() === robot.joint_names.join();
  ctx.session.open(same ? { ...info, q } : info);
}
