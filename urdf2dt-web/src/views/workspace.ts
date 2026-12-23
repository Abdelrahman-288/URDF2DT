import { ApiError, CheckResponse, DhRow } from "../lib/api";
import { angleFromUnit, angleToUnit, coordinateUnit, formatAngle, formatNumber } from "../lib/format";
import { button, esc, stateBlock } from "../ui/dom";
import { loadPoses, savePoses } from "../lib/pose";
import { createRobotView, RobotView } from "../viewport/robotview";
import { errorState, linkCountLine, Mount, needRobot, reopen } from "./context";
import { homePose } from "../state/session";
import { mountSurroundings } from "./surroundings";

const MM = (m: number) => `${(m * 1000).toFixed(m < 0.01 ? 1 : 0)} mm`;

/** What to look out for at a pose, or a plain all-clear. */
export function checkList(r: CheckResponse): string {
  const lines = [
    ...r.near_limits.map((l) => (l.outside ? `<b>${esc(l.joint)}</b> is outside its limits` : `<b>${esc(l.joint)}</b> is ${l.room <= 1e-6 ? "at" : "close to"} its limit`)),
    ...(r.singular ? ["Singular pose: the tool cannot move in every direction"] : []),
    ...r.contacts.slice(0, 8).map((c) => (c.touching ? `<b>${esc(c.a)}</b> touches <b>${esc(c.b)}</b>` : `<b>${esc(c.a)}</b> is ${MM(c.distance_m)} from <b>${esc(c.b)}</b>`)),
    ...(r.contacts.length > 8 ? [`and ${r.contacts.length - 8} more contacts`] : []),
  ];
  const shapes = r.links_with_shape === 0 ? "This file has no shapes, so collisions cannot be checked."
    : `${r.exact === false ? "Preparing the exact shapes; until then a warning can come early." : "Each part is checked as a few convex pieces, so a warning can come slightly early."}${r.always_touching.length ? ` Not compared, because they touch at rest: ${esc(r.always_touching.map((p) => p.join(" and ")).join("; "))}.` : ""}`;
  return `${lines.length ? `<ul class="checks">${lines.map((l) => `<li>${l}</li>`).join("")}</ul>` : `<p class="all-clear">No warnings.</p>`}<p class="muted small">${shapes}</p>`;
}

const DH_COLUMNS = [["a", "a (m)"], ["alpha", "α (rad)"], ["d", "d (m)"], ["theta_offset", "θ offset (rad)"]] as const;

/** The DH rows, laid out to fit the side panel: four values on a line, or two when they have many decimals. */
export function dhTable(rows: DhRow[], precision: number): string {
  const wide = precision > 4;
  const cell = (r: DhRow, [key, label]: (typeof DH_COLUMNS)[number]) =>
    `<td>${wide ? `<span class="unit">${label}</span>` : ""}${esc(r.display[key])}</td>`;
  const lines = wide ? [DH_COLUMNS.slice(0, 2), DH_COLUMNS.slice(2)] : [DH_COLUMNS];
  return `<table class="dh-table">${wide ? "" : `<thead><tr>${DH_COLUMNS.map(([, label]) => `<th scope="col" class="num">${label}</th>`).join("")}</tr></thead>`}
    ${rows.map((r) => `<tbody><tr class="dh-name"><th colspan="${wide ? 2 : 4}" scope="rowgroup">${esc(r.joint)}</th></tr>${lines
      .map((columns) => `<tr>${columns.map((c) => cell(r, c)).join("")}</tr>`).join("")}</tbody>`).join("")}</table>`;
}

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
        ${(robot.tip_choices?.length ?? 0) > 1 ? `<label class="tip-pick small">Tip link
          <select class="mono" data-role="tip">${robot.tip_choices!.map((t) =>
            `<option value="${esc(t)}" ${t === robot.tip_link ? "selected" : ""}>${esc(t)}</option>`).join("")}</select>
        </label>` : ""}
        <div data-role="chain">${stateBlock({ kind: "loading", title: "Loading structure" })}</div>
        <div data-role="warnings"></div>
        <h2>Checks at this pose</h2>
        <div data-role="checks" aria-live="polite"></div>
        <h2>Around the robot</h2>
        <div data-role="surroundings"></div>
      </aside>
      <section class="viewport-wrap" aria-label="3D viewport">
        <div class="viewport" data-role="viewport"></div>
        <div class="viewport-bar">
          <label class="check"><input type="checkbox" data-role="show-dh" checked /> DH frames</label>
          <span class="segmented" role="group" aria-label="Drag the tool">
            ${button("Move tool", 'data-action="drag-move" aria-pressed="false" title="Drag the tool in 3D; the joints follow"')}
            ${robot.dof >= 6 ? button("Turn tool", 'data-action="drag-turn" aria-pressed="false" title="Turn the tool in place; the joints follow"') : ""}
          </span>
          <span class="muted small" data-role="viewport-status">Loading robot…</span>
          ${button("Fit view (F)", 'data-action="fit"', "ghost")}
        </div>
      </section>
      <aside class="panel" aria-label="Joints and DH table">
        <h2>Joints</h2>
        <div class="pose-actions">
          ${button("Undo", 'data-action="undo"')}${button("Redo", 'data-action="redo"')}
          ${button("Reset pose", 'data-action="reset"')}${button("Random pose", 'data-action="random"')}
          ${button("Save pose", 'data-action="save-pose" title="Keep this pose for the Motion screen"')}
        </div>
        <div data-role="sliders"></div>
        <h2>DH table</h2>
        <p class="muted small">Standard DH · precision ${ctx.session.settings.precision} decimals · m and rad</p>
        <div data-role="dh">${stateBlock({ kind: "loading", title: "Loading DH table" })}</div>
      </aside>
    </div>`;

  let view: RobotView | null = null;
  let disposed = false;
  let dhReady = false;
  const types = robot.joint_types ?? [];

  const q = (): number[] => ctx.session.q;
  const s = () => ctx.session.settings;

  function paintSliders(): void {
    const box = root.querySelector<HTMLElement>('[data-role="sliders"]');
    if (!box) return;
    const lower = robot!.joint_limits.lower;
    const upper = robot!.joint_limits.upper;
    box.innerHTML = robot!.joint_names
      .map((name, i) => {
        const prismatic = types[i] === "prismatic";
        const unit = coordinateUnit(prismatic, s().angleUnit);
        const lo = lower[i] ?? (prismatic ? -1 : -Math.PI);
        const hi = upper[i] ?? (prismatic ? 1 : Math.PI);
        const toUnit = (v: number) => (prismatic ? v : angleToUnit(v, s().angleUnit));
        const shown = prismatic ? formatNumber(q()[i], s().precision) : formatAngle(q()[i], s().angleUnit, s().precision);
        return `<div class="joint">
          <div class="joint-head"><span class="mono">${esc(name)}</span><span class="mono num" data-joint-value="${i}">${shown} ${unit}</span></div>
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
        // One drag is one undo step: the first move records it, the rest of the drag updates it.
        ctx.session.setJoint(i, prismatic ? value : angleFromUnit(value, s().angleUnit), input.dataset.dragging === "1");
        input.dataset.dragging = "1";
      });
      input.addEventListener("change", () => delete input.dataset.dragging);
    });
  }

  async function paintDh(): Promise<void> {
    const box = root.querySelector<HTMLElement>('[data-role="dh"]');
    if (!box) return;
    try {
      const dh = await ctx.api.dh(robot!.id, s().precision);
      if (disposed) return;
      dhReady = true;
      painted = layoutKey();
      paintSliders();
      box.innerHTML = dhTable(dh.rows, dh.precision);
    } catch (error) {
      box.innerHTML = errorState(error, "Try again");
    }
  }

  /** Move the slider knobs and value labels to the current pose without rebuilding them, so a drag is not cut. */
  function updateSliders(): void {
    root.querySelectorAll<HTMLInputElement>("input[data-joint]").forEach((input) => {
      const i = Number(input.dataset.joint);
      const prismatic = types[i] === "prismatic";
      const value = prismatic ? q()[i] : angleToUnit(q()[i], s().angleUnit);
      if (input !== document.activeElement || Number(input.value) !== value) input.value = String(value);
      const label = root.querySelector<HTMLElement>(`[data-joint-value="${i}"]`);
      if (label) {
        const shown = prismatic ? formatNumber(q()[i], s().precision) : formatAngle(q()[i], s().angleUnit, s().precision);
        label.textContent = `${shown} ${coordinateUnit(prismatic, s().angleUnit)}`;
      }
    });
  }

  let scheduled = false;
  function refreshFrames(): void {
    view?.show(q(), showDhFrames());
    scheduleCheck();
  }

  const showDhFrames = (): boolean => root.querySelector<HTMLInputElement>('[data-role="show-dh"]')?.checked ?? true;
  const setStatus = (text: string) => {
    const el = root.querySelector<HTMLElement>('[data-role="viewport-status"]');
    if (el) el.textContent = text;
  };

  // Update the joint list and the frames once per frame of the browser, not once per slider event.
  // The sliders are rebuilt only when the units or precision change; a pose change just moves them.
  const layoutKey = () => `${s().angleUnit}|${s().precision}|${dhReady}`;
  let painted = layoutKey();
  const unsubscribe = ctx.session.subscribe(() => {
    if (scheduled) return;
    scheduled = true;
    requestAnimationFrame(() => {
      scheduled = false;
      if (disposed) return;
      if (layoutKey() !== painted) {
        painted = layoutKey();
        paintSliders();
      } else {
        updateSliders();
      }
      refreshFrames();
    });
  });

  // The arm follows the dragged tool: one quick solve at a time, from the pose it is in.
  let wanted: { target: number[][]; first: boolean } | null = null;
  let solving = false;
  async function follow(): Promise<void> {
    if (solving) return;
    solving = true;
    let first = false;
    while (wanted && !disposed) {
      const { target } = wanted;
      first = first || wanted.first;
      wanted = null;
      try {
        const answer = await ctx.api.ikFollow(robot!.id, target, q(), robot!.dof < 6);
        const next = answer.solutions[0] ?? answer.closest;
        setStatus(answer.success ? view!.status : "Out of reach: showing the nearest pose");
        // A jump to another arm posture would look like a glitch while dragging.
        if (next && next.every((v, i) => Math.abs(v - q()[i]) < 1.5)) {
          ctx.session.setPose(next, !first);
          first = false;
        }
      } catch (error) {
        setStatus(error instanceof ApiError ? error.message : "Could not follow the tool.");
      }
    }
    solving = false;
  }
  let drag: "move" | "turn" | null = null;
  function toggleDrag(mode: "move" | "turn"): void {
    drag = drag === mode ? null : mode;
    view?.viewport.setDrag(drag, (target, first) => {
      wanted = { target, first: first || (wanted?.first ?? false) };
      void follow();
    });
    for (const m of ["move", "turn"]) root.querySelector(`[data-action="drag-${m}"]`)?.setAttribute("aria-pressed", String(m === drag));
  }

  // Limits, singular poses and collisions, once the pose has settled for a moment.
  let checkTimer: number | undefined;
  let checkCount = 0;
  const checks = root.querySelector<HTMLElement>('[data-role="checks"]')!;
  const around = mountSurroundings(root.querySelector<HTMLElement>('[data-role="surroundings"]')!, robot, (now) => {
    view?.viewport.setObstacles(now.obstacles, new Set());
    scheduleCheck();
  });
  function scheduleCheck(): void {
    window.clearTimeout(checkTimer);
    checkTimer = window.setTimeout(() => void runCheck(), 150);
  }
  async function runCheck(): Promise<void> {
    const id = ++checkCount;
    try {
      const result = await ctx.api.check(robot!.id, q(), around().floor ? 0 : null, around().obstacles);
      if (disposed || id !== checkCount) return;
      checks.innerHTML = checkList(result);
      const touching = new Set(result.contacts.filter((c) => c.touching).flatMap((c) => [c.a, c.b]));
      view?.viewport.setWarnings(touching);
      view?.viewport.setObstacles(around().obstacles, touching);
      if (result.exact === false) checkTimer = window.setTimeout(() => void runCheck(), 1000);
    } catch (error) {
      if (!disposed && id === checkCount) checks.innerHTML = `<p class="notice">${esc(error instanceof Error ? error.message : "The checks failed.")}</p>`;
    }
  }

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
    if (action === "fit") view?.viewport.fitView();
    if (action === "drag-move") toggleDrag("move");
    if (action === "drag-turn") toggleDrag("turn");
    if (action === "save-pose") {
      const poses = loadPoses(window.localStorage, robot!);
      savePoses(window.localStorage, robot!, [...poses, { name: `Pose ${poses.length + 1}`, q: q().slice() }]);
      ctx.notify(`Saved as Pose ${poses.length + 1}. Motion plays the saved poses.`, "ok");
    }
  });
  root.querySelector('[data-role="show-dh"]')?.addEventListener("change", () => refreshFrames());
  root.querySelector<HTMLSelectElement>('[data-role="tip"]')?.addEventListener("change", (event) => {
    const select = event.target as HTMLSelectElement;
    const tip = select.value;
    select.disabled = true;
    reopen(ctx, robot, { tip })
      .then(() => ctx.go("workspace"))
      .catch((error: unknown) => {
        select.value = robot.tip_link;
        select.disabled = false;
        ctx.notify(error instanceof Error ? `Cannot use ${tip} as the tip: ${error.message}` : "Could not change the tip.", "error");
      });
  });
  const onKey = (event: KeyboardEvent) => {
    const typing = event.target instanceof HTMLElement && /^(INPUT|TEXTAREA|SELECT)$/.test(event.target.tagName);
    if (event.key.toLowerCase() === "f" && !typing && !event.ctrlKey && !event.metaKey && !event.altKey) {
      view?.viewport.fitView();
    }
  };
  document.addEventListener("keydown", onKey);

  void (async () => {
    try {
      const tree = await ctx.api.tree(robot.id);
      if (disposed) return;
      root.querySelector('[data-role="chain"]')!.innerHTML = `<ol class="chain">${tree.chain.links
        .map((l) => `<li class="mono">${esc(l)}</li>`).join("")}</ol>`;
      const linked = robot.linked_joints ?? [];
      if (linked.length > 0) {
        root.querySelector('[data-role="chain"]')!.insertAdjacentHTML("beforeend", `<p class="muted small">Linked joints: ${linked
          .map((l) => `<span class="mono">${esc(l.joint)}</span> follows <span class="mono">${esc(l.follows)}</span>`).join(", ")}.</p>`);
      }
      const warnings = robot.warnings.length + robot.inertia_issues.length;
      root.querySelector('[data-role="warnings"]')!.innerHTML = warnings
        ? `<p class="notice">${warnings} import or inertia note${warnings === 1 ? "" : "s"}. See Structure.</p>` : "";
      view = await createRobotView(root.querySelector<HTMLElement>('[data-role="viewport"]')!, ctx.api, robot, q(), showDhFrames(),
        (error) => setStatus(error instanceof ApiError ? error.message : "Could not update the pose."), () => disposed);
      if (!view) return;
      setStatus(view.status);
      refreshFrames();
      void runCheck();
    } catch (error) {
      root.querySelector('[data-role="viewport"]')?.insertAdjacentHTML("beforebegin", errorState(error, "Reopen"));
      setStatus("");
      void runCheck();
    }
    await paintDh();
  })();

  return () => {
    disposed = true;
    unsubscribe();
    document.removeEventListener("keydown", onKey);
    window.clearTimeout(checkTimer);
    view?.dispose();
  };
};
