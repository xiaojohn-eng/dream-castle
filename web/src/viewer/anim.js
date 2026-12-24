// 动画接口：按 scene.json 的 anim 段，用节点名字去模型里找节点；找不到就放占位体。
// 真模型合装后，只要节点名和 extras 对上，这里的动画就会作用在真模型上。
import * as THREE from 'three';
import { P, inPoly, bbox, centroid, rng, randomIn } from './coords.js';
import { flock } from './anim2.js';

const rand = rng(7);
const ease = (t) => (t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2);

// ---------- 喷泉水 ----------
function fountainAnim(node, def, tier) {
  if (!node) return null;
  if (node.isMesh && node.material?.map) return { update(dt) { node.material.map.offset.y -= dt * 0.6; } };
  const top = node.userData.top ?? def.center?.[2] ?? 5, tiers = node.userData.tiers ?? def.tiers ?? 3;
  const N = tier === 'low' ? 260 : tier === 'medium' ? 520 : 900;
  const pos = new Float32Array(N * 3), vel = new Float32Array(N * 3);
  const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  const pts = new THREE.Points(geo, new THREE.PointsMaterial({ color: 0xe4f6ff, size: 0.11, transparent: true, opacity: 0.85, depthWrite: false }));
  pts.frustumCulled = false; node.add(pts);
  const tierH = (top - 0.6) / tiers;
  const spawn = (i) => {
    const t = Math.floor(rand() * (tiers + 1)), an = rand() * Math.PI * 2;
    if (t === tiers) { pos[i * 3] = 0; pos[i * 3 + 1] = top; pos[i * 3 + 2] = 0; const s = 0.4 + rand() * 0.5; vel[i * 3] = Math.cos(an) * s; vel[i * 3 + 1] = 2.2 + rand() * 1.2; vel[i * 3 + 2] = Math.sin(an) * s; }
    else { const r = (def.basin_radius ?? 6) * (0.5 - t * 0.13); pos[i * 3] = Math.cos(an) * r; pos[i * 3 + 1] = 0.6 + (t + 1) * tierH; pos[i * 3 + 2] = Math.sin(an) * r; vel[i * 3] = Math.cos(an) * 0.5; vel[i * 3 + 1] = 0.2; vel[i * 3 + 2] = Math.sin(an) * 0.5; }
  };
  for (let i = 0; i < N; i++) { spawn(i); pos[i * 3 + 1] -= rand() * 2; }
  return {
    update(dt) {
      for (let i = 0; i < N; i++) {
        vel[i * 3 + 1] -= 9.8 * dt;
        pos[i * 3] += vel[i * 3] * dt; pos[i * 3 + 1] += vel[i * 3 + 1] * dt; pos[i * 3 + 2] += vel[i * 3 + 2] * dt;
        if (pos[i * 3 + 1] < 0.6) spawn(i);
      }
      geo.attributes.position.needsUpdate = true;
    },
    dispose() { geo.dispose(); pts.material.dispose(); node.remove(pts); },
  };
}

// ---------- 水面（池水、泳池、鱼池） ----------
function waterAnim(node) {
  if (!node?.material) return null;
  const m = node.material, base = m.color.clone();
  return {
    update(dt, t) {
      if (m.normalMap) { m.normalMap.offset.x += dt * 0.02; m.normalMap.offset.y += dt * 0.013; }
      else m.color.copy(base).offsetHSL(0, 0, Math.sin(t * 1.3 + node.id) * 0.03);
    },
  };
}

// ---------- 电梯 ----------
export class Elevator {
  constructor(cab, doorL, doorR, def) {
    this.cab = cab; this.def = def; this.doors = [doorL, doorR].filter(Boolean);
    this.doorBase = this.doors.map((d) => d.position.clone());
    this.openDist = def.doors?.open_dist ?? 0.45;
    this.stops = def.stops || [];
    this.level = this.stops[0]?.level; this.open = 1; this.busy = false; this.listeners = [];
    if (cab) cab.position.y = this.stops[0]?.z ?? cab.position.y;
  }
  get y() { return this.cab ? this.cab.position.y : 0; }
  setOpen(v) { this.open = v; this.doors.forEach((d, i) => { d.position.x = this.doorBase[i].x + (i === 0 ? -1 : 1) * v * this.openDist; }); }
  tween(dur, fn) { return new Promise((res) => this.listeners.push({ t: 0, dur, fn, res })); }
  async goTo(levelId) {
    const s = this.stops.find((x) => x.level === levelId);
    if (!s || this.busy || !this.cab) return false;
    this.busy = true;
    await this.tween(0.8, (k) => this.setOpen(1 - ease(k)));
    const y0 = this.cab.position.y, dist = Math.abs(s.z - y0), dur = Math.max(1.2, dist / (this.def.speed_mps || 1.2));
    await this.tween(dur, (k) => { this.cab.position.y = y0 + (s.z - y0) * ease(k); });
    this.level = levelId;
    await this.tween(0.8, (k) => this.setOpen(ease(k)));
    this.busy = false;
    return true;
  }
  update(dt) {
    for (const l of this.listeners) { l.t += dt; l.fn(Math.min(1, l.t / l.dur)); if (l.t >= l.dur) l.res(); }
    this.listeners = this.listeners.filter((l) => l.t < l.dur);
  }
}

// ---------- 过山车 ----------
export class Coaster {
  constructor(cars, def, curve) {
    this.cars = cars; this.def = def;
    this.curve = curve || (def?.track?.length > 2 ? new THREE.CatmullRomCurve3(def.track.map((p) => P(p[0], p[1], p[2])), def.closed !== false, 'centripetal') : null);
    this.len = this.curve ? this.curve.getLength() : 1;
    this.s = 0; this.v = 3; this.running = true;
    if (this.curve) { let mx = -1e9; for (let i = 0; i <= 200; i++) mx = Math.max(mx, this.curve.getPointAt(i / 200).y); this.top = mx; }
    this.spacing = def?.car_spacing_m ?? 2.3;
    this._p = new THREE.Vector3(); this._q = new THREE.Vector3();
  }
  pose(s, out, look) {
    const u = ((s % this.len) + this.len) % this.len / this.len;
    this.curve.getPointAt(u, out);
    this.curve.getPointAt((((s + 1.5) % this.len) + this.len) % this.len / this.len, look);
  }
  update(dt) {
    if (!this.curve || !this.running) return;
    this.pose(this.s, this._p, this._q);
    const h = this._p.y;
    const minV = this.def.min_speed_mps ?? 3, lift = this.def.lift_speed_mps ?? 2.6;
    this.v = Math.max(minV, Math.min(14, Math.sqrt(Math.max(0, 2 * 9.8 * (this.top + 0.6 - h)))));
    const slope = this._q.y - this._p.y;
    if (slope > 0.12 && h < this.top - 0.5) this.v = Math.max(lift, Math.min(this.v, lift + 1));
    this.s += this.v * dt;
    this.cars.forEach((c, i) => {
      if (!c) return;
      this.pose(this.s - i * this.spacing, this._p, this._q);
      c.position.copy(this._p); c.lookAt(this._q);
    });
  }
  camPose(pos, target) {
    this.pose(this.s + 0.6, pos, target);
    pos.y += 1.35; this.pose(this.s + 9, target, this._q); target.y += 0.9;
  }
}

// ---------- 动物占位 ----------
const SPECIES = {
  alpaca: { c: 0xf3ead8, s: [0.7, 1.0, 1.4], h: 1.7 }, deer: { c: 0xb87a45, s: [0.5, 0.9, 1.4], h: 1.5 }, rabbit: { c: 0xfafafa, s: [0.25, 0.25, 0.4], h: 0.4 },
  cat: { c: 0xf0a24a, s: [0.22, 0.25, 0.5], h: 0.35 }, dog: { c: 0xd9b27c, s: [0.3, 0.4, 0.8], h: 0.6 }, peacock: { c: 0x2e7d8c, s: [0.3, 0.45, 0.8], h: 1.0 },
};
function animalPlaceholder(sp) {
  const d = SPECIES[sp] || { c: 0xcccccc, s: [0.4, 0.5, 0.8], h: 0.8 };
  const g = new THREE.Group();
  const m = new THREE.MeshStandardMaterial({ color: d.c, roughness: 0.9 });
  const body = new THREE.Mesh(new THREE.BoxGeometry(...d.s), m); body.position.y = d.h - d.s[1] / 2 - (sp === 'alpaca' ? 0.4 : 0); body.castShadow = true;
  const head = new THREE.Mesh(new THREE.SphereGeometry(Math.max(0.1, d.s[0] * 0.45), 10, 8), m); head.position.set(0, d.h - 0.05, d.s[2] / 2 + 0.05); head.castShadow = true;
  g.add(body, head); g.userData.placeholder = true;
  return g;
}
function animalAnim(node, def) {
  const poly = def.range, tgt = new THREE.Vector3(); let idle = rand() * 3;
  const [x, y] = randomIn(poly, rand); node.position.copy(P(x, y, 0)); node.rotation.y = rand() * 6.28;
  const pick = () => { const [tx, ty] = randomIn(poly, rand); tgt.copy(P(tx, ty, 0)); };
  pick();
  return {
    update(dt, t) {
      if (idle > 0) { idle -= dt; return; }
      const dx = tgt.x - node.position.x, dz = tgt.z - node.position.z, d = Math.hypot(dx, dz);
      if (d < 0.3) { idle = 1.5 + rand() * 5; pick(); return; }
      const want = Math.atan2(dx, dz); let da = want - node.rotation.y; da = Math.atan2(Math.sin(da), Math.cos(da));
      node.rotation.y += da * Math.min(1, dt * 3);
      const sp = def.speed_mps ?? 0.8;
      node.position.x += Math.sin(node.rotation.y) * sp * dt; node.position.z += Math.cos(node.rotation.y) * sp * dt;
      if (node.userData.placeholder) node.children[0].position.y += Math.sin(t * 10) * 0.002;
    },
  };
}

// ---------- 鱼 ----------
function fishAnim(def, parent) {
  const n = def.count || 12, poly = def.range, [z0, z1] = def.z || [-1, -0.2];
  const mesh = new THREE.InstancedMesh(new THREE.SphereGeometry(0.12, 8, 6).scale(1, 0.6, 2.4), new THREE.MeshStandardMaterial({ roughness: 0.5 }), n);
  const cols = [0xff7a2f, 0xffffff, 0xf2c14e, 0xe8463a].map((c) => new THREE.Color(c));
  const fish = Array.from({ length: n }, (_, i) => { const [x, y] = randomIn(poly, rand); mesh.setColorAt(i, cols[i % cols.length]); return { x, y, z: z0 + rand() * (z1 - z0), a: rand() * 6.28, v: 0.3 + rand() * 0.4 }; });
  const c = centroid(poly), m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), e = new THREE.Euler(), one = new THREE.Vector3(1, 1, 1);
  parent.add(mesh);
  return {
    update(dt, t) {
      fish.forEach((f, i) => {
        f.a += Math.sin(t * 0.7 + i) * dt * 0.8;
        let nx = f.x + Math.cos(f.a) * f.v * dt, ny = f.y + Math.sin(f.a) * f.v * dt;
        if (!inPoly(nx, ny, poly)) { f.a = Math.atan2(c[1] - f.y, c[0] - f.x) + (rand() - 0.5); nx = f.x; ny = f.y; }
        f.x = nx; f.y = ny;
        m4.compose(P(f.x, f.y, f.z + Math.sin(t + i) * 0.05), q.setFromEuler(e.set(0, Math.atan2(Math.cos(f.a), -Math.sin(f.a)) + Math.PI, 0)), one);
        mesh.setMatrixAt(i, m4);
      });
      mesh.instanceMatrix.needsUpdate = true;
    },
  };
}

// ---------- 鸟、蝴蝶 ----------
const birdsAnim = (def, parent) => (def.center && def.radius ? flock({ count: 8, ...def }, parent) : null); // 鸟的样子和飞法都在 anim2.js，两处共用
function butterfliesAnim(def, parent) {
  const ranges = def.ranges || []; if (!ranges.length) return null;
  const n = def.count || 20;
  const mesh = new THREE.InstancedMesh(new THREE.PlaneGeometry(0.22, 0.16), new THREE.MeshBasicMaterial({ side: THREE.DoubleSide }), n);
  const cols = [0xffe066, 0xff8fab, 0xffffff, 0x9bf6ff, 0xffb35c].map((c) => new THREE.Color(c));
  const bs = Array.from({ length: n }, (_, i) => { const r = ranges[i % ranges.length]; const [x, y] = randomIn(r, rand); mesh.setColorAt(i, cols[i % cols.length]); return { x, y, r, ph: rand() * 6.28 }; });
  const m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), e = new THREE.Euler(), s = new THREE.Vector3();
  parent.add(mesh);
  return {
    update(dt, t) {
      bs.forEach((b, i) => {
        const nx = b.x + Math.sin(t * 0.8 + b.ph) * dt * 0.9, ny = b.y + Math.cos(t * 0.6 + b.ph * 2) * dt * 0.9;
        if (inPoly(nx, ny, b.r)) { b.x = nx; b.y = ny; } else b.ph += 1;
        m4.compose(P(b.x, b.y, (def.z?.[0] ?? 0.4) + 0.6 + Math.sin(t * 2 + b.ph) * 0.4), q.setFromEuler(e.set(Math.sin(t * 20 + i) * 0.9, t + b.ph, 0)), s.set(1, 1, 1));
        mesh.setMatrixAt(i, m4);
      });
      mesh.instanceMatrix.needsUpdate = true;
    },
  };
}

// ---------- 大铁门：人走近自动开 ----------
function gateAnim(nodes, def, getViewer) {
  const leaves = nodes.filter(Boolean); if (!leaves.length) return null;
  let open = 0;
  const pivot = new THREE.Vector3();
  return {
    update(dt) {
      leaves[0].getWorldPosition(pivot);
      const d = getViewer().distanceTo(pivot);
      const want = d < (def.auto_open_distance_m ?? 20) ? 1 : 0;
      open += (want - open) * Math.min(1, dt * 1.5);
      leaves.forEach((l) => { const sd = l.userData.side ?? (l.name.endsWith('_L') ? -1 : 1); l.rotation.y = sd * open * (def.open_deg ?? 78) * Math.PI / 180; });
    },
  };
}

// 总入口：返回 { list, elevator, coaster, update(dt,t), dispose() }
export function createAnimators({ anim = {}, find, root, tier = 'medium', extra = {}, getViewer }) {
  const list = [];
  const fx = new THREE.Group(); fx.name = 'ANIM_FX'; root.add(fx);
  const push = (a) => a && list.push(a);
  for (const f of anim.fountains || []) push(fountainAnim(find(f.node), f, tier));
  for (const w of anim.waters || []) push(waterAnim(find(w.node)));
  let elevator = null, coaster = null;
  if (anim.elevator) { elevator = new Elevator(find(anim.elevator.node), find(anim.elevator.doors?.left), find(anim.elevator.doors?.right), anim.elevator); list.push(elevator); }
  if (anim.coaster) { coaster = new Coaster((anim.coaster.cars || []).map(find), anim.coaster, extra.coasterCurve); if (coaster.curve) list.push(coaster); else coaster = null; }
  const maxAnimals = tier === 'low' ? 10 : 60;
  for (const a of (anim.animals || []).slice(0, maxAnimals)) {
    let node = find(a.node);
    if (!node) { node = animalPlaceholder(a.species); node.name = a.node; fx.add(node); }
    push(animalAnim(node, a));
  }
  for (const f of anim.fish || []) push(fishAnim(tier === 'low' ? { ...f, count: Math.ceil(f.count / 2) } : f, fx));
  if (tier !== 'low') for (const b of anim.birds || []) push(birdsAnim(b, fx));
  for (const b of anim.butterflies || []) push(butterfliesAnim(tier === 'low' ? { ...b, count: 8 } : b, fx));
  if (anim.gate) push(gateAnim((anim.gate.nodes || []).map(find), anim.gate, getViewer));
  void bbox;
  return {
    list, elevator, coaster,
    update(dt, t) { for (const a of list) a.update(dt, t); },
    dispose() { list.forEach((a) => a.dispose?.()); root.remove(fx); },
  };
}
