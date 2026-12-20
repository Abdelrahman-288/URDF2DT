import { TreeResponse } from "../lib/api";
import { formatAngle, formatNumber } from "../lib/format";
import { esc, stateBlock, table } from "../ui/dom";
import { errorState, linkCountLine, Mount, needRobot } from "./context";

/** Structure, read-only: links and joints of the whole tree, and which of them form the chain. */
export const mountStructure: Mount = (root, ctx) => {
  const robot = ctx.session.robot;
  if (!robot) {
    root.innerHTML = needRobot(ctx);
    return;
  }
  const s = () => ctx.session.settings;
  root.innerHTML = `
    <div class="page">
      <header class="page-head">
        <h1>Structure</h1>
        <p class="muted">${linkCountLine(robot)} · read only · ${esc(robot.name)}</p>
      </header>
      <div data-role="body">${stateBlock({ kind: "loading", title: "Reading the tree" })}</div>
    </div>`;
  const body = root.querySelector<HTMLElement>('[data-role="body"]')!;

  const paint = (tree: TreeResponse) => {
    const chain = new Set(tree.chain.links);
    const limitText = (j: TreeResponse["joints"][number]) => {
      if (!j.limit) return "—";
      const prismatic = j.type === "prismatic";
      const f = (v: number | null) => (v === null ? "∞" : prismatic ? formatNumber(v, s().precision) : formatAngle(v, s().angleUnit, s().precision));
      return `${f(j.limit.lower)} … ${f(j.limit.upper)} ${prismatic ? "m" : s().angleUnit}`;
    };
    const joints = table(
      ["Joint", "Type", "Parent → child", "Axis", "Origin (m)", "Limits", "Chain"],
      tree.joints.map((j) => [
        `<span class="mono">${esc(j.name)}</span>${j.mimic ? ' <span class="badge">mimic</span>' : ""}`,
        esc(j.type),
        `<span class="mono">${esc(j.parent)} → ${esc(j.child)}</span>`,
        `<span class="mono num">${j.axis.map((v) => formatNumber(v, 2)).join(" ")}</span>`,
        `<span class="mono num">${j.xyz_m.map((v) => formatNumber(v, s().precision)).join(" ")}</span>`,
        `<span class="mono num">${limitText(j)}</span>`,
        chain.has(j.child) ? "yes" : "no",
      ]),
    );
    const links = tree.links.map((l) => `<li class="mono ${chain.has(l) ? "on-chain" : ""}">${esc(l)}</li>`).join("");
    body.innerHTML = `
      <div class="grid-2">
        <section class="card"><h2>Roots</h2><p class="mono">${tree.roots.map(esc).join(", ") || "—"}</p>
          <h2>Links (${tree.links.length})</h2><p class="muted small">Links on the chain are marked. Count from the API, one function.</p><ul class="link-list">${links}</ul></section>
        <section class="card"><h2>Inertia and import</h2>
          ${robot!.inertia_issues.length === 0 ? "<p>No inertia issues.</p>" : `<ul class="issues">${robot!.inertia_issues.map((i) => `<li><code>${esc(i.code)}</code> ${esc(i.message)}</li>`).join("")}</ul>`}
          ${robot!.warnings.length === 0 ? "<p>No import warnings.</p>" : `<h3>Import warnings (${robot!.warnings.length})</h3><ul class="issues">${robot!.warnings.map((w) => `<li><code>${esc(w.code)}</code> ${esc(w.message)}</li>`).join("")}</ul>`}
        </section>
      </div>
      <section class="card wide"><h2>Joints</h2>${joints}</section>`;
  };

  ctx.api.tree(robot.id)
    .then(paint)
    .catch((error: unknown) => {
      body.innerHTML = errorState(error, "Reload");
    });
  return undefined;
};
