import { download } from "../lib/download";
import { button, esc } from "../ui/dom";
import { errorText, Mount, needRobot } from "./context";

const FORMATS: Array<[string, string, string]> = [
  ["csv", "DH table (CSV)", "Every DH value at full precision, for a spreadsheet or your own code."],
  ["matlab", "MATLAB script", "A SerialLink model for Peter Corke's Robotics Toolbox."],
  ["python", "Python script", "A DHRobot model for the Robotics Toolbox for Python."],
  ["mujoco", "MuJoCo model", "The chain with its masses, to run in MuJoCo. Without shapes."],
  ["urdf", "URDF as opened", "Plain URDF: xacro expanded and repairs made. Estimated masses are not written into it."],
];

/** Export: the open robot in the formats of other tools. */
export const mountExport: Mount = (root, ctx) => {
  const robot = ctx.session.robot;
  if (!robot) {
    root.innerHTML = needRobot(ctx);
    return;
  }
  root.innerHTML = `
    <div class="page narrow">
      <header class="page-head"><h1>Export</h1><p class="muted">Use <span class="mono">${esc(robot.name)}</span> in other tools. All values are in metres, radians and kilograms.</p></header>
      ${FORMATS.map(([kind, title, body]) => `<section class="card row"><div class="grow"><h2>${title}</h2><p class="muted">${body}</p></div>${button("Save…", `data-export="${kind}" aria-label="Save ${title}"`)}</section>`).join("")}
      <p class="muted small">The MuJoCo file is tested in MuJoCo. The two scripts have not been run in their toolboxes yet: check the first pose before relying on them.</p>
    </div>`;
  root.addEventListener("click", (event) => {
    const kind = (event.target as HTMLElement).closest<HTMLElement>("[data-export]")?.dataset.export;
    if (!kind) return;
    ctx.api.exportAs(robot.id, kind)
      .then((file) => download(file.filename, Uint8Array.from(atob(file.content_base64), (c) => c.charCodeAt(0))))
      .catch((error: unknown) => ctx.notify(errorText(error).body, "error"));
  });
};
