import type { Api, RobotInfo } from "../lib/api";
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

/** The message a user can act on: the API's own text for API errors, a plain line otherwise. */
export function errorText(error: unknown): { title: string; body: string } {
  if (error instanceof ApiError) {
    const issues = error.issues.map((i) => `<li><code>${esc(i.code)}</code> ${esc(i.message)}</li>`).join("");
    return {
      title: error.code === "unreachable" ? "The robot engine is not running" : `Request failed (${error.status})`,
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
