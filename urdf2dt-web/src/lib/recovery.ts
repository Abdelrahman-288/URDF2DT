/**
 * Autosave and crash recovery (plan 4c). While the app runs it writes its working state to storage.
 * A clean exit marks the save as clean; a save that is not clean on the next start means the last
 * session ended without an exit, and the UI offers to restore it.
 */

export const AUTOSAVE_KEY = "urdf2dt.autosave";

export interface WorkingState {
  robotId?: string;
  source?: string;
  q: number[];
  savedAt: string;
}

interface Stored {
  clean: boolean;
  state: WorkingState;
}

type Store = Pick<Storage, "getItem" | "setItem">;

export function writeAutosave(storage: Store, state: WorkingState): void {
  const stored: Stored = { clean: false, state };
  storage.setItem(AUTOSAVE_KEY, JSON.stringify(stored));
}

export function markClean(storage: Store): void {
  const current = readRaw(storage);
  if (current) storage.setItem(AUTOSAVE_KEY, JSON.stringify({ ...current, clean: true }));
}

/** The unsaved state from a session that did not exit cleanly, or null. */
export function pendingRecovery(storage: Store): WorkingState | null {
  const current = readRaw(storage);
  if (!current || current.clean) return null;
  return current.state;
}

function readRaw(storage: Store): Stored | null {
  try {
    const text = storage.getItem(AUTOSAVE_KEY);
    if (text === null) return null;
    const parsed = JSON.parse(text) as Partial<Stored>;
    if (typeof parsed !== "object" || parsed === null || !parsed.state || !Array.isArray(parsed.state.q)) return null;
    if (!parsed.state.q.every((v) => typeof v === "number" && Number.isFinite(v))) return null;
    return { clean: parsed.clean === true, state: parsed.state };
  } catch {
    return null;
  }
}
