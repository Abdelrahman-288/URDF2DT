import { ApiError, ReportResponse } from "../lib/api";
import { formatNumber } from "../lib/format";
import { esc, button, stateBlock } from "../ui/dom";
import { errorState, linkCountLine, Mount, needRobot } from "./context";

/** localStorage key of the project file the reports are stored in (plan 4f.2: every report is stored in SQLite). */
export const REPORT_PROJECT_KEY = "urdf2dt.reportProject";

/** Reports: HTML or PDF of the current pose, with the inputs, versions and results; each one is stored in a project file. */
export const mountReports: Mount = (root, ctx) => {
  const robot = ctx.session.robot;
  if (!robot) {
    root.innerHTML = needRobot(ctx);
    return;
  }
  const storage = window.localStorage;
  const s = () => ctx.session.settings;
  root.innerHTML = `
    <div class="page narrow">
      <header class="page-head">
        <h1>Reports</h1>
        <p class="muted">${linkCountLine(robot)} · the report records the URDF, the pose, the settings, the versions and the results.</p>
      </header>
      <section class="card">
        <form class="report-form" data-form="report">
          <label>Format
            <select name="format"><option value="html">HTML (opens in any browser)</option><option value="pdf">PDF</option></select></label>
          <label>Project file to store the report in (SQLite)
            <input class="mono" name="project" autocomplete="off" placeholder="D:\\projects\\urdf2dt-reports.sqlite" value="${esc(storage.getItem(REPORT_PROJECT_KEY) ?? "")}" /></label>
          <p class="small muted">Pose: ${ctx.session.q.map((v) => formatNumber(v, s().precision)).join(", ")} · ${s().precision} decimal places · angles in ${s().angleUnit}. The file is created if it does not exist.</p>
          ${button("Create report", 'type="submit"', "primary")}
        </form>
      </section>
      <div class="report-result" aria-live="polite"></div>
    </div>`;

  const result = root.querySelector<HTMLElement>(".report-result")!;

  const show = (report: ReportResponse) => {
    const bytes = Uint8Array.from(atob(report.content_base64), (c) => c.charCodeAt(0));
    const url = URL.createObjectURL(new Blob([bytes], { type: report.format === "pdf" ? "application/pdf" : "text/html" }));
    const preview = report.format === "html"
      ? `<iframe class="report-preview" title="Report preview" sandbox="" srcdoc="${esc(new TextDecoder().decode(bytes))}"></iframe>`
      : `<p class="muted small">The PDF is ready to download. Open it in a PDF viewer.</p>`;
    result.innerHTML = `
      <section class="card">
        <h2>Report stored</h2>
        <dl class="report-facts">
          <dt>Stored as</dt><dd>report ${report.report_id} in <span class="mono">${esc(report.project)}</span></dd>
          <dt>Generated</dt><dd>${esc(report.generated_at)}</dd>
          <dt>Content SHA-256</dt><dd class="mono">${esc(report.content_sha256)}</dd>
        </dl>
        <p><a class="btn btn-primary" href="${url}" download="${esc(report.filename)}">Download ${report.format.toUpperCase()}</a></p>
        ${preview}
      </section>`;
  };

  root.addEventListener("submit", (event) => {
    event.preventDefault();
    const form = event.target as HTMLFormElement;
    const format = (form.elements.namedItem("format") as HTMLSelectElement).value as "html" | "pdf";
    const project = (form.elements.namedItem("project") as HTMLInputElement).value.trim();
    if (project === "") {
      ctx.notify("Give a project file for the report first.", "error");
      return;
    }
    storage.setItem(REPORT_PROJECT_KEY, project);
    result.innerHTML = stateBlock({ kind: "loading", title: "Creating the report" });
    ctx.api.report(robot.id, {
      format, project, q: ctx.session.q, precision: s().precision, angle_unit: s().angleUnit,
    })
      .then(show)
      .catch((error: unknown) => {
        const detail = error instanceof ApiError && error.status === 422 ? error.message : "";
        result.innerHTML = `${errorState(error, "Dismiss")}${detail ? `<p class="small">${esc(detail)}</p>` : ""}`;
      });
  });
  root.addEventListener("click", (event) => {
    if ((event.target as HTMLElement).closest('[data-action="retry"]')) result.innerHTML = "";
  });
};
