/** Command palette (Ctrl K) entries, filtering and keyboard shortcuts (plan 4c). */

export interface Command {
  id: string;
  title: string;
  group: string;
  shortcut?: string;
  run: () => void;
}

/** Subsequence match on the title and group, case-insensitive; earlier and tighter matches rank first. */
export function filterCommands(commands: readonly Command[], query: string): Command[] {
  const q = query.trim().toLowerCase();
  if (q === "") return [...commands];
  const scored: Array<{ command: Command; score: number }> = [];
  for (const command of commands) {
    const haystack = `${command.group} ${command.title}`.toLowerCase();
    const score = subsequenceScore(haystack, q);
    if (score !== null) scored.push({ command, score });
  }
  return scored.sort((x, y) => x.score - y.score).map((s) => s.command);
}

function subsequenceScore(text: string, query: string): number | null {
  let position = -1;
  let gaps = 0;
  for (const ch of query) {
    const found = text.indexOf(ch, position + 1);
    if (found === -1) return null;
    gaps += found - position - 1;
    position = found;
  }
  return gaps + text.indexOf(query[0]);
}

export interface KeyEvent {
  key: string;
  ctrlKey: boolean;
  metaKey: boolean;
  shiftKey: boolean;
  altKey: boolean;
}

/** Shortcut text for a key event, such as "Ctrl+Shift+Z". Ctrl and Cmd are treated the same. */
export function shortcutOf(event: KeyEvent): string {
  const parts: string[] = [];
  if (event.ctrlKey || event.metaKey) parts.push("Ctrl");
  if (event.altKey) parts.push("Alt");
  if (event.shiftKey) parts.push("Shift");
  const key = event.key.length === 1 ? event.key.toUpperCase() : event.key;
  if (key !== "Control" && key !== "Shift" && key !== "Alt" && key !== "Meta") parts.push(key);
  return parts.join("+");
}

export const DEFAULT_SHORTCUTS: Record<string, string> = {
  "palette.open": "Ctrl+K",
  "edit.undo": "Ctrl+Z",
  "edit.redo": "Ctrl+Shift+Z",
  "edit.redoAlt": "Ctrl+Y",
  "go.start": "Alt+1",
  "go.workspace": "Alt+2",
  "go.structure": "Alt+3",
  "go.kinematics": "Alt+4",
  "go.dynamics": "Alt+5",
  "go.analysis": "Alt+6",
  "go.settings": "Alt+7",
};
