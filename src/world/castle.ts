import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { fetchBuffer } from '../render/assets';
import type { WalkShape, XZ } from './area';
import type { Terrain } from './terrain';

/**
 * The Crooked Castle (burned 1390) standing on Three Crosses Hill in the 1900 walk: a deliberate anachronism, like the
 * lost gates, reached by travel from the map. The model is the whole castle after S. Lasavickas, the same file as the
 * /gates viewer's (tools/blender/kreivoji_visa.py, docs/research/kreivoji-pilis.md), on its own LiDAR ground; the
 * same script writes kreivoji_walk.json: where the walker may go (the citadel's yard, out through its gate and down
 * the road through the lower ring's gate), where travel puts them down, and the model's ground there.
 *
 * Loaded on the first travel there, behind the travel veil. The walk's own ground (cobbled, smoothed at 4 m) is sunk under
 * the model's, and an apron of grass carries the hills on beyond the model's square.
 */
const MODEL = 'assets/models/kreivoji_pilis_visa.glb';
/** The citadel's middle (game frame), for the map's travel button before the castle has loaded. */
export const CASTLE_AT: XZ = [664.5, -937.4];
/** The citadel's wall on the map: the summit (65 x 35 m) out to the rampart's crest, turned 13 degrees west of north
 * as the LiDAR finds it (kreivoji_pilis.py), as a ring in the game frame. */
export function citadelRing(): XZ[] {
  const turn = 0.2251, hx = 17.5 + 7.5, hy = 32.5 + 7.5, r = 12 + 7.5, c = Math.cos(turn), s = Math.sin(turn), ring: XZ[] = [];
  for (let i = 0; i < 48; i++) {
    const t = (i / 48) * Math.PI * 2, ct = Math.cos(t), st = Math.sin(t);
    const x = (ct > 0 ? hx - r : r - hx) + r * ct, y = (st > 0 ? hy - r : r - hy) + r * st;   // the rounded oblong, along its axes
    ring.push([CASTLE_AT[0] + x * c - y * s, CASTLE_AT[1] - (x * s + y * c)]);   // model (x east, y north) to game (x, z = -north)
  }
  return ring;
}
const WALK = 'assets/models/kreivoji_walk.json';

interface WalkFile {
  shapes: WalkShape[];
  arrive: [number, number, number];
  origin: [number, number, number];          // the model's origin: game X, Z, metres above sea level
  box: [number, number, number, number];     // the model's ground: x0, z0, x1, z1 (game frame)
  ground: { x0: number; z0: number; cell: number; nx: number; nz: number; h: number[] };
}

export interface Castle {
  group: THREE.Group;
  /** Where travel puts the walker down: x, z, yaw. */
  arrive: [number, number, number];
  centre: XZ;
  shapes: WalkShape[];
  /** The model's ground where the walker may go (relative to the walk's h0), or null outside it. */
  groundAt(x: number, z: number): number | null;
}

export async function loadCastle(h0: number, terrain: Terrain, sink: THREE.Mesh[]): Promise<Castle> {
  const [walk, buf] = await Promise.all([fetch(WALK).then(r => r.json() as Promise<WalkFile>), fetchBuffer(MODEL)]);
  const gltf = await new GLTFLoader(new THREE.LoadingManager()).parseAsync(buf, 'assets/models/');
  const [ox, oz, oy] = walk.origin;
  const group = new THREE.Group();
  group.name = 'crooked-castle';
  gltf.scene.position.set(ox, oy - h0, oz);
  let grass: THREE.Material | null = null;
  gltf.scene.traverse(o => {
    const m = o as THREE.Mesh;
    if (!m.isMesh) return;
    const ground = m.name.startsWith('kv_ground') || m.name.startsWith('kv_water');
    m.castShadow = !ground;
    m.receiveShadow = true;
    for (const mat of Array.isArray(m.material) ? m.material : [m.material]) if (mat.name === 'kp_grass') grass = mat;
  });
  group.add(gltf.scene);

  // the walk's ground goes under the model's, a little inside its square (the model's cut edge hides the seam)
  const [bx0, bz0, bx1, bz1] = walk.box;
  const inside = (x: number, z: number, inset: number) => x > bx0 + inset && x < bx1 - inset && z > bz0 + inset && z < bz1 - inset;
  const sinkIn = (mesh: THREE.Mesh, inset: number, depth: number) => {
    const pos = mesh.geometry.getAttribute('position') as THREE.BufferAttribute;
    const p = new THREE.Vector3();
    let moved = 0;
    for (let i = 0; i < pos.count; i++) {
      p.fromBufferAttribute(pos, i).applyMatrix4(mesh.matrixWorld);
      if (inside(p.x, p.z, inset)) { pos.setY(i, pos.getY(i) - depth); moved++; }
    }
    if (moved) { pos.needsUpdate = true; mesh.geometry.computeVertexNormals(); mesh.geometry.computeBoundingSphere(); }
  };
  for (const m of sink) sinkIn(m, 6, 6);
  // the apron: the hills beyond the model's square, in its grass; under the town's ground where that reaches
  if (grass) {
    const apron = terrain.buildMesh(grass, ox, oz, 2000, 8, 7);
    apron.name = 'castle-apron';
    apron.geometry.deleteAttribute('color');
    apron.receiveShadow = true;
    apron.updateMatrixWorld();
    sinkIn(apron, 10, 6);
    const pos = apron.geometry.getAttribute('position') as THREE.BufferAttribute;
    const box = new THREE.Box3();
    for (const m of sink) { m.geometry.computeBoundingBox(); box.union(m.geometry.boundingBox!.clone().applyMatrix4(m.matrixWorld)); }
    for (let i = 0; i < pos.count; i++) {
      const x = pos.getX(i), z = pos.getZ(i);
      if (!inside(x, z, 10) && x > box.min.x && x < box.max.x && z > box.min.z && z < box.max.z) pos.setY(i, pos.getY(i) - 0.6);
    }
    pos.needsUpdate = true;
    group.add(apron);
  }

  const g = walk.ground;
  const groundAt = (x: number, z: number): number | null => {
    const fx = (x - g.x0) / g.cell, fz = (z - g.z0) / g.cell;
    if (fx < 0 || fz < 0 || fx > g.nx - 1 || fz > g.nz - 1) return null;
    const i = Math.min(g.nx - 2, Math.floor(fx)), j = Math.min(g.nz - 2, Math.floor(fz)), tx = fx - i, tz = fz - j;
    const at = (a: number, b: number) => g.h[b * g.nx + a];
    const v = (at(i, j) * (1 - tx) + at(i + 1, j) * tx) * (1 - tz) + (at(i, j + 1) * (1 - tx) + at(i + 1, j + 1) * tx) * tz;
    return v - h0;
  };
  return { group, arrive: walk.arrive, centre: [ox, oz], shapes: walk.shapes, groundAt };
}
