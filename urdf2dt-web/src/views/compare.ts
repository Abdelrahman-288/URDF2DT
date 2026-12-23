import type { RobotInfo, Summary } from "../lib/api";
import { formatNumber } from "../lib/format";
import { IN_APP, pickFile } from "../lib/native";
import { readRecent } from "../lib/recent";
import { button, esc, stateBlock, table } from "../ui/dom";
import { errorState, Mount, needRobot } from "./context";

type Side = { info: RobotInfo; figures: Summary };
const or = (v: number | null, digits: number, unit: string) => (v === null ? '<span class="muted">not in the file</span>' : `${formatNumber(v, digits)} ${unit}`);

/** Compare: the open robot beside another one, with the figures that decide between two arms. */
export const mountCompare: Mount = (root, ctx) => {
  const robot = ctx.session.robot;
  if (!robot) {
    root.innerHTML = needRobot(ctx);
    return;
  }
  const recent = readRecent(window.localStorage).filter((r) => r.path !== robot.source_path);
  root.innerHTML = `
    <div class="page">
      <header class="page-head"><h1>Compare</h1><p class="muted">${esc(robot.name)} beside another robot.</p></header>
      <section class="card"><form class="row" data-form="compare">
        <label class="grow">Robot to compare with <input class="mono" name="path" list="recent-robots" placeholder="D:\\robots\\other.urdf" autocomplete="off" /></label>
        <datalist id="recent-robots">${recent.map((r) => `<option value="${esc(r.path)}">${esc(r.name)}</option>`).join("")}</datalist>
        ${IN_APP ? button("Browse…", 'data-action="browse"') : ""}${button("Compare", 'type="submit"', "primary")}
      </form></section>
      <div data-role="result" aria-live="polite">${stateBlock({ kind: "empty", title: "Choose the other robot", body: "Its file is only read; the robot you have open stays open." })}</div>
    </div>`;
  const out = root.querySelector<HTMLElement>('[data-role="result"]')!;
  const input = root.querySelector<HTMLInputElement>('[name="path"]')!;

  async function run(path: string): Promise<void> {
    out.innerHTML = stateBlock({ kind: "loading", title: "Comparing" });
    try {
      const other = await ctx.api.openPath(path);
      const [a, b] = await Promise.all([robot!, other].map(async (info): Promise<Side> => ({ info, figures: await ctx.api.summary(info.id) })));
      if (root.isConnected) out.innerHTML = comparison(a, b);
    } catch (error) {
      out.innerHTML = errorState(error);
    }
  }
  root.addEventListener("submit", (event) => {
    event.preventDefault();
    const path = input.value.trim();
    if (path) void run(path);
    else ctx.notify("Choose a robot file first.", "error");
  });
  root.addEventListener("click", (event) => {
    const action = (event.target as HTMLElement).closest<HTMLElement>("[data-action]")?.dataset.action;
    if (action === "go-start") ctx.go("start");
    const picked = action === "browse" ? pickFile("urdf") : null;
    if (picked) {
      input.value = picked;
      void run(picked);
    }
  });
  return undefined;
};

export function comparison(a: Side, b: Side): string {
  const row = (label: string, cell: (s: Side) => string) => [label, cell(a), cell(b)];
  const rows = [
    row("Tip link", (s) => `<span class="mono">${esc(s.info.tip_link)}</span>`),
    row("Joints", (s) => String(s.info.dof)),
    row("Reach from the base", (s) => `${formatNumber(s.figures.reach_m, 3)} m`),
    row("Mass of the arm", (s) => (s.figures.mass_kg > 0 ? `${formatNumber(s.figures.mass_kg, 1)} kg` : '<span class="muted">not in the file</span>')),
    row("Weight it holds in every pose", (s) => or(s.figures.payload_kg, 1, "kg")),
    row("Fastest tool speed", (s) => or(s.figures.tool_speed_m_s, 2, "m/s")),
  ];
  const joints = (s: Side) => table(["Joint", "Range", "Speed limit", "Torque limit", "To hold the arm"], s.figures.joints.map((j) => {
    const slide = j.type === "prismatic";
    const range = j.lower === null || j.upper === null ? "endless" : `${formatNumber(j.upper - j.lower, 2)} ${slide ? "m" : "rad"}`;
    return [`<span class="mono">${esc(j.joint)}</span>`, range, or(j.speed, 2, slide ? "m/s" : "rad/s"), or(j.effort, 1, slide ? "N" : "N m"), `${formatNumber(j.own_torque, 1)} ${slide ? "N" : "N m"}`];
  }));
  return `<section class="card">${table(["", esc(a.info.name), esc(b.info.name)], rows)}
      <p class="muted small">Weights are for an arm standing still, from the masses and torque limits in each file. Many files have rounded or placeholder limits: check them against the maker's data sheet.</p></section>
    <div class="grid-2 joint-compare">${[a, b].map((s) => `<section class="card"><h2>${esc(s.info.name)}</h2>${joints(s)}</section>`).join("")}</div>`;
}
