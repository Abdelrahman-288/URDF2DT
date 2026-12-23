/** Open dialogs of the desktop window; the texts are answered by urdf2dt-desktop/portable/app_window.py. */
export const IN_APP = typeof navigator !== "undefined" && navigator.userAgent.includes("QtWebEngine");

/** Opens the PDF manual in the computer's own PDF reader. */
export function openManual(): boolean {
  return window.prompt("urdf2dt:open-manual") === "ok";
}

export function pickFile(what: "urdf" | "project"): string | null {
  return window.prompt(`urdf2dt:pick-${what}`) || null;
}
