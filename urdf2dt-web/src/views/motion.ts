import type { MotionRequest, MotionResponse } from "../lib/api";
import { csv, download } from "../lib/download";
import { formatAngle, formatNumber } from "../lib/format";
import { loadPoses, savePoses } from "../lib/pose";
import { rosTrajectory } from "../lib/ros2";
import { loadSurroundings } from "../lib/surroundings";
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
  const around = loadSurroundings(window.localStorage, robot);
  let result: MotionResponse | null = null;
  root.innerHTML = `
    <div class="page wide">
      <header class="page-head"><h1>Motion</h1><p class="muted">The robot moves through the saved poses, one after another.</p></header>
      <div class="player-grid">
        ${PLAYER}
        <aside class="panel">
          <h2>Poses</h2>
          <div data-role="poses"></div>
          <div class="pose-actions">${button("Add current pose", 'data-action="add"')}</div>
          <form class="stack" data-form="motion">
            <label>Path <select name="path">
              <option value="stop">Stop at each pose</option>
              <option value="smooth">Pass smoothly through the poses</option>
              <option value="line">Move the tool in straight lines</option></select></label>
            <label>Speed, share of each joint's limit <input type="range" class="slider" name="speed" min="5" max="100" value="50" /></label>
            <div class="row"><label class="grow">Acceleration (rad/s²)<input class="mono" type="number" name="turn" min="0.01" max="1000" step="any" value="3" /></label>
              ${robot.joint_types.includes("prismatic") ? `<label class="grow">Sliding (m/s²)<input class="mono" type="number" name="slide" min="0.01" max="1000" step="any" value="1" /></label>` : ""}</div>
            <label class="check"><input type="checkbox" name="avoid" /> Find a way round collisions</label>
            <p class="muted small" data-role="around"></p>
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
    const value = (name: string) => (form.elements.namedItem(name) as HTMLInputElement | null)?.value;
    const avoid = (form.elements.namedItem("avoid") as HTMLInputElement).checked;
    const turn = Number(value("turn"));
    const slide = Number(value("slide") ?? 1);
    summary.innerHTML = stateBlock({ kind: "loading", title: avoid ? "Looking for a way round" : "Computing the motion" });
    try {
      const m = await ctx.api.motion(robot!.id, {
        poses: poses.map((p) => p.q), speed: Number(value("speed")) / 100, path: value("path") as MotionRequest["path"],
        floor_m: around.floor ? 0 : null, obstacles: around.obstacles, avoid, turn_acceleration: turn, slide_acceleration: slide,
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
        <p><strong>${formatNumber(m.duration_s, 2)} s</strong>${m.waypoints.length > poses.length ? `, with ${m.waypoints.length - poses.length} extra ${value("path") === "smooth" ? "poses" : "stops"} to go round` : ""}.</p>
        ${m.note ? `<p class="notice">${esc(m.note)}</p>` : ""}
        ${m.collisions.length ? `<ul class="checks">${m.collisions.map((k) => `<li><b>${esc(k.a)}</b> touches <b>${esc(k.b)}</b> from ${formatNumber(k.from_s, 2)} s</li>`).join("")}</ul>` : `<p class="all-clear">No collision found on the way.</p>`}
        ${m.assumed_speed.length ? `<p class="muted small">The file gives no speed limit for ${esc(m.assumed_speed.join(", "))}: 1 rad/s or 0.25 m/s is assumed.</p>` : `<p class="muted small">Speed limits come from the file; the acceleration is the one set above, times the speed share.</p>`}
        ${robot!.inertia_issues.length ? `<p class="muted small">Torque leaves out what the file gives no mass for; see Dynamics.</p>` : ""}
        <div class="pose-actions">${button("Save as CSV", 'data-action="csv"')}${button("Save for ROS 2", 'data-action="ros2" title="A trajectory_msgs/JointTrajectory message in YAML. Try it in simulation first."')}</div>`;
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
    if (el.dataset.action === "ros2" && result) {
      download(`${robot.name}-trajectory.yaml`, rosTrajectory(robot.joint_names, result), "application/yaml");
      return;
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
  // A straight line cannot go round anything, so the two choices exclude each other.
  root.querySelector('[name="path"]')!.addEventListener("change", (event) => {
    const box = root.querySelector<HTMLInputElement>('[name="avoid"]')!;
    box.disabled = (event.target as HTMLSelectElement).value === "line";
    if (box.disabled) box.checked = false;
  });
  const things = [...(around.floor ? ["the floor"] : []), ...around.obstacles.map((o) => o.name)];
  root.querySelector('[data-role="around"]')!.textContent = things.length
    ? `Around the robot: ${things.join(", ")}. Change this in the Workspace.` : "Nothing is around the robot. Add a table, walls or boxes in the Workspace.";
  player.setObstacles(around.obstacles);
  paintPoses();
  return () => player.dispose();
};
