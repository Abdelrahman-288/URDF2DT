import * as THREE from "three";
import { expect, it } from "vitest";
import { parseTextMesh } from "./meshes";

const dae = (up: string) => `<?xml version="1.0"?>
<COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema" version="1.4.1">
<asset><unit name="meter" meter="1"/><up_axis>${up}</up_axis></asset>
<library_geometries><geometry id="g"><mesh>
<source id="p"><float_array id="pa" count="9">0 0 0 1 0 0 0 0 5</float_array><technique_common>
<accessor source="#pa" count="3" stride="3"><param name="X" type="float"/><param name="Y" type="float"/><param name="Z" type="float"/></accessor></technique_common></source>
<vertices id="v"><input semantic="POSITION" source="#p"/></vertices>
<triangles count="1"><input semantic="VERTEX" source="#v" offset="0"/><p>0 1 2</p></triangles>
</mesh></geometry></library_geometries>
<library_visual_scenes><visual_scene id="s"><node id="n"><instance_geometry url="#g"/></node></visual_scene></library_visual_scenes>
<scene><instance_visual_scene url="#s"/></scene></COLLADA>`;

it.each(["Z_UP", "Y_UP"])("keeps a %s COLLADA part the way the robot file expects", (up) => {
  const { object } = parseTextMesh("dae", dae(up), new THREE.MeshBasicMaterial());
  const box = new THREE.Box3().setFromObject(object);
  expect(box.max.toArray().map((v) => Math.round(v * 1e6) / 1e6)).toEqual([1, 0, 5]);
});
