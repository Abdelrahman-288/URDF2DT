import type { VehicleParameter } from "../lib/api";
import { lineChart, pathChart } from "../ui/chart";
import { button, esc, stateBlock } from "../ui/dom";
import { errorState, Mount } from "./context";

const NAMES: Record<string, string> = { wheeled: "Wheeled base", drone: "Drone (four rotors)", underwater: "Underwater vehicle" };

/** Vehicles: simple textbook models for robots that are not arms. They need no URDF. */
export const mountVehicles: Mount = (root, ctx) => {
  root.innerHTML = `
    <div class="page">
      <header class="page-head"><h1>Vehicles <span class="badge">experimental</span></h1>
        <p class="muted">Textbook models worked out from the numbers below, not from a robot file. They have not been compared with real vehicles.</p></header>
      <div class="grid-2">
        <section class="card"><div data-role="form">${stateBlock({ kind: "loading", title: "Loading" })}</div></section>
        <section class="card"><div data-role="path">${stateBlock({ kind: "empty", title: "No run yet", body: "Choose a vehicle and press Run." })}</div></section>
      </div>
      <div class="charts" data-role="charts"></div>
    </div>`;
  const box = root.querySelector<HTMLElement>('[data-role="form"]')!;
  const path = root.querySelector<HTMLElement>('[data-role="path"]')!;
  const charts = root.querySelector<HTMLElement>('[data-role="charts"]')!;
  let all: Record<string, VehicleParameter[]> = {};
  let kind = "wheeled";

  function paint(): void {
    box.innerHTML = `<form class="ik-form" data-form="vehicle">
      <label>Vehicle <select name="kind">${Object.keys(all).map((k) => `<option value="${esc(k)}" ${k === kind ? "selected" : ""}>${esc(NAMES[k] ?? k)}</option>`).join("")}</select></label>
      ${all[kind].map((p) => `<label>${esc(p.label)} <input name="${esc(p.name)}" data-parameter type="number" step="any" min="${p.min}" max="${p.max}" value="${p.value}" required /></label>`).join("")}
      <label>Seconds <input name="seconds" type="number" step="any" min="0.1" max="60" value="10" required /></label>
      ${button("Run", 'type="submit"', "primary")}</form>`;
  }

  box.addEventListener("change", (event) => {
    const select = event.target as HTMLSelectElement;
    if (select.name !== "kind") return;
    kind = select.value;
    paint();
  });
  box.addEventListener("submit", (event) => {
    event.preventDefault();
    const form = event.target as HTMLFormElement;
    const parameters = Object.fromEntries([...form.querySelectorAll<HTMLInputElement>("[data-parameter]")].map((i) => [i.name, Number(i.value)]));
    ctx.api.runVehicle(kind, parameters, Number((form.elements.namedItem("seconds") as HTMLInputElement).value)).then((r) => {
      const side = kind !== "wheeled";
      pathChart(path, side ? "Path from the side" : "Path from above", r.path_m, side ? [0, 2] : [0, 1], ["x", side ? "z" : "y"]);
      path.insertAdjacentHTML("beforeend", `<p>${esc(r.summary)}</p>`);
      // One chart per unit, taken from the "name (unit)" of each series.
      const units = new Map<string, Array<{ name: string; values: number[] }>>();
      for (const [label, values] of Object.entries(r.series)) {
        const [, name, unit] = label.match(/^(.*) \((.*)\)$/)!;
        units.set(unit, [...(units.get(unit) ?? []), { name, values }]);
      }
      charts.innerHTML = "";
      for (const [unit, series] of units) {
        const host = document.createElement("div");
        charts.append(host);
        lineChart(host, series.length === 1 ? series[0].name : { m: "Position", rad: "Angle", "m/s": "Speed" }[unit] ?? "Values", unit, r.t, series);
      }
    }).catch((error: unknown) => { path.innerHTML = errorState(error); });
  });
  ctx.api.vehicles().then((r) => { all = r.vehicles; paint(); }).catch((error: unknown) => { box.innerHTML = errorState(error); });
};
