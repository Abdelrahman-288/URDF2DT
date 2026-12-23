import type { Edit, TreeResponse } from "../lib/api";
import { download } from "../lib/download";
import { button, esc, stateBlock } from "../ui/dom";
import { errorState, Mount, needRobot, reopen } from "./context";

const JOINT_COLUMNS = [["x", "x (m)"], ["y", "y (m)"], ["z", "z (m)"], ["lower", "Lower limit"], ["upper", "Upper limit"], ["velocity", "Speed limit"], ["effort", "Torque limit"]] as const;
const text = (v: number | null | undefined) => (v === null || v === undefined ? "" : String(Number(v.toPrecision(12))));

/** Edit robot: lengths, limits and masses of a copy; the file is never written. */
export const mountEdit: Mount = (root, ctx) => {
  const robot = ctx.session.robot;
  if (!robot) {
    root.innerHTML = needRobot(ctx);
    return;
  }
  const changes = robot.warnings.filter((w) => w.code === "edited");
  root.innerHTML = `
    <div class="page wide">
      <header class="page-head"><h1>Edit robot</h1>
        <p class="muted">Change lengths, limits and masses to try another design. Metres, radians, kilograms, N m (N for sliding joints). Your file is not changed.</p></header>
      ${changes.length ? `<section class="notice"><strong>This is a changed copy.</strong><ul class="issues">${changes
        .map((c) => `<li>${esc(c.message.replace("Changed in this app: ", ""))}</li>`).join("")}</ul>
        <div class="pose-actions">${button("Save as a new URDF…", 'data-action="save-urdf"')}${robot.source_path ? button("Go back to the file", 'data-action="original"', "ghost") : ""}</div>
        <p class="muted small">Save it in the same folder as the original, so it still finds its mesh files.</p></section>` : ""}
      <form data-form="edit">${stateBlock({ kind: "loading", title: "Reading the robot" })}</form>
    </div>`;
  const form = root.querySelector<HTMLFormElement>('[data-form="edit"]')!;

  const cell = (element: string, field: string, value: number | null | undefined, label: string) =>
    `<td><input class="mono" type="number" step="any" value="${text(value)}" data-was="${text(value)}" data-element="${esc(element)}" data-field="${field}" aria-label="${esc(`${label} of ${element}`)}" /></td>`;

  function paint(tree: TreeResponse): void {
    const masses = Object.entries(tree.mass_kg ?? {}).filter(([, mass]) => mass > 0);
    const joints = tree.joints.map((j) => `<tr><th scope="row" class="mono">${esc(j.name)}</th>${JOINT_COLUMNS.map(([field, label], i) => {
      const moves = j.type !== "fixed" && !j.mimic;
      if (i > 2 && (!moves || (j.type === "continuous" && (field === "lower" || field === "upper")))) return "<td></td>";
      const value = i < 3 ? j.xyz_m[i] : field === "lower" || field === "upper" ? j.limit?.[field] : j[field as "velocity" | "effort"];
      return cell(j.name, field, value, label);
    }).join("")}</tr>`).join("");
    form.innerHTML = `
      <section class="card"><h2>Joints</h2><p class="muted small">x, y and z are where the joint sits, measured from the joint before it. The drawn shapes keep their size, so a longer link shows a gap.</p>
        <div class="table-wrap edit-table"><table><thead><tr><th scope="col">Joint</th>${JOINT_COLUMNS.map(([, label]) => `<th scope="col">${label}</th>`).join("")}</tr></thead><tbody>${joints}</tbody></table></div></section>
      ${masses.length ? `<section class="card"><h2>Masses</h2><p class="muted small">The inertia grows or shrinks with the mass, as if the part were made of another material.</p>
        <div class="mass-list">${masses.map(([link, mass]) => `<label><span class="mono">${esc(link)}</span> (kg)<table><tr>${cell(link, "mass", mass, "Mass")}</tr></table></label>`).join("")}</div></section>` : ""}
      <div class="pose-actions sticky-actions">${button("Apply changes", 'type="submit"', "primary")}<span class="muted small" data-role="count">Nothing changed yet.</span></div>`;
  }
  const edits = (): Edit[] => [...form.querySelectorAll<HTMLInputElement>("input[data-field]")]
    .filter((i) => i.value !== i.dataset.was)
    .map((i) => ({ element: i.dataset.element!, field: i.dataset.field!, value: i.value.trim() === "" ? NaN : Number(i.value) }));

  form.addEventListener("input", () => {
    const count = edits().length;
    form.querySelector<HTMLElement>('[data-role="count"]')!.textContent = count ? `${count} value${count === 1 ? "" : "s"} changed.` : "Nothing changed yet.";
  });
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const list = edits();
    if (list.length === 0 || list.some((e) => !Number.isFinite(e.value))) {
      ctx.notify(list.length === 0 ? "Change a value first." : "Every changed field needs a number.", "error");
      return;
    }
    reopen(ctx, robot, { edits: list })
      .then(() => { ctx.notify("Changes applied to the copy in this app."); ctx.go("edit"); })
      .catch((error: unknown) => ctx.notify(error instanceof Error ? error.message : "Could not apply the changes.", "error"));
  });
  root.addEventListener("click", (event) => {
    const action = (event.target as HTMLElement).closest<HTMLElement>("[data-action]")?.dataset.action;
    if (action === "go-start") ctx.go("start");
    if (action === "original") {
      ctx.api.openPath(robot.source_path!, { tip: robot.tip_link, repair: robot.warnings.some((w) => w.code === "repaired"), estimate_mass: robot.mass_estimated })
        .then((info) => { ctx.session.open(info); ctx.go("edit"); })
        .catch((error: unknown) => ctx.notify(error instanceof Error ? error.message : "Could not open the file.", "error"));
    }
    if (action === "save-urdf") {
      ctx.api.exportAs(robot.id, "urdf")
        .then((file) => download(file.filename.replace(".urdf", "-changed.urdf"), Uint8Array.from(atob(file.content_base64), (c) => c.charCodeAt(0)), "application/xml"))
        .catch((error: unknown) => ctx.notify(error instanceof Error ? error.message : "Could not save the robot.", "error"));
    }
  });
  void ctx.api.tree(robot.id).then(paint).catch((error: unknown) => { form.innerHTML = errorState(error); });
  return undefined;
};
