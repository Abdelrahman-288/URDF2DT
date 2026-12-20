import { Command, filterCommands } from "../lib/commands";
import { esc } from "./dom";

/** Command palette (Ctrl K): a filter box, arrow keys to move, Enter to run, Esc to close. */
export function openPalette(commands: readonly Command[]): void {
  if (document.querySelector(".palette")) return;
  const previous = document.activeElement as HTMLElement | null;
  const overlay = document.createElement("div");
  overlay.className = "palette";
  overlay.innerHTML = `
    <div class="palette-box" role="dialog" aria-modal="true" aria-label="Command palette">
      <input class="palette-input" type="text" placeholder="Search or run a command" aria-label="Search commands" />
      <ul class="palette-list" role="listbox"></ul>
    </div>`;
  document.body.appendChild(overlay);
  const input = overlay.querySelector<HTMLInputElement>("input")!;
  const list = overlay.querySelector<HTMLUListElement>("ul")!;
  let shown: Command[] = [];
  let active = 0;

  const close = () => {
    overlay.remove();
    previous?.focus();
  };
  const paint = () => {
    shown = filterCommands(commands, input.value);
    active = Math.min(active, Math.max(0, shown.length - 1));
    list.innerHTML = shown.length === 0
      ? `<li class="palette-empty">No command matches “${esc(input.value)}”.</li>`
      : shown.map((c, i) => `<li role="option" class="palette-item ${i === active ? "active" : ""}" data-index="${i}">
          <span class="muted small">${esc(c.group)}</span> ${esc(c.title)}
          ${c.shortcut ? `<kbd>${esc(c.shortcut)}</kbd>` : ""}</li>`).join("");
  };
  const run = (index: number) => {
    const command = shown[index];
    if (!command) return;
    close();
    command.run();
  };

  input.addEventListener("input", () => {
    active = 0;
    paint();
  });
  input.addEventListener("keydown", (event) => {
    if (event.key === "Escape") close();
    if (event.key === "ArrowDown") { active = Math.min(shown.length - 1, active + 1); paint(); event.preventDefault(); }
    if (event.key === "ArrowUp") { active = Math.max(0, active - 1); paint(); event.preventDefault(); }
    if (event.key === "Enter") run(active);
  });
  list.addEventListener("click", (event) => {
    const item = (event.target as HTMLElement).closest<HTMLElement>("[data-index]");
    if (item) run(Number(item.dataset.index));
  });
  overlay.addEventListener("click", (event) => {
    if (event.target === overlay) close();
  });
  paint();
  input.focus();
}
