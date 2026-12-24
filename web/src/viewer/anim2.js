// v2 动画（数据约定 v2 第四节）：只读 scene.json 的 anim 段。节点在各自的包里，包到了才绑上。
// 门：点一下开、再点关（平开绕本地竖轴，推拉沿本地 x）。电梯：轿厢 + 同层层门一起开。动物错开起点。
import * as THREE from 'three';
import { P, inPoly, rng } from './coords.js';
import { Spins } from './spin.js';

const rand = rng(11);
const D2R = Math.PI / 180;
const UP = new THREE.Vector3(0, 1, 0);
const ease = (t) => (t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2);

/**
 * 一只蝴蝶：左右各一片前翅、一片后翅，深色边、两个浅点一个深点，加一根身子。全部顶点色，不用贴图；头朝 +z，翅膀摊平在 xz 面。
 * 底色乘每只自己的颜色。side 记左右（身子是 0），翅膀一合一张在显卡里转，整群还是一次画完。
 */
function butterflyGeometry() {
  const pos = [], col = [], side = [], DARK = [0.07, 0.045, 0.05], LIT = [1, 1, 1], ROOT = [0.5, 0.42, 0.42];
  const put = (S, y, ...ps) => { for (const [x, z, c] of ps) { pos.push(x * S, y, z); col.push(...c); side.push(S); } };
  const FORE = [[0.004, 0.012], [0.03, 0.052], [0.072, 0.078], [0.104, 0.074], [0.108, 0.05], [0.088, 0.02], [0.05, 0.0], [0.006, -0.004]];
  const HIND = [[0.005, 0.002], [0.048, 0.0], [0.078, -0.016], [0.082, -0.042], [0.062, -0.066], [0.036, -0.066], [0.014, -0.036]];
  for (const S of [1, -1]) {
    for (const [L, y] of [[FORE, 0.0008], [HIND, 0]]) {
      const cx = L.reduce((a, q) => a + q[0], 0) / L.length, cz = L.reduce((a, q) => a + q[1], 0) / L.length, inn = L.map(([x, z]) => [cx + (x - cx) * 0.74, cz + (z - cz) * 0.74]);
      L.forEach((a, i) => {
        const j = (i + 1) % L.length, b = L[j], c = inn[i], d = inn[j], near = (q) => (q[0] < 0.024 ? ROOT : LIT);
        put(S, y, [cx, cz, LIT], [c[0], c[1], near(c)], [d[0], d[1], near(d)]);
        put(S, y, [a[0], a[1], DARK], [b[0], b[1], DARK], [d[0], d[1], DARK]); put(S, y, [a[0], a[1], DARK], [d[0], d[1], DARK], [c[0], c[1], DARK]);
      });
    }
    const dot = (x, z, r, c, y) => { for (const k of [1, -1]) { put(S, y, [x - r, z, c], [x + r, z, c], [x, z + r * k, c]); put(S, -y, [x - r, z, c], [x + r, z, c], [x, z + r * k, c]); } };
    dot(0.094, 0.066, 0.0045, LIT, 0.002); dot(0.1, 0.052, 0.0035, LIT, 0.002); dot(0.052, -0.036, 0.009, DARK, 0.002);
  }
  for (const [ax, ay] of [[0.006, 0], [0, 0.006]]) for (const k of [1, -1]) for (const [x, y, z] of [[0, 0, 0.05], [ax * k, ay * k, 0.0], [0, 0, -0.05]]) { pos.push(x, y + 0.002, z); col.push(...DARK); side.push(0); }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3)); g.setAttribute('side', new THREE.Float32BufferAttribute(side, 1));
  return g;
}
function butterflyMaterial(clock) {
  const m = new THREE.MeshBasicMaterial({ side: THREE.DoubleSide, vertexColors: true });
  m.onBeforeCompile = (sh) => {
    sh.uniforms.uFlap = clock;
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nattribute float side; attribute float phase; uniform float uFlap;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nif (side != 0.0) { float w = 0.12 + 1.2 * pow(0.5 + 0.5 * sin(uFlap * 11.0 + phase), 1.4), r = abs(position.x); transformed.x = side * (r * cos(w) - position.y * sin(w)); transformed.y = position.y * cos(w) + r * sin(w); }');
  };
  return m;
}

/**
 * 一只小鸟：灰背白腹，尖嘴、圆头、叉尾、两片翅。全部顶点色，不用贴图，86 个三角。头朝 +z，翼展 1.1 米，画的时候再放大三成（比真的大，四五十米外才认得出）。
 * bend 是离肩多远（左正右负，身子是 0），翅膀在显卡里扇，一群一次画完。
 */
function birdGeometry() {
  const pos = [], col = [], bend = [], idx = [], BACK = [0.13, 0.16, 0.22], CAP = [0.09, 0.11, 0.16], BELLY = [0.93, 0.92, 0.88], TIP = [0.07, 0.08, 0.10], BEAK = [0.80, 0.46, 0.14], N = 6;
  const put = (x, y, z, c, b = 0) => { pos.push(x, y, z); col.push(...c); bend.push(b); return pos.length / 3 - 1; };
  // 身子：一圈一圈套起来 [前后, 高低, 半宽, 半高]
  const R = [[0.285, 0.020, 0.030, 0.030], [0.235, 0.026, 0.054, 0.054], [0.165, 0.010, 0.052, 0.050], [0.06, 0.0, 0.080, 0.074], [-0.08, 0.004, 0.066, 0.058], [-0.22, 0.014, 0.026, 0.022]];
  const ring = R.map(([z, y, w, h], k) => Array.from({ length: N }, (_, i) => { const a = (i / N) * Math.PI * 2 + Math.PI / 2, up = Math.sin(a); return put(Math.cos(a) * w, y + up * h, z, up > 0.2 ? (k < 2 ? CAP : BACK) : BELLY); }));
  const beak = put(0, 0.012, 0.345, BEAK), rump = put(0, 0.014, -0.25, BACK);
  for (let i = 0; i < N; i++) {
    const j = (i + 1) % N; idx.push(beak, ring[0][i], ring[0][j], rump, ring[R.length - 1][j], ring[R.length - 1][i]);
    for (let k = 0; k < R.length - 1; k++) idx.push(ring[k][i], ring[k + 1][i], ring[k + 1][j], ring[k][i], ring[k + 1][j], ring[k][j]);
  }
  for (const S of [1, -1]) {
    const tri = (a, b, c) => (S > 0 ? idx.push(a, b, c) : idx.push(a, c, b)), w = (x, z, c) => put(S * x, 0.022, z, c, S * Math.max(0, x - 0.05));
    // 尾：燕子那样叉开
    const t0 = put(0, 0.016, -0.18, BACK), t1 = put(S * 0.030, 0.016, -0.20, BACK), t2 = put(S * 0.105, 0.010, -0.40, TIP), t3 = put(0, 0.014, -0.29, BACK); tri(t0, t1, t3); tri(t1, t2, t3);
    // 翅：里半截宽，外半截尖、往后掠
    const a = [w(0.03, 0.115, BACK), w(0.20, 0.150, BACK), w(0.36, 0.090, BACK), w(0.55, -0.060, TIP)], b = [w(0.03, -0.075, BACK), w(0.20, -0.055, TIP), w(0.36, -0.045, TIP)];
    for (let k = 0; k < 2; k++) { tri(a[k], a[k + 1], b[k + 1]); tri(a[k], b[k + 1], b[k]); } tri(a[2], a[3], b[2]);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3)); g.setAttribute('bend', new THREE.Float32BufferAttribute(bend, 1)); g.setIndex(idx); g.computeVertexNormals();
  return g;
}
function birdMaterial(clock) {
  const m = new THREE.MeshLambertMaterial({ side: THREE.DoubleSide, vertexColors: true });
  m.onBeforeCompile = (sh) => {
    sh.uniforms.uFlap = clock;
    // 扇几下、滑一段：wing 是这只鸟的错开和快慢。外半截比里半截慢半拍，翅膀才软
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nattribute float bend; attribute vec2 wing; uniform float uFlap;')
      .replace('#include <begin_vertex>', `#include <begin_vertex>
if (bend != 0.0) {
  float go = smoothstep(-0.35, 0.25, sin(uFlap * 0.55 * wing.y + wing.x * 3.0)), ph = uFlap * 15.0 * wing.y + wing.x * 7.0, r = abs(bend), sd = sign(bend);
  float w1 = 0.13 + go * 0.62 * sin(ph), w2 = w1 - 0.10 + go * 0.55 * sin(ph - 1.1), ri = min(r, 0.15), ro = max(r - 0.15, 0.0);
  transformed.x = sd * (0.05 + ri * cos(w1) + ro * cos(w2)); transformed.y += ri * sin(w1) + ro * sin(w2);
}`);
    // 翅膀底下浅一点；抬头看到的是背光的肚子，添一点天光（跟着时段走），再垫一点夜空的蓝，不然又是一团黑
    sh.fragmentShader = sh.fragmentShader.replace('#include <color_fragment>', '#include <color_fragment>\n if (!gl_FrontFacing) diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.44, 0.47, 0.52), 0.55);')
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\n#if NUM_HEMI_LIGHTS > 0\n totalEmissiveRadiance += diffuseColor.rgb * hemisphereLights[0].skyColor * 0.42 + vec3(0.020, 0.030, 0.055);\n#else\n totalEmissiveRadiance += diffuseColor.rgb * 0.4;\n#endif');
  };
  return m;
}
/** 一群鸟绕着圈飞，两三只一伙。位置只看时间，页面放到后台再回来是接着飞。看房、游戏共用；老数据那份（anim.js）也用它 */
export function flock(b, parent) {
  const n = b.count || 6, clock = { value: 0 }, mesh = new THREE.InstancedMesh(birdGeometry(), birdMaterial(clock), n); mesh.name = 'BIRDS'; mesh.raycast = () => {}; // 点不着，不挡别的
  const zs = b.z || [12, 20], teams = Math.ceil(n / 3), T = Array.from({ length: teams }, (_, k) => ({ a: (k / teams) * 6.283 + rand() * 0.5, r: b.radius * (0.62 + rand() * 0.38), z: zs[0] + (0.6 + 0.35 * rand()) * (zs[1] - zs[0]), v: 6.5 + rand() * 1.5, ph: rand() * 6.28 }));
  const bs = Array.from({ length: n }, (_, i) => { const t = T[Math.floor(i / 3)], k = i % 3; return { t, da: (-k * (2.2 + rand())) / t.r, dr: (k === 1 ? 2.4 : k === 2 ? -2.0 : 0) + rand() * 0.6, dz: (rand() - 0.5) * 1.6, ph: rand() * 6.28 }; });
  mesh.geometry.setAttribute('wing', new THREE.InstancedBufferAttribute(Float32Array.from(bs.flatMap((x) => [x.ph, 0.9 + rand() * 0.2])), 2));
  mesh.boundingSphere = new THREE.Sphere(P(b.center[0], b.center[1], (zs[0] + zs[1]) / 2), Math.hypot(b.radius * 1.12 + 6, zs[1] - zs[0] + 4)); // 整圈都算在里面，不会飞着飞着被当成看不见
  const p0 = new THREE.Vector3(), p1 = new THREE.Vector3(), m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), e = new THREE.Euler(), s = new THREE.Vector3(1.3, 1.3, 1.3);
  const at = (x, t, out) => {
    const a = x.t.a + x.da + (t * x.t.v) / x.t.r + 0.10 * Math.sin(t * 0.21 + x.t.ph), r = x.t.r * (1 + 0.10 * Math.sin(t * 0.17 + x.t.ph * 2)) + x.dr + 0.5 * Math.sin(t * 0.5 + x.ph);
    return out.set(b.center[0] + Math.cos(a) * r, x.t.z + x.dz + 0.8 * Math.sin(t * 0.31 + x.ph), -(b.center[1] + Math.sin(a) * r));
  };
  parent.add(mesh);
  return { update: (dt, t) => {
    clock.value = t;
    bs.forEach((x, i) => {
      at(x, t, p0); at(x, t + 0.2, p1); const dx = p1.x - p0.x, dy = p1.y - p0.y, dz = p1.z - p0.z, yaw = Math.atan2(dx, dz);
      at(x, t + 0.4, p1); const d = Math.atan2(p1.x - p0.x - dx, p1.z - p0.z - dz) - yaw, turn = Math.atan2(Math.sin(d), Math.cos(d)) / 0.2; // 每秒转多少，转得急就斜得多
      m4.compose(p0, q.setFromEuler(e.set(-Math.atan2(dy, Math.hypot(dx, dz)), yaw, THREE.MathUtils.clamp(-turn * 1.8, -0.7, 0.7), 'YXZ')), s); mesh.setMatrixAt(i, m4);
    });
    mesh.instanceMatrix.needsUpdate = true;
  } };
}

export class Anim2 {
  constructor(viewer, anim) {
    this.v = viewer; this.a = anim || {};
    this.list = []; this.doors = new Map(); this.bound = new Set();
    this.elevator = null; this.coaster = null; this.t = 0; this.taken = new Map();
    this.spins = new Spins(viewer, this.a.spins, (n) => this.find(n)); // 会转的设施（约定 v3）
    this.fx = new THREE.Group(); this.fx.name = 'ANIM_FX'; viewer.root.add(this.fx);
    this.swarms();
    this.coasterReady = this.loadCoaster();
  }
  find(name) { return name ? this.v.root.getObjectByName(name) : null; }

  /**
   * 找会动的节点，并把原点放回合包时的地方。压缩（量化）会把有网格的节点原点挪到别处，照着它转、照着它摆就会飞出去。
   * 照 anim.origins 在外面套一层空节点：位置是原来的原点，朝向不变；后面的动画只动这一层。没挪过的、表里没有的原样返回。
   */
  take(name) {
    if (this.taken.has(name)) return this.taken.get(name); // 只放回一次：动起来以后位置本来就变了
    const n = this.home(name);
    if (n) this.taken.set(name, n);
    return n;
  }
  home(name) {
    const n = this.find(name) || (name ? this.find(THREE.PropertyBinding.sanitizeNodeName(name)) : null); // 名字里的点，three 载入时会去掉
    const o = this.a.origins?.[name];
    if (!n || !n.parent || n.userData.originOf || !Array.isArray(o) || o.length !== 3 || !o.every(Number.isFinite)) return n;
    n.updateWorldMatrix(true, false);
    const at = P(...o);
    if (at.distanceTo(new THREE.Vector3().setFromMatrixPosition(n.matrixWorld)) < 0.002) return n;
    const h = new THREE.Object3D();
    h.name = n.name; h.userData = { ...n.userData, originOf: name };
    h.position.copy(n.parent.worldToLocal(at)); h.quaternion.copy(n.quaternion);
    n.parent.add(h); h.updateMatrixWorld(true); h.attach(n);
    return h;
  }

  /** 每个包到了调一次，把这个包里的会动节点绑上 */
  bind() {
    const a = this.a;
    for (const d of a.doors || []) if (!this.bound.has(d.node)) { const n = this.take(d.node); if (n) { this.bound.add(d.node); this.addDoor(n, d); } }
    if (a.elevator?.cab && !this.elevator) { const cab = this.take(a.elevator.cab.node); if (cab) this.addElevator(cab, a.elevator); }
    if (this.elevator) for (const d of a.elevator?.doors || []) if (!this.bound.has(d.node)) { const n = this.take(d.node); if (n) { this.bound.add(d.node); this.elevator.addLanding(n, d); } }
    for (const w of a.waters || []) if (!this.bound.has(w.node)) { const n = this.take(w.node); if (n) { this.bound.add(w.node); this.addWater(n); } }
    for (const f of a.fountains || []) if (!this.bound.has(f.node)) { const n = this.take(f.node); if (n) { this.bound.add(f.node); this.addFountain(n, f); } }
    for (const f of a.fish || []) for (const name of f.nodes || [f.node]) if (name && !this.bound.has(name)) { const n = this.take(name); if (n) { this.bound.add(name); this.addFish(n, f); } }
    for (const an of a.animals || []) if (!this.bound.has(an.node)) { const n = this.take(an.node); if (n) { this.bound.add(an.node); this.addAnimal(n, an); } }
    for (const c of a.clock_hands || []) if (!this.bound.has(c.node)) { const n = this.take(c.node); if (n) { this.bound.add(c.node); this.addClock(n, c); } }
    for (const p of a.pendulums || []) if (!this.bound.has(p.node)) { const n = this.take(p.node); if (n) { this.bound.add(p.node); this.addPendulum(n, p); } }
    this.spins.bind();
    if (this.coaster && !this.coaster.cars.length) this.coaster.bindCars((a.coaster?.cars || []).map((x) => this.take(x)).filter(Boolean));
  }

  // ---------- 门 ----------
  addDoor(node, d) {
    // 键名有的块不带 x_ 前缀，统一认
    d = { ...d, x_hinge: d.x_hinge ?? d.hinge, x_hinge_axis: d.x_hinge_axis ?? d.hinge_axis, x_open_deg: d.x_open_deg ?? d.open_deg, x_move: d.x_move ?? d.move };
    let target = node;
    if (Array.isArray(d.x_hinge) && d.x_move !== 'slide') { // 铰链点不在原点：套一个转轴
      node.updateWorldMatrix(true, false);
      const wp = new THREE.Vector3(); node.getWorldPosition(wp);
      const hinge = P(d.x_hinge[0], d.x_hinge[1], 0); hinge.y = wp.y;
      const pivot = new THREE.Object3D(); pivot.name = `${node.name}__转轴`;
      node.parent.add(pivot); pivot.parent.worldToLocal(hinge); pivot.position.copy(hinge);
      pivot.attach(node); target = pivot;
    }
    const st = { node, target, d, open: 0, want: 0, rot0: target.quaternion.clone(), pos0: target.position.clone() };
    this.doors.set(node, st);
    this.list.push({ update: (dt) => {
      if (st.open === st.want) return;
      st.open += Math.sign(st.want - st.open) * Math.min(Math.abs(st.want - st.open), dt / 1.2);
      const k = ease(st.open);
      if (d.x_move === 'slide') { const dir = new THREE.Vector3(1, 0, 0).applyQuaternion(target.quaternion); target.position.copy(st.pos0).addScaledVector(dir, k * (d.x_slide_dist ?? 0.9)); }
      else target.quaternion.setFromAxisAngle(UP, k * (d.x_open_deg ?? 90) * D2R).premultiply(st.rot0); // Blender 本地 Z = glTF 本地 Y。不能直接改 rotation.y：朝向过 90 度的件，欧拉角会翻面，门就反着开
    } });
  }
  /** 点到的物体是不是门：返回门的说明 */
  clickDoor(obj) {
    for (let o = obj; o; o = o.parent) {
      const st = this.doors.get(o);
      if (st) {
        if (st.d.x_locked) return `${st.d.label_zh || '门'}锁着`;
        st.want = st.want ? 0 : 1;
        return `${st.d.label_zh || '门'}${st.want ? '开了' : '关上了'}`;
      }
    }
    return null;
  }

  // ---------- 电梯 ----------
  addElevator(cab, spec) {
    const c = spec.cab;
    const stops = (c.x_stops || []).map((s) => ({ level: s.level, z: s.z }));
    const cabDoors = ['ELEV_DOOR_L', 'ELEV_DOOR_R'].map((n) => cab.getObjectByName(n) || this.find(n)).filter(Boolean);
    const e = {
      cab, stops, level: stops[0]?.level, busy: false, cabDoors, base: cabDoors.map((d) => d.position.clone()),
      landing: [], openDist: c.x_door_open_dist ?? 0.45, tweens: [],
      center: c.x_center, size: c.x_size,
      get y() { return cab.position.y; },
      addLanding(node, d) { this.landing.push({ node, d, z0: node.position.z }); },
      setOpen(v, level) {
        this.cabDoors.forEach((d, i) => { d.position.set(1, 0, 0).applyQuaternion(d.quaternion).multiplyScalar((i ? 1 : -1) * v * this.openDist).add(this.base[i]); }); // 轿厢门沿门扇自己的 x 开（门扇横着装，直接改 position.x 会往外飞）
        this.landing.filter((l) => l.d.x_level === level).forEach((l) => { l.node.position.z = l.z0 - (l.d.x_open_dir ?? 1) * v * (l.d.x_open_dist ?? 0.45); }); // 层门在井道 +x 那面，左右开就是沿 z；x_open_dir 是项目坐标 y 的正负，和这里的 z 相反
      },
      tween(dur, fn) { return new Promise((res) => this.tweens.push({ t: 0, dur, fn, res })); },
      async goTo(level) {
        const s = this.stops.find((x) => x.level === level);
        if (!s || this.busy) return false;
        this.busy = true;
        await this.tween(0.8, (k) => this.setOpen(1 - ease(k), this.level));
        const y0 = cab.position.y, y1 = s.z, dur = Math.max(2, Math.abs(y1 - y0) / Math.max(0.63, c.x_speed_mps || 0.63) * 0.35);
        await this.tween(dur, (k) => { cab.position.y = y0 + (y1 - y0) * ease(k); });
        this.level = level;
        await this.tween(0.8, (k) => this.setOpen(ease(k), level));
        this.busy = false; return true;
      },
      update(dt) { for (const t of this.tweens) { t.t += dt; t.fn(Math.min(1, t.t / t.dur)); if (t.t >= t.dur) t.res(); } this.tweens = this.tweens.filter((t) => t.t < t.dur); },
    };
    this.elevator = e; this.list.push(e);
  }

  // ---------- 过山车：照 coaster.json 的轨道和每点速度 ----------
  async loadCoaster() {
    const f = this.a.coaster?.file;
    if (!f) return;
    try {
      const c = await (await fetch(f)).json();
      const pts = c.track.map((p) => P(p[0], p[1], p[2]));
      const curve = new THREE.CatmullRomCurve3(pts, c.closed !== false, 'centripetal');
      const len = curve.getLength();
      const sArr = c.s_m || pts.map((_, i) => (i / pts.length) * len), sp = c.speed_mps || pts.map(() => 4);
      const speedAt = (s) => { const L = c.length_m || len; s = ((s % L) + L) % L; let i = 0; while (i < sArr.length - 1 && sArr[i + 1] < s) i++; return Math.max(1.5, sp[i] || 4); };
      const co = { curve, len, s: c.car_front_s_m_at_station || 0, cars: [], spacing: c.car_spacing_m || 1.75, eye: c.rider_eye_above_rail_m || 1.35, riding: false,
        bindCars(cars) { this.cars = cars; },
        pose(s, p, q) { const u = (((s % len) + len) % len) / len; curve.getPointAt(u, p); curve.getPointAt((((s + 1.2) % len + len) % len) / len, q); },
        update(dt) {
          this.s += speedAt(this.s) * dt;
          const p = new THREE.Vector3(), q = new THREE.Vector3();
          this.cars.forEach((car, i) => {
            this.pose(this.s - i * this.spacing, p, q);
            const lp = car.parent ? car.parent.worldToLocal(p.clone()) : p;
            car.position.copy(lp);
            car.lookAt(q); // lookAt 用世界坐标；车头是本地 +Z（glTF）
          });
        },
        camPose(pos, target) { const q = new THREE.Vector3(); this.pose(this.s - 0.5, pos, q); pos.y += this.eye; this.pose(this.s + 8, target, q); target.y += this.eye * 0.6; },
      };
      this.coaster = co; this.list.push(co);
      co.bindCars((this.a.coaster?.cars || []).map((x) => this.take(x)).filter(Boolean));
    } catch (e) { console.warn('过山车数据读不了', e); }
  }

  // ---------- 水、喷泉、鱼、动物、钟 ----------
  addWater(n) {
    const mats = []; n.traverse((o) => { if (o.isMesh) [].concat(o.material).forEach((m) => mats.push(m)); });
    const base = mats.map((m) => m.color?.clone());
    this.list.push({ update: (dt, t) => mats.forEach((m, i) => { if (m.normalMap) { m.normalMap.offset.x += dt * 0.02; m.normalMap.offset.y += dt * 0.013; } else if (base[i]) m.color.copy(base[i]).offsetHSL(0, 0, Math.sin(t * 1.3 + i) * 0.025); }) });
  }
  addFountain(n) { // 水柱网格轻轻起伏（的真水柱在出图那边做）
    const s0 = n.scale.clone();
    this.list.push({ update: (dt, t) => { n.scale.set(s0.x * (1 + Math.sin(t * 7) * 0.02), s0.y * (1 + Math.sin(t * 5.3) * 0.04), s0.z * (1 + Math.cos(t * 6.1) * 0.02)); } });
  }
  addFish(n, f) {
    const poly = f.range || n.userData?.x_swim_poly || f.x_swim_poly, z = f.z || n.userData?.x_swim_z;
    if (!poly || poly.length < 3) return;
    n.rotation.reorder('YXZ'); // 先转朝向，不然朝向过 90 度的鱼会倒着游
    const parent = n.parent; const w = new THREE.Vector3(); n.getWorldPosition(w);
    const st = { x: w.x, y: -w.z, a: rand() * 6.28, v: 0.25 + rand() * 0.35, zz: z ? z[0] + rand() * (z[1] - z[0]) : w.y };
    // 鱼有身子：按身子的上下边收高度，背不出水、肚子不进缸底
    const box = new THREE.Box3().setFromObject(n), size = box.getSize(new THREE.Vector3()), pool = f.water && this.find(f.water);
    const up = box.max.y - w.y, down = w.y - box.min.y, top = Math.min(pool ? new THREE.Box3().setFromObject(pool).max.y - 0.1 : 1e9, z && !pool ? z[1] : 1e9) - up;
    const xs = poly.map((p) => p[0]), ys = poly.map((p) => p[1]), x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
    if (Math.max(size.x, size.z) > 1.2) { // 一整群做成一件的：打转会扫出池壁，所以不转身，高度照摆的来，只左右慢慢漂
      const room = Math.max(0, Math.min(1.2, box.min.x - x0, x1 - box.max.x)), ph = rand() * 6.28, h = Math.min(w.y, top);
      this.list.push({ update: (dt, t) => { const wp = P(w.x + Math.sin(t * 0.2 + ph) * room, -w.z, h + Math.sin(t * 0.5 + ph) * 0.04); parent.worldToLocal(wp); n.position.copy(wp); } });
      return;
    }
    st.zz = Math.min(z ? Math.max(st.zz, Math.min(w.y, z[0] + down)) : st.zz, top);
    const reach = Math.hypot(Math.max(box.max.x - w.x, w.x - box.min.x), Math.max(box.max.z - w.z, w.z - box.min.z));
    if (Math.min(x1 - x0, y1 - y0) < reach * 3) { // 窄缸：贴着中线来回游，到头才转身，身子不伸出玻璃
      const long = x1 - x0 >= y1 - y0, lo = (long ? x0 : y0) + reach + 0.12, hi = (long ? x1 : y1) - reach - 0.12, mid = long ? (y0 + y1) / 2 : (x0 + x1) / 2;
      let u = Math.min(Math.max(long ? w.x : -w.z, lo), Math.max(lo, hi)), a = rand() < 0.5 ? 0 : Math.PI, want = a; const sp = st.v * 0.5;
      this.list.push({ update: (dt, t) => {
        if (u >= hi) want = Math.PI; else if (u <= lo) want = 0;
        a += Math.max(-2.5 * dt, Math.min(2.5 * dt, want - a)); u += Math.cos(a) * sp * dt;
        const h = long ? a : a + Math.PI / 2, wp = P(long ? u : mid, long ? mid : u, st.zz + Math.sin(t + st.v * 7) * 0.03); parent.worldToLocal(wp); n.position.copy(wp);
        n.rotation.y = Math.atan2(Math.cos(h), -Math.sin(h));
      } });
      return;
    }
    const cx = poly.reduce((s, p) => s + p[0], 0) / poly.length, cy = poly.reduce((s, p) => s + p[1], 0) / poly.length;
    this.list.push({ update: (dt, t) => {
      st.a += Math.sin(t * 0.7 + st.v * 9) * dt * 0.8;
      let nx = st.x + Math.cos(st.a) * st.v * dt, ny = st.y + Math.sin(st.a) * st.v * dt;
      if (!inPoly(nx, ny, poly)) { st.a = Math.atan2(cy - st.y, cx - st.x) + (rand() - 0.5); nx = st.x; ny = st.y; }
      st.x = nx; st.y = ny;
      const wp = P(st.x, st.y, st.zz + Math.sin(t + st.v * 7) * 0.04); parent.worldToLocal(wp); n.position.copy(wp);
      n.rotation.y = Math.atan2(Math.cos(st.a), -Math.sin(st.a));
    } });
  }
  addAnimal(n, an) {
    const poly = an.x_range || n.userData?.x_range;
    const sp = an.x_speed_mps ?? 0.5, off = an.x_anim_offset_s ?? rand() * 5;
    n.rotation.reorder('YXZ'); // 先转朝向，不然朝向过 90 度的动物会底朝天
    const parent = n.parent; const w = new THREE.Vector3(); n.getWorldPosition(w);
    const st = { x: w.x, y: -w.z, gz: w.y, tx: null, ty: null, idle: off, yaw0: n.rotation.y };
    const pick = () => { if (!poly || poly.length < 3) return; for (let k = 0; k < 30; k++) { const xs = poly.map((p) => p[0]), ys = poly.map((p) => p[1]); const x = Math.min(...xs) + rand() * (Math.max(...xs) - Math.min(...xs)), y = Math.min(...ys) + rand() * (Math.max(...ys) - Math.min(...ys)); if (inPoly(x, y, poly)) { st.tx = x; st.ty = y; return; } } };
    this.list.push({ update: (dt, t) => {
      // 原地小动作：点头、转身（起点错开）
      n.rotation.x = Math.sin((t + off) * 1.7) * 0.04;
      if (!poly || poly.length < 3 || sp <= 0) return;
      if (st.idle > 0) { st.idle -= dt; return; }
      if (st.tx == null) pick();
      if (st.tx == null) return;
      const dx = st.tx - st.x, dy = st.ty - st.y, d = Math.hypot(dx, dy);
      if (d < 0.3) { st.tx = null; st.idle = 2 + rand() * 6; return; }
      const want = Math.atan2(dx, -dy); let da = want - n.rotation.y; da = Math.atan2(Math.sin(da), Math.cos(da));
      n.rotation.y += da * Math.min(1, dt * 2.5);
      st.x += (dx / d) * sp * dt; st.y += (dy / d) * sp * dt;
      const wp = P(st.x, st.y, 0); wp.y = st.gz; parent.worldToLocal(wp); n.position.copy(wp);
    } });
  }
  addClock(n, c) {
    const hour = /时针|hour/i.test(c.label_zh || n.name), r0 = n.rotation.y - this.handAngle(n);
    this.list.push({ update: () => { const d = new Date(); const turns = hour ? ((d.getHours() % 12) + d.getMinutes() / 60) / 12 : (d.getMinutes() + d.getSeconds() / 60) / 60; n.rotation.y = r0 - turns * Math.PI * 2; } });
  }
  /** 针建模时指着几点：从转轴到最远那个点（针尖）的角度，从 12 点起算，顺时针为正。返回要加回去的负角 */
  handAngle(n) {
    n.updateWorldMatrix(true, true);
    const o = new THREE.Vector3().setFromMatrixPosition(n.matrixWorld), face = new THREE.Vector3(0, 1, 0).transformDirection(n.matrixWorld);
    const up = new THREE.Vector3(0, 1, 0), right = new THREE.Vector3().crossVectors(up, face), v = new THREE.Vector3(); let far = 0, ang = 0;
    n.traverse((m) => { const p = m.geometry?.attributes?.position; if (!p) return; for (let i = 0; i < p.count; i++) { v.fromBufferAttribute(p, i).applyMatrix4(m.matrixWorld).sub(o); const x = v.dot(right), y = v.dot(up), l = Math.hypot(x, y); if (l > far) { far = l; ang = Math.atan2(x, y); } } });
    return -ang;
  }
  addPendulum(n, p) {
    const T = p.x_period_s || 2;
    if (Array.isArray(p.x_pivot)) { // 写了吊点：摆锤连摆杆一起绕吊点左右摆
      const g = new THREE.Object3D(), len = Math.max(0.1, p.x_pivot[2] - P(0, 0, 0).setFromMatrixPosition(n.matrixWorld).y); g.name = `${n.name}__吊点`;
      n.parent.updateWorldMatrix(true, false); g.position.copy(n.parent.worldToLocal(P(...p.x_pivot))); n.parent.add(g); g.updateMatrixWorld(true);
      g.attach(n); for (const k of p.x_with || []) { const m = this.take(k); if (m) g.attach(m); }
      this.list.push({ update: (dt, t) => { g.rotation.z = Math.sin((t / T) * Math.PI * 2) * (0.17 / len); } }); // 摆锤左右各约 17 厘米
      return;
    }
    const r0 = n.rotation.x;
    this.list.push({ update: (dt, t) => { n.rotation.x = r0 + Math.sin((t / T) * Math.PI * 2) * 0.17; } });
  }

  // ---------- 成群的：鸟、蝴蝶、萤火虫（不靠节点） ----------
  swarms() {
    for (const b of this.a.birds || []) {
      if (!b.center || !b.radius) continue; // 这一栏里也有屋里带节点的小鸟，那种不归这里飞
      this.list.push(flock(b, this.fx));
    }
    for (const b of this.a.butterflies || []) {
      const ranges = b.ranges || (b.range ? [b.range] : []); if (!ranges.length) continue;
      const n = Math.min(b.count || 12, 30), clock = { value: 0 }, mesh = new THREE.InstancedMesh(butterflyGeometry(), butterflyMaterial(clock), n); mesh.name = 'BUTTERFLIES';
      const cols = [0xffe066, 0xff8fab, 0xffffff, 0x9bf6ff, 0xffb35c].map((c) => new THREE.Color(c));
      const bs = Array.from({ length: n }, (_, i) => { const r = ranges[i % ranges.length]; const xs = r.map((p) => p[0]), ys = r.map((p) => p[1]); mesh.setColorAt(i, cols[i % cols.length]); return { x: (Math.min(...xs) + Math.max(...xs)) / 2 + (rand() - 0.5) * 6, y: (Math.min(...ys) + Math.max(...ys)) / 2 + (rand() - 0.5) * 6, r, ph: rand() * 6.28 }; });
      mesh.geometry.setAttribute('phase', new THREE.InstancedBufferAttribute(Float32Array.from(bs, (x) => { x.bob = x.ph; x.yaw = x.ph; return x.ph; }), 1));
      const z0 = b.z?.[0] ?? 0.4, m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), e = new THREE.Euler(), s = new THREE.Vector3(1, 1, 1);
      this.fx.add(mesh);
      this.list.push({ update: (dt, t) => { clock.value = t; bs.forEach((x, i) => { const vx = Math.sin(t * 0.8 + x.ph), vy = Math.cos(t * 0.6 + x.ph * 2), nx = x.x + vx * dt * 0.9, ny = x.y + vy * dt * 0.9, d = Math.atan2(vx, -vy) - x.yaw; x.yaw += Math.atan2(Math.sin(d), Math.cos(d)) * Math.min(1, dt * 3); /* 头慢慢转向飞的方向，碰到边界也不抖 */ if (inPoly(nx, ny, x.r)) { x.x = nx; x.y = ny; } else x.ph += 1; m4.compose(P(x.x, x.y, z0 + 0.6 + Math.sin(t * 2 + x.bob) * 0.4), q.setFromEuler(e.set(-0.25, x.yaw, Math.sin(t * 3 + x.bob) * 0.2, 'YXZ')), s); mesh.setMatrixAt(i, m4); }); mesh.instanceMatrix.needsUpdate = true; } });
    }
    const ff = this.a.fireflies;
    const ffList = Array.isArray(ff) ? ff : ff ? [ff] : [];
    for (const f of ffList) {
      const pts = f.points_sample || []; if (!pts.length) continue;
      const g = new THREE.BufferGeometry(), arr = new Float32Array(pts.length * 3);
      pts.forEach((p, i) => { const v = P(p[0], p[1], p[2]); arr.set([v.x, v.y, v.z], i * 3); });
      g.setAttribute('position', new THREE.BufferAttribute(arr, 3));
      const m = new THREE.PointsMaterial({ color: f.color || '#D8FF6A', size: 0.18, transparent: true, opacity: 0, depthWrite: false });
      const pts3 = new THREE.Points(g, m); pts3.name = 'FIREFLIES'; this.fx.add(pts3);
      this.list.push({ update: (dt, t) => { m.opacity = this.v.time === 'night' ? 0.55 + Math.sin(t * 3) * 0.35 : 0; } });
    }
  }

  update(dt) { this.t += dt; for (const x of this.list) x.update(dt, this.t); this.spins.update(dt); }
  dispose() { this.spins.dispose(); this.v.root.remove(this.fx); }
}
