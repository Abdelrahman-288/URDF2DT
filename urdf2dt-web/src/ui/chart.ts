import { esc } from "./dom";

/** Line charts over time. One unit per chart, at most eight lines in fixed colours, a crosshair that lists the values. */
export interface Series { name: string; values: number[] }
export interface Chart { cursor(t: number | null): void }

const [W, H, LEFT, RIGHT, TOP, BOTTOM] = [640, 210, 52, 10, 8, 24];
export const MAX_LINES = 8;

/** Round tick values covering low..high. */
export function ticks(low: number, high: number, count = 6): number[] {
  const span = high - low || 1;
  const raw = span / count;
  const power = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 5, 10].map((m) => m * power).find((v) => v >= raw)!;
  const found: number[] = [];
  for (let v = Math.ceil(low / step - 1e-9) * step; v <= high + step * 1e-9; v += step) found.push(Math.abs(v) < step * 1e-9 ? 0 : v);
  return found;
}

const text = (v: number) => (v !== 0 && (Math.abs(v) >= 1e5 || Math.abs(v) < 1e-3) ? v.toExponential(1) : String(Number(v.toPrecision(4))));

export function lineChart(host: HTMLElement, title: string, unit: string, t: number[], all: Series[]): Chart {
  // More lines than colours: show those that change most, and say so.
  const range = (s: Series) => Math.max(...s.values) - Math.min(...s.values);
  const kept = all.length <= MAX_LINES ? all : [...all].sort((a, b) => range(b) - range(a)).slice(0, MAX_LINES);
  const shown = all.filter((s) => kept.includes(s));
  const values = shown.flatMap((s) => s.values);
  let low = Math.min(...values);
  let high = Math.max(...values);
  if (high - low < 1e-9 * Math.max(1, Math.abs(high))) [low, high] = [low - 1, high + 1];
  const pad = (high - low) * 0.05;
  [low, high] = [low - pad, high + pad];
  const end = t[t.length - 1] || 1;
  const x = (v: number) => LEFT + (v / end) * (W - LEFT - RIGHT);
  const y = (v: number) => TOP + ((high - v) / (high - low)) * (H - TOP - BOTTOM);
  const lines = shown.map((s, i) => `<polyline class="line s${i + 1}" points="${s.values.map((v, k) => `${x(t[k]).toFixed(1)},${y(v).toFixed(1)}`).join(" ")}" />`).join("");
  host.innerHTML = `<figure class="chart">
    <figcaption><strong>${esc(title)}</strong> <span class="muted">${esc(unit)}${kept.length < all.length ? ` · the ${MAX_LINES} of ${all.length} that change most` : ""}</span></figcaption>
    <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(title)} over ${text(end)} s">
      ${ticks(low, high).map((v) => `<line class="grid" x1="${LEFT}" x2="${W - RIGHT}" y1="${y(v)}" y2="${y(v)}" /><text class="tick" x="${LEFT - 6}" y="${y(v) + 4}" text-anchor="end">${text(v)}</text>`).join("")}
      ${ticks(0, end, 6).map((v) => `<text class="tick" x="${x(v)}" y="${H - 6}" text-anchor="middle">${text(v)} s</text>`).join("")}
      ${lines}<line class="cursor" y1="${TOP}" y2="${H - BOTTOM}" hidden /></svg>
    <ul class="legend-list">${shown.map((s, i) => `<li><i class="key s${i + 1}"></i>${esc(s.name)} <span class="mono" data-value="${i}"></span></li>`).join("")}</ul>
  </figure>`;
  const svg = host.querySelector("svg")!;
  const line = host.querySelector<SVGLineElement>(".cursor")!;
  const labels = [...host.querySelectorAll<HTMLElement>("[data-value]")];
  let playing: number | null = null;
  const show = (at: number | null) => {
    line.toggleAttribute("hidden", at === null);
    if (at !== null) {
      line.setAttribute("x1", String(x(at)));
      line.setAttribute("x2", String(x(at)));
    }
    let k = at === null ? -1 : t.findIndex((v) => v >= at);
    if (at !== null && k < 0) k = t.length - 1;
    labels.forEach((el, i) => { el.textContent = k < 0 ? "" : text(Math.abs(shown[i].values[k]) < (high - low) * 1e-6 ? 0 : shown[i].values[k]); });
  };
  svg.addEventListener("pointermove", (event) => {
    const box = svg.getBoundingClientRect();
    const at = (((event.clientX - box.left) / box.width) * W - LEFT) / (W - LEFT - RIGHT) * end;
    show(Math.min(end, Math.max(0, at)));
  });
  svg.addEventListener("pointerleave", () => show(playing));
  return { cursor: (at) => { playing = at; show(at); } };
}

/** Joint curves: angles and lengths never share an axis. */
export function jointCharts(host: HTMLElement, title: string, units: [string, string], t: number[], names: string[], types: string[], rows: number[][]): Chart {
  host.innerHTML = "";
  const charts = [false, true].flatMap((sliding) => {
    const series = names.map((name, i) => ({ name, values: rows.map((r) => r[i]) })).filter((_, i) => (types[i] === "prismatic") === sliding);
    if (series.length === 0) return [];
    const box = document.createElement("div");
    host.append(box);
    return [lineChart(box, title, units[sliding ? 1 : 0], t, series)];
  });
  return { cursor: (at) => charts.forEach((c) => c.cursor(at)) };
}

/** A path seen along one axis, with the same scale both ways. */
export function pathChart(host: HTMLElement, title: string, points: number[][], [a, b]: [number, number], names: [string, string]): void {
  const xs = points.map((p) => p[a]);
  const ys = points.map((p) => p[b]);
  const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  const size = Math.max(x1 - x0, y1 - y0, 1e-6) * 1.15;
  const scale = 260 / size;
  const x = (v: number) => 300 + (v - (x0 + x1) / 2) * scale;
  const y = (v: number) => 140 - (v - (y0 + y1) / 2) * scale;
  host.innerHTML = `<figure class="chart"><figcaption><strong>${esc(title)}</strong> <span class="muted">m</span></figcaption>
    <svg viewBox="0 0 600 290" role="img" aria-label="${esc(title)}">
      <polyline class="line s1" points="${points.map((p) => `${x(p[a]).toFixed(1)},${y(p[b]).toFixed(1)}`).join(" ")}" />
      <circle class="end" cx="${x(xs[0])}" cy="${y(ys[0])}" r="5" /><circle class="end s1" cx="${x(xs[xs.length - 1])}" cy="${y(ys[ys.length - 1])}" r="5" />
      <text class="tick" x="${x(xs[0]) + 9}" y="${y(ys[0]) + 4}">start</text>
      <text class="tick" x="8" y="284">${names[0]} ${text(x0)} … ${text(x1)} · ${names[1]} ${text(y0)} … ${text(y1)}</text></svg></figure>`;
}
