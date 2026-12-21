import { ApiError, DhRow } from "../lib/api";
import { angleFromUnit, angleToUnit, coordinateUnit, formatAngle, formatNumber } from "../lib/format";
import { button, esc, stateBlock, table } from "../ui/dom";
import type { Viewport } from "../viewport/scene";
import { errorState, linkCountLine, Mount, needRobot } from "./context";
import { homePose } from "../state/session";

/** Workspace: viewport with robot and frames, joint sliders, DH table and the structure summary. */
export const mountWorkspace: Mount = (root, ctx) => {
  const robot = ctx.session.robot;
  if (!robot) {
    root.innerHTML = needRobot(ctx);
    return;
  }
  root.innerHTML = `
    <div class="workspace">
      <aside class="panel" aria-label="Structure">
        <h2>Chain</h2>
        <p class="link-count" data-role="links">${linkCountLine(robot)}</p>
        <p class="muted small">${esc(robot.base_link)} → ${esc(robot.tip_link)}</p>
        <div data-role="chain">${stateBlock({ kind: "loading", title: "Loading structure" })}</div>
        <div data-role="warnings"></div>
      </aside>
      <section class="viewport-wrap" aria-label="3D viewport">
        <div class="viewport" data-role="viewport"></div>
        <div class="viewport-bar">
          <label class="check"><input type="checkbox" data-role="show-dh" checked /> DH frames</label>
          <span class="muted small" data-role="viewport-status">Loading robot…</span>
          ${button("Fit view (F)", 'data-action="fit"', "ghost")}
        </div>
      </section>
      <aside class="panel" aria-label="Joints and DH table">
        <h2>Joints</h2>
        <div class="pose-actions">
          ${button("Undo", 'data-action="undo"')}${button("Redo", 'data-action="redo"')}
          ${button("Reset pose", 'data-action="reset"')}${button("Random pose", 'data-action="random"')}
        </div>
        <div data-role="sliders"></div>
        <h2>DH table</h2>
        <p class="muted small">Standard DH · precision ${ctx.session.settings.precision} decimals · m and rad</p>
        <div data-role="dh">${stateBlock({ kind: "loading", title: "Loading DH table" })}</div>
      </aside>
    </div>`;

  let viewport: Viewport | null = null;
  let frameRequest = 0;
  let disposed = false;
  let dhRows: DhRow[] = [];

  const q = (): number[] => ctx.session.q;
  const s = () => ctx.session.settings;

  function paintSliders(): void {
    const box = root.querySelector<HTMLElement>('[data-role="sliders"]');
    if (!box) return;
    const lower = robot!.joint_limits.lower;
    const upper = robot!.joint_limits.upper;
    const types = dhRows.map((r) => r.joint_type);
    box.innerHTML = robot!.joint_names
      .map((name, i) => {
        const prismatic = types[i] === "prismatic";
        const unit = coordinateUnit(prismatic, s().angleUnit);
        const lo = lower[i] ?? (prismatic ? -1 : -Math.PI);
        const hi = upper[i] ?? (prismatic ? 1 : Math.PI);
        const toUnit = (v: number) => (prismatic ? v : angleToUnit(v, s().angleUnit));
        const shown = prismatic ? formatNumber(q()[i], s().precision) : formatAngle(q()[i], s().angleUnit, s().precision);
        return `<div class="joint">
          <div class="joint-head"><span class="mono">${esc(name)}</span><span class="mono num">${shown} ${unit}</span></div>
          <input type="range" class="slider" aria-label="${esc(name)} in ${unit}" min="${toUnit(lo)}" max="${toUnit(hi)}"
                 step="${prismatic ? 0.001 : (s().angleUnit === "deg" ? 0.1 : 0.001)}" value="${toUnit(q()[i])}"
                 data-joint="${i}" />
          <div class="joint-range muted small mono">${formatNumber(toUnit(lo), 2)} … ${formatNumber(toUnit(hi), 2)} ${unit}</div>
        </div>`;
      })
      .join("");
    box.querySelectorAll<HTMLInputElement>("input[data-joint]").forEach((input) => {
      input.addEventListener("input", () => {
        const i = Number(input.dataset.joint);
        const prismatic = types[i] === "prismatic";
        const value = Number(input.value);
        ctx.session.setJoint(i, prismatic ? value : angleFromUnit(value, s().angleUnit));
      });
    });
  }

  async function paintDh(): Promise<void> {
    const box = root.querySelector<HTMLElement>('[data-role="dh"]');
    if (!box) return;
    try {
      const dh = await ctx.api.dh(robot!.id, s().precision);
      if (disposed) return;
      dhRows = dh.rows;
      paintSliders();
      box.innerHTML = table(
        ["Joint", "a (m)", "α (rad)", "d (m)", "θ offset (rad)"],
        dh.rows.map((r) => [esc(r.joint), r.display.a, r.display.alpha, r.display.d, r.display.theta_offset]),
        [false, true, true, true, true],
      );
    } catch (error) {
      box.innerHTML = errorState(error, "Try again");
    }
  }

  let scheduled = false;
  async function refreshFrames(): Promise<void> {
    if (!viewport || disposed) return;
    const id = ++frameRequest;
    try {
      const frames = await ctx.api.frames(robot!.id, q());
      if (id !== frameRequest || disposed) return;
      viewport.setFrames(frames, showDhFrames());
    } catch (error) {
      setStatus(error instanceof ApiError ? error.message : "Could not update the pose.");
    }
  }

  const showDhFrames = (): boolean => root.querySelector<HTMLInputElement>('[data-role="show-dh"]')?.checked ?? true;
  const setStatus = (text: string) => {
    const el = root.querySelector<HTMLElement>('[data-role="viewport-status"]');
    if (el) el.textContent = text;
  };

  // Re-draw the joint list and the frames once per frame of the browser, not once per slider event.
  const unsubscribe = ctx.session.subscribe(() => {
    if (scheduled) return;
    scheduled = true;
    requestAnimationFrame(() => {
      scheduled = false;
      if (disposed) return;
      paintSliders();
      void refreshFrames();
    });
  });

  root.addEventListener("click", (event) => {
    const action = (event.target as HTMLElement).closest<HTMLElement>("[data-action]")?.dataset.action;
    if (action === "undo") ctx.session.undo();
    if (action === "redo") ctx.session.redo();
    if (action === "reset") ctx.session.setPose(homePose(robot!));
    if (action === "random") {
      const lower = robot!.joint_limits.lower;
      const upper = robot!.joint_limits.upper;
      ctx.session.setPose(lower.map((lo, i) => {
        const a = lo ?? -Math.PI;
        const b = upper[i] ?? Math.PI;
        return a + Math.random() * (b - a);
      }));
    }
    if (action === "go-start") ctx.go("start");
    if (action === "fit") viewport?.fitView();
  });
  root.querySelector('[data-role="show-dh"]')?.addEventListener("change", () => void refreshFrames());
  const onKey = (event: KeyboardEvent) => {
    const typing = event.target instanceof HTMLElement && /^(INPUT|TEXTAREA|SELECT)$/.test(event.target.tagName);
    if (event.key.toLowerCase() === "f" && !typing && !event.ctrlKey && !event.metaKey && !event.altKey) {
      viewport?.fitView();
    }
  };
  document.addEventListener("keydown", onKey);

  void (async () => {
    try {
      const [tree, visuals] = await Promise.all([ctx.api.tree(robot.id), ctx.api.visuals(robot.id)]);
      if (disposed) return;
      root.querySelector('[data-role="chain"]')!.innerHTML = `<ol class="chain">${tree.chain.links
        .map((l) => `<li class="mono">${esc(l)}</li>`).join("")}</ol>`;
      const warnings = robot.warnings.length + robot.inertia_issues.length;
      root.querySelector('[data-role="warnings"]')!.innerHTML = warnings
        ? `<p class="notice">${warnings} import warnings and inertia notes. See Structure.</p>` : "";
      const viewportEl = root.querySelector<HTMLElement>('[data-role="viewport"]')!;
      // three.js is loaded when a robot is shown, so the start page and the other screens stay small.
      const { createViewport } = await import("../viewport/scene");
      if (disposed) return;
      viewport = createViewport(viewportEl);
      const visualResult = await viewport.setVisuals(visuals.visuals, (u) => u);
      setStatus(`${visualResult.meshes} meshes${visualResult.simplified ? `, ${visualResult.simplified} simplified` : ""} · ${robot.dof} joints`);
      await refreshFrames();
      viewport.fitView();
    } catch (error) {
      root.querySelector('[data-role="viewport"]')?.insertAdjacentHTML("beforebegin", errorState(error, "Reopen"));
    }
    await paintDh();
  })();

  return () => {
    disposed = true;
    unsubscribe();
    document.removeEventListener("keydown", onKey);
    viewport?.dispose();
  };
};
