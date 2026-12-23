import { esc, button, stateBlock } from "../ui/dom";
import { addRecent, keepExisting, readRecent, RecentItem, writeRecent } from "../lib/recent";
import { ApiError } from "../lib/api";
import { IN_APP, pickFile } from "../lib/native";
import { TOUR_KEY } from "../ui/tour";
import { errorState, Mount } from "./context";


/** The tip picker for a URDF with several leaves. The default is tool0 (the usual arm flange) when it is a leaf. */
function tipChoice(path: string, leaves: readonly string[]): string {
  const preferred = leaves.includes("tool0") ? "tool0" : leaves[0];
  const options = leaves.map((l) => `<option value="${esc(l)}" ${l === preferred ? "selected" : ""}>${esc(l)}</option>`).join("");
  return `<form class="tip-choice" data-form="tip" data-path="${esc(path)}">
      <p>This URDF has ${leaves.length} ends. Choose the tip link for the chain.</p>
      <label>Tip link <select class="mono" name="tip">${options}</select></label>
      ${button("Open with this tip", 'type="submit"', "primary")}
    </form>`;
}

/** A rejected file that can be opened once some mistakes are fixed: what would change, and one button. */
function repairOffer(path: string, repairs: readonly string[]): string {
  return `<form class="card repair" data-form="repair" data-path="${esc(path)}">
      <h2>This file has mistakes that can be repaired</h2>
      <ul class="issues">${repairs.map((r) => `<li>${esc(r)}</li>`).join("")}</ul>
      <p class="muted small">Your file is not changed: the repaired copy is used in this app only, and the repairs are listed under Structure.</p>
      ${button("Repair and open", 'type="submit"', "primary")}
    </form>`;
}

/** Start: open the sample or a file, and recent items that still exist (plan 4c). */
export const mountStart: Mount = (root, ctx) => {
  const storage = window.localStorage;
  let busy = false;

  const paint = async (): Promise<void> => {
    const recent = readRecent(storage);
    let shown: RecentItem[] = recent;
    let missing = 0;
    let note = "";
    if (recent.length > 0) {
      try {
        const check = await ctx.api.checkFiles(recent.map((r) => r.path));
        shown = keepExisting(recent, new Set(check.existing));
        missing = recent.length - shown.length;
      } catch (error) {
        note = errorState(error, "Try again");
      }
    }
    const recentHtml = shown.length === 0
      ? stateBlock({ kind: "empty", title: "No recent robots", body: "Robots you open appear here. Items whose files are gone are not listed." })
      : `<ul class="recent-list">${shown
          .map((r) => `<li><button type="button" class="recent-item" data-open-path="${esc(r.path)}">
              <strong>${esc(r.name)}</strong><span class="mono muted">${esc(r.path)}</span></button></li>`)
          .join("")}</ul>`;
    const missingHtml = missing > 0
      ? `<p class="notice">${missing} recent ${missing === 1 ? "item is" : "items are"} missing on this computer.
           ${button("Remove missing", 'data-action="remove-missing"', "ghost")}</p>`
      : "";
    root.innerHTML = `
      <div class="start">
        <header class="page-head">
          <h1>URDF2DT</h1>
          <p class="muted">Robot kinematics and dynamics. Everything runs on this computer.</p>
        </header>
        ${storage.getItem(TOUR_KEY) ? "" : `<section class="card first-time"><div class="grow"><h2>First time here?</h2>
          <p>A tour of five short steps shows the main screens.</p></div>
          ${button("Take the tour", 'data-action="tour"', "primary")}${button("No, thanks", 'data-action="no-tour"', "ghost")}</section>`}
        <div class="start-grid">
          <section class="card">
            <h2>Open a robot</h2>
            <p>Sample: Industrial arm (UR5), 6 joints, fixed base.</p>
            ${button("Open the sample arm", 'data-action="open-sample"', "primary")}
            <form class="open-path" data-form="open-path">
              <label for="path-input">Or a URDF or xacro file on this computer</label>
              <div class="row">
                <input id="path-input" class="mono" name="path" placeholder="D:\\robots\\arm.urdf" autocomplete="off" />
                ${IN_APP ? button("Browse…", 'data-action="browse"') : ""}
                ${button("Open", 'type="submit"')}
              </div>
            </form>
            <p class="busy" aria-live="polite">${busy ? "Opening…" : ""}</p>
            ${note}
          </section>
          <section class="card">
            <h2>Recent</h2>
            ${missingHtml}
            ${recentHtml}
          </section>
        </div>
      </div>`;
  };

  const open = async (request: () => Promise<import("../lib/api").RobotInfo>, path?: string) => {
    if (busy) return;
    busy = true;
    const status = root.querySelector<HTMLElement>(".busy");
    if (status) status.textContent = "Opening…";
    try {
      const info = await request();
      ctx.session.open(info);
      if (info.source_path) {
        const recent = addRecent(readRecent(storage), { path: info.source_path, name: info.name, openedAt: new Date().toISOString() });
        writeRecent(storage, recent);
      }
      void path;
      ctx.notify(`Opened ${info.name}`, "ok");
      ctx.go("workspace");
    } catch (error) {
      busy = false;
      if (status) status.textContent = "";
      root.querySelector(".open-error")?.remove();
      const detail = error instanceof ApiError && error.status === 404 ? " The file was not found." : "";
      // Several leaves: ask for the tip, then open the same file with it (plan 4f.2).
      const tips = error instanceof ApiError && path !== undefined && error.leaves.length > 0 ? tipChoice(path, error.leaves) : "";
      const body = tips || `${errorState(error, "Dismiss")}${detail ? `<p>${esc(detail)}</p>` : ""}`;
      root.querySelector(".start-grid")?.insertAdjacentHTML("afterend", `<div class="open-error">${body}${error instanceof ApiError && path !== undefined && error.repairs.length > 0 ? repairOffer(path, error.repairs) : ""}</div>`);
      return;
    }
    busy = false;
  };

  root.addEventListener("click", (event) => {
    const target = (event.target as HTMLElement).closest<HTMLElement>("[data-action],[data-open-path]");
    if (!target) return;
    if (target.dataset.openPath) {
      const path = target.dataset.openPath;
      void open(() => ctx.api.openPath(path), path);
    } else if (target.dataset.action === "open-sample") {
      void open(() => ctx.api.openSample("ur5"));
    } else if (target.dataset.action === "remove-missing") {
      const recent = readRecent(storage);
      void ctx.api.checkFiles(recent.map((r) => r.path)).then((check) => {
        writeRecent(storage, keepExisting(recent, new Set(check.existing)));
        void paint();
      });
    } else if (target.dataset.action === "browse") {
      // The desktop window answers this prompt with a path from the Open dialog ("" when cancelled).
      const picked = pickFile("urdf");
      if (picked) void open(() => ctx.api.openPath(picked), picked);
    } else if (target.dataset.action === "tour" || target.dataset.action === "no-tour") {
      storage.setItem(TOUR_KEY, "seen");
      root.querySelector(".first-time")?.remove();
      if (target.dataset.action === "tour") ctx.tour?.();
    } else if (target.dataset.action === "retry") {
      void paint();
    }
  });
  root.addEventListener("submit", (event) => {
    event.preventDefault();
    const form = event.target as HTMLFormElement;
    if (form.dataset.form === "repair") {
      const path = form.dataset.path ?? "";
      void open(() => ctx.api.openPath(path, { repair: true }), path);
      return;
    }
    if (form.dataset.form === "tip") {
      const tip = (form.elements.namedItem("tip") as HTMLSelectElement).value;
      const tipPath = form.dataset.path ?? "";
      void open(() => ctx.api.openPath(tipPath, { tip }), tipPath);
      return;
    }
    const path = (form.elements.namedItem("path") as HTMLInputElement).value.trim();
    if (path === "") {
      ctx.notify("Type the full path of a .urdf or .xacro file first.", "error");
      return;
    }
    void open(() => ctx.api.openPath(path), path);
  });

  // A robot file given to the app (double-clicked, or on the command line) arrives as #/start?open=<path>.
  const given = new URLSearchParams(location.hash.split("?")[1] ?? "").get("open");
  void paint().then(() => { if (given) void open(() => ctx.api.openPath(given), given); });
};
