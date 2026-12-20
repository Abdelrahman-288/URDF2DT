import * as THREE from "three";

/** Triangle budget for one mesh in the viewer. The same budget as the API's STL simplification. */
export const MAX_DISPLAY_TRIANGLES = 20_000;

/**
 * Vertex clustering on a triangle soup (same rule as the API for STL): vertices snap to a grid, each
 * occupied cell becomes one vertex, and triangles that collapse are dropped. The cell grows until the
 * result fits. Returns null when the mesh is already within the budget.
 * shortcut: vertex clustering blurs sharp edges, fine for display only; not for measurement.
 */
export function simplifyGeometry(geometry: THREE.BufferGeometry, maxTriangles = MAX_DISPLAY_TRIANGLES): THREE.BufferGeometry | null {
  const flat = geometry.index ? geometry.toNonIndexed() : geometry;
  const position = flat.getAttribute("position");
  if (position.count / 3 <= maxTriangles) return null;
  const box = new THREE.Box3().setFromBufferAttribute(position as THREE.BufferAttribute);
  const size = box.getSize(new THREE.Vector3());
  const extent = Math.max(size.x, size.y, size.z);
  const out = new THREE.BufferGeometry();
  if (extent <= 0) {
    out.setAttribute("position", new THREE.Float32BufferAttribute([], 3));
    return out;
  }

  let cell = extent / 1024;
  for (;;) {
    const cells = new Map<number, number>();
    const sums: number[] = [];
    const counts: number[] = [];
    const id = new Int32Array(position.count);
    for (let v = 0; v < position.count; v++) {
      const ix = Math.floor((position.getX(v) - box.min.x) / cell);
      const iy = Math.floor((position.getY(v) - box.min.y) / cell);
      const iz = Math.floor((position.getZ(v) - box.min.z) / cell);
      const key = (ix * 2048 + iy) * 2048 + iz;
      let index = cells.get(key);
      if (index === undefined) {
        index = counts.length;
        cells.set(key, index);
        sums.push(0, 0, 0);
        counts.push(0);
      }
      sums[index * 3] += position.getX(v);
      sums[index * 3 + 1] += position.getY(v);
      sums[index * 3 + 2] += position.getZ(v);
      counts[index]++;
      id[v] = index;
    }
    const kept: number[] = [];
    for (let t = 0; t < position.count; t += 3) {
      const a = id[t];
      const b = id[t + 1];
      const c = id[t + 2];
      if (a === b || b === c || a === c) continue;
      for (const k of [a, b, c]) {
        kept.push(sums[k * 3] / counts[k], sums[k * 3 + 1] / counts[k], sums[k * 3 + 2] / counts[k]);
      }
    }
    if (kept.length / 9 <= maxTriangles || cell > extent) {
      out.setAttribute("position", new THREE.Float32BufferAttribute(kept, 3));
      out.computeVertexNormals();
      return out;
    }
    cell *= 1.25;
  }
}
