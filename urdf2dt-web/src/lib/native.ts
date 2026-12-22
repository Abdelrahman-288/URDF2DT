/** Open dialogs of the desktop window; the texts are answered by urdf2dt-desktop/portable/app_window.py. */
export const IN_APP = typeof navigator !== "undefined" && navigator.userAgent.includes("QtWebEngine");

export function pickFile(what: "urdf" | "project"): string | null {
  return window.prompt(`urdf2dt:pick-${what}`) || null;
}
