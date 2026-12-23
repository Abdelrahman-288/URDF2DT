import { DEFAULT_SETTINGS, saveSettings, Settings } from "../lib/settings";
import { DEFAULT_SHORTCUTS } from "../lib/commands";
import { MAX_PRECISION, MIN_PRECISION } from "../lib/format";
import { writeRecent } from "../lib/recent";
import { IN_APP, openManual } from "../lib/native";
import { button, esc, table } from "../ui/dom";
import { Mount } from "./context";

export const UPDATES_KEY = "urdf2dt.updates";

const SHORTCUT_LABELS: Record<string, string> = {
  "palette.open": "Open the command palette",
  "edit.undo": "Undo",
  "edit.redo": "Redo",
  "go.start": "Go to Start",
  "go.workspace": "Go to Workspace",
  "go.structure": "Go to Structure",
  "go.kinematics": "Go to Kinematics",
  "go.dynamics": "Go to Dynamics",
  "go.analysis": "Go to Analysis",
  "go.settings": "Go to Settings",
};

/** Settings: precision, degrees or radians, theme, shortcuts, and clearing the recent list. */
export const mountSettings: Mount = (root, ctx) => {
  const current = ctx.session.settings;
  const shortcutRows = Object.entries(DEFAULT_SHORTCUTS)
    .filter(([id]) => id !== "edit.redoAlt")
    .map(([id, keys]) => [
      SHORTCUT_LABELS[id] ?? id,
      id === "edit.redo" ? `<kbd>${keys}</kbd> or <kbd>${DEFAULT_SHORTCUTS["edit.redoAlt"]}</kbd>` : `<kbd>${keys}</kbd>`,
    ]);
  root.innerHTML = `
    <div class="page narrow">
      <header class="page-head"><h1>Settings</h1><p class="muted">Saved on this computer.</p></header>
      <section class="card">
        <form class="settings-form" data-form="settings">
          <label>Decimal places <span class="muted small">(${MIN_PRECISION} to ${MAX_PRECISION}, default ${DEFAULT_SETTINGS.precision})</span>
            <input class="mono" name="precision" type="number" min="${MIN_PRECISION}" max="${MAX_PRECISION}" step="1" value="${current.precision}" /></label>
          <fieldset><legend>Angles</legend>
            <label class="check"><input type="radio" name="angleUnit" value="rad" ${current.angleUnit === "rad" ? "checked" : ""}/> radians (rad)</label>
            <label class="check"><input type="radio" name="angleUnit" value="deg" ${current.angleUnit === "deg" ? "checked" : ""}/> degrees (°)</label>
          </fieldset>
          <fieldset><legend>Theme</legend>
            <label class="check"><input type="radio" name="theme" value="night" ${current.theme === "night" ? "checked" : ""}/> Night Blue (dark)</label>
            <label class="check"><input type="radio" name="theme" value="light" ${current.theme === "light" ? "checked" : ""}/> Light</label>
          </fieldset>
          ${button("Save", 'type="submit"', "primary")}
          ${button("Reset to defaults", 'data-action="defaults"', "ghost")}
          ${button("Clear recent list", 'data-action="clear-recent"', "ghost")}
        </form>
        <p class="saved small muted" aria-live="polite"></p>
      </section>
      <section class="card">
        <h2>Help and updates</h2>
        <div class="pose-actions">${IN_APP ? button("Open the manual", 'data-action="manual"') : ""}${button("Take the tour", 'data-action="tour"')}
          ${button("Check for a new version", 'data-action="update"')}</div>
        <label class="check"><input type="checkbox" data-role="updates" ${window.localStorage.getItem(UPDATES_KEY) === "yes" ? "checked" : ""} /> Look for a new version each time the app starts</label>
        <p class="small muted">URDF2DT works offline. Only these two ask GitHub for the newest version number; nothing about you or your robots is sent.</p>
        <p data-role="update" aria-live="polite"></p>
      </section>
      <section class="card">
        <h2>Keyboard shortcuts</h2>
        ${table(["Action", "Keys"], shortcutRows)}
        <p class="small muted">Ctrl K opens the command palette. Cmd works in place of Ctrl on macOS.</p>
      </section>
    </div>`;

  const read = (form: HTMLFormElement): Settings => {
    const precision = Number((form.elements.namedItem("precision") as HTMLInputElement).value);
    const angleUnit = (form.querySelector<HTMLInputElement>('input[name="angleUnit"]:checked')?.value ?? "rad") as Settings["angleUnit"];
    const theme = (form.querySelector<HTMLInputElement>('input[name="theme"]:checked')?.value ?? "night") as Settings["theme"];
    return { precision, angleUnit, theme };
  };

  const apply = (next: Settings) => {
    if (!Number.isInteger(next.precision) || next.precision < MIN_PRECISION || next.precision > MAX_PRECISION) {
      ctx.notify(`Decimal places must be a whole number from ${MIN_PRECISION} to ${MAX_PRECISION}.`, "error");
      return;
    }
    saveSettings(window.localStorage, next);
    document.documentElement.dataset.theme = next.theme;
    ctx.session.setSettings(next);
    root.querySelector<HTMLElement>(".saved")!.textContent = "Saved.";
  };

  root.addEventListener("submit", (event) => {
    event.preventDefault();
    apply(read(event.target as HTMLFormElement));
  });
  // Undo can change the settings while this screen is open: the form follows them (typed values that
  // were not changed by undo stay as they are).
  let shown = JSON.stringify(current);
  const unsubscribe = ctx.session.subscribe(() => {
    const json = JSON.stringify(ctx.session.settings);
    const form = root.querySelector<HTMLFormElement>('[data-form="settings"]');
    if (json === shown || !form) return;
    shown = json;
    const next = ctx.session.settings;
    (form.elements.namedItem("precision") as HTMLInputElement).value = String(next.precision);
    form.querySelector<HTMLInputElement>(`input[name="angleUnit"][value="${next.angleUnit}"]`)!.checked = true;
    form.querySelector<HTMLInputElement>(`input[name="theme"][value="${next.theme}"]`)!.checked = true;
  });
  root.addEventListener("click", (event) => {
    const action = (event.target as HTMLElement).closest<HTMLElement>("[data-action]")?.dataset.action;
    if (action === "defaults") {
      const form = root.querySelector<HTMLFormElement>('[data-form="settings"]')!;
      (form.elements.namedItem("precision") as HTMLInputElement).value = String(DEFAULT_SETTINGS.precision);
      form.querySelector<HTMLInputElement>(`input[name="angleUnit"][value="${DEFAULT_SETTINGS.angleUnit}"]`)!.checked = true;
      form.querySelector<HTMLInputElement>(`input[name="theme"][value="${DEFAULT_SETTINGS.theme}"]`)!.checked = true;
      apply({ ...DEFAULT_SETTINGS });
    }
    if (action === "tour") ctx.tour?.();
    if (action === "manual" && !openManual()) ctx.notify("The manual could not be opened.", "error");
    if (action === "update") {
      const out = root.querySelector<HTMLElement>('[data-role="update"]')!;
      out.textContent = "Asking GitHub…";
      ctx.api.checkForUpdate()
        .then((u) => { out.innerHTML = u.newer ? `Version ${esc(u.latest)} is available; you have ${esc(u.current)}. <a href="${esc(u.url)}">See what is new</a>` : `You have the newest version, ${esc(u.current)}.`; })
        .catch((error: unknown) => { out.textContent = error instanceof Error ? error.message : "Could not check."; });
    }
    if (action === "clear-recent") {
      writeRecent(window.localStorage, []);
      ctx.notify("Recent list cleared", "ok");
    }
  });
  root.querySelector('[data-role="updates"]')!.addEventListener("change", (event) =>
    window.localStorage.setItem(UPDATES_KEY, (event.target as HTMLInputElement).checked ? "yes" : "no"));
  return unsubscribe;
};
