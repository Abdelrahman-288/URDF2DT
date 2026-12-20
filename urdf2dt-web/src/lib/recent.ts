/** Recent robots. Only entries whose file still exists are shown; missing ones can be removed (plan 4c). */

export interface RecentItem {
  path: string;
  name: string;
  openedAt: string;
}

export const RECENT_KEY = "urdf2dt.recent";
export const RECENT_LIMIT = 10;

export function addRecent(list: readonly RecentItem[], item: RecentItem): RecentItem[] {
  return [item, ...list.filter((r) => r.path !== item.path)].slice(0, RECENT_LIMIT);
}

/** Keep only entries that the API reports as existing. */
export function keepExisting(list: readonly RecentItem[], existing: ReadonlySet<string>): RecentItem[] {
  return list.filter((r) => existing.has(r.path));
}

export function readRecent(storage: Pick<Storage, "getItem">): RecentItem[] {
  try {
    const parsed = JSON.parse(storage.getItem(RECENT_KEY) ?? "[]") as unknown;
    if (!Array.isArray(parsed)) return [];
    return parsed.filter(
      (r): r is RecentItem =>
        typeof r === "object" && r !== null && typeof (r as RecentItem).path === "string" &&
        typeof (r as RecentItem).name === "string",
    ).slice(0, RECENT_LIMIT);
  } catch {
    return [];
  }
}

export function writeRecent(storage: Pick<Storage, "setItem">, list: readonly RecentItem[]): void {
  storage.setItem(RECENT_KEY, JSON.stringify(list.slice(0, RECENT_LIMIT)));
}
