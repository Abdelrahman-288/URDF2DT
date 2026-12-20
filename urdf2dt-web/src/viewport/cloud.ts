import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { colourAt } from "./colormap";

/**
 * Workspace cloud in 3D: one point per sampled tool position (base frame, URDF axes, z up), coloured
 * by manipulability. Returns the function that stops the viewer.
 */
export function createCloudViewer(container: HTMLElement, points: number[][], values: number[]): () => void {
  const renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  container.replaceChildren(renderer.domElement);

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x0d1117);
  const camera = new THREE.PerspectiveCamera(45, 1, 0.01, 100);
  const controls = new OrbitControls(camera, renderer.domElement);
  const robot = new THREE.Group();
  robot.rotation.x = -Math.PI / 2;
  robot.add(new THREE.GridHelper(2, 20, 0x30363d, 0x21262d), new THREE.AxesHelper(0.2));
  scene.add(robot);

  const low = Math.min(...values);
  const span = Math.max(...values) - low || 1;
  const positions = new Float32Array(points.length * 3);
  const colours = new Float32Array(points.length * 3);
  points.forEach((p, i) => {
    positions.set(p, i * 3);
    colours.set(colourAt((values[i] - low) / span), i * 3);
  });
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.BufferAttribute(positions, 3));
  geometry.setAttribute("color", new THREE.BufferAttribute(colours, 3));
  geometry.computeBoundingSphere();
  robot.add(new THREE.Points(geometry, new THREE.PointsMaterial({ size: 0.015, vertexColors: true })));

  // Frame the cloud: its bounding sphere in world coordinates, seen from the front and a little above.
  robot.updateMatrixWorld(true);
  const sphere = geometry.boundingSphere ?? new THREE.Sphere(new THREE.Vector3(), 0.5);
  const center = sphere.center.clone().applyMatrix4(robot.matrixWorld);
  const radius = Math.max(sphere.radius, 0.1);
  const distance = (radius / Math.sin(THREE.MathUtils.degToRad(camera.fov) / 2)) * 1.1;
  controls.target.copy(center);
  camera.position.copy(center).addScaledVector(new THREE.Vector3(1, 0.6, 1.3).normalize(), distance);
  camera.near = distance / 100;
  camera.far = distance * 100;
  controls.update();

  renderer.setAnimationLoop(() => {
    controls.update();
    renderer.render(scene, camera);
  });
  const resize = () => {
    const { clientWidth, clientHeight } = container;
    if (clientWidth === 0 || clientHeight === 0) return;
    renderer.setSize(clientWidth, clientHeight, false);
    camera.aspect = clientWidth / clientHeight;
    camera.updateProjectionMatrix();
  };
  const observer = new ResizeObserver(resize);
  observer.observe(container);
  resize();

  return () => {
    observer.disconnect();
    renderer.setAnimationLoop(null);
    geometry.dispose();
    controls.dispose();
    renderer.dispose();
  };
}
