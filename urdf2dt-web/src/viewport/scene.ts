/**
 * three.js viewport: DH frames, link frames with their connecting segments, and link geometry from
 * the URDF (STL meshes from the API, boxes, cylinders and spheres). Poses come from the API as
 * row-major 4x4 matrices in the base frame (SI: metres, URDF axes: z up).
 */
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { TransformControls } from "three/examples/jsm/controls/TransformControls.js";
import { STLLoader } from "three/examples/jsm/loaders/STLLoader.js";
import type { FramesResponse, Obstacle, Visual } from "../lib/api";
import { floorGrid } from "./grid";
import { appFetch } from "../lib/transport";

export interface Viewport {
  setFrames(frames: FramesResponse, showDh: boolean): void;
  setVisuals(visuals: Visual[], meshUrl: (url: string) => string): Promise<{ meshes: number; simplified: number }>;
  /** Show a handle on the tool: ``move`` along the base axes, ``turn`` about the tool's own axes, null hides it. */
  setDrag(mode: "move" | "turn" | null, onDrag: (target: number[][], first: boolean) => void): void;
  /** Draw these links in the warning colour. */
  setWarnings(links: ReadonlySet<string>): void;
  /** Draw what stands around the robot; the ones in ``hit`` take the warning colour. */
  setObstacles(obstacles: readonly Obstacle[], hit: ReadonlySet<string>): void;
  /** Frame the robot's bounding box in view (also bound to F in the workspace). */
  fitView(): void;
  resize(): void;
  dispose(): void;
}

const COLORS = { link: 0x8b949e, warning: 0xf85149, segment: 0xe6edf3, obstacle: 0xd29922 };

function setMatrix(object: THREE.Object3D, rows: number[][]): void {
  object.matrixAutoUpdate = false;
  object.matrix.set(...(rows.flat() as [number, number, number, number, number, number, number, number, number, number, number, number, number, number, number, number]));
}

export function createViewport(container: HTMLElement): Viewport {
  let renderer: THREE.WebGLRenderer;
  try {
    renderer = new THREE.WebGLRenderer({ antialias: true });
  } catch {
    throw new Error("This computer cannot draw the 3D view. Everything else works; updating the graphics driver may help.");
  }
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  container.replaceChildren(renderer.domElement);

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x0d1117);
  const camera = new THREE.PerspectiveCamera(45, 1, 0.01, 100);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.target.set(0, 0.3, 0);
  camera.position.set(1.4, 1.0, 1.4);
  controls.update();

  scene.add(new THREE.HemisphereLight(0xffffff, 0x222a35, 1.6));
  const sun = new THREE.DirectionalLight(0xffffff, 1.2);
  sun.position.set(2, 3, 2);
  scene.add(sun);

  // URDF is z-up; three.js is y-up. The floor grid is rotated on its own, so it lies in the URDF x-y plane. Everything of the robot lives in this group, rotated -90° about x,
  // so URDF coordinates (metres) are used unchanged and the floor grid lies on the URDF x-y plane.
  const robot = new THREE.Group();
  robot.rotation.x = -Math.PI / 2;
  scene.add(robot);
  const frameGroup = new THREE.Group();
  const linkGroup = new THREE.Group();
  const obstacleGroup = new THREE.Group();
  robot.add(floorGrid(), new THREE.AxesHelper(0.2), frameGroup, linkGroup, obstacleGroup);
  const linkObjects = new Map<string, THREE.Group>();
  const linkMatrices = new Map<string, number[][]>();

  const loader = new STLLoader();
  const material = new THREE.MeshStandardMaterial({ color: COLORS.link, metalness: 0.15, roughness: 0.6 });

  const warningMaterial = new THREE.MeshStandardMaterial({ color: COLORS.warning, metalness: 0.15, roughness: 0.6 });

  // The tool handle. It sits in the robot group, so its position and rotation are base-frame values.
  const handle = new THREE.Object3D();
  robot.add(handle);
  const transform = new TransformControls(camera, renderer.domElement);
  transform.setSpace("local");
  transform.setSize(0.8);
  scene.add(transform.getHelper());
  let dragMode: "move" | "turn" | null = null;
  let dragging = false;
  let firstMove = false;
  let onDragged: (target: number[][], first: boolean) => void = () => undefined;
  let tool: number[][] | null = null;
  function placeHandle(): void {
    if (!tool || dragging) return;
    const matrix = new THREE.Matrix4().set(...(tool.flat() as Parameters<THREE.Matrix4["set"]>));
    handle.position.setFromMatrixPosition(matrix);
    if (dragMode === "turn") handle.quaternion.setFromRotationMatrix(matrix);
    else handle.quaternion.identity();
  }
  transform.addEventListener("dragging-changed", (event) => {
    dragging = Boolean(event.value);
    firstMove = dragging;
    controls.enabled = !dragging;
    if (!dragging) placeHandle(); // back onto the tool, when the target was out of reach
  });
  transform.addEventListener("objectChange", () => {
    if (!dragging || !tool) return;
    handle.updateMatrix();
    const e = handle.matrix.elements;
    const target = [0, 1, 2].map((r) => [...(dragMode === "turn" ? [e[r], e[r + 4], e[r + 8]] : tool![r].slice(0, 3)), e[r + 12]]);
    onDragged([...target, [0, 0, 0, 1]], firstMove);
    firstMove = false;
  });
  function setDrag(mode: "move" | "turn" | null, onDrag: typeof onDragged): void {
    dragMode = mode;
    onDragged = onDrag;
    if (!mode) {
      transform.detach();
      return;
    }
    transform.setMode(mode === "move" ? "translate" : "rotate");
    placeHandle();
    transform.attach(handle);
  }

  function setWarnings(links: ReadonlySet<string>): void {
    for (const [name, object] of linkObjects) {
      object.traverse((node) => { if (node instanceof THREE.Mesh) node.material = links.has(name) ? warningMaterial : material; });
    }
  }

  function setObstacles(obstacles: readonly Obstacle[], hit: ReadonlySet<string>): void {
    clear(obstacleGroup);
    for (const o of obstacles) {
      const [a, b, c] = o.size_m;
      let shape: THREE.BufferGeometry;
      if (o.kind === "box") shape = new THREE.BoxGeometry(a, b, c);
      else if (o.kind === "cylinder") shape = new THREE.CylinderGeometry(a, a, b, 32).rotateX(Math.PI / 2);
      else shape = new THREE.SphereGeometry(a, 32, 16);
      const color = hit.has(o.name) ? COLORS.warning : COLORS.obstacle;
      const body = new THREE.Mesh(shape, new THREE.MeshStandardMaterial({ color, transparent: true, opacity: 0.35, roughness: 0.8, depthWrite: false }));
      body.position.set(...(o.xyz_m as [number, number, number]));
      body.rotation.copy(new THREE.Euler(...(o.rpy_rad as [number, number, number]), "ZYX"));
      body.add(new THREE.LineSegments(new THREE.EdgesGeometry(shape, 30), new THREE.LineBasicMaterial({ color })));
      obstacleGroup.add(body);
    }
  }

  function resize(): void {
    const { clientWidth, clientHeight } = container;
    if (clientWidth === 0 || clientHeight === 0) return;
    renderer.setSize(clientWidth, clientHeight, false);
    camera.aspect = clientWidth / clientHeight;
    camera.updateProjectionMatrix();
  }

  renderer.setAnimationLoop(() => {
    controls.update();
    renderer.render(scene, camera);
  });
  const observer = new ResizeObserver(resize);
  observer.observe(container);
  resize();

  function clear(group: THREE.Group): void {
    for (const child of group.children) {
      child.traverse((node) => {
        if (node instanceof THREE.Mesh || node instanceof THREE.Line || node instanceof THREE.Points) {
          node.geometry.dispose();
        }
      });
    }
    group.clear();
  }

  function setFrames(frames: FramesResponse, showDh: boolean): void {
    clear(frameGroup);
    if (showDh) {
      for (const frame of frames.dh) {
        const axes = new THREE.AxesHelper(0.07);
        setMatrix(axes, frame.matrix);
        frameGroup.add(axes);
      }
    }
    const origins = frames.links.map((l) => new THREE.Vector3(l.matrix[0][3], l.matrix[1][3], l.matrix[2][3]));
    const points = origins.flatMap((p, i) => (i === 0 ? [] : [origins[i - 1], p]));
    if (points.length > 0) {
      const segments = new THREE.BufferGeometry().setFromPoints(points);
      frameGroup.add(new THREE.LineSegments(segments, new THREE.LineBasicMaterial({ color: COLORS.segment })));
    }
    for (const link of frames.links) {
      const axes = new THREE.AxesHelper(0.05);
      setMatrix(axes, link.matrix);
      frameGroup.add(axes);
      linkMatrices.set(link.name, link.matrix);
    }
    for (const link of frames.others) linkMatrices.set(link.name, link.matrix);
    tool = frames.links[frames.links.length - 1]?.matrix ?? null;
    placeHandle();
    for (const [name, object] of linkObjects) {
      const matrix = linkMatrices.get(name);
      if (matrix) setMatrix(object, matrix);
    }
  }

  async function setVisuals(visuals: Visual[], meshUrl: (url: string) => string) {
    clear(linkGroup);
    linkObjects.clear();
    let meshes = 0;
    let simplified = 0;
    await Promise.all(visuals.map(async (visual) => {
      if (!linkObjects.has(visual.link)) {
        const group = new THREE.Group();
        linkObjects.set(visual.link, group);
        linkGroup.add(group);
        const matrix = linkMatrices.get(visual.link);
        if (matrix) setMatrix(group, matrix);
      }
      const holder = linkObjects.get(visual.link)!;
      const origin = new THREE.Group();
      origin.position.set(...(visual.origin_xyz_m as [number, number, number]));
      origin.rotation.copy(new THREE.Euler(...(visual.origin_rpy_rad as [number, number, number]), "ZYX"));
      holder.add(origin);
      if (visual.kind === "box") {
        const [x, y, z] = visual.size_m;
        origin.add(new THREE.Mesh(new THREE.BoxGeometry(x, y, z), material));
      } else if (visual.kind === "cylinder") {
        const [radius, length] = visual.size_m;
        const geometry = new THREE.CylinderGeometry(radius, radius, length, 24);
        geometry.rotateX(Math.PI / 2);
        origin.add(new THREE.Mesh(geometry, material));
      } else if (visual.kind === "sphere") {
        origin.add(new THREE.Mesh(new THREE.SphereGeometry(visual.size_m[0], 24, 16), material));
      } else if (visual.kind === "mesh" && visual.url) {
        meshes++;
        origin.scale.set(...((visual.scale ?? [1, 1, 1]) as [number, number, number]));
        const response = await appFetch(meshUrl(visual.url));
        if (response.ok && (visual.format === "obj" || visual.format === "dae")) {
          // Loaded on first use, so the OBJ and COLLADA loaders stay out of the main bundle.
          const { parseTextMesh } = await import("./meshes");
          const parsed = parseTextMesh(visual.format, await response.text(), material);
          if (parsed.simplified) simplified++;
          origin.add(parsed.object);
        } else if (response.ok) {
          if (response.headers.get("X-Simplified") === "true") simplified++;
          const geometry = loader.parse(await response.arrayBuffer());
          origin.add(new THREE.Mesh(geometry, material));
        }
      }
    }));
    return { meshes, simplified };
  }

  function fitView(): void {
    robot.updateMatrixWorld(true);
    const box = new THREE.Box3();
    box.expandByObject(frameGroup);
    box.expandByObject(linkGroup);
    if (box.isEmpty()) box.set(new THREE.Vector3(-0.3, -0.3, 0), new THREE.Vector3(0.3, 0.3, 0.6));
    const sphere = box.getBoundingSphere(new THREE.Sphere());
    const radius = Math.max(sphere.radius, 0.1);
    const distance = (radius / Math.sin(THREE.MathUtils.degToRad(camera.fov) / 2)) * 1.1;
    // The box is already in world (three.js) coordinates; look from the front, a little above.
    const center = sphere.center.clone();
    controls.target.copy(center);
    camera.position.copy(center).addScaledVector(new THREE.Vector3(1, 0.6, 1.3).normalize(), distance);
    camera.near = distance / 100;
    camera.far = distance * 100;
    camera.updateProjectionMatrix();
    controls.update();
  }

  function dispose(): void {
    observer.disconnect();
    renderer.setAnimationLoop(null);
    clear(frameGroup);
    clear(linkGroup);
    clear(obstacleGroup);
    transform.detach();
    transform.dispose();
    controls.dispose();
    renderer.dispose();
  }

  return { setFrames, setVisuals, setDrag, setWarnings, setObstacles, fitView, resize, dispose };
}
