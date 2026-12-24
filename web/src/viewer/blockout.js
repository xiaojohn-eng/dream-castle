// 体块占位模型：读总图（master_plan.json 或样例总图）用简单几何体搭出整个庄园，让查看器的所有功能现在就能试。
// 合装时换成 Blender 导出的真模型（scene.json 的 models），这里只做兜底。
// 节点命名和真模型一致（ELEV_CAB、COASTER_CAR_1、FOUNTAIN_WATER……），动画按名字找节点。
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { P, shapeOf, bbox, inPoly, rng, randomIn, centroid } from './coords.js';

const std = (color, o = {}) => new THREE.MeshStandardMaterial({ color, roughness: 0.85, metalness: 0, ...o });

export function makeMaterials() {
  const m = {
    wallExt: std(0xf1ebe0), wallInt: std(0xf7f3ec), parapet: std(0xece4d6), slab: std(0xe2d6c2),
    roof: std(0x4f6e8f, { roughness: 0.6 }), trim: std(0xd9cdb9),
    glass: std(0xa8d4e6, { transparent: true, opacity: 0.32, roughness: 0.05, metalness: 0.1, depthWrite: false }),
    window: std(0x8fb3c7, { roughness: 0.1, metalness: 0.2, emissive: 0xffc977, emissiveIntensity: 0 }),
    floorR: std(0xf0dfc7), floorL: std(0xdfe8d8), floorC: std(0xf4ede1), floorB: std(0xe3e0ec),
    stair: std(0xcfe8f2, { transparent: true, opacity: 0.55, roughness: 0.05 }), flowerCol: std(0x7aa35a),
    elevGlass: std(0xbfe3f0, { transparent: true, opacity: 0.25, roughness: 0.05, depthWrite: false }), elevFrame: std(0xc9ccd0, { metalness: 0.6, roughness: 0.3 }),
    cut: new THREE.MeshBasicMaterial({ color: 0x5a4f45 }),
    // 室外
    grass: std(0x86ad62), grassFar: std(0x7a9c5a), lawn: std(0x93ba6c), gravel: std(0xe7dfcf), cobble: std(0xb8b0a3), stone: std(0xe9e2d3),
    white: std(0xf7f5f0), iron: std(0x2b2b2e, { metalness: 0.6, roughness: 0.4 }), water: std(0x4fa6c8, { transparent: true, opacity: 0.85, roughness: 0.05, metalness: 0.1 }),
    tile: std(0x9fd3e6), soil: std(0x5d7d3f), rubber: std(0xd67b5c), dirt: std(0xc9b48a), fence: std(0xa77b52), barn: std(0xb5523b), wood: std(0x9c7350),
    hedge: std(0x4d7a3a), trunk: std(0x6b4f36), leaf: std(0xffffff), flower: std(0xffffff), track: std(0xd2463c, { metalness: 0.3, roughness: 0.4 }), support: std(0xe8e8e8, { metalness: 0.4, roughness: 0.5 }),
    car: std(0xf2b631), pv: std(0x26344f, { metalness: 0.5, roughness: 0.3 }), lamp: std(0xfff4d6, { emissive: 0xffd48a, emissiveIntensity: 0 }),
  };
  m.building = [m.wallExt, m.wallInt, m.parapet, m.slab, m.roof, m.trim, m.glass, m.window, m.floorR, m.floorL, m.floorC, m.floorB, m.stair, m.flowerCol, m.elevGlass, m.elevFrame, m.tile];
  return m;
}

// 把很多小几何体按材质合并，减少绘制次数（手机友好）
class Batch {
  constructor() { this.map = new Map(); this.col = []; }
  add(mat, geo, matrix, { collide = false, group = 'ext', visible = true } = {}) {
    let g = geo.index ? geo.toNonIndexed() : geo.clone();
    for (const k of Object.keys(g.attributes)) if (!['position', 'normal', 'uv'].includes(k)) g.deleteAttribute(k);
    if (!g.attributes.uv) g.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(g.attributes.position.count * 2), 2));
    g.clearGroups();
    if (matrix) g.applyMatrix4(matrix);
    if (visible) {
      const key = `${group}|${mat.uuid}`;
      if (!this.map.has(key)) this.map.set(key, { mat, group, geos: [] });
      this.map.get(key).geos.push(g);
    }
    if (collide) { const c = new THREE.BufferGeometry(); c.setAttribute('position', g.attributes.position.clone()); this.col.push(c); }
  }
  build(groups) {
    for (const { mat, group, geos } of this.map.values()) {
      const mesh = new THREE.Mesh(mergeGeometries(geos, false), mat);
      mesh.castShadow = mat.transparent ? false : true; mesh.receiveShadow = true;
      groups[group].add(mesh);
      geos.forEach((g) => g.dispose());
    }
    this.map.clear();
  }
}

const M4 = new THREE.Matrix4(), Q = new THREE.Quaternion(), S = new THREE.Vector3(), E = new THREE.Euler();
function mat4(pos, rotY = 0, scale = [1, 1, 1]) { Q.setFromEuler(E.set(0, rotY, 0)); return new THREE.Matrix4().compose(pos, Q, S.set(...scale)); }
const BOX = new THREE.BoxGeometry(1, 1, 1);
// 从项目坐标 p0→p1 拉一段墙：厚 t，从 z0 到 z1
function segBox(batch, mat, p0, p1, t, z0, z1, opts) {
  const dx = p1[0] - p0[0], dy = p1[1] - p0[1], L = Math.hypot(dx, dy);
  if (L < 0.02 || z1 - z0 < 0.02) return;
  batch.add(mat, BOX, mat4(P((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2, (z0 + z1) / 2), Math.atan2(dy, dx), [L, z1 - z0, t]), opts);
}
function flat(batch, mat, poly, z, opts, holes = []) {
  const g = new THREE.ShapeGeometry(shapeOf(poly, holes));
  g.rotateX(-Math.PI / 2); g.translate(0, z, 0);
  batch.add(mat, g, null, opts); g.dispose();
}
function slab(batch, mat, poly, z0, z1, opts, holes = []) {
  const g = new THREE.ExtrudeGeometry(shapeOf(poly, holes), { depth: z1 - z0, bevelEnabled: false, curveSegments: 24 });
  g.rotateX(-Math.PI / 2); g.translate(0, z0, 0);
  batch.add(mat, g, null, opts); g.dispose();
}
function circlePts(c, r, n = 48) { return Array.from({ length: n }, (_, i) => [c[0] + Math.cos((i / n) * Math.PI * 2) * r, c[1] + Math.sin((i / n) * Math.PI * 2) * r]); }
function gable(batch, mat, poly, eave, ridge, dir = 'x', opts) {
  // 三角形截面沿屋脊方向拉伸。截面在 Shape 的 XY 平面：x=横向坐标，y=高度；ExtrudeGeometry 沿局部 +Z 拉。
  const [x0, y0, x1, y1] = bbox(poly);
  const sh = new THREE.Shape();
  if (dir === 'x') {
    // 绕 Y 转 +90°：局部 (sx,sy,sz) → (sz,sy,-sx)，sx 取项目 y，正好对上 three 的 z = -项目 y
    sh.moveTo(y0, 0); sh.lineTo(y1, 0); sh.lineTo((y0 + y1) / 2, ridge - eave); sh.closePath();
    const g = new THREE.ExtrudeGeometry(sh, { depth: x1 - x0, bevelEnabled: false });
    g.rotateY(Math.PI / 2); g.translate(x0, eave, 0);
    batch.add(mat, g, null, opts); g.dispose();
  } else {
    // 绕 Y 转 180°：局部 (sx,sy,sz) → (-sx,sy,-sz)，所以 sx 取 -项目 x，再把 z 平移 -y0
    sh.moveTo(-x1, 0); sh.lineTo(-x0, 0); sh.lineTo(-(x0 + x1) / 2, ridge - eave); sh.closePath();
    const g = new THREE.ExtrudeGeometry(sh, { depth: y1 - y0, bevelEnabled: false });
    g.rotateY(Math.PI); g.translate(0, eave, -y0);
    batch.add(mat, g, null, opts); g.dispose();
  }
}

// 总图还在改，字段写法可能有两种：数字或 [最小, 最大] 区间都认
const num = (v, d) => (Array.isArray(v) ? Math.max(...v) : (v ?? d));
// 矩形：用 polygon，或 center+size
const rectOf = (o) => (o?.polygon ? o.polygon : o?.center && o?.size ? [[o.center[0] - o.size[0] / 2, o.center[1] - o.size[1] / 2], [o.center[0] + o.size[0] / 2, o.center[1] - o.size[1] / 2], [o.center[0] + o.size[0] / 2, o.center[1] + o.size[1] / 2], [o.center[0] - o.size[0] / 2, o.center[1] + o.size[1] / 2]] : null);
// 某一块读不懂就跳过这一块，别让整页崩
const safe = (label, fn) => { try { fn(); } catch (e) { console.warn(`体块「${label}」没搭成，先跳过：`, e?.message || e); } };

// 一面墙按门窗洞切成几段
function wallWithOpenings(batch, mats, w, openings, opts, floorZ) {
  if (w.kind === 'virtual' || !(w.thickness > 0) || !(w.z?.[1] > w.z?.[0])) return;
  const [x0, y0] = w.p0, [x1, y1] = w.p1, L = Math.hypot(x1 - x0, y1 - y0);
  if (L < 0.02) return;
  const ux = (x1 - x0) / L, uy = (y1 - y0) / L;
  const at = (s) => [x0 + ux * s, y0 + uy * s];
  const [z0, z1] = w.z;
  const mat = w.kind === 'glass' ? mats.glass : w.kind === 'interior' ? mats.wallInt : w.kind === 'parapet' ? mats.parapet : mats.wallExt;
  const ops = openings.filter((o) => o.wall === w.id).map((o) => ({ ...o, a: Math.max(0, o.center_offset - o.width / 2), b: Math.min(L, o.center_offset + o.width / 2) })).sort((p, q) => p.a - q.a);
  let s = 0;
  for (const o of ops) {
    if (o.a > s) segBox(batch, mat, at(s), at(o.a), w.thickness, z0, z1, opts);
    // 门（窗台 < 0.3 m）从墙底开到门顶；窗从「楼面 + 窗台高」开起
    const isDoor = (o.sill ?? 0) < 0.3;
    const base = isDoor ? z0 : Math.max(z0, floorZ ?? z0);
    const bottom = isDoor ? z0 : base + (o.sill ?? 0);
    const top = Math.min(z1, (isDoor ? Math.max(z0, floorZ ?? z0) : bottom) + o.height);
    if (bottom > z0 + 0.02) segBox(batch, mat, at(o.a), at(o.b), w.thickness, z0, bottom, opts);
    if (top < z1 - 0.02) segBox(batch, mat, at(o.a), at(o.b), w.thickness, top, z1, opts);
    if (['window', 'glass_wall', 'glass_door'].includes(o.kind)) segBox(batch, mats.window, at(o.a), at(o.b), 0.06, bottom, top, { ...opts, collide: true });
    s = o.b;
  }
  if (s < L) segBox(batch, mat, at(s), at(L), w.thickness, z0, z1, opts);
}

export function buildBlockout(plan, scene, mats, { maxTrees = 420 } = {}) {
  const root = new THREE.Group(); root.name = 'BLOCKOUT';
  const groups = { ext: new THREE.Group(), int: new THREE.Group(), out: new THREE.Group() };
  groups.ext.name = 'SHELL'; groups.int.name = 'INTERIOR'; groups.out.name = 'SITE';
  Object.values(groups).forEach((g) => root.add(g));
  const batch = new Batch();
  const B = plan.building || {}, O = plan.outdoor || {}, RT = plan.rooftop || {};
  const lv = Object.fromEntries((plan.levels || []).map((l) => [l.id, l]));
  const lvList = plan.levels || [];
  const rand = rng(20261221);
  const named = {}; // 名字 → 节点（给动画用）
  const extra = { lamps: [], nightLights: [], stairCenter: null };
  const fp = B.footprint || [[-20, 0], [20, 0], [20, 30], [-20, 30]];
  const atr = B.atrium;

  // ---------- 场地 ----------
  const sb = plan.site?.bounds || [-100, -100, 100, 100];
  const sitePoly = [[sb[0], sb[1]], [sb[2], sb[1]], [sb[2], sb[3]], [sb[0], sb[3]]];
  const waterHoles = [O.fish_pool?.polygon, O.fish_pool?.aquarium?.polygon, O.koi_pond?.polygon].filter(Boolean);
  flat(batch, mats.grass, sitePoly, 0, { collide: true, group: 'out' }, waterHoles);
  const far = 900;
  flat(batch, mats.grassFar, [[-far, -far], [far, -far], [far, far], [-far, far]], -0.02, { group: 'out' }, [sitePoly.slice().reverse()]);
  for (const z of O.garden?.zones || []) if (z.kind === 'lawn') flat(batch, mats.lawn, z.polygon, 0.015, { group: 'out' });
  if (O.forecourt?.polygon) flat(batch, mats.stone, O.forecourt.polygon, 0.02, { group: 'out' });
  // 车道、小路
  const strip = (line, w, mat, z = 0.03) => { for (let i = 0; i < line.length - 1; i++) segBox(batch, mat, line[i], line[i + 1], w, z - 0.02, z, { group: 'out' }); };
  if (O.driveway) {
    strip(O.driveway.centerline, O.driveway.width, mats.cobble);
    for (const br of [...(O.driveway.branches || []), ...(O.driveway_branches || [])]) strip(br.centerline, br.width, mats.cobble);
    if (O.driveway.loop) {
      const { center, radius } = O.driveway.loop, w = O.driveway.width;
      const g = new THREE.RingGeometry(radius - w / 2, radius + w / 2, 72); g.rotateX(-Math.PI / 2); g.translate(center[0], 0.031, -center[1]);
      batch.add(mats.cobble, g, null, { group: 'out' });
    }
  }
  for (const p of O.paths || []) strip(p.centerline, p.width, mats.gravel, 0.035);
  if (O.parking?.polygon) {
    flat(batch, mats.cobble, O.parking.polygon, 0.03, { group: 'out' });
    const [x0, y0, x1, y1] = bbox(O.parking.polygon);
    segBox(batch, mats.pv, [x0 + 1, (y0 + y1) / 2], [x1 - 1, (y0 + y1) / 2], (y1 - y0) * 0.55, 3.0, 3.12, { group: 'out' });
    for (let x = x0 + 2; x <= x1 - 2; x += 6) segBox(batch, mats.support, [x, (y0 + y1) / 2 - 0.1], [x, (y0 + y1) / 2 + 0.1], 0.2, 0, 3.0, { group: 'out', collide: true });
  }
  if (O.garage?.polygon) { const [x0, y0, x1, y1] = bbox(O.garage.polygon); slab(batch, mats.white, O.garage.polygon, 0, O.garage.height || 5, { group: 'out', collide: true }); segBox(batch, mats.roof, [x0 - 0.4, (y0 + y1) / 2], [x1 + 0.4, (y0 + y1) / 2], y1 - y0 + 0.8, O.garage.height || 5, (O.garage.height || 5) + 0.3, { group: 'out' }); }

  // 围墙、柱子、大门
  if (O.perimeter?.path) {
    const path = O.perimeter.path, h = O.perimeter.height || 2.6, t = O.perimeter.thickness || 0.45;
    const gate = O.gate;
    const piers = [];
    const n = path.length;
    for (let i = 0; i < (O.perimeter.closed === false ? n - 1 : n); i++) {
      const a = path[i], b = path[(i + 1) % n];
      const L = Math.hypot(b[0] - a[0], b[1] - a[1]), ux = (b[0] - a[0]) / L, uy = (b[1] - a[1]) / L;
      let cuts = [[0, L]];
      if (gate) {
        const gx = gate.center[0] - a[0], gy = gate.center[1] - a[1];
        const along = gx * ux + gy * uy, off = Math.abs(gx * -uy + gy * ux);
        if (off < 1 && along > 0 && along < L) cuts = [[0, along - gate.width / 2 - 0.6], [along + gate.width / 2 + 0.6, L]];
      }
      for (const [s0, s1] of cuts) if (s1 > s0) {
        segBox(batch, mats.white, [a[0] + ux * s0, a[1] + uy * s0], [a[0] + ux * s1, a[1] + uy * s1], t, 0, h, { group: 'out', collide: true });
        segBox(batch, mats.stone, [a[0] + ux * s0, a[1] + uy * s0], [a[0] + ux * s1, a[1] + uy * s1], t + 0.12, h, h + 0.12, { group: 'out' });
      }
      for (let s = 0; s < L; s += O.perimeter.pier_spacing || 6) piers.push([a[0] + ux * s, a[1] + uy * s]);
    }
    const pm = new THREE.InstancedMesh(new THREE.BoxGeometry(0.8, h + 0.5, 0.8), mats.white, piers.length);
    piers.forEach((p, i) => pm.setMatrixAt(i, mat4(P(p[0], p[1], (h + 0.5) / 2))));
    pm.castShadow = true; groups.out.add(pm);
    if (gate) {
      const gw = gate.width, gh = gate.height || 5, [gx, gy] = gate.center;
      for (const sx of [-1, 1]) {
        segBox(batch, mats.stone, [gx + sx * (gw / 2 + 0.6) - 0.6, gy], [gx + sx * (gw / 2 + 0.6) + 0.6, gy], 1.2, 0, gh + 0.6, { group: 'out', collide: true });
        const pivot = new THREE.Group(); pivot.name = sx < 0 ? 'GATE_LEAF_L' : 'GATE_LEAF_R';
        pivot.position.copy(P(gx + sx * gw / 2, gy, 0));
        const leaf = new THREE.Mesh(new THREE.BoxGeometry(gw / 2, gh - 0.4, 0.08), mats.iron);
        leaf.position.set(-sx * gw / 4, (gh - 0.4) / 2 + 0.1, 0); leaf.castShadow = true;
        pivot.add(leaf); pivot.userData.side = sx; groups.out.add(pivot); named[pivot.name] = pivot;
      }
    }
  }

  // 路灯（夜晚亮）
  const lampPts = [];
  if (O.driveway) {
    const cl = O.driveway.centerline, w = O.driveway.width;
    for (let i = 0; i < cl.length - 1; i++) {
      const a = cl[i], b = cl[i + 1], L = Math.hypot(b[0] - a[0], b[1] - a[1]), ux = (b[0] - a[0]) / L, uy = (b[1] - a[1]) / L;
      for (let s = 6; s < L; s += 14) for (const sd of [-1, 1]) lampPts.push([a[0] + ux * s - uy * sd * (w / 2 + 1), a[1] + uy * s + ux * sd * (w / 2 + 1)]);
    }
    if (O.driveway.loop) { const { center, radius } = O.driveway.loop; for (let i = 0; i < 12; i++) { const an = (i / 12) * Math.PI * 2 + Math.PI / 12; lampPts.push([center[0] + Math.cos(an) * (radius + w / 2 + 1), center[1] + Math.sin(an) * (radius + w / 2 + 1)]); } }
    // 中轴线上不放路灯，免得挡住正门视线
    for (let i = lampPts.length - 1; i >= 0; i--) if (Math.abs(lampPts[i][0]) < 2.5 && lampPts[i][1] > -60) lampPts.splice(i, 1);
  }
  if (lampPts.length) {
    const post = new THREE.InstancedMesh(new THREE.CylinderGeometry(0.06, 0.09, 3.6, 6), mats.iron, lampPts.length);
    const head = new THREE.InstancedMesh(new THREE.SphereGeometry(0.28, 10, 8), mats.lamp, lampPts.length);
    lampPts.forEach((p, i) => { post.setMatrixAt(i, mat4(P(p[0], p[1], 1.8))); head.setMatrixAt(i, mat4(P(p[0], p[1], 3.7))); });
    groups.out.add(post, head); extra.lamps = lampPts;
  }

  // 花坛、绿篱、迷宫、花田
  const flowerPts = [];
  for (const f of O.flowerbeds || []) { slab(batch, mats.soil, f.polygon, 0, 0.35, { group: 'out' }); for (let k = 0; k < 40; k++) { const [x, y] = randomIn(f.polygon, rand); flowerPts.push([x, y, 0.45]); } }
  const hedgeRow = (a, b, w = 0.9, h = 1.2) => segBox(batch, mats.hedge, a, b, w, 0, h, { group: 'out', collide: true });
  for (const z of O.garden?.zones || []) {
    const [x0, y0, x1, y1] = bbox(z.polygon);
    if (z.kind === 'hedge') { const horiz = x1 - x0 > y1 - y0; for (let k = 0; k < 3; k++) { const t = (k + 0.5) / 3; horiz ? hedgeRow([x0, y0 + (y1 - y0) * t], [x1, y0 + (y1 - y0) * t]) : hedgeRow([x0 + (x1 - x0) * t, y0], [x0 + (x1 - x0) * t, y1]); } }
    else if (z.kind === 'maze') {
      const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
      for (let r = 0; r < 5; r++) {
        const hx = (x1 - x0) / 2 - r * 3, hy = (y1 - y0) / 2 - r * 3; if (hx < 2 || hy < 2) break;
        const gap = r % 2 ? 'n' : 's';
        hedgeRow([cx - hx, cy - hy], [cx - hx, cy + hy], 0.8, 1.8); hedgeRow([cx + hx, cy - hy], [cx + hx, cy + hy], 0.8, 1.8);
        if (gap === 's') { hedgeRow([cx - hx, cy - hy], [cx - 1.2, cy - hy], 0.8, 1.8); hedgeRow([cx + 1.2, cy - hy], [cx + hx, cy - hy], 0.8, 1.8); hedgeRow([cx - hx, cy + hy], [cx + hx, cy + hy], 0.8, 1.8); }
        else { hedgeRow([cx - hx, cy + hy], [cx - 1.2, cy + hy], 0.8, 1.8); hedgeRow([cx + 1.2, cy + hy], [cx + hx, cy + hy], 0.8, 1.8); hedgeRow([cx - hx, cy - hy], [cx + hx, cy - hy], 0.8, 1.8); }
      }
    } else if (z.kind === 'parterre') {
      const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2, lw = 0.4, lh = 0.5;
      hedgeRow([x0, y0], [x1, y0], lw, lh); hedgeRow([x0, y1], [x1, y1], lw, lh); hedgeRow([x0, y0], [x0, y1], lw, lh); hedgeRow([x1, y0], [x1, y1], lw, lh);
      for (const [ax, ay] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) {
        const c = [cx + ax * (x1 - x0) / 4, cy + ay * (y1 - y0) / 4];
        const pts = circlePts(c, Math.min(x1 - x0, y1 - y0) / 5, 24);
        for (let i = 0; i < pts.length; i++) segBox(batch, mats.hedge, pts[i], pts[(i + 1) % pts.length], lw, 0, lh, { group: 'out' });
        for (let k = 0; k < 30; k++) { const [x, y] = randomIn(pts, rand); flowerPts.push([x, y, 0.15]); }
      }
      strip([[x0, cy], [x1, cy]], 2, mats.gravel, 0.035); strip([[cx, y0], [cx, y1]], 2, mats.gravel, 0.035);
    } else if (z.kind === 'flower') {
      const area = (x1 - x0) * (y1 - y0);
      for (let k = 0; k < Math.min(500, area / 1.2); k++) { const [x, y] = randomIn(z.polygon, rand); flowerPts.push([x, y, 0.15]); }
    }
  }
  if (flowerPts.length) {
    const fm = new THREE.InstancedMesh(new THREE.IcosahedronGeometry(0.28, 0), mats.flower, flowerPts.length);
    const cols = [0xf28bb1, 0xe0567a, 0xb27ad8, 0xffd25e, 0xffffff, 0xff9a5c].map((c) => new THREE.Color(c));
    flowerPts.forEach((p, i) => { fm.setMatrixAt(i, mat4(P(p[0], p[1], p[2]), rand() * 6, [1, 0.7, 1])); fm.setColorAt(i, cols[Math.floor(rand() * cols.length)]); });
    groups.out.add(fm);
  }
  extra.flowerRanges = [...(O.flowerbeds || []).map((f) => f.polygon), ...(O.garden?.zones || []).filter((z) => ['flower', 'parterre'].includes(z.kind)).map((z) => z.polygon)];

  // 树（按画质只显示前 N 棵）
  const treePts = [];
  for (const z of O.garden?.zones || []) {
    if (z.kind === 'grove') { const [x0, y0, x1, y1] = bbox(z.polygon); for (let k = 0; k < (x1 - x0) * (y1 - y0) / 30; k++) treePts.push(randomIn(z.polygon, rand)); }
    if (z.kind === 'orchard') { const [x0, y0, x1, y1] = bbox(z.polygon); for (let x = x0 + 3; x < x1; x += 5) for (let y = y0 + 3; y < y1; y += 5) treePts.push([x, y, 0.6]); }
  }
  if (O.perimeter?.path) { const [x0, y0, x1, y1] = bbox(O.perimeter.path); for (let x = x0 + 4; x < x1 - 2; x += 9) { treePts.push([x, y1 - 4]); if (Math.abs(x) > 14) treePts.push([x, y0 + 4]); } for (let y = y0 + 4; y < y1 - 2; y += 9) { treePts.push([x0 + 4, y]); treePts.push([x1 - 4, y]); } }
  for (let i = treePts.length - 1; i > 0; i--) { const j = Math.floor(rand() * (i + 1)); [treePts[i], treePts[j]] = [treePts[j], treePts[i]]; }
  treePts.length = Math.min(treePts.length, maxTrees);
  const trunk = new THREE.InstancedMesh(new THREE.CylinderGeometry(0.16, 0.24, 2.6, 6), mats.trunk, treePts.length);
  const crown = new THREE.InstancedMesh(new THREE.IcosahedronGeometry(1.9, 1), mats.leaf, treePts.length);
  const greens = [0x4f7f3a, 0x5d8f44, 0x6a9a4c, 0x47703a, 0x7aa858].map((c) => new THREE.Color(c));
  treePts.forEach((p, i) => { const s = (p[2] || 1) * (0.8 + rand() * 0.6); trunk.setMatrixAt(i, mat4(P(p[0], p[1], 1.3 * s), 0, [s, s, s])); crown.setMatrixAt(i, mat4(P(p[0], p[1], 3.6 * s), rand() * 6, [s * 1.1, s * (1 + rand() * 0.4), s * 1.1])); crown.setColorAt(i, greens[Math.floor(rand() * greens.length)]); });
  trunk.castShadow = crown.castShadow = true; groups.out.add(trunk, crown);
  extra.trees = [trunk, crown];

  // 喷泉
  if (O.fountain) {
    const f = O.fountain, R = f.basin_radius || 6, c = f.center;
    const lathe = (pts, mat, z0) => { const g = new THREE.LatheGeometry(pts.map(([r, h]) => new THREE.Vector2(r, h)), 48); g.translate(c[0], z0, -c[1]); batch.add(mat, g, null, { group: 'out' }); g.dispose(); };
    lathe([[R - 0.5, 0.05], [R - 0.5, 0.7], [R - 0.3, 0.8], [R + 0.2, 0.8], [R + 0.2, 0]], mats.stone, 0);
    const ring = circlePts(c, R, 32); for (let i = 0; i < ring.length; i++) segBox(batch, mats.stone, ring[i], ring[(i + 1) % ring.length], 0.6, 0, 0.8, { group: 'out', collide: true, visible: false });
    const tiers = f.tiers || 3, top = f.top_z || 5, tierH = (top - 0.6) / tiers;
    for (let i = 0; i < tiers; i++) {
      const z0 = 0.6 + i * tierH, r = R * (0.5 - i * 0.13), pr = 0.45 - i * 0.08;
      lathe([[pr, 0], [pr, tierH - 0.35]], mats.stone, z0);
      lathe([[0.2, 0], [r, 0.2], [r + 0.1, 0.45], [r - 0.15, 0.45], [0.2, 0.25]], mats.stone, z0 + tierH - 0.45);
    }
    const statue = new THREE.Mesh(new THREE.SphereGeometry(0.35, 12, 10), mats.white); statue.position.copy(P(c[0], c[1], top - 0.2)); groups.out.add(statue);
    const basinWater = new THREE.Mesh(new THREE.CircleGeometry(R - 0.5, 48).rotateX(-Math.PI / 2), mats.water.clone());
    basinWater.position.copy(P(c[0], c[1], 0.6)); basinWater.name = 'FOUNTAIN_BASIN_WATER'; groups.out.add(basinWater); named[basinWater.name] = basinWater;
    const fw = new THREE.Group(); fw.name = 'FOUNTAIN_WATER'; fw.position.copy(P(c[0], c[1], 0)); fw.userData = { top, R, tiers }; groups.out.add(fw); named[fw.name] = fw;
    extra.nightLights.push({ pos: P(c[0], c[1], 1.5), color: 0xbfe6ff, intensity: 30, distance: 22 });
  }

  // 水池：大鱼池、锦鲤池（地面挖洞，池壁、池底、水面）
  const pool = (poly, waterZ, depth, name) => {
    flat(batch, mats.tile, poly, -depth, { group: 'out', collide: true });
    for (let i = 0; i < poly.length; i++) { const a = poly[i], b = poly[(i + 1) % poly.length]; segBox(batch, mats.tile, a, b, 0.3, -depth, 0, { group: 'out', collide: true }); segBox(batch, mats.stone, a, b, 0.6, 0, 0.35, { group: 'out', collide: true }); }
    const g = new THREE.ShapeGeometry(shapeOf(poly)); g.rotateX(-Math.PI / 2);
    const w = new THREE.Mesh(g, mats.water.clone()); w.position.y = waterZ; w.name = name; groups.out.add(w); named[name] = w;
  };
  safe('大鱼池', () => {
    if (!O.fish_pool?.polygon) return;
    const dp = num(O.fish_pool.depth, 2.4);
    pool(O.fish_pool.polygon, O.fish_pool.water_z ?? -0.15, dp, 'FISHPOOL_WATER');
    const aq = O.fish_pool.aquarium?.polygon;
    if (aq) { // 观赏鱼缸：和泳池隔一面玻璃墙，鱼在这里游
      pool(aq, O.fish_pool.aquarium.water_z ?? O.fish_pool.water_z ?? -0.15, num(O.fish_pool.aquarium.water_depth ?? O.fish_pool.depth, 2), 'AQUARIUM_WATER');
      for (let i = 0; i < aq.length; i++) segBox(batch, mats.glass, aq[i], aq[(i + 1) % aq.length], 0.08, 0.35, 1.2, { group: 'out', collide: true });
    }
  });
  safe('锦鲤池', () => { if (O.koi_pond?.polygon) pool(O.koi_pond.polygon, O.koi_pond.water_z ?? -0.1, num(O.koi_pond.depth, 0.9), 'KOI_WATER'); });

  // 游乐场与过山车
  if (O.playground?.polygon) {
    flat(batch, mats.rubber, O.playground.polygon, 0.025, { group: 'out' });
    const [x0, y0, x1, y1] = bbox(O.playground.polygon);
    // 秋千架、滑梯（占位）
    const sx = x0 + 6, sy = y1 - 8;
    segBox(batch, mats.wood, [sx, sy], [sx + 6, sy], 0.15, 2.6, 2.75, { group: 'out' });
    for (const dx of [0, 6]) segBox(batch, mats.wood, [sx + dx, sy - 0.8], [sx + dx, sy + 0.8], 0.15, 0, 2.7, { group: 'out', collide: true });
    slab(batch, mats.car, [[sx + 10, sy - 1], [sx + 12, sy - 1], [sx + 12, sy + 1], [sx + 10, sy + 1]], 0, 2.2, { group: 'out', collide: true });
    segBox(batch, mats.track, [sx + 12, sy], [sx + 16, sy], 0.9, 0.3, 0.45, { group: 'out' });
    void x1; void y0;
  }
  if (O.coaster?.track?.length > 2) safe('过山车', () => {
    const pts = O.coaster.track.map((p) => P(p[0], p[1], p[2]));
    const curve = new THREE.CatmullRomCurve3(pts, O.coaster.closed !== false, 'centripetal', 0.5);
    const tube = new THREE.Mesh(new THREE.TubeGeometry(curve, 600, 0.22, 8, O.coaster.closed !== false), mats.track);
    tube.castShadow = true; tube.name = 'COASTER_TRACK'; groups.out.add(tube);
    const len = curve.getLength(), sup = [];
    for (let s = 0; s < len; s += 4) { const p = curve.getPointAt(s / len); if (p.y > 0.5) sup.push(p); }
    const sm = new THREE.InstancedMesh(new THREE.CylinderGeometry(0.09, 0.12, 1, 6), mats.support, sup.length);
    sup.forEach((p, i) => sm.setMatrixAt(i, mat4(new THREE.Vector3(p.x, p.y / 2 - 0.15, p.z), 0, [1, p.y - 0.3, 1])));
    groups.out.add(sm);
    const st = O.coaster.station;
    safe('过山车站台', () => {
      if (st?.polygon) {
        const pz = st.platform_z ?? st.z ?? 1.0, [x0, y0, x1, y1] = bbox(st.polygon);
        slab(batch, mats.wood, st.polygon, 0, pz, { group: 'out', collide: true });
        slab(batch, mats.barn, [[x0 - 1, y0 - 2.5], [x1 + 1, y0 - 2.5], [x1 + 1, y1 + 2.5], [x0 - 1, y1 + 2.5]], pz + 3.2, pz + 3.4, { group: 'out' });
      } else if (st?.center) {
        const hd = (st.heading_deg || 0) * Math.PI / 180, [cx, cy] = st.center, L = st.length || 10, W = st.width || 4;
        const ax = Math.sin(hd), ay = Math.cos(hd);
        segBox(batch, mats.wood, [cx - ax * L / 2 + ay * (W / 2 + 0.2), cy - ay * L / 2 - ax * (W / 2 + 0.2)], [cx + ax * L / 2 + ay * (W / 2 + 0.2), cy + ay * L / 2 - ax * (W / 2 + 0.2)], 2, 0, st.z ?? 1.2, { group: 'out', collide: true });
        segBox(batch, mats.barn, [cx - ax * L / 2, cy - ay * L / 2], [cx + ax * L / 2, cy + ay * L / 2], W + 3, 4.4, 4.6, { group: 'out' });
      }
    });
    const cars = O.coaster.cars || 3;
    for (let i = 0; i < cars; i++) {
      const car = new THREE.Group(); car.name = `COASTER_CAR_${i + 1}`;
      const body = new THREE.Mesh(new THREE.BoxGeometry(1.2, 0.6, 1.9), i % 2 ? mats.car : mats.track); body.position.y = 0.55; body.castShadow = true;
      const seat = new THREE.Mesh(new THREE.BoxGeometry(1.0, 0.5, 0.3), mats.iron); seat.position.set(0, 0.9, 0.6);
      car.add(body, seat); groups.out.add(car); named[car.name] = car;
    }
    extra.coasterCurve = curve;
  });

  // 小动物园：草场、围栏、小屋、谷仓
  for (const pd of O.zoo?.paddocks || []) {
    flat(batch, pd.species === 'rabbit' || pd.species === 'pets' ? mats.lawn : mats.dirt, pd.polygon, 0.02, { group: 'out' });
    const poly = pd.polygon, posts = [];
    for (let i = 0; i < poly.length; i++) {
      const a = poly[i], b = poly[(i + 1) % poly.length], L = Math.hypot(b[0] - a[0], b[1] - a[1]);
      for (const h of [0.45, 0.95]) segBox(batch, mats.fence, a, b, 0.08, h, h + 0.1, { group: 'out' });
      segBox(batch, mats.fence, a, b, 0.3, 0, 1.2, { group: 'out', collide: true, visible: false });
      for (let s = 0; s < L; s += 2.5) posts.push([a[0] + (b[0] - a[0]) * s / L, a[1] + (b[1] - a[1]) * s / L]);
    }
    const pm = new THREE.InstancedMesh(new THREE.BoxGeometry(0.14, 1.3, 0.14), mats.fence, posts.length);
    posts.forEach((p, i) => pm.setMatrixAt(i, mat4(P(p[0], p[1], 0.65)))); groups.out.add(pm);
    safe(`${pd.animal_zh || pd.id}小屋`, () => {
      const sp = rectOf(pd.shelter); if (!sp) return;
      const [x0, y0, x1, y1] = bbox(sp), h = pd.shelter.height || 2.6;
      slab(batch, mats.wood, sp, 0, h, { group: 'out', collide: true }); gable(batch, mats.barn, sp, h, h + Math.min(x1 - x0, y1 - y0) * 0.4, x1 - x0 >= y1 - y0 ? 'x' : 'y', { group: 'out' });
    });
  }
  if (O.zoo?.barn?.polygon) safe('谷仓', () => { const bp = O.zoo.barn.polygon, h = O.zoo.barn.height || 6; slab(batch, mats.barn, bp, 0, h * 0.65, { group: 'out', collide: true }); gable(batch, mats.roof, bp, h * 0.65, h, 'x', { group: 'out' }); });

  // 设计师补充的户外小品
  for (const e of O.extras || []) {
    if (!Array.isArray(e.location) || e.kind === 'tower') continue;
    const [x, y] = e.location;
    const sq = (w, d) => [[x - w / 2, y - d / 2], [x + w / 2, y - d / 2], [x + w / 2, y + d / 2], [x - w / 2, y + d / 2]];
    if (e.kind === 'treehouse') { segBox(batch, mats.trunk, [x, y - 0.4], [x, y + 0.4], 0.8, 0, 5, { group: 'out', collide: true }); slab(batch, mats.wood, sq(4, 4), 3.2, 5.6, { group: 'out' }); gable(batch, mats.barn, sq(4.6, 4.6), 5.6, 7.2, 'x', { group: 'out' }); }
    else if (e.kind === 'greenhouse') slab(batch, mats.glass, sq(12, 7), 0, 4.2, { group: 'out', collide: true });
    else if (e.kind === 'pavilion') { for (const [dx, dy] of [[-3, -3], [3, -3], [3, 3], [-3, 3]]) segBox(batch, mats.white, [x + dx, y + dy - 0.15], [x + dx, y + dy + 0.15], 0.3, 0, 3, { group: 'out', collide: true }); const cone = new THREE.ConeGeometry(5, 2.2, 4); cone.rotateY(Math.PI / 4); cone.translate(x, 4.1, -y); batch.add(mats.roof, cone, null, { group: 'out' }); }
    else if (e.kind === 'stage') slab(batch, mats.wood, sq(10, 6), 0, 0.7, { group: 'out', collide: true });
    else if (e.kind === 'kiosk') { slab(batch, mats.white, sq(3.5, 3.5), 0, 3, { group: 'out', collide: true }); gable(batch, mats.roof, sq(4, 4), 3, 4.2, 'x', { group: 'out' }); }
    else if (e.kind === 'rain_garden') flat(batch, mats.tile, circlePts([x, y], 3, 20), 0.03, { group: 'out' });
    else slab(batch, mats.stone, sq(1.6, 1.6), 0, 1.2, { group: 'out' });
  }

  // ---------- 城堡外壳 ----------
  const hole = atr ? circlePts(atr.center, atr.radius, 48).reverse() : null;
  lvList.forEach((l, i) => {
    const z1 = l.floor_z, z0 = i === 0 ? 0 : (lvList[i - 1].ceiling_z ?? z1 - 0.4);
    slab(batch, mats.slab, fp, z0, z1, { collide: true }, i > 0 && hole ? [hole] : []);
  });
  const ent = B.entrance_steps || (B.entrance?.polygon ? { ...B.entrance, steps: 1 } : null);
  if (ent?.polygon) safe('正门台阶', () => {
    const st = ent, [x0, y0, x1, y1] = bbox(st.polygon), n = st.steps || 3, h = (st.z?.[1] ?? 0.45) / n;
    for (let k = 0; k < n; k++) { const yy0 = y0 + ((y1 - y0) * k) / n; slab(batch, mats.stone, [[x0, yy0], [x1, yy0], [x1, y1], [x0, y1]], 0, h * (k + 1), {}); }
    // 碰撞用一个斜坡代替台阶，走路更顺
    const rg = new THREE.BufferGeometry();
    const v = [P(x0, y0, 0), P(x1, y0, 0), P(x1, y1, st.z?.[1] ?? 0.45), P(x0, y1, st.z?.[1] ?? 0.45)];
    rg.setAttribute('position', new THREE.BufferAttribute(new Float32Array([v[0], v[1], v[2], v[0], v[2], v[3]].flatMap((q) => [q.x, q.y, q.z])), 3));
    batch.col.push(rg);
  });
  const openings = B.openings || [];
  for (const w of B.walls || []) if (w?.p0 && w?.p1 && w?.z) wallWithOpenings(batch, mats, w, openings, { collide: true, group: w.kind === 'interior' || w.kind === 'glass' ? 'int' : 'ext' }, lv[w.level]?.floor_z);
  for (const t of B.towers || []) {
    const h = t.wall_top_z - (t.base_z || 0);
    const cyl = new THREE.CylinderGeometry(t.radius, t.radius, h, 32); cyl.translate(t.center[0], (t.base_z || 0) + h / 2, -t.center[1]);
    batch.add(mats.wallExt, cyl, null, { collide: true }); cyl.dispose();
    const band = new THREE.CylinderGeometry(t.radius + 0.25, t.radius + 0.25, 0.5, 32); band.translate(t.center[0], t.wall_top_z - 0.25, -t.center[1]); batch.add(mats.trim, band); band.dispose();
    if (t.roof === 'cone') { const cone = new THREE.ConeGeometry(t.radius + 0.6, t.roof_top_z - t.wall_top_z, 32); cone.translate(t.center[0], t.wall_top_z + (t.roof_top_z - t.wall_top_z) / 2, -t.center[1]); batch.add(mats.roof, cone); cone.dispose(); }
    // 塔楼窗户（夜晚亮灯）
    for (const l of lvList.slice(0, 2)) for (let k = 0; k < 4; k++) { const an = (k / 4) * Math.PI * 2 + Math.PI / 4, px = t.center[0] + Math.cos(an) * (t.radius + 0.02), py = t.center[1] + Math.sin(an) * (t.radius + 0.02); batch.add(mats.window, BOX, mat4(P(px, py, l.floor_z + 2), an + Math.PI / 2, [1.0, 1.8, 0.1])); }
  }
  const rfz = lv.RF?.floor_z ?? 9.9;
  // 坡屋顶：屋檐高于屋顶层楼面时下面补一段墙；屋脊方向取 ridge_dir，或按 ridge 两点、或按长边
  for (const r of B.roof?.pitched || []) safe(`坡屋顶 ${r.id || ''}`, () => {
    const rp = r.polygon, [x0, y0, x1, y1] = bbox(rp);
    const dir = r.ridge_dir || (r.ridge ? (Math.abs(r.ridge[1][0] - r.ridge[0][0]) >= Math.abs(r.ridge[1][1] - r.ridge[0][1]) ? 'x' : 'y') : (x1 - x0 >= y1 - y0 ? 'x' : 'y'));
    if (r.eave_z > rfz + 0.1) slab(batch, mats.wallExt, rp, rfz, r.eave_z, { collide: true });
    gable(batch, mats.roof, rp, r.eave_z, r.ridge_z, dir, {});
  });
  // 中庭玻璃穹顶：新写法 atrium.dome {center,radius,spring_z,top_z}；旧写法 roof.skylight / rooftop.pavilion {center,radius,height}
  let sky = null;
  safe('玻璃穹顶', () => {
    const d = atr?.dome;
    if (d?.center) sky = { center: d.center, radius: d.radius, z: [d.spring_z ?? rfz, d.top_z ?? rfz + d.radius] };
    else if (B.roof?.skylight?.center) sky = B.roof.skylight;
    else if (RT.pavilion?.center) sky = { center: RT.pavilion.center, radius: RT.pavilion.radius, z: [rfz, rfz + (RT.pavilion.height || 3.6)] };
    if (RT.pavilion?.polygon) { // 屋顶玻璃亭（楼梯电梯出口）：玻璃盒子，顶到穹顶起拱处
      const top = d?.spring_z ?? rfz + 3.6;
      const pp = RT.pavilion.polygon;
      for (let i = 0; i < pp.length; i++) segBox(batch, mats.glass, pp[i], pp[(i + 1) % pp.length], 0.08, rfz, top, {});
      slab(batch, mats.trim, pp, top - 0.3, top, {}, sky ? [circlePts(sky.center, Math.min(sky.radius, 6), 40).reverse()] : []);
    }
    if (!sky) return;
    const dome = new THREE.SphereGeometry(sky.radius, 40, 16, 0, Math.PI * 2, 0, Math.PI / 2); dome.scale(1, Math.max(0.3, sky.z[1] - sky.z[0]) / sky.radius, 1); dome.translate(sky.center[0], sky.z[0], -sky.center[1]);
    batch.add(mats.glass, dome); dome.dispose();
    const ribs = circlePts(sky.center, sky.radius, 16); for (const p of ribs) segBox(batch, mats.elevFrame, [p[0], p[1]], [p[0] + 0.01, p[1]], 0.12, sky.z[0], sky.z[0] + 0.4, {});
  });
  // 屋顶：无边泳池、廊架、更衣室、躺椅
  safe('屋顶无边泳池', () => {
    if (!RT.infinity_pool?.polygon) return;
    const ip = RT.infinity_pool, wz = ip.water_z ?? rfz + 0.45;
    flat(batch, mats.tile, ip.polygon, rfz + 0.02, {});
    // 无边的那条边：[[x,y],[x,y]] 或 {p0,p1} 都认
    const edges = (ip.infinity_edges || []).map((e) => (Array.isArray(e) ? e : [e.p0, e.p1])).filter((e) => e[0] && e[1]);
    const same = (p, q) => Math.hypot(p[0] - q[0], p[1] - q[1]) < 0.05;
    for (let i = 0; i < ip.polygon.length; i++) {
      const a = ip.polygon[i], b = ip.polygon[(i + 1) % ip.polygon.length];
      const inf = edges.some(([p, q]) => (same(a, p) && same(b, q)) || (same(a, q) && same(b, p)));
      segBox(batch, mats.tile, a, b, 0.3, rfz, inf ? wz - 0.02 : wz + 0.12, { collide: true });
    }
    const g = new THREE.ShapeGeometry(shapeOf(ip.polygon)); g.rotateX(-Math.PI / 2);
    const w = new THREE.Mesh(g, mats.water.clone()); w.position.y = wz; w.name = 'POOL_WATER'; groups.ext.add(w); named[w.name] = w;
  });
  safe('屋顶廊架', () => {
    if (!RT.pergola?.polygon) return;
    const pg = RT.pergola, [x0, y0, x1, y1] = bbox(pg.polygon), h = pg.top_z ?? rfz + (pg.height || 3.2), sk = pg.skip_circle;
    const skip = (x, y) => sk && Math.hypot(x - sk.center[0], y - sk.center[1]) < sk.radius;
    for (let x = x0; x <= x1 + 0.01; x += 4) for (const y of [y0, y1]) if (!skip(x, y)) segBox(batch, mats.white, [x, y - 0.15], [x, y + 0.15], 0.3, rfz, h, { collide: true });
    for (let x = x0; x <= x1; x += 1.2) { let ya = y0; for (let y = y0; y <= y1 + 0.01; y += 0.5) { const s = skip(x, y) || y >= y1; if (s) { if (y - ya > 0.6) segBox(batch, mats.white, [x, ya], [x, Math.min(y, y1)], 0.12, h, h + 0.25, {}); ya = y + 0.5; } } }
  });
  safe('屋顶更衣室', () => { if (RT.pool_house?.polygon) slab(batch, mats.wallExt, RT.pool_house.polygon, rfz, rfz + (RT.pool_house.height || 3), { collide: true }); });
  safe('屋顶躺椅', () => { if (RT.lounge?.polygon) { const [x0, y0, x1] = bbox(RT.lounge.polygon); for (let x = x0 + 1; x < x1 - 1; x += 2.2) slab(batch, mats.white, [[x, y0 + 1], [x + 0.8, y0 + 1], [x + 0.8, y0 + 3], [x, y0 + 3]], rfz, rfz + 0.4, {}); } });

  // ---------- 中庭：旋转楼梯、电梯、回廊栏杆、连接桥 ----------
  const st = B.stair;
  if (st) safe('旋转楼梯', () => {
    const zFrom = lv[st.from]?.floor_z ?? 0.45, zTo = lv[st.to]?.floor_z ?? rfz;
    const n = Math.round((zTo - zFrom) / 0.18), dA = (Math.PI * 2 * ((zTo - zFrom) / 4.6)) / n;
    const steps = new THREE.InstancedMesh(new THREE.BoxGeometry(st.r_outer - st.r_inner, 0.06, 0.55), mats.stair, n);
    for (let k = 0; k < n; k++) {
      const an = (st.start_angle_deg || 0) * Math.PI / 180 + (st.clockwise ? -1 : 1) * k * dA, rm = (st.r_inner + st.r_outer) / 2;
      steps.setMatrixAt(k, mat4(P(st.center[0] + Math.cos(an) * rm, st.center[1] + Math.sin(an) * rm, zFrom + (k + 1) * 0.18), an));
    }
    groups.ext.add(steps);
    const core = new THREE.CylinderGeometry(st.r_inner * 0.85, st.r_inner * 0.95, Math.min(zTo, (lv.F2?.ceiling_z ?? 9)) - zFrom, 16); core.translate(st.center[0], zFrom + (Math.min(zTo, (lv.F2?.ceiling_z ?? 9)) - zFrom) / 2, -st.center[1]);
    batch.add(mats.flowerCol, core, null, {}); core.dispose();
    const stc = circlePts(st.center, st.r_outer + 0.1, 24); for (let i = 0; i < stc.length; i++) segBox(batch, mats.stair, stc[i], stc[(i + 1) % stc.length], 0.1, zFrom, zFrom + 1.1, { collide: true, visible: false });
    // 楼梯芯里的花（孩子说「楼梯里头有很多花」）
    const coreH = Math.min(zTo, (lv.F2?.ceiling_z ?? 9)) - zFrom, nf = 90;
    const fl = new THREE.InstancedMesh(new THREE.IcosahedronGeometry(0.22, 0), mats.flower, nf);
    const cols = [0xf28bb1, 0xe0567a, 0xb27ad8, 0xffd25e, 0xffffff].map((x) => new THREE.Color(x));
    for (let k = 0; k < nf; k++) { const an = rand() * 6.283, h = zFrom + rand() * coreH; fl.setMatrixAt(k, mat4(P(st.center[0] + Math.cos(an) * st.r_inner * 0.88, st.center[1] + Math.sin(an) * st.r_inner * 0.88, h))); fl.setColorAt(k, cols[k % cols.length]); }
    groups.ext.add(fl);
  });
  const el = B.elevator;
  let bridges = [];
  if (el) safe('电梯', () => {
    const [w, d] = el.size || [1.8, 1.8], c = el.center, stops = (el.stops || []).map((s) => lv[s]?.floor_z ?? 0);
    const zTop = Math.max(...stops) + 3.2, zBot = Math.min(...stops) - 0.2;
    const shaft = new THREE.BoxGeometry(w + 0.3, zTop - zBot, d + 0.3); shaft.translate(c[0], (zTop + zBot) / 2, -c[1]); batch.add(mats.elevGlass, shaft, null, {}); shaft.dispose();
    for (const [dx, dy] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) segBox(batch, mats.elevFrame, [c[0] + dx * (w / 2 + 0.15), c[1] + dy * (d / 2 + 0.15) - 0.05], [c[0] + dx * (w / 2 + 0.15), c[1] + dy * (d / 2 + 0.15) + 0.05], 0.1, zBot, zTop, {});
    const cab = new THREE.Group(); cab.name = 'ELEV_CAB';
    const floor = new THREE.Mesh(new THREE.BoxGeometry(w, 0.12, d), mats.elevFrame); floor.position.y = -0.06;
    const ceil = new THREE.Mesh(new THREE.BoxGeometry(w, 0.1, d), mats.elevFrame); ceil.position.y = 2.6;
    const shell = new THREE.Mesh(new THREE.BoxGeometry(w - 0.02, 2.6, d - 0.02), mats.elevGlass); shell.position.y = 1.3;
    const da = (el.door_angle_deg ?? -90) * Math.PI / 180;
    const doorL = new THREE.Mesh(new THREE.BoxGeometry(w / 2, 2.3, 0.04), mats.elevGlass), doorR = doorL.clone();
    doorL.name = 'ELEV_DOOR_L'; doorR.name = 'ELEV_DOOR_R';
    // 门面朝 door_angle 方向：让局部 -Z 对上项目方向 (cos da, sin da)，即 three 的 (cos da, 0, -sin da)
    const doorFrame = new THREE.Group(); doorFrame.rotation.y = Math.atan2(-Math.cos(da), Math.sin(da));
    doorFrame.position.set(0, 1.15, 0);
    doorL.position.set(-w / 4, 0, -d / 2 - 0.03); doorR.position.set(w / 4, 0, -d / 2 - 0.03);
    doorFrame.add(doorL, doorR); cab.add(floor, ceil, shell, doorFrame);
    cab.position.copy(P(c[0], c[1], stops[0] ?? 0)); groups.ext.add(cab);
    named.ELEV_CAB = cab; named.ELEV_DOOR_L = doorL; named.ELEV_DOOR_R = doorR;
    // 楼层到电梯门口的连接桥（中庭开洞处）
    const dir = [Math.cos(da), Math.sin(da)];
    const doorPt = [c[0] + dir[0] * (d / 2 + 0.15), c[1] + dir[1] * (d / 2 + 0.15)];
    (el.stops || []).forEach((sid, i) => {
      if (i === 0 || !atr) return;
      let s = 0; while (s < 20 && Math.hypot(doorPt[0] + dir[0] * s - atr.center[0], doorPt[1] + dir[1] * s - atr.center[1]) < atr.radius + 0.3) s += 0.25;
      const end = [doorPt[0] + dir[0] * s, doorPt[1] + dir[1] * s], z = stops[i];
      segBox(batch, mats.slab, doorPt, end, 1.6, z - 0.25, z, { collide: true });
      for (const sd of [-1, 1]) segBox(batch, mats.glass, [doorPt[0] - dir[1] * sd * 0.8, doorPt[1] + dir[0] * sd * 0.8], [end[0] - dir[1] * sd * 0.8, end[1] + dir[0] * sd * 0.8], 0.05, z, z + 1.1, { collide: true });
      bridges.push({ a: doorPt, b: end, w: 1.8 });
    });
    // 井道三面挡住，门那面开着
    for (const [k, [ax, ay]] of [[0, [1, 0]], [1, [0, 1]], [2, [-1, 0]], [3, [0, -1]]]) {
      if (Math.abs(ax - dir[0]) < 0.3 && Math.abs(ay - dir[1]) < 0.3) continue;
      const mx = c[0] + ax * (w / 2 + 0.15), my = c[1] + ay * (d / 2 + 0.15);
      segBox(batch, mats.elevGlass, [mx - ay * (w / 2 + 0.15), my - ax * (d / 2 + 0.15)], [mx + ay * (w / 2 + 0.15), my + ax * (d / 2 + 0.15)], 0.05, zBot, zTop, { collide: true, visible: false });
      void k;
    }
    extra.elevator = { center: c, size: [w, d], dir, stops: (el.stops || []).map((s, i) => ({ level: s, z: stops[i] })) };
  });
  // 二层回廊和屋顶穹顶厅的玻璃栏杆（桥那里留口）
  if (atr) safe('中庭栏杆', () => {
    for (const l of lvList.slice(1)) {
      const r = l.id === 'RF' && sky ? Math.min(atr.radius, sky.radius - 0.3) : atr.radius;
      const pts = circlePts(atr.center, r, 56);
      for (let i = 0; i < pts.length; i++) {
        const a = pts[i], b = pts[(i + 1) % pts.length], m = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
        if (bridges.some((br) => { const vx = br.b[0] - br.a[0], vy = br.b[1] - br.a[1], L = Math.hypot(vx, vy) || 1; const t = ((m[0] - br.a[0]) * vx + (m[1] - br.a[1]) * vy) / L; const off = Math.abs((m[0] - br.a[0]) * -vy / L + (m[1] - br.a[1]) * vx / L); return t > -0.5 && t < L + 0.8 && off < br.w / 2 + 0.2; })) continue;
        segBox(batch, mats.glass, a, b, 0.05, l.floor_z, l.floor_z + 1.1, { collide: true });
      }
    }
  });

  // ---------- 室内：房间地面颜色（按左右分色） ----------
  const fmat = { 右: mats.floorR, 左: mats.floorL, 中: mats.floorC, 后: mats.floorB };
  for (const r of plan.rooms || []) {
    if (!r.polygon || r.polygon.length < 3 || r.level === 'RF') continue;
    const z = (lv[r.level]?.floor_z ?? 0) + 0.015;
    safe(`房间地面 ${r.id}`, () => flat(batch, fmat[r.side] || mats.floorC, r.polygon, z, { group: 'int' }, r.level !== 'F1' && atr && inPoly(atr.center[0], atr.center[1], r.polygon) ? [circlePts(atr.center, atr.radius, 48).reverse()] : []));
  }
  if (flowerPts.length) { /* 中庭花柱的花和花坛一起已经放在 flowerPts 里，上面的 InstancedMesh 已建好，不再重复 */ }

  batch.build(groups);
  // 碰撞体：所有标了 collide 的几何体合成一份
  const colliderGeo = mergeGeometries(batch.col, false);
  batch.col.forEach((g) => g.dispose());
  void scene; void centroid;
  return { root, groups, named, colliderGeo, extra };
}
