import * as THREE from "three";
import { ColladaLoader } from "three/examples/jsm/loaders/ColladaLoader.js";
import { OBJLoader } from "three/examples/jsm/loaders/OBJLoader.js";
import { simplifyGeometry } from "./simplify";

/**
 * OBJ and COLLADA (DAE) meshes through three's loaders, then the same triangle budget as the STL
 * meshes. The file's own colours are not used: every mesh takes the viewer's material.
 */
export function parseTextMesh(format: "obj" | "dae", text: string, material: THREE.Material): { object: THREE.Object3D; simplified: boolean } {
  const object = format === "obj" ? new OBJLoader().parse(text) : new ColladaLoader().parse(text, "").scene;
  // The COLLADA loader tips Z-up files over to three's Y-up. A robot file places the part as it was drawn.
  object.rotation.set(0, 0, 0);
  let simplified = false;
  object.traverse((node) => {
    if (!(node instanceof THREE.Mesh)) return;
    const reduced = simplifyGeometry(node.geometry);
    if (reduced) {
      node.geometry.dispose();
      node.geometry = reduced;
      simplified = true;
    }
    node.material = material;
  });
  return { object, simplified };
}
