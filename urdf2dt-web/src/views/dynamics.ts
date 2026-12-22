import { ApiError } from "../lib/api";
import { formatNumber } from "../lib/format";
import { button, esc, matrixTable, parseList, stateBlock } from "../ui/dom";
import { errorState, linkCountLine, Mount, needRobot, reopen } from "./context";

/** Dynamics: gravity, Coriolis, mass matrix, and inverse or forward dynamics for given velocities and torques. */
export const mountDynamics: Mount = (root, ctx) => {
  const robot = ctx.session.robot;
  if (!robot) {
    root.innerHTML = needRobot(ctx);
    return;
  }
  const s = () => ctx.session.settings;
  const zeros = new Array<number>(robot.dof).fill(0).join(", ");
  const missing = robot.inertia_issues.filter((i) => i.code === "inertial_missing");
  const others = robot.inertia_issues.filter((i) => i.code !== "inertial_missing");

  root.innerHTML = `
    <div class="page">
      <header class="page-head">
        <h1>Dynamics</h1>
        <p class="muted">${linkCountLine(robot)} · SI: kg m², N m, rad/s², m/s² · counts the links of the chain, not parts on other branches</p>
      </header>
      ${missing.length >= robot.dof ? stateBlock({
        kind: "warning",
        title: `No inertial data for ${missing.length} link${missing.length === 1 ? "" : "s"}`,
        body: "Mass and inertia are zero where the URDF has no &lt;inertial&gt;. Gravity and dynamics results are not physical until the robot has inertia.",
      }) : missing.length > 0
        // A few massless links are usually frames such as tool0 or a flange: a note, not an alarm.
        ? `<p class="notice">Treated as massless (no &lt;inertial&gt;): ${esc(missing.map((i) => i.message.match(/'([^']+)'/)?.[1] ?? i.message).join(", "))}.</p>`
        : ""}
      ${robot.mass_estimated ? `<p class="notice"><strong>Some masses are estimates.</strong> The file gives none for these links, so they were guessed from the shapes as solid parts of one density. A real part can easily weigh half or twice as much. Structure lists each one.
        ${button("Use only the file's masses", 'data-action="estimate-off"', "ghost")}</p>`
        : missing.length > 0 && robot.source_path ? `<p>${button("Estimate the missing masses from the shapes", 'data-action="estimate-on"')}</p>` : ""}
      ${others.length > 0 ? `<p class="notice">${others.length} inertia note${others.length === 1 ? "" : "s"}: ${esc(others.map((i) => i.message).join(" "))}</p>` : ""}
      <section class="card">
        <form class="dyn-form" data-form="dyn">
          <label>q (from the workspace pose) <span class="mono small">${ctx.session.q.map((v) => formatNumber(v, s().precision)).join(", ")}</span></label>
          <label>qd (rad/s or m/s) <input class="mono" name="qd" value="${zeros}" /></label>
          <label>qdd (rad/s² or m/s²) for inverse dynamics <input class="mono" name="qdd" placeholder="leave empty to skip" /></label>
          <label>τ (N m or N) for forward dynamics <input class="mono" name="tau" placeholder="leave empty to skip" /></label>
          ${button("Compute", 'type="submit"', "primary")}
        </form>
      </section>
      <div class="grid-2" data-role="results" aria-live="polite">${stateBlock({ kind: "empty", title: "No results yet", body: "Press Compute." })}</div>
    </div>`;

  root.addEventListener("click", (event) => {
    const action = (event.target as HTMLElement).closest<HTMLElement>("[data-action]")?.dataset.action;
    if (action !== "estimate-on" && action !== "estimate-off") return;
    const on = action === "estimate-on";
    reopen(ctx, robot, { estimate_mass: on })
      .then(() => {
        if (on && !ctx.session.robot?.mass_estimated) ctx.notify("These links have no shape either, so there is nothing to estimate from.", "error");
        ctx.go("dynamics");
      })
      .catch((error: unknown) => ctx.notify(error instanceof Error ? error.message : "Could not reopen the robot.", "error"));
  });

  async function compute(form: HTMLFormElement): Promise<void> {
    const out = root.querySelector<HTMLElement>('[data-role="results"]')!;
    const read = (name: string): number[] | null | undefined => {
      const text = (form.elements.namedItem(name) as HTMLInputElement).value;
      if (text.trim() === "") return undefined;
      return parseList(text);
    };
    const qd = read("qd");
    const qdd = read("qdd");
    const tau = read("tau");
    if (qd === null || qdd === null || tau === null) {
      ctx.notify("Use numbers separated by commas.", "error");
      return;
    }
    if ((qd && qd.length !== robot!.dof) || (qdd && qdd.length !== robot!.dof) || (tau && tau.length !== robot!.dof)) {
      ctx.notify(`Each list needs ${robot!.dof} values.`, "error");
      return;
    }
    out.innerHTML = stateBlock({ kind: "loading", title: "Computing dynamics" });
    try {
      const body = { q: ctx.session.q, qd: qd ?? undefined, qdd: qdd ?? undefined, tau: tau ?? undefined };
      const r = await ctx.api.dynamics(robot!.id, body);
      const p = s().precision;
      const vector = (v: number[]) => v.map((x) => formatNumber(x, p)).join(" · ");
      const cards = [
        `<section class="card"><h2>Gravity g(q)</h2><p class="mono num">${vector(r.gravity_Nm)} N·m</p></section>`,
        `<section class="card"><h2>Coriolis C(q, qd)·qd</h2><p class="mono num">${vector(r.coriolis_Nm)} N·m</p></section>`,
        `<section class="card wide"><h2>Mass matrix M(q), kg m²</h2>${matrixTable(r.mass_matrix, (v) => formatNumber(v, p))}</section>`,
      ];
      if (r.inverse_dynamics_Nm) cards.push(`<section class="card"><h2>Inverse dynamics τ</h2><p class="mono num">${vector(r.inverse_dynamics_Nm)} N·m</p></section>`);
      if (r.forward_dynamics) cards.push(`<section class="card"><h2>Forward dynamics q̈</h2><p class="mono num">${vector(r.forward_dynamics)} rad/s² (m/s² prismatic)</p></section>`);
      if (r.forward_dynamics_error) cards.push(stateBlock({ kind: "warning", title: "No forward dynamics for this robot", body: esc(r.forward_dynamics_error) }));
      out.innerHTML = cards.join("");
    } catch (error) {
      out.innerHTML = error instanceof ApiError && error.code === "singular_mass_matrix"
        ? stateBlock({ kind: "warning", title: "The mass matrix is singular here", body: "Forward dynamics needs an invertible M(q). Change the pose or add inertia." })
        : errorState(error, "Try again");
    }
  }

  root.querySelector<HTMLFormElement>('[data-form="dyn"]')!.addEventListener("submit", (event) => {
    event.preventDefault();
    void compute(event.target as HTMLFormElement);
  });
  return undefined;
};
