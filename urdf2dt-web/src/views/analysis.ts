import { WorkspaceResponse } from "../lib/api";
import { formatNumber } from "../lib/format";
import { button, stateBlock, table } from "../ui/dom";
import { errorState, linkCountLine, Mount, needRobot } from "./context";

/** Analysis: manipulability at the current pose, and a sampled workspace cloud (plan 4a, phase 2). */
export const mountAnalysis: Mount = (root, ctx) => {
  const robot = ctx.session.robot;
  if (!robot) {
    root.innerHTML = needRobot(ctx);
    return;
  }
  const s = () => ctx.session.settings;
  root.innerHTML = `
    <div class="page">
      <header class="page-head">
        <h1>Analysis</h1>
        <p class="muted">${linkCountLine(robot)} · measures at the current pose and over the joint limits</p>
      </header>
      <div class="grid-2">
        <section class="card" aria-labelledby="man-h">
          <h2 id="man-h">Manipulability at the current pose</h2>
          <div data-role="man">${stateBlock({ kind: "loading", title: "Computing" })}</div>
        </section>
        <section class="card" aria-labelledby="ws-h">
          <h2 id="ws-h">Workspace</h2>
          <form class="ws-form" data-form="ws">
            <label>Samples <input class="mono" name="count" type="number" min="1" max="100000" value="10000" /></label>
            <label>Seed <input class="mono" name="seed" type="number" value="0" /></label>
            ${button("Sample workspace", 'type="submit"', "primary")}
          </form>
          <div data-role="ws" aria-live="polite">${stateBlock({ kind: "empty", title: "No sample yet", body: "Sample the joint limits to see the reachable points (top view, metres)." })}</div>
        </section>
      </div>
    </div>`;

  async function paintManipulability(): Promise<void> {
    const box = root.querySelector<HTMLElement>('[data-role="man"]')!;
    try {
      const m = await ctx.api.manipulability(robot!.id, ctx.session.q);
      const p = s().precision;
      box.innerHTML = table(
        ["Measure", "Value", "Unit"],
        [
          ["Yoshikawa measure w", formatNumber(m.yoshikawa, p), "—"],
          ["Condition number", m.condition_number === null ? "∞" : formatNumber(m.condition_number, p), "—"],
          ["Smallest singular value σmin", formatNumber(m.smallest_singular_value, p), "—"],
          ["Singular", m.singular ? "yes" : "no", `threshold ${formatNumber(m.threshold, 4)}`],
        ],
        [false, true, false],
      );
    } catch (error) {
      box.innerHTML = errorState(error, "Try again");
    }
  }

  async function sample(form: HTMLFormElement): Promise<void> {
    const box = root.querySelector<HTMLElement>('[data-role="ws"]')!;
    const count = Number((form.elements.namedItem("count") as HTMLInputElement).value);
    const seed = Number((form.elements.namedItem("seed") as HTMLInputElement).value);
    if (!Number.isInteger(count) || count < 1 || count > 100000 || !Number.isInteger(seed)) {
      ctx.notify("Samples must be a whole number from 1 to 100000; seed a whole number.", "error");
      return;
    }
    box.innerHTML = stateBlock({ kind: "loading", title: `Sampling ${count.toLocaleString("en")} poses`, body: "This can take a few seconds." });
    try {
      const r = await ctx.api.workspace(robot!.id, count, seed);
      box.innerHTML = summary(r) + `<canvas class="scatter" width="520" height="360" aria-label="Workspace, top view"></canvas>`;
      drawScatter(box.querySelector<HTMLCanvasElement>("canvas")!, r);
    } catch (error) {
      box.innerHTML = errorState(error, "Try again");
    }
  }

  function summary(r: WorkspaceResponse): string {
    const p = s().precision;
    return table(
      ["Measure", "Value"],
      [
        ["Samples", r.count.toLocaleString("en")],
        ["Reach (from base)", `${formatNumber(r.reach_m, p)} m`],
        ["Singular fraction", `${formatNumber(r.singular_fraction * 100, 1)} %`],
        ["Manipulability min / median / max", `${formatNumber(r.manipulability.min, p)} / ${formatNumber(r.manipulability.median, p)} / ${formatNumber(r.manipulability.max, p)}`],
      ],
      [false, true],
    ) + `<p class="small muted">Top view (x and y, m) of ${r.points_returned.toLocaleString("en")} sampled tool positions.</p>`;
  }

  function drawScatter(canvas: HTMLCanvasElement, r: WorkspaceResponse): void {
    const ctx2 = canvas.getContext("2d");
    if (!ctx2) return;
    const pts = r.points_m;
    const xs = pts.map((p) => p[0]);
    const ys = pts.map((p) => p[1]);
    const [x0, x1] = [Math.min(...xs), Math.max(...xs)];
    const [y0, y1] = [Math.min(...ys), Math.max(...ys)];
    const pad = 16;
    const w = canvas.width - 2 * pad;
    const h = canvas.height - 2 * pad;
    const sx = (x: number) => pad + ((x - x0) / Math.max(1e-9, x1 - x0)) * w;
    const sy = (y: number) => pad + h - ((y - y0) / Math.max(1e-9, y1 - y0)) * h;
    ctx2.fillStyle = getComputedStyle(root).getPropertyValue("--canvas-bg").trim() || "#0d1117";
    ctx2.fillRect(0, 0, canvas.width, canvas.height);
    ctx2.fillStyle = "#58a6ff";
    for (const p of pts) ctx2.fillRect(sx(p[0]), sy(p[1]), 2, 2);
    ctx2.fillStyle = "#8b949e";
    ctx2.font = "12px Inter, system-ui, sans-serif";
    ctx2.fillText(`x ${formatNumber(x0, 2)} … ${formatNumber(x1, 2)} m`, pad, canvas.height - 4);
  }

  root.querySelector<HTMLFormElement>('[data-form="ws"]')!.addEventListener("submit", (event) => {
    event.preventDefault();
    void sample(event.target as HTMLFormElement);
  });
  void paintManipulability();
  const unsubscribe = ctx.session.subscribe(() => void paintManipulability());
  return () => unsubscribe();
};

