import * as THREE from "three";

/**
 * Floor grid for the URDF x-y plane. A GridHelper lies in its local x-z plane, so it is turned
 * 90° about x here; placed without that turn it stands up as a wall behind the robot.
 */
export function floorGrid(): THREE.GridHelper {
  const grid = new THREE.GridHelper(2, 20, 0x30363d, 0x21262d);
  grid.rotation.x = Math.PI / 2;
  return grid;
}
