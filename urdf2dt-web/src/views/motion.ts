import type { MotionResponse } from "../lib/api";
import { csv, download } from "../lib/download";
import { formatAngle, formatNumber } from "../lib/format";
import { loadPoses, savePoses } from "../lib/pose";
import { jointCharts } from "../ui/chart";
import { button, esc, stateBlock } from "../ui/dom";
import { errorState, Mount, needRobot } from "./context";
import { PLAYER, startPlayer } from "./player";

/** Motion: play the saved poses one after another, with position, speed and torque over time. */
export const mountMotion: Mount = (root, ctx) => {
  const robot = ctx.session.robot;
  if (!robot) {
    root.innerHTML = needRobot(ctx);
    return;
  }
  let poses = loadPoses(window.localStorage, robot);
  let result: MotionResponse | null = null;
  root.innerHTML = `
    <div class="page wide">
      <header class="page-head"><h1>Motion</h1><p class="muted">The robot moves from pose to pose and stops at each one.</p></header>
      <div class="player-grid">
        ${PLAYER}
        <aside class="panel">
          <h2>Poses</h2>
          <div data-role="poses"></div>
          <div class="pose-actions">${button("Add current pose", 'data-action="add"')}</div>
          <form class="stack" data-form="motion">
            <label>Speed, share of each joint's limit <input type="range" class="slider" name="speed" min="5" max="100" value="50" /></label>
            <label class="check"><input type="checkbox" name="floor" /> Floor at the base (z = 0)</label>
            <label class="check"><input type="checkbox" name="avoid" /> Find a way round collisions</label>
            ${button("Compute motion", 'type="submit"', "primary")}
          </form>
          <div data-role="summary" aria-live="polite"></div>
        </aside>
      </div>
      <div class="charts" data-role="charts"></div>
    </div>`;
  const player = startPlayer(root, ctx, robot);
  const list = root.querySelector<HTMLElement>('[data-role="poses"]')!;
  const summary = root.querySelector<HTMLElement>('[data-role="summary"]')!;
  const charts = root.querySelector<HTMLElement>('[data-role="charts"]')!;
  const { angleUnit, precision } = ctx.session.settings;

  function paintPoses(): void {
    savePoses(window.localStorage, robot!, poses);
    list.innerHTML = poses.length === 0
      ? stateBlock({ kind: "empty", title: "No saved poses", body: "Set a pose in the Workspace and save it, or add the current one here. A motion needs two." })
      : `<ol class="pose-list">${poses.map((p, i) => `<li>
          <input class="pose-name" data-rename="${i}" value="${esc(p.name)}" aria-label="Name of pose ${i + 1}" />
          <button type="button" class="btn btn-small" data-up="${i}" ${i === 0 ? "disabled" : ""} aria-label="Move ${esc(p.name)} up">↑</button>
          <button type="button" class="btn btn-small" data-remove="${i}" aria-label="Remove ${esc(p.name)}">Remove</button>
          <span class="mono small muted">${p.q.map((v, j) => (robot!.joint_types[j] === "prismatic" ? `${formatNumber(v, 3)} m` : formatAngle(v, angleUnit, Math.min(precision, 2)))).join(", ")}</span></li>`).join("")}</ol>`;
  }

  async function compute(form: HTMLFormElement): Promise<void> {
    if (poses.length < 2) {
      ctx.notify("Save at least two poses first.", "error");
      return;
    }
    const checked = (name: string) => (form.elements.namedItem(name) as HTMLInputElement).checked;
    summary.innerHTML = stateBlock({ kind: "loading", title: checked("avoid") ? "Looking for a way round" : "Computing the motion" });
    try {
      const m = await ctx.api.motion(robot!.id, {
        poses: poses.map((p) => p.q), speed: Number((form.elements.namedItem("speed") as HTMLInputElement).value) / 100,
        floor_m: checked("floor") ? 0 : null, avoid: checked("avoid"),
      });
      if (!root.isConnected) return;
      result = m;
      const deg = angleUnit === "deg" ? 180 / Math.PI : 1;
      const shown = (rows: number[][]) => rows.map((r) => r.map((v, j) => (robot!.joint_types[j] === "prismatic" ? v : v * deg)));
      charts.innerHTML = "<div></div><div></div><div></div>";
      const [a, b, c] = [...charts.children] as HTMLElement[];
      const { joint_names: names, joint_types: types } = robot!;
      player.load(m.t, m.q, [
        jointCharts(a, "Position", [angleUnit, "m"], m.t, names, types, shown(m.q)),
        jointCharts(b, "Speed", [`${angleUnit}/s`, "m/s"], m.t, names, types, shown(m.qd)),
        jointCharts(c, "Motor torque", ["N m", "N"], m.t, names, types, m.tau),
      ]);
      summary.innerHTML = `
        <p><strong>${formatNumber(m.duration_s, 2)} s</strong>${m.waypoints.length > poses.length ? `, with ${m.waypoints.length - poses.length} extra stops to go round` : ""}.</p>
        ${m.collisions.length ? `<ul class="checks">${m.collisions.map((k) => `<li><b>${esc(k.a)}</b> touches <b>${esc(k.b)}</b> from ${formatNumber(k.from_s, 2)} s</li>`).join("")}</ul>` : `<p class="all-clear">No collision found on the way.</p>`}
        ${m.assumed_speed.length ? `<p class="muted small">The file gives no speed limit for ${esc(m.assumed_speed.join(", "))}: 1 rad/s or 0.25 m/s is assumed. Acceleration is always assumed (3 rad/s², 1 m/s²).</p>` : `<p class="muted small">Speed limits come from the file; acceleration is assumed (3 rad/s², 1 m/s²).</p>`}
        ${robot!.inertia_issues.length ? `<p class="muted small">Torque leaves out what the file gives no mass for; see Dynamics.</p>` : ""}
        ${button("Save as CSV", 'data-action="csv"')}`;
    } catch (error) {
      summary.innerHTML = errorState(error);
    }
  }

  root.addEventListener("click", (event) => {
    const el = (event.target as HTMLElement).closest<HTMLElement>("[data-action],[data-up],[data-remove]");
    if (!el) return;
    if (el.dataset.action === "go-start") ctx.go("start");
    if (el.dataset.action === "add") poses = [...poses, { name: `Pose ${poses.length + 1}`, q: ctx.session.q.slice() }];
    if (el.dataset.remove) poses = poses.filter((_, i) => i !== Number(el.dataset.remove));
    if (el.dataset.up) {
      const i = Number(el.dataset.up);
      poses = poses.map((p, k) => (k === i - 1 ? poses[i] : k === i ? poses[i - 1] : p));
    }
    if (el.dataset.action === "csv" && result) {
      const names = robot.joint_names;
      download(`${robot.name}-motion.csv`, csv(["t_s", ...["q", "qd", "qdd", "tau"].flatMap((k) => names.map((n) => `${k}_${n}`)), "tool_x_m", "tool_y_m", "tool_z_m"],
        result.t.map((t, i) => [t, ...result!.q[i], ...result!.qd[i], ...result!.qdd[i], ...result!.tau[i], ...result!.tool_m[i]])), "text/csv");
      return;
    }
    paintPoses();
  });
  list.addEventListener("change", (event) => {
    const input = event.target as HTMLInputElement;
    if (input.dataset.rename) poses[Number(input.dataset.rename)].name = input.value.trim() || `Pose ${Number(input.dataset.rename) + 1}`;
    paintPoses();
  });
  root.addEventListener("submit", (event) => {
    event.preventDefault();
    void compute(event.target as HTMLFormElement);
  });
  paintPoses();
  return () => player.dispose();
};
