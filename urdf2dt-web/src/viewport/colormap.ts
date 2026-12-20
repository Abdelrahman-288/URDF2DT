/** Manipulability colour scale (viridis-like, five stops). Shared by the 3D cloud, the 2D view and the legend. */
export const COLOUR_STOPS: ReadonlyArray<readonly [number, number, number]> = [
  [0x44, 0x01, 0x54], [0x3b, 0x52, 0x8b], [0x21, 0x91, 0x8c], [0x5e, 0xc9, 0x62], [0xfd, 0xe7, 0x25],
];

/** Colour for t in [0, 1] (clamped), as RGB components from 0 to 1. */
export function colourAt(t: number): [number, number, number] {
  const x = Math.min(1, Math.max(0, Number.isFinite(t) ? t : 0)) * (COLOUR_STOPS.length - 1);
  const i = Math.min(COLOUR_STOPS.length - 2, Math.floor(x));
  const f = x - i;
  const a = COLOUR_STOPS[i];
  const b = COLOUR_STOPS[i + 1];
  return [0, 1, 2].map((k) => (a[k] + (b[k] - a[k]) * f) / 255) as [number, number, number];
}

/** CSS gradient for the legend bar, lowest value on the left. */
export function legendGradient(): string {
  return `linear-gradient(to right, ${COLOUR_STOPS.map((c) => `rgb(${c.join(",")})`).join(", ")})`;
}
