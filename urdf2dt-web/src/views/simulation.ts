import { formatNumber } from "../lib/format";
import { loadPoses } from "../lib/pose";
import { jointCharts, lineChart } from "../ui/chart";
import { button, esc, stateBlock } from "../ui/dom";
import { errorState, Mount, needRobot } from "./context";
import { PLAYER, startPlayer } from "./player";

/** Simulation: let the robot fall with the motors off, or let the motors pull it to a pose. And: would it tip over? */
export const mountSimulation: Mount = (root, ctx) => {
  const robot = ctx.session.robot;
  if (!robot) {
    root.innerHTML = needRobot(ctx);
    return;
  }
  const poses = loadPoses(window.localStorage, robot);
  root.innerHTML = `
    <div class="page wide">
      <header class="page-head"><h1>Simulation</h1><p class="muted">Rigid bodies under gravity, starting at rest from the current pose. The joint limits are hard stops; there is no contact with the floor or between links.</p></header>
      <div class="player-grid">
        ${PLAYER}
        <aside class="panel">
          <h2>Run</h2>
          <form class="stack" data-form="simulate">
            <label>Motors <select name="mode">
              <option value="free">Off: the arm falls</option>
              <option value="current">On: hold the current pose</option>
              ${poses.map((p, i) => `<option value="${i}">On: go to ${esc(p.name)}</option>`).join("")}</select></label>
            <label>Seconds <input name="seconds" type="number" min="0.1" max="10" step="any" value="2" required /></label>
            <label>Joint damping (N m s/rad or N s/m) <input name="damping" type="number" min="0" max="10000" step="any" value="0" required /></label>
            ${button("Simulate", 'type="submit"', "primary")}
          </form>
          ${robot.mass_estimated ? `<p class="notice">Some masses are estimates, so treat this as a sketch.</p>` : ""}
          <div data-role="summary" aria-live="polite"></div>
          <h2>Balance</h2>
          <p class="muted small">For a robot that stands freely on level ground: is its weight above the parts that touch the ground?</p>
          ${button("Check balance at this pose", 'data-action="balance"')}
          <div data-role="balance" aria-live="polite"></div>
        </aside>
      </div>
      <div class="charts" data-role="charts"></div>
    </div>`;
  const player = startPlayer(root, ctx, robot);
  const summary = root.querySelector<HTMLElement>('[data-role="summary"]')!;
  const charts = root.querySelector<HTMLElement>('[data-role="charts"]')!;

  root.addEventListener("submit", (event) => {
    event.preventDefault();
    const form = event.target as HTMLFormElement;
    const value = (name: string) => (form.elements.namedItem(name) as HTMLInputElement).value;
    const mode = value("mode");
    summary.innerHTML = stateBlock({ kind: "loading", title: "Simulating" });
    ctx.api.simulate(robot.id, {
      q: ctx.session.q, mode: mode === "free" ? "free" : "hold", seconds: Number(value("seconds")), damping: Number(value("damping")),
      ...(mode === "free" ? {} : { target: mode === "current" ? ctx.session.q : poses[Number(mode)].q }),
    }).then((r) => {
      if (!root.isConnected) return;
      const deg = ctx.session.settings.angleUnit === "deg" ? 180 / Math.PI : 1;
      charts.innerHTML = "<div></div><div></div><div></div>";
      const [a, b, c] = [...charts.children] as HTMLElement[];
      player.load(r.t, r.q, [
        jointCharts(a, "Position", [ctx.session.settings.angleUnit, "m"], r.t, robot.joint_names, robot.joint_types,
          r.q.map((row) => row.map((v, j) => (robot.joint_types[j] === "prismatic" ? v : v * deg)))),
        jointCharts(b, "Motor torque", ["N m", "N"], r.t, robot.joint_names, robot.joint_types, r.tau),
        lineChart(c, "Energy of motion", "J", r.t, [{ name: "kinetic energy", values: r.kinetic_J }]),
      ]);
      summary.innerHTML = r.stopped ? `<p class="notice">Stopped at ${formatNumber(r.t[r.t.length - 1], 2)} s. ${esc(r.stopped)}</p>` : `<p>Done. Press Play.</p>`;
    }).catch((error: unknown) => { summary.innerHTML = errorState(error); });
  });
  root.addEventListener("click", (event) => {
    if (!(event.target as HTMLElement).closest('[data-action="balance"]')) return;
    const out = root.querySelector<HTMLElement>('[data-role="balance"]')!;
    ctx.api.balance(robot.id, ctx.session.q).then((b) => {
      out.innerHTML = `<p class="${b.stands ? "all-clear" : "notice"}">${b.stands
        ? `It stands: the weight is ${formatNumber(b.margin_m * 1000, 0)} mm inside the edge.`
        : `It would tip over: the weight is ${formatNumber(-b.margin_m * 1000, 0)} mm outside the parts that carry it.`}</p>
        <p class="muted small">${formatNumber(b.mass_kg, 2)} kg in all, carried by ${esc(b.support_links.join(", "))}.</p>`;
    }).catch((error: unknown) => { out.innerHTML = errorState(error); });
  });
  return () => player.dispose();
};
