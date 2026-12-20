import * as THREE from "three";
import { describe, expect, it } from "vitest";
import { simplifyGeometry } from "./simplify";

/** A flat grid of n x n cells, two triangles each. */
function grid(n: number): THREE.BufferGeometry {
  const positions: number[] = [];
  for (let i = 0; i < n; i++) {
    for (let j = 0; j < n; j++) {
      positions.push(i, j, 0, i + 1, j, 0, i, j + 1, 0);
      positions.push(i + 1, j, 0, i + 1, j + 1, 0, i, j + 1, 0);
    }
  }
  return new THREE.BufferGeometry().setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
}

describe("simplifyGeometry", () => {
  it("leaves a mesh within the budget alone", () => {
    expect(simplifyGeometry(grid(10), 1000)).toBeNull();
  });

  it("reduces a large mesh to the budget and keeps its bounds", () => {
    const big = grid(150); // 45,000 triangles
    const small = simplifyGeometry(big, 5000);
    expect(small).not.toBeNull();
    const triangles = small!.getAttribute("position").count / 3;
    expect(triangles).toBeGreaterThan(0);
    expect(triangles).toBeLessThanOrEqual(5000);
    small!.computeBoundingBox();
    expect(small!.boundingBox!.max.x).toBeCloseTo(150, 0);
    expect(small!.boundingBox!.max.y).toBeCloseTo(150, 0);
  });

  it("returns an empty geometry for a flat zero-size mesh", () => {
    const flat = new THREE.BufferGeometry().setAttribute("position", new THREE.Float32BufferAttribute(new Array(9 * 30000).fill(0), 3));
    expect(simplifyGeometry(flat, 100)!.getAttribute("position").count).toBe(0);
  });
});
