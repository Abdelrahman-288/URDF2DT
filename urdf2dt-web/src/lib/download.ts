/** Hands a file to the user; in the desktop window this opens the Save dialog. */
export function download(name: string, content: Uint8Array | string, type = "application/octet-stream"): void {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([content as BlobPart], { type }));
  link.download = name;
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(link.href), 60_000);
}

export function csv(headers: string[], rows: number[][]): string {
  return [headers.map((h) => (/[",\n]/.test(h) ? `"${h.replace(/"/g, '""')}"` : h)).join(","), ...rows.map((r) => r.join(","))].join("\n") + "\n";
}
