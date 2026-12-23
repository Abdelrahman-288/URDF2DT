import type { Obstacle } from "../lib/api";
import { freeName, loadSurroundings, PRESETS, saveSurroundings, SIZE_LABELS, Surroundings, validObstacle } from "../lib/surroundings";
import { button, esc } from "../ui/dom";

const DEG = 180 / Math.PI;
const shown = (v: number) => String(Number(v.toFixed(4)));

/** The floor switch and the list of obstacles, edited in place. ``onChange`` runs after every valid change. */
export function mountSurroundings(host: HTMLElement, robot: { source_path: string | null; name: string }, onChange: (now: Surroundings) => void): () => Surroundings {
  const now = loadSurroundings(window.localStorage, robot);
  let open: string | null = null;

  const field = (i: number, name: string, label: string, value: number, step = 0.01) =>
    `<label>${label}<input class="mono" type="number" step="${step}" value="${shown(value)}" data-obstacle="${i}" data-field="${name}" /></label>`;
  const card = (o: Obstacle, i: number) => `<details class="obstacle" data-name="${esc(o.name)}" ${o.name === open ? "open" : ""}>
      <summary>${esc(o.name)}</summary>
      <div class="fields">
        <label class="whole">Name<input value="${esc(o.name)}" maxlength="60" data-obstacle="${i}" data-field="name" /></label>
        ${o.size_m.map((v, k) => field(i, `size${k}`, `${SIZE_LABELS[o.kind][k]} (m)`, v)).join("")}
        ${["x", "y", "z"].map((axis, k) => field(i, `xyz${k}`, `Centre ${axis} (m)`, o.xyz_m[k])).join("")}
        ${o.kind === "box" ? field(i, "turn", "Turn about z (°)", o.rpy_rad[2] * DEG, 1) : ""}
      </div>
      <button type="button" class="btn btn-small" data-remove-obstacle="${i}">Remove</button>
    </details>`;

  function paint(): void {
    host.innerHTML = `
      <label class="check small"><input type="checkbox" data-role="floor" ${now.floor ? "checked" : ""} /> Floor at the base (z = 0)</label>
      ${now.obstacles.map(card).join("")}
      <div class="pose-actions add-obstacle" role="group" aria-label="Add an obstacle">${Object.keys(PRESETS)
        .map((name) => button(`+ ${name}`, `data-add-obstacle="${name}" title="Add a ${name.toLowerCase()}"`)).join("")}</div>`;
  }
  function changed(): void {
    saveSurroundings(window.localStorage, robot, now);
    onChange(now);
  }

  host.addEventListener("click", (event) => {
    const el = (event.target as HTMLElement).closest<HTMLElement>("[data-add-obstacle],[data-remove-obstacle]");
    if (!el) return;
    if (el.dataset.addObstacle) {
      const name = freeName(el.dataset.addObstacle, now.obstacles);
      now.obstacles = [...now.obstacles, { name, ...structuredClone(PRESETS[el.dataset.addObstacle]) }];
      open = name;
    } else {
      now.obstacles = now.obstacles.filter((_, i) => i !== Number(el.dataset.removeObstacle));
    }
    paint();
    changed();
  });
  host.addEventListener("toggle", (event) => {
    const item = event.target as HTMLDetailsElement;
    if (item.open) open = item.dataset.name ?? null;
    else if (open === item.dataset.name) open = null;
  }, true);
  host.addEventListener("change", (event) => {
    const input = event.target as HTMLInputElement;
    if (input.dataset.role === "floor") {
      now.floor = input.checked;
      changed();
      return;
    }
    const i = Number(input.dataset.obstacle);
    const next = structuredClone(now.obstacles[i]);
    const name = input.dataset.field!;
    const value = Number(input.value);
    if (name === "name") next.name = freeName(input.value.trim() || next.kind, now.obstacles.filter((_, k) => k !== i));
    else if (name === "turn") next.rpy_rad[2] = value / DEG;
    else if (name.startsWith("size")) next.size_m[Number(name[4])] = value;
    else next.xyz_m[Number(name[3])] = value;
    const good = input.value.trim() !== "" && validObstacle(next);
    input.setAttribute("aria-invalid", String(!good));
    if (!good) return; // the old value stays in use until the new one makes sense
    now.obstacles[i] = next;
    if (name === "name") {
      open = next.name;
      paint();
    }
    changed();
  });
  paint();
  return () => now;
}
