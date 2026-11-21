import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';

// ---- units: 1 stud = 1 world unit, brick = 1.2 high, plate = 0.4 high
const BRICK = 1.2, PLATE = 0.4;
const SIZE = 40; // baseplate studs per side

const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.setSize(innerWidth, innerHeight);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
document.body.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x8ecff0);
scene.fog = new THREE.Fog(0x8ecff0, 70, 140);

const camera = new THREE.PerspectiveCamera(45, innerWidth / innerHeight, 0.1, 300);

scene.add(new THREE.HemisphereLight(0xffffff, 0x88aa66, 1.1));
const sun = new THREE.DirectionalLight(0xfff2d6, 2.6);
sun.position.set(-25, 40, 20);
sun.castShadow = true;
sun.shadow.mapSize.set(4096, 4096);
Object.assign(sun.shadow.camera, { left: -35, right: 35, top: 35, bottom: -35, near: 1, far: 120 });
sun.shadow.bias = -0.0004;
scene.add(sun);

// ---- shared geometry / materials
const matCache = new Map();
function plastic(color) {
  if (!matCache.has(color))
    matCache.set(color, new THREE.MeshPhysicalMaterial({ color, roughness: 0.28, clearcoat: 0.6, clearcoatRoughness: 0.2 }));
  return matCache.get(color);
}
const studGeo = new THREE.CylinderGeometry(0.3, 0.3, 0.2, 14).translate(0, 0.1, 0);
const boxCache = new Map();
function boxGeo(w, h, d) {
  const k = `${w}|${h}|${d}`;
  if (!boxCache.has(k)) boxCache.set(k, new RoundedBoxGeometry(w - 0.04, h, d - 0.04, 3, 0.06));
  return boxCache.get(k);
}

// ---- brick builder. x,z = corner in studs, y = bottom in world units
const solids = []; // AABBs for collision
function brick(x, y, z, w, d, h, color, { studs = true, solid = false, cast = true } = {}) {
  const g = new THREE.Group();
  const m = new THREE.Mesh(boxGeo(w, h, d), plastic(color));
  m.position.y = h / 2;
  m.castShadow = cast; m.receiveShadow = true;
  g.add(m);
  if (studs)
    for (let i = 0; i < w; i++) for (let j = 0; j < d; j++) {
      const s = new THREE.Mesh(studGeo, plastic(color));
      s.position.set(-w / 2 + 0.5 + i, h, -d / 2 + 0.5 + j);
      s.castShadow = cast;
      g.add(s);
    }
  g.position.set(x + w / 2 - SIZE / 2, y, z + d / 2 - SIZE / 2);
  scene.add(g);
  if (solid) solids.push({ x0: x - SIZE / 2 - 0.4, x1: x + w - SIZE / 2 + 0.4, z0: z - SIZE / 2 - 0.4, z1: z + d - SIZE / 2 + 0.4 });
  return g;
}

// ---- baseplate: instanced studs
const BASE_H = PLATE;
{
  const base = new THREE.Mesh(new THREE.BoxGeometry(SIZE, BASE_H, SIZE), plastic(0x2f9e44));
  base.position.y = -BASE_H / 2; base.receiveShadow = true;
  scene.add(base);
  const inst = new THREE.InstancedMesh(studGeo, plastic(0x2f9e44), SIZE * SIZE);
  const mtx = new THREE.Matrix4(); let n = 0;
  for (let i = 0; i < SIZE; i++) for (let j = 0; j < SIZE; j++)
    inst.setMatrixAt(n++, mtx.makeTranslation(i + 0.5 - SIZE / 2, 0, j + 0.5 - SIZE / 2));
  inst.castShadow = inst.receiveShadow = true;
  scene.add(inst);
}

// flat tiles on baseplate (smooth top, no studs)
function tiles(x, z, w, d, color, h = PLATE) { return brick(x, 0, z, w, d, h, color, { studs: false, cast: false }); }

// road ring + river
tiles(4, 4, 32, 4, 0x555b63);     // north road
tiles(4, 32, 32, 4, 0x555b63);    // south road
tiles(4, 8, 4, 24, 0x555b63);     // west road
tiles(32, 8, 4, 24, 0x555b63);    // east road
for (let i = 0; i < 12; i++) {    // road dashes
  tiles(5 + i * 2.6, 5.85, 1.2, 0.3, 0xf4f4f4, PLATE + 0.02);
  tiles(5 + i * 2.6, 33.85, 1.2, 0.3, 0xf4f4f4, PLATE + 0.02);
}
// river through the middle with a bridge
const water = brick(10, 0, 18, 20, 4, PLATE * 0.9, 0x1c7ed6, { studs: false, cast: false });
water.children[0].material = new THREE.MeshPhysicalMaterial({ color: 0x2b8fe8, roughness: 0.05, clearcoat: 1, transparent: true, opacity: 0.85 });
tiles(19, 17.6, 2.6, 4.8, 0xc9a66b, PLATE * 1.8);
brick(19, PLATE * 1.8, 17.6, 3, 1, 0.5, 0xb02a2a, { studs: false, cast: true });
brick(19, PLATE * 1.8, 21.4, 3, 1, 0.5, 0xb02a2a, { studs: false, cast: true });

// ---- houses
function house(x, z, w, d, wall, roof, floors = 2) {
  const doorW = 1.4;
  // walls in staggered layers, windows as dark inset plates
  for (let f = 0; f < floors * 3; f++) {
    const y = f * BRICK;
    brick(x, y, z, w, d, BRICK, f % 2 ? wall : wall, { studs: false, solid: f === 0 });
  }
  const topY = floors * 3 * BRICK;
  // windows & door on south face (z + d)
  for (let f = 0; f < floors; f++)
    for (let i = 0; i < Math.floor((w - 1) / 3); i++) {
      const wx = x + 1.2 + i * 3;
      if (f === 0 && i === Math.floor(((w - 1) / 3) / 2)) continue;
      const win = new THREE.Mesh(new THREE.BoxGeometry(1.6, 1.4, 0.2), plastic(0x9fd8ff));
      win.position.set(wx + 0.8 - SIZE / 2, f * 3 * BRICK + 1.6, z + d - SIZE / 2 + 0.05);
      scene.add(win);
      const frame = new THREE.Mesh(new THREE.BoxGeometry(1.9, 1.7, 0.12), plastic(0xffffff));
      frame.position.copy(win.position).z -= 0.04; scene.add(frame);
    }
  const door = new THREE.Mesh(new THREE.BoxGeometry(doorW, 2.4, 0.25), plastic(0x7a4a21));
  door.position.set(x + w / 2 - SIZE / 2, 1.2, z + d - SIZE / 2 + 0.05);
  scene.add(door);
  // stepped roof
  let rw = w + 1, rd = d + 1, ry = topY, rx = x - 0.5, rz = z - 0.5;
  while (rd > 1) {
    brick(rx, ry, rz, rw, rd, PLATE * 2, roof, { studs: rd <= 2 });
    ry += PLATE * 2; rz += 1; rd -= 2; // shrink along depth
    if (rd < 1) break;
  }
  // chimney
  brick(x + w - 2.5, topY + 0.6, z + 2, 1, 1, 1.8, 0xa94438, { studs: true });
}
house(6, 8, 9, 6, 0xf5e6c8, 0xc0392b, 2);
house(16, 8, 7, 6, 0xffd500, 0x1c4fa8, 1);
house(25, 8, 8, 6, 0xe8553d, 0x333a45, 2);
house(8, 25, 8, 5, 0x4cc9f0, 0xc0392b, 2);
house(24, 26, 9, 5, 0xffffff, 0x2f6b3a, 1);

// ---- trees
function tree(x, z, h = 3) {
  for (let i = 0; i < h; i++) brick(x, i * BRICK, z, 1, 1, BRICK, 0x7a4a21, { studs: false });
  const base = h * BRICK;
  brick(x - 2, base, z - 2, 5, 5, BRICK, 0x1f7a33, { solid: false });
  brick(x - 1, base + BRICK, z - 1, 3, 3, BRICK, 0x2f9e44);
  brick(x, base + BRICK * 2, z, 1, 1, BRICK * 0.7, 0x57c25a);
  solids.push({ x0: x - SIZE / 2 - 0.2, x1: x + 1 - SIZE / 2 + 0.2, z0: z - SIZE / 2 - 0.2, z1: z + 1 - SIZE / 2 + 0.2 });
}
[[2, 2], [36, 2], [1, 20], [37, 20], [2, 37], [36, 37], [14, 14], [28, 14], [14, 28], [30, 29], [20, 2], [20, 37]].forEach(([x, z]) => tree(x, z));

// flowers & fences
const flowerCols = [0xff5d8f, 0xffd500, 0xffffff, 0xb15cff];
for (let i = 0; i < 24; i++) {
  const x = 5 + (i * 7) % 30, z = 14 + ((i * 5) % 5) * 0.0;
  brick(x, 0, 14.5 + (i % 3), 1, 1, 0.4, 0x2f9e44, { studs: false, cast: false });
  const f = new THREE.Mesh(new THREE.CylinderGeometry(0.28, 0.28, 0.2, 10), plastic(flowerCols[i % 4]));
  f.position.set(x + 0.5 - SIZE / 2, 0.55, 14.5 + (i % 3) + 0.5 - SIZE / 2); scene.add(f);
}
for (let i = 0; i < 8; i++) brick(10 + i * 2, 0, 16, 1, 0.6, 0.9, 0xffffff, { studs: false });

// ---- coin studs (collectibles)
const coins = [];
const coinGeo = new THREE.CylinderGeometry(0.45, 0.45, 0.14, 24).rotateX(Math.PI / 2);
const coinMat = new THREE.MeshPhysicalMaterial({ color: 0xffc400, metalness: 0.6, roughness: 0.2, emissive: 0x553300, emissiveIntensity: 0.5 });
[[-14, -14], [14, -14], [-14, 14], [14, 14], [0, -14], [0, 14], [-14, 0], [14, 0], [-5, -8], [6, 8], [-8, 8], [8, -8],
 [0, 6], [-3, 10], [3, -10]].forEach(([x, z]) => {
  const c = new THREE.Mesh(coinGeo, coinMat);
  c.position.set(x, 1.3, z); c.castShadow = true; scene.add(c); coins.push(c);
});
document.getElementById('total').textContent = coins.length;
let score = 0;

// ---- minifig
function minifig({ torso = 0xd01012, legs = 0x1c4fa8, head = 0xffd500, hat = 0x111111 } = {}) {
  const fig = new THREE.Group();
  const add = (parent, geo, color, x, y, z) => {
    const m = new THREE.Mesh(geo, plastic(color)); m.position.set(x, y, z);
    m.castShadow = true; parent.add(m); return m;
  };
  // legs (pivot at hip)
  const hipY = 1.2;
  const mkLeg = (sx) => { const p = new THREE.Group(); p.position.set(sx * 0.42, hipY, 0); fig.add(p);
    add(p, new RoundedBoxGeometry(0.78, 1.2, 0.9, 3, 0.08), legs, 0, -0.6, 0); return p; };
  const legL = mkLeg(-1), legR = mkLeg(1);
  add(fig, new RoundedBoxGeometry(1.7, 0.45, 0.95, 3, 0.08), legs, 0, hipY + 0.1, 0);
  // torso
  add(fig, new RoundedBoxGeometry(1.7, 1.6, 0.95, 3, 0.1), torso, 0, hipY + 1.1, 0);
  const badge = add(fig, new THREE.BoxGeometry(0.7, 0.25, 0.05), 0xffd500, 0, hipY + 1.4, 0.5);
  // arms (pivot at shoulder)
  const mkArm = (sx) => { const p = new THREE.Group(); p.position.set(sx * 1.1, hipY + 1.75, 0); fig.add(p);
    add(p, new RoundedBoxGeometry(0.5, 1.4, 0.55, 3, 0.08), torso, 0, -0.65, 0);
    add(p, new THREE.CylinderGeometry(0.28, 0.28, 0.4, 12), head, 0, -1.45, 0); return p; };
  const armL = mkArm(-1), armR = mkArm(1);
  // head
  const headY = hipY + 2.55;
  add(fig, new THREE.CylinderGeometry(0.62, 0.62, 0.15, 16), head, 0, headY - 0.55, 0);
  const headM = add(fig, new THREE.CylinderGeometry(0.6, 0.6, 0.95, 24), head, 0, headY, 0);
  add(fig, studGeo.clone().scale(1.2, 1, 1.2), head, 0, headY + 0.475, 0);
  // face
  const eyeM = new THREE.MeshBasicMaterial({ color: 0x111111 });
  [-0.2, 0.2].forEach(x => { const e = new THREE.Mesh(new THREE.CircleGeometry(0.06, 12), eyeM); e.position.set(x, headY + 0.1, 0.605); fig.add(e); });
  const smile = new THREE.Mesh(new THREE.TorusGeometry(0.22, 0.03, 6, 16, Math.PI), eyeM);
  smile.rotation.z = Math.PI; smile.position.set(0, headY - 0.05, 0.6); fig.add(smile);
  // cap
  add(fig, new THREE.CylinderGeometry(0.66, 0.66, 0.3, 24), hat, 0, headY + 0.55, 0);
  const brim = add(fig, new RoundedBoxGeometry(0.9, 0.1, 0.55, 2, 0.04), hat, 0, headY + 0.45, 0.62);
  fig.userData = { legL, legR, armL, armR };
  return fig;
}
const hero = minifig();
hero.position.set(1, 0, -3);
hero.rotation.y = -0.6;
scene.add(hero);
// a few NPCs
[[-9, -3, 0x2f9e44, 0x111111, 0.8], [9, 4, 0xffd500, 0x7a4a21, -2.2], [-6, 11, 0xff7f00, 0x1c4fa8, 3.6]].forEach(([x, z, t, l, r]) => {
  const n = minifig({ torso: t, legs: l, hat: t === 0xffd500 ? 0xd01012 : 0xffffff });
  n.position.set(x, 0, z); n.rotation.y = r; scene.add(n);
});

// ---- input + movement
const keys = {};
addEventListener('keydown', e => keys[e.code] = true);
addEventListener('keyup', e => keys[e.code] = false);
let walkT = 0;
const camTarget = new THREE.Vector3();
function update(dt) {
  const dx = (keys.KeyD || keys.ArrowRight ? 1 : 0) - (keys.KeyA || keys.ArrowLeft ? 1 : 0);
  const dz = (keys.KeyS || keys.ArrowDown ? 1 : 0) - (keys.KeyW || keys.ArrowUp ? 1 : 0);
  const moving = dx || dz;
  if (moving) {
    const v = new THREE.Vector3(dx, 0, dz).normalize().multiplyScalar(9 * dt);
    const nx = hero.position.x + v.x, nz = hero.position.z + v.z;
    const hit = (x, z) => solids.some(s => x > s.x0 && x < s.x1 && z > s.z0 && z < s.z1);
    const lim = SIZE / 2 - 1;
    if (!hit(nx, hero.position.z) && Math.abs(nx) < lim) hero.position.x = nx;
    if (!hit(hero.position.x, nz) && Math.abs(nz) < lim) hero.position.z = nz;
    const ang = Math.atan2(v.x, v.z);
    hero.rotation.y += Math.atan2(Math.sin(ang - hero.rotation.y), Math.cos(ang - hero.rotation.y)) * Math.min(1, dt * 12);
    walkT += dt * 11;
  } else walkT = 0;
  const sw = moving ? Math.sin(walkT) * 0.7 : 0;
  const { legL, legR, armL, armR } = hero.userData;
  legL.rotation.x = sw; legR.rotation.x = -sw; armL.rotation.x = -sw; armR.rotation.x = sw;
  hero.position.y = moving ? Math.abs(Math.sin(walkT)) * 0.12 : 0;

  coins.forEach((c, i) => {
    if (!c.visible) return;
    c.rotation.y += dt * 2.5;
    c.position.y = 1.3 + Math.sin(performance.now() / 400 + i) * 0.15;
    if (c.position.distanceTo(new THREE.Vector3(hero.position.x, 1.5, hero.position.z)) < 1.6) {
      c.visible = false; document.getElementById('score').textContent = ++score;
    }
  });

  camTarget.lerp(hero.position, Math.min(1, dt * 5));
  camera.position.set(camTarget.x + 13, 30, camTarget.z + 30);
  camera.lookAt(camTarget.x, 1.5, camTarget.z);
}
camTarget.copy(hero.position);

let last = performance.now();
renderer.setAnimationLoop(() => {
  const now = performance.now(); update(Math.min(0.05, (now - last) / 1000)); last = now;
  renderer.render(scene, camera);
});
addEventListener('resize', () => {
  camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix(); renderer.setSize(innerWidth, innerHeight);
});
window.__ready = true;
