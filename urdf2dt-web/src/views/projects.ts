import type { Library } from "../lib/api";
import { IN_APP, pickFile } from "../lib/native";
import { button, esc, stateBlock } from "../ui/dom";
import { errorText, Mount } from "./context";

const PATH_KEY = "urdf2dt.library";
const AUTHOR_KEY = "urdf2dt.author";

/** Projects: robots and poses saved in one file, projects from the old app, and review notes that travel with the file. */
export const mountProjects: Mount = (root, ctx) => {
  const storage = window.localStorage;
  const robot = ctx.session.robot;
  let path = storage.getItem(PATH_KEY) ?? "";
  root.innerHTML = `
    <div class="page">
      <header class="page-head"><h1>Projects</h1><p class="muted">Saved robots and poses, with review notes. Everything is in one file, so sending that file shares it all.</p></header>
      <section class="card">
        <form class="row" data-form="library">
          <label class="grow">Project file <input class="mono" name="path" autocomplete="off" /></label>
          ${IN_APP ? button("Browse…", 'data-action="browse"') : ""}${button("Open", 'type="submit"')}
        </form>
        <form class="row" data-form="save">
          <label class="grow">Save the open robot and pose as
            <input name="name" value="${esc(robot?.name ?? "")}" ${robot ? "" : 'disabled placeholder="Open a robot first"'} /></label>
          ${button("Save", `type="submit" ${robot ? "" : "disabled"}`, "primary")}
          ${button("Import a project from the old app…", 'data-action="import"', "ghost")}
        </form>
        <div data-role="error" aria-live="polite"></div>
      </section>
      <div data-role="list">${stateBlock({ kind: "loading", title: "Loading projects" })}</div>
    </div>`;
  const input = root.querySelector<HTMLInputElement>('[name="path"]')!;
  const list = root.querySelector<HTMLElement>('[data-role="list"]')!;
  const problem = root.querySelector<HTMLElement>('[data-role="error"]')!;
  const fail = (error: unknown) => {
    const { title, body } = errorText(error);
    problem.innerHTML = `<p class="notice"><strong>${esc(title)}</strong> ${body}</p>`;
  };

  function paint(library: Library): void {
    problem.innerHTML = "";
    path = library.path;
    input.value = path;
    storage.setItem(PATH_KEY, path);
    if (library.sessions.length === 0) {
      list.innerHTML = stateBlock({ kind: "empty", title: "Nothing saved yet", body: "Save the open robot above, or import a project folder or ZIP from the old app." });
      return;
    }
    list.innerHTML = library.sessions.map((s) => `
      <section class="card project">
        <div class="row"><div class="grow"><h2>${esc(s.robot || s.name)}${s.old_app ? ' <span class="badge">old app</span>' : ""}</h2>
          <p class="muted small">Saved ${esc(new Date(s.updated_at).toLocaleString())}</p></div>
          <button type="button" class="btn btn-primary" data-open="${s.id}">Open</button></div>
        <details ${s.notes.some((n) => !n.resolved) ? "open" : ""}><summary>Review notes (${s.notes.filter((n) => !n.resolved).length} open)</summary>
          <ul class="notes">${s.notes.map((n) => `<li class="${n.resolved ? "done" : ""}"><p>${esc(n.body)}</p>
            <span class="muted small">${esc(n.author || "No name")}, ${esc(new Date(n.created_at).toLocaleString())}</span>
            <button type="button" class="btn btn-small" data-note="${n.id}" data-resolved="${n.resolved}">${n.resolved ? "Reopen" : "Done"}</button></li>`).join("")}</ul>
          <form class="row" data-form="note" data-session="${s.id}">
            <label>Your name <input name="author" value="${esc(storage.getItem(AUTHOR_KEY) ?? "")}" /></label>
            <label class="grow">Note <input name="body" required maxlength="5000" /></label>${button("Add note", 'type="submit"')}</form></details>
      </section>`).join("");
  }
  const load = (file: string) => ctx.api.library(file).then(paint).catch((error: unknown) => {
    list.innerHTML = "";
    input.value = file;
    fail(error);
  });

  root.addEventListener("click", (event) => {
    const el = (event.target as HTMLElement).closest<HTMLElement>("[data-action],[data-open],[data-note]");
    if (!el) return;
    if (el.dataset.action === "browse") {
      const picked = pickFile("project");
      if (picked) void load(picked);
    } else if (el.dataset.action === "import") {
      const source = IN_APP ? pickFile("project") : window.prompt("Full path of the old project folder or ZIP");
      if (source) ctx.api.importProject(path, source).then((r) => { paint(r); ctx.notify("Project imported", "ok"); }).catch(fail);
    } else if (el.dataset.open) {
      ctx.api.openProject(path, Number(el.dataset.open)).then((info) => { ctx.session.open(info); ctx.go("workspace"); }).catch(fail);
    } else if (el.dataset.note) {
      ctx.api.resolveNote(path, Number(el.dataset.note), el.dataset.resolved !== "true").then(paint).catch(fail);
    }
  });
  root.addEventListener("submit", (event) => {
    event.preventDefault();
    const form = event.target as HTMLFormElement;
    const value = (name: string) => (form.elements.namedItem(name) as HTMLInputElement).value.trim();
    if (form.dataset.form === "library") void load(value("path"));
    if (form.dataset.form === "save" && robot) {
      ctx.api.saveProject(robot.id, path, ctx.session.q, value("name") || robot.name)
        .then(() => { ctx.notify("Saved", "ok"); return load(path); }).catch(fail);
    }
    if (form.dataset.form === "note") {
      storage.setItem(AUTHOR_KEY, value("author"));
      ctx.api.addNote(path, Number(form.dataset.session), value("author"), value("body")).then(paint).catch(fail);
    }
  });
  if (path) void load(path);
  else ctx.api.defaultLibrary().then((d) => load(d.path)).catch(fail);
};
