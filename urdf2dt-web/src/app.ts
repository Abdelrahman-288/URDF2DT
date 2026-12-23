import type { Ctx } from "./views/context";
import { ApiError, createApi as makeApi } from "./lib/api";
import { Command, DEFAULT_SHORTCUTS, shortcutOf } from "./lib/commands";
import { loadSettings, saveSettings } from "./lib/settings";
import { MENU, parseRoute, Route, ROUTES, routeHash } from "./lib/routes";
import { markClean, pendingRecovery, writeAutosave } from "./lib/recovery";
import { appFetch } from "./lib/transport";
import { esc } from "./ui/dom";
import { openPalette } from "./ui/palette";
import { homePose, Session } from "./state/session";
import { mountStart } from "./views/start";
import { mountWorkspace } from "./views/workspace";
import { mountStructure } from "./views/structure";
import { mountKinematics } from "./views/kinematics";
import { mountDynamics } from "./views/dynamics";
import { mountAnalysis } from "./views/analysis";
import { mountSettings } from "./views/settings";
import { mountReports } from "./views/reports";
import { mountMotion } from "./views/motion";
import { mountSimulation } from "./views/simulation";
import { mountVehicles } from "./views/vehicles";
import { mountProjects } from "./views/projects";
import { mountExport } from "./views/export";
import { mountEdit } from "./views/edit";
import { mountCompare } from "./views/compare";
import { startTour } from "./ui/tour";
import { UPDATES_KEY } from "./views/settings";
import type { Mount } from "./views/context";

const MOUNTS: Record<Route, Mount> = {
  start: mountStart,
  workspace: mountWorkspace,
  structure: mountStructure,
  kinematics: mountKinematics,
  dynamics: mountDynamics,
  analysis: mountAnalysis,
  motion: mountMotion,
  simulation: mountSimulation,
  vehicles: mountVehicles,
  edit: mountEdit,
  compare: mountCompare,
  projects: mountProjects,
  export: mountExport,
  reports: mountReports,
  settings: mountSettings,
};

/** Builds the shell (header menu, screen, status bar) and wires routing, shortcuts, autosave and recovery. */
export function startApp(root: HTMLElement): void {
  const session = new Session();
  session.setSettings(loadSettings(window.localStorage));
  document.documentElement.dataset.theme = session.settings.theme;
  const api = makeApi(appFetch);

  // One row: four group menus with dropdowns. The pages of the current group form a tab bar below.
  const chevron = `<svg width="10" height="10" viewBox="0 0 10 10" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><path d="M2 3.5l3 3 3-3"/></svg>`;
  const menu = MENU.map((group) => `
    <div class="menu-group">
      <button type="button" class="menu-trigger" data-group="${esc(group.name)}" aria-haspopup="true" aria-expanded="false">${esc(group.name)}${chevron}</button>
      <div class="menu-panel" role="menu" hidden>
        ${group.items.map((item) =>
          `<a class="menu-item" role="menuitem" href="${routeHash(item.route)}" data-route="${item.route}">${esc(item.title)}</a>`).join("")}
      </div>
    </div>`).join("");
  root.innerHTML = `
    <div class="shell">
      <header class="topbar">
        <a class="brand" href="${routeHash("start")}">URDF2DT</a>
        <nav class="menu" aria-label="Main">${menu}</nav>
        <span class="spacer"></span>
        <button type="button" class="btn btn-ghost" data-action="palette" title="Command palette (Ctrl K)">Search <kbd>Ctrl K</kbd></button>
        <a class="btn btn-ghost" href="${routeHash("settings")}" data-route="settings" title="Settings">Settings</a>
      </header>
      <nav class="subtabs" aria-label="Pages in this group" data-role="subtabs" hidden></nav>
      <div class="banner" data-role="banner" hidden></div>
      <main id="screen" class="screen" tabindex="-1"></main>
      <footer class="statusbar" data-role="status" aria-live="polite"></footer>
      <div class="toast" data-role="toast" role="status" hidden></div>
    </div>`;
  const subtabs = root.querySelector<HTMLElement>('[data-role="subtabs"]')!;
  const closeMenus = () => {
    root.querySelectorAll<HTMLElement>(".menu-panel").forEach((panel) => { panel.hidden = true; });
    root.querySelectorAll<HTMLElement>(".menu-trigger").forEach((t) => t.setAttribute("aria-expanded", "false"));
  };
  root.querySelector(".menu")!.addEventListener("click", (event) => {
    const target = event.target as HTMLElement;
    const trigger = target.closest<HTMLElement>(".menu-trigger");
    if (trigger) {
      const panel = trigger.nextElementSibling as HTMLElement;
      const open = panel.hidden;
      closeMenus();
      panel.hidden = !open;
      trigger.setAttribute("aria-expanded", String(open));
    } else if (target.closest("a[data-route]")) {
      closeMenus();
    }
  });
  document.addEventListener("click", (event) => {
    if (!(event.target as HTMLElement).closest(".menu-group")) closeMenus();
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") closeMenus();
  });
  let screen = root.querySelector<HTMLElement>("#screen")!;
  const banner = root.querySelector<HTMLElement>('[data-role="banner"]')!;
  const status = root.querySelector<HTMLElement>('[data-role="status"]')!;
  const toast = root.querySelector<HTMLElement>('[data-role="toast"]')!;

  let toastTimer: number | undefined;
  const notify = (message: string, kind: "ok" | "error" = "ok") => {
    toast.textContent = message;
    toast.dataset.kind = kind;
    toast.hidden = false;
    window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(() => { toast.hidden = true; }, 3500);
  };
  const go = (route: Route) => {
    if (location.hash === routeHash(route)) render();
    else location.hash = routeHash(route);
  };
  const tour = () => startTour(root, { go, hasRobot: () => session.robot !== null, openSample: async () => { session.open(await api.openSample("ur5")); } });
  const ctx: Ctx = { api, session, go, notify, tour };

  let cleanup: (() => void) | void = undefined;
  let rendered: Route | null = null;
  const render = () => {
    const route = parseRoute(location.hash);
    if (typeof cleanup === "function") cleanup();
    cleanup = undefined;
    // A fresh element per screen: listeners a screen puts on its root must not outlive it.
    const fresh = screen.cloneNode(false) as HTMLElement;
    screen.replaceWith(fresh);
    screen = fresh;
    rendered = route;
    cleanup = MOUNTS[route](screen, ctx);
    const group = MENU.find((g) => g.items.some((item) => item.route === route));
    subtabs.hidden = !group;
    subtabs.innerHTML = group
      ? group.items.map((item) => `<a class="subtab" href="${routeHash(item.route)}" data-route="${item.route}">${esc(item.title)}</a>`).join("")
      : "";
    root.querySelectorAll<HTMLElement>(".menu-trigger").forEach((t) => t.classList.toggle("active", t.dataset.group === group?.name));
    root.querySelectorAll<HTMLElement>("[data-route]").forEach((a) => {
      a.classList.toggle("active", a.dataset.route === route);
      if (a.dataset.route === route) a.setAttribute("aria-current", "page");
      else a.removeAttribute("aria-current");
    });
    screen.focus({ preventScroll: true });
    updateStatus();
    void rendered;
  };

  const updateStatus = () => {
    const robot = session.robot;
    status.innerHTML = robot
      ? `<span>${esc(robot.name)}</span><span>${robot.link_count} links</span><span>${robot.dof} joints</span>
         <span>${esc(ROUTES[parseRoute(location.hash)].title)}</span><span class="muted">Standard DH · ${session.settings.precision} decimals · ${session.settings.angleUnit}</span>`
      : `<span class="muted">No robot open</span>`;
  };

  // Autosave the working pose (debounced) and mark a clean exit so a crash can be recovered next start.
  // Settings can change by undo as well, so the theme and the stored settings follow the session.
  let saveTimer: number | undefined;
  let storedSettings = JSON.stringify(session.settings);
  session.subscribe(() => {
    const json = JSON.stringify(session.settings);
    if (json !== storedSettings) {
      storedSettings = json;
      saveSettings(window.localStorage, session.settings);
      document.documentElement.dataset.theme = session.settings.theme;
    }
    updateStatus();
    window.clearTimeout(saveTimer);
    saveTimer = window.setTimeout(() => {
      if (!session.robot) return;
      writeAutosave(window.localStorage, {
        robotId: session.robot.id,
        source: session.robot.source_path ?? undefined,
        q: session.q,
        savedAt: new Date().toISOString(),
      });
    }, 300);
  });
  window.addEventListener("beforeunload", () => markClean(window.localStorage));

  const pending = pendingRecovery(window.localStorage);
  if (pending && pending.source) {
    banner.hidden = false;
    banner.innerHTML = `<span>An unsaved pose from an earlier session was found for <span class="mono">${esc(pending.source)}</span>.</span>
      <button type="button" class="btn btn-primary" data-action="restore">Restore pose</button>
      <button type="button" class="btn btn-ghost" data-action="discard">Discard</button>`;
    banner.addEventListener("click", (event) => {
      const action = (event.target as HTMLElement).closest<HTMLElement>("[data-action]")?.dataset.action;
      if (action === "discard") {
        markClean(window.localStorage);
        banner.hidden = true;
      }
      if (action === "restore") {
        api.openPath(pending.source!)
          .then((info) => {
            session.open(info);
            session.setPose(pending.q);
            banner.hidden = true;
            notify("Pose restored", "ok");
            go("workspace");
          })
          .catch((error: unknown) => notify(error instanceof ApiError ? error.message : "Could not restore the pose.", "error"));
      }
    });
  }

  // Keyboard: Ctrl K palette, undo and redo, Alt+1..7 for screens.
  const commands: Command[] = [
    ...(Object.values(ROUTES).map((r) => ({
      id: `go.${r.route}`, title: `Go to ${r.title}`, group: "Navigate", shortcut: r.shortcut, run: () => go(r.route),
    }))),
    { id: "robot.sample", title: "Open the sample industrial arm", group: "File", run: () => {
      api.openSample("ur5").then((info) => { session.open(info); go("workspace"); }).catch((e: unknown) => notify(e instanceof Error ? e.message : "Failed", "error"));
    } },
    { id: "help.tour", title: "Take the tour", group: "Help", run: tour },
    { id: "edit.undo", title: "Undo", group: "Edit", shortcut: DEFAULT_SHORTCUTS["edit.undo"], run: () => session.undo() },
    { id: "edit.redo", title: "Redo", group: "Edit", shortcut: DEFAULT_SHORTCUTS["edit.redo"], run: () => session.redo() },
    { id: "pose.reset", title: "Reset pose", group: "Edit", run: () => session.robot && session.setPose(homePose(session.robot)) },
    { id: "view.deg", title: "Show angles in degrees", group: "Settings", run: () => setSettings({ ...session.settings, angleUnit: "deg" }) },
    { id: "view.rad", title: "Show angles in radians", group: "Settings", run: () => setSettings({ ...session.settings, angleUnit: "rad" }) },
    { id: "view.light", title: "Switch to the light theme", group: "Settings", run: () => setSettings({ ...session.settings, theme: "light" }) },
    { id: "view.night", title: "Switch to the Night Blue theme", group: "Settings", run: () => setSettings({ ...session.settings, theme: "night" }) },
    { id: "view.p2", title: "Show 2 decimal places", group: "Settings", run: () => setSettings({ ...session.settings, precision: 2 }) },
    { id: "view.p4", title: "Show 4 decimal places", group: "Settings", run: () => setSettings({ ...session.settings, precision: 4 }) },
    { id: "view.p6", title: "Show 6 decimal places", group: "Settings", run: () => setSettings({ ...session.settings, precision: 6 }) },
  ];
  function setSettings(next: typeof session.settings) {
    saveSettings(window.localStorage, next);
    document.documentElement.dataset.theme = next.theme;
    session.setSettings(next);
  }

  document.addEventListener("keydown", (event) => {
    const editing = event.target instanceof HTMLElement && /^(INPUT|TEXTAREA|SELECT)$/.test(event.target.tagName);
    const keys = shortcutOf(event);
    if (keys === DEFAULT_SHORTCUTS["palette.open"]) {
      event.preventDefault();
      openPalette(commands);
      return;
    }
    if (editing && !keys.startsWith("Alt")) return;
    const match = commands.find((c) => c.shortcut === keys && c.id !== "robot.sample");
    if (match) {
      event.preventDefault();
      match.run();
    }
  });
  root.querySelector('[data-action="palette"]')!.addEventListener("click", () => openPalette(commands));
  window.addEventListener("hashchange", render);
  render();

  // Going online is the person's choice: nothing is asked of the network until they turn this on.
  if (window.localStorage.getItem(UPDATES_KEY) === "yes") {
    api.checkForUpdate().then((u) => {
      if (!u.newer || !banner.hidden) return;
      banner.hidden = false;
      banner.innerHTML = `<span>URDF2DT ${esc(u.latest)} is available; you have ${esc(u.current)}.</span> <a class="btn" href="${esc(u.url)}">See what is new</a>
        <button type="button" class="btn btn-ghost" data-action="later">Later</button>`;
      banner.querySelector('[data-action="later"]')!.addEventListener("click", () => { banner.hidden = true; });
    }).catch(() => undefined); // offline is normal
  }

  api.health().catch((error: unknown) => {
    notify(error instanceof ApiError ? error.message : "The robot engine did not start.", "error");
  });
}
