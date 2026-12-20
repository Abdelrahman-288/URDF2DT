/** Small DOM helpers. Views build HTML strings; every value that comes from outside is escaped. */

export function esc(value: unknown): string {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export type StateKind = "empty" | "loading" | "error" | "warning";

export interface StateBlock {
  kind: StateKind;
  title: string;
  body?: string;
  actions?: string;
}

/** Designed empty, loading, error and warning states (plan 4c). Same layout for every screen. */
export function stateBlock({ kind, title, body = "", actions = "" }: StateBlock): string {
  const icon = { empty: "○", loading: "◌", error: "✕", warning: "!" }[kind];
  const role = kind === "error" ? ' role="alert"' : ' role="status"';
  return `<section class="state state-${kind}"${role} data-state="${kind}">
    <span class="state-icon" aria-hidden="true">${icon}</span>
    <h2>${esc(title)}</h2>
    ${body ? `<p>${body}</p>` : ""}
    ${actions ? `<div class="state-actions">${actions}</div>` : ""}
  </section>`;
}

/** A button. Its type is "button" unless the attributes give one (a duplicate type attribute would be ignored). */
export function button(label: string, attrs = "", variant: "primary" | "ghost" | "" = ""): string {
  const type = /\btype=/.test(attrs) ? "" : 'type="button"';
  return `<button ${type} class="btn ${variant ? `btn-${variant}` : ""}" ${attrs}>${esc(label)}</button>`;
}

export function table(headers: string[], rows: string[][], numeric: boolean[] = []): string {
  const head = headers.map((h, i) => `<th scope="col" class="${numeric[i] ? "num" : ""}">${esc(h)}</th>`).join("");
  const body = rows
    .map((cells) => `<tr>${cells.map((c, i) => `<td class="${numeric[i] ? "num mono" : ""}">${c}</td>`).join("")}</tr>`)
    .join("");
  return `<div class="table-wrap"><table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table></div>`;
}

export function matrixTable(matrix: number[][], formatCell: (v: number) => string, labels?: string[]): string {
  const headers = ["", ...matrix[0].map((_, i) => String(i + 1))];
  const rows = matrix.map((row, i) => [labels ? esc(labels[i]) : String(i + 1), ...row.map((v) => formatCell(v))]);
  return table(headers, rows, headers.map((_, i) => i > 0));
}

/** Parse "1, 2.5, -3" into numbers; null when any item is not a finite number. */
export function parseList(text: string): number[] | null {
  const items = text.split(/[\s,]+/).filter((s) => s.length > 0);
  const values = items.map(Number);
  return values.every((v) => Number.isFinite(v)) ? values : null;
}
