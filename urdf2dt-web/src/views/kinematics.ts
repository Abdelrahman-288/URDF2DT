import { formatAngle, formatNumber } from "../lib/format";
import { button, esc, matrixTable, stateBlock, table } from "../ui/dom";
import { errorState, linkCountLine, Mount, needRobot } from "./context";

/** Kinematics: forward pose, Jacobian, and inverse kinematics to a target with the solutions listed. */
export const mountKinematics: Mount = (root, ctx) => {
  const robot = ctx.session.robot;
  if (!robot) {
    root.innerHTML = needRobot(ctx);
    return;
  }
  const s = () => ctx.session.settings;
  const angle = (v: number) => formatAngle(v, s().angleUnit, s().precision);
  const unitLabel = () => s().angleUnit;
  let prismatic: boolean[] = [];
  let disposed = false;

  root.innerHTML = `
    <div class="page">
      <header class="page-head">
        <h1>Kinematics</h1>
        <p class="muted">${linkCountLine(robot)} · ${robot.dof} joints · Standard DH · tool pose in the base frame</p>
      </header>
      <div class="grid-2">
        <section class="card" aria-labelledby="fk-h">
          <h2 id="fk-h">Forward kinematics</h2>
          <div data-role="fk">${stateBlock({ kind: "loading", title: "Computing pose" })}</div>
        </section>
        <section class="card" aria-labelledby="ik-h">
          <h2 id="ik-h">Inverse kinematics</h2>
          <p class="muted small">Target position in metres. The orientation is held at the current pose.</p>
          <form class="ik-form" data-form="ik">
            <label>x <input class="mono" name="x" type="number" step="0.01" /></label>
            <label>y <input class="mono" name="y" type="number" step="0.01" /></label>
            <label>z <input class="mono" name="z" type="number" step="0.01" /></label>
            <label class="check"><input type="checkbox" name="position_only" /> position only</label>
            ${button("Solve", 'type="submit"', "primary")}
          </form>
          <div data-role="ik" aria-live="polite"></div>
        </section>
      </div>
      <section class="card" aria-labelledby="jac-h">
        <h2 id="jac-h">Jacobian</h2>
        <p class="muted small">Linear rows in m per unit of q, angular rows in rad per unit of q (rad for revolute, m for prismatic).</p>
        <div data-role="jac">${stateBlock({ kind: "loading", title: "Computing Jacobian" })}</div>
      </section>
    </div>`;

  async function paintFk(): Promise<void> {
    const box = root.querySelector<HTMLElement>('[data-role="fk"]')!;
    try {
      const fk = await ctx.api.fk(robot!.id, ctx.session.q);
      if (disposed) return;
      const [r, p, y] = fk.rpy_rad;
      box.innerHTML = `
        <dl class="kv">
          <dt>Position</dt><dd class="mono num">x ${formatNumber(fk.position_m[0], s().precision)} · y ${formatNumber(fk.position_m[1], s().precision)} · z ${formatNumber(fk.position_m[2], s().precision)} m</dd>
          <dt>Roll, pitch, yaw</dt><dd class="mono num">${angle(r)} · ${angle(p)} · ${angle(y)} ${unitLabel()}</dd>
        </dl>
        <h3>Pose matrix (m, base frame)</h3>
        ${matrixTable(fk.matrix, (v) => formatNumber(v, s().precision))}`;
      setTargetFields(ctx.session.target ?? fk.position_m);
    } catch (error) {
      box.innerHTML = errorState(error, "Try again");
    }
  }

  async function paintJacobian(): Promise<void> {
    const box = root.querySelector<HTMLElement>('[data-role="jac"]')!;
    try {
      const jac = await ctx.api.jacobian(robot!.id, ctx.session.q);
      if (disposed) return;
      box.innerHTML = matrixTable(jac.matrix, (v) => formatNumber(v, s().precision), jac.rows);
    } catch (error) {
      box.innerHTML = errorState(error, "Try again");
    }
  }

  // The fields show the chosen precision. The full value is kept, and used unless the text was edited.
  let fieldFull: number[] = [];
  let fieldShown: string[] = [];
  function setTargetFields(position: number[]): void {
    const form = root.querySelector<HTMLFormElement>('[data-form="ik"]');
    if (!form) return;
    fieldFull = position.slice();
    fieldShown = position.map((v) => formatNumber(v, s().precision));
    (["x", "y", "z"] as const).forEach((name, i) => {
      const input = form.elements.namedItem(name) as HTMLInputElement;
      if (document.activeElement !== input) input.value = fieldShown[i];
    });
  }
  function readTarget(form: HTMLFormElement): number[] {
    return (["x", "y", "z"] as const).map((name, i) => {
      const text = (form.elements.namedItem(name) as HTMLInputElement).value;
      return text === fieldShown[i] ? fieldFull[i] : Number(text);
    });
  }

  async function solve(position: number[], positionOnly: boolean): Promise<void> {
    const out = root.querySelector<HTMLElement>('[data-role="ik"]')!;
    out.innerHTML = stateBlock({ kind: "loading", title: "Solving" });
    try {
      const fk = await ctx.api.fk(robot!.id, ctx.session.q);
      const matrix = fk.matrix.map((row) => row.slice());
      matrix[0][3] = position[0];
      matrix[1][3] = position[1];
      matrix[2][3] = position[2];
      const result = await ctx.api.ik(robot!.id, matrix, ctx.session.q, positionOnly);
      if (disposed) return;
      if (!result.success) {
        out.innerHTML = stateBlock({
          kind: "warning",
          title: "No solution within the joint limits",
          body: `${esc(result.reason)} Closest attempt is ${formatNumber(result.position_error_m, s().precision)} m away.`,
        });
        return;
      }
      const rows = result.solutions.map((sol, i) => [
        String(i + 1),
        sol.map((v, j) => (prismatic[j] ? `${formatNumber(v, s().precision)} m` : `${angle(v)} ${unitLabel()}`)).join(" · "),
        formatNumber(result.distances[i], s().precision),
        `<button type="button" class="btn btn-small" data-use="${i}">Use</button>`,
      ]);
      out.innerHTML = `
        <p class="small muted">${result.solutions.length} distinct solution${result.solutions.length === 1 ? "" : "s"}, nearest first.
          Position error ${formatNumber(result.position_error_m, s().precision)} m, rotation error ${formatNumber(result.rotation_error_rad, s().precision)} rad.</p>
        ${table(["#", "Joints", "Distance", ""], rows, [false, false, true, false])}`;
      out.querySelectorAll<HTMLButtonElement>("button[data-use]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const sol = result.solutions[Number(btn.dataset.use)];
          ctx.session.setPose(sol.slice());
          ctx.notify("Pose set from the IK solution", "ok");
        });
      });
    } catch (error) {
      out.innerHTML = errorState(error, "Try again");
    }
  }

  root.querySelector<HTMLFormElement>('[data-form="ik"]')!.addEventListener("submit", (event) => {
    event.preventDefault();
    const form = event.target as HTMLFormElement;
    const values = readTarget(form);
    if (values.some((v) => !Number.isFinite(v))) {
      ctx.notify("Enter x, y and z in metres.", "error");
      return;
    }
    ctx.session.setTarget(values);
    void solve(values, (form.elements.namedItem("position_only") as HTMLInputElement).checked);
  });

  const unsubscribe = ctx.session.subscribe(() => {
    void paintFk();
    void paintJacobian();
  });
  void paintFk();
  void paintJacobian();
  ctx.api.dh(robot.id, s().precision)
    .then((dh) => { prismatic = dh.rows.map((r) => r.joint_type === "prismatic"); })
    .catch(() => { prismatic = []; });

  return () => {
    disposed = true;
    unsubscribe();
  };
};

