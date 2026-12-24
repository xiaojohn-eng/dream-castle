// 拼装第二步：照 web/数据约定-v2.md（fdcfe3c9）把一块的 glb 切成分包件。一块一档一个进程，≤1.5 GB。
// 用法：nice -n 10 node 分区.mjs <块> <d|m>      环境变量 ONLY_PKG=包1,包2 只写这几个包（走通用）
// 输出：合装/分区/块件/<包id>/<块>.<d|m>.glb，清单 合装/分区/清单/<块>.<d|m>.json，改名表 合装/分区/改名/<块>.<d|m>.json
// 规则：
//  - SHELL_A、SHELL_B：每个三角先按房间多边形边线（竖直面）和层界 z 4.77、9.15 切开，再从三角中心沿面法线外推 5 cm 取点，
//    点落在哪层哪间就归 shell_<间>，哪间都不在就归 facade。墙因此按中线切开，两面各归朝向的那一间。
//    带 anim / web_role 的节点不切，整件按中心归。
//  - 室内块（F1A F1B F1C F2L F2RA F2RB KID ATR RAIN ROOF）：每个网格节点、每个实例按世界包围盒中心归到本块自己的间
//    （总图 rooms[].module = 本块）；中心不在本块任何间里就归最近的本块间。包 furn_<间>。
//  - 室外：SITE_A、SITE_B → out_s；PLAY → out_w；SITE_C → out_n；ZOO → out_nw；FTN 按中心 y<0 → out_s，其余 out_n。
//  - 节点名一律补成 <块>_原名，块内重名再补 _2、_3，改名表另存。
//  坐标：glTF（Y 朝上）→ 项目坐标 X=gx, Y=-gz, Z=gy。
import fs from 'node:fs';
import path from 'node:path';
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { cloneDocument, prune } from '@gltf-transform/functions';

const ROOT = (process.env.CASTLE_ROOT || decodeURIComponent(new URL('../..', import.meta.url).pathname).replace(/\/$/, ''));
const [blk, tier] = process.argv.slice(2);
if (!blk || !['d', 'm'].includes(tier)) { console.error('用法：node 分区.mjs <块> <d|m>'); process.exit(2); }
const SRC = path.join(ROOT, 'blender/out', blk + (tier === 'm' ? '-手机' : '') + '.glb');
const OUT = path.join(ROOT, '合装/分区');
const ONLY = process.env.ONLY_PKG ? new Set(process.env.ONLY_PKG.split(',')) : null;
const T0 = Date.now();
const log = (...a) => console.log(`[${blk}.${tier} ${((Date.now() - T0) / 1000).toFixed(1)}s]`, ...a);
const guard = tag => { const r = process.memoryUsage().rss / 2 ** 30; if (r > 1.45) { console.error('内存超 1.45 GiB，停在', tag); process.exit(3); } return r; };

const plan = JSON.parse(fs.readFileSync(path.join(ROOT, '00-设计/master_plan.json'), 'utf8'));
const ROOMS = plan.rooms.map(r => {
  const xs = r.polygon.map(p => p[0]), ys = r.polygon.map(p => p[1]);
  return { ...r, bb: [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)] };
});
const levelOf = z => (z < 4.77 ? 'F1' : z < 9.15 ? 'F2' : 'RF');
const LV = { F1: 0, F2: 1, RF: 2 };
const SHELL = new Set(['SHELL_A', 'SHELL_B']);
const INSIDE = new Set(['F1A', 'F1B', 'F1C', 'F2L', 'F2RA', 'F2RB', 'KID', 'ATR', 'RAIN', 'ROOF']);
const OUTDOOR = { SITE_A: 'out_s', SITE_B: 'out_s', PLAY: 'out_w', SITE_C: 'out_n', ZOO: 'out_nw' };

function inPoly(x, y, P) {
  let c = false;
  for (let i = 0, j = P.length - 1; i < P.length; j = i++) {
    const [xi, yi] = P[i], [xj, yj] = P[j];
    if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) c = !c;
  }
  return c;
}
function distPoly(x, y, P) {
  if (inPoly(x, y, P)) return 0;
  let best = Infinity;
  for (let i = 0, j = P.length - 1; i < P.length; j = i++) {
    const [ax, ay] = P[j], [bx, by] = P[i];
    const dx = bx - ax, dy = by - ay, L2 = dx * dx + dy * dy || 1e-12;
    const t = Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / L2));
    best = Math.min(best, Math.hypot(x - ax - t * dx, y - ay - t * dy));
  }
  return best;
}
const roomAt = (x, y, lv) => ROOMS.find(r => r.level === lv && x >= r.bb[0] && x <= r.bb[2] && y >= r.bb[1] && y <= r.bb[3] && inPoly(x, y, r.polygon));

// 室内块：按本块自己的间归
const OWN = ROOMS.filter(r => r.module === blk);
function ownRoom(X, Y, Z) {
  const lv = levelOf(Z);
  const hit = OWN.filter(r => inPoly(X, Y, r.polygon));
  if (hit.length) {
    hit.sort((a, b) => Math.abs(LV[a.level] - LV[lv]) - Math.abs(LV[b.level] - LV[lv]));
    return { room: hit[0].id, how: hit[0].level === lv ? '在间里' : '在间里（跨层）' };
  }
  let best = null, bd = Infinity;
  for (const r of OWN) {
    const d = distPoly(X, Y, r.polygon) + 3 * Math.abs(LV[r.level] - LV[lv]);
    if (d < bd) { bd = d; best = r; }
  }
  return { room: best ? best.id : null, how: `最近的间（离 ${bd.toFixed(2)}）` };
}

// ---------- 矩阵 ----------
function mul(a, b) { const o = new Array(16); for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) { let s = 0; for (let k = 0; k < 4; k++) s += a[k * 4 + j] * b[i * 4 + k]; o[i * 4 + j] = s; } return o; }
function trs(t, r, s) {
  t = t || [0, 0, 0]; r = r || [0, 0, 0, 1]; s = s || [1, 1, 1];
  const [x, y, z, w] = r, xx = x * x, yy = y * y, zz = z * z, xy = x * y, xz = x * z, yz = y * z, wx = w * x, wy = w * y, wz = w * z;
  return [(1 - 2 * (yy + zz)) * s[0], 2 * (xy + wz) * s[0], 2 * (xz - wy) * s[0], 0, 2 * (xy - wz) * s[1], (1 - 2 * (xx + zz)) * s[1], 2 * (yz + wx) * s[1], 0,
    2 * (xz + wy) * s[2], 2 * (yz - wx) * s[2], (1 - 2 * (xx + yy)) * s[2], 0, t[0], t[1], t[2], 1];
}
const xf = (M, x, y, z) => [M[0] * x + M[4] * y + M[8] * z + M[12], M[1] * x + M[5] * y + M[9] * z + M[13], M[2] * x + M[6] * y + M[10] * z + M[14]];
function normalMat(M) { // 3×3 逆转置（行主序返回）
  const a = M[0], b = M[4], c = M[8], d = M[1], e = M[5], f = M[9], g = M[2], h = M[6], i = M[10];
  const A = e * i - f * h, B = -(d * i - f * g), C = d * h - e * g, D = -(b * i - c * h), E = a * i - c * g, F = -(a * h - b * g), G = b * f - c * e, H = -(a * f - c * d), I = a * e - b * d;
  const det = a * A + b * B + c * C;
  return { m: [A, B, C, D, E, F, G, H, I], det }; // 逆转置 = 余子式 / det，方向够用，后面再归一
}
function instMats(node, W) {
  const inst = node.getExtension('EXT_mesh_gpu_instancing');
  if (!inst) return null;
  const T = inst.getAttribute('TRANSLATION'), R = inst.getAttribute('ROTATION'), S = inst.getAttribute('SCALE');
  const n = (T || R || S).getCount(); const out = [];
  for (let k = 0; k < n; k++) out.push(mul(W, trs(T && T.getElement(k, []), R && R.getElement(k, []), S && S.getElement(k, []))));
  return out;
}
function meshLocalBB(mesh) {
  const bb = [Infinity, Infinity, Infinity, -Infinity, -Infinity, -Infinity];
  for (const p of mesh.listPrimitives()) {
    const P = p.getAttribute('POSITION'); if (!P) continue;
    const mn = P.getMin([]), mx = P.getMax([]);
    for (let k = 0; k < 3; k++) { bb[k] = Math.min(bb[k], mn[k]); bb[k + 3] = Math.max(bb[k + 3], mx[k]); }
  }
  return bb;
}
function worldCenter(M, bb) { // 返回项目坐标中心
  const pts = [];
  for (const x of [bb[0], bb[3]]) for (const y of [bb[1], bb[4]]) for (const z of [bb[2], bb[5]]) pts.push(xf(M, x, y, z));
  const g = [0, 1, 2].map(k => (Math.min(...pts.map(p => p[k])) + Math.max(...pts.map(p => p[k]))) / 2);
  return [g[0], -g[2], g[1]];
}

// ---------- 读 ----------
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS);
const doc = await io.read(SRC);
const root = doc.getRoot();
log('读入', SRC, '节点', root.listNodes().length, '内存 GiB', guard('读入').toFixed(2));

// 改名：先在原文件里改，所有包共用
const renames = [];
{
  const seen = new Map();
  for (const n of root.listNodes()) {
    const old = n.getName() || 'node';
    // 约定第 1 版第 5 节的固定名网页按名字找，不加前缀（v2 第一节说固定名照旧）
    const fixed = /^(ELEV_CAB|ELEV_DOOR_[LR]|COASTER_CAR_\d+|COASTER_TRACK|ANIM_[^_]+_[^_]+_\d+|GATE_LEAF_[LR]|FOUNTAIN_BASIN_WATER|POOL_WATER|FISHPOOL_WATER|KOI_WATER)$/.test(old);
    let nm = fixed || old.startsWith(blk + '_') ? old : `${blk}_${old}`;
    const c = (seen.get(nm) || 0) + 1; seen.set(nm, c);
    if (c > 1) nm = `${nm}_${c}`;
    if (nm !== old) { renames.push([old, nm]); n.setName(nm); }
  }
}

// 每个节点自己的内容归哪个包：own[i] = Set(包)；实例按包分：instPkg[i] = [包...]；网格包 meshPkg[i]；灯 lightPkg[i]
const nodes = root.listNodes();
const idx = new Map(nodes.map((n, i) => [n, i]));
const own = nodes.map(() => new Set());
const meshPkg = new Array(nodes.length).fill(null), lightPkg = new Array(nodes.length).fill(null), instPkg = new Array(nodes.length).fill(null);
const how = {};
const newNodes = new Map(); // 外壳：包 -> [新节点]
let shellStats = null;

function pkgOfPoint(X, Y, Z) {
  if (INSIDE.has(blk)) { const r = ownRoom(X, Y, Z); how[r.how] = (how[r.how] || 0) + 1; return 'furn_' + r.room; }
  if (blk === 'FTN' && tier === 'm') return Y < 0 ? 'out_ks' : 'out_kn'; // 手机远粗近细：新喷泉单独成包，走近才下；远处看的粗件在 合装/粗件/
  if (blk === 'FTN') return Y < 0 ? 'out_s' : 'out_n';
  return OUTDOOR[blk];
}

const colliders = []; // extras.role=collider 的碰撞代理件（ATR 27 件，材质「碰撞体_ATR」底色 1,0,1）：不进任何显示包，只该在碰撞版
if (!SHELL.has(blk)) {
  for (const n of nodes) {
    const i = idx.get(n); const W = n.getWorldMatrix();
    if ((n.getExtras() || {}).role === 'collider') { colliders.push(n.getName()); continue; }
    const m = n.getMesh();
    if (m) {
      const skin = n.getSkin();
      if (skin) { // 带骨骼：按骨骼位置平均
        const js = skin.listJoints(); const c = [0, 0, 0];
        for (const j of js) { const t = j.getWorldMatrix(); c[0] += t[12]; c[1] += t[13]; c[2] += t[14]; }
        const g = c.map(v => v / Math.max(1, js.length));
        const p = pkgOfPoint(g[0], -g[2], g[1]); meshPkg[i] = p; own[i].add(p);
        for (const j of js) own[idx.get(j)].add(p);
        const sk = skin.getSkeleton(); if (sk) own[idx.get(sk)].add(p);
      } else {
        const bb = meshLocalBB(m); const IM = instMats(n, W);
        if (IM) { instPkg[i] = IM.map(M => pkgOfPoint(...worldCenter(M, bb))); instPkg[i].forEach(p => own[i].add(p)); }
        else { const p = pkgOfPoint(...worldCenter(W, bb)); meshPkg[i] = p; own[i].add(p); }
      }
    }
    if (n.getExtension('KHR_lights_punctual')) { const p = pkgOfPoint(W[12], -W[14], W[13]); lightPkg[i] = p; own[i].add(p); }
    if (!m && !n.getExtension('KHR_lights_punctual') && n.listChildren().length === 0 && Object.keys(n.getExtras() || {}).length) {
      own[i].add(pkgOfPoint(W[12], -W[14], W[13])); // 带 extras 的空点（标签、锚点）
    }
  }
} else {
  // ---------- 外壳切间 ----------
  const scene = root.listScenes()[0]; const buf = root.listBuffers()[0];
  const EDGES = { F1: [], F2: [], RF: [] };
  { const key = new Set();
    for (const r of ROOMS) for (let i = 0; i < r.polygon.length; i++) {
      const a = r.polygon[i], b = r.polygon[(i + 1) % r.polygon.length];
      const k = [r.level, ...[a, b].sort((p, q) => p[0] - q[0] || p[1] - q[1]).flat().map(v => v.toFixed(3))].join(',');
      if (key.has(k)) continue; key.add(k);
      const L = Math.hypot(b[0] - a[0], b[1] - a[1]); if (L < 1e-6) continue;
      EDGES[r.level].push({ ax: a[0], ay: a[1], nx: -(b[1] - a[1]) / L, ny: (b[0] - a[0]) / L, bb: [Math.min(a[0], b[0]) - 0.02, Math.min(a[1], b[1]) - 0.02, Math.max(a[0], b[0]) + 0.02, Math.max(a[1], b[1]) + 0.02] });
    } }
  const ZC = [4.77, 9.15, 12.2]; const LVZ = { F1: [-99, 4.77], F2: [4.77, 9.15], RF: [9.15, 99] };
  const kidTower = ROOMS.find(r => r.id === 'F2_KID_TOWER');
  // 孩子塔楼的秘密基地在 9.15–12.1，屋顶层这一段也要按塔边线切
  if (kidTower) for (let i = 0; i < kidTower.polygon.length; i++) {
    const a = kidTower.polygon[i], b = kidTower.polygon[(i + 1) % kidTower.polygon.length];
    const L = Math.hypot(b[0] - a[0], b[1] - a[1]); if (L < 1e-6) continue;
    EDGES.RF.push({ ax: a[0], ay: a[1], nx: -(b[1] - a[1]) / L, ny: (b[0] - a[0]) / L, bb: [Math.min(a[0], b[0]) - 0.02, Math.min(a[1], b[1]) - 0.02, Math.max(a[0], b[0]) + 0.02, Math.max(a[1], b[1]) + 0.02] });
  }
  const acc = new Map(); // 包|材质序号 -> {mat, v:[]}  v: 每顶点 10 个数 gx gy gz nx ny nz u v u1 v1
  const matId = new Map(); let hasUV1 = false;
  let nTri = 0, nOut = 0, nSplit = 0;
  const lerp = (A, B, t) => A.map((v, k) => v + (B[k] - v) * t);
  function splitBy(tri, s) { // tri: 3 个顶点；s: 3 个有符号距离。返回 [正侧三角..., 负侧三角...]
    const pos = [], neg = [];
    for (let k = 0; k < 3; k++) {
      const a = tri[k], b = tri[(k + 1) % 3], sa = s[k], sb = s[(k + 1) % 3];
      if (sa >= 0) pos.push(a); if (sa <= 0) neg.push(a);
      if ((sa > 0 && sb < 0) || (sa < 0 && sb > 0)) { const v = lerp(a, b, sa / (sa - sb)); pos.push(v); neg.push(v); }
    }
    const fan = P => { const o = []; for (let k = 1; k + 1 < P.length; k++) o.push([P[0], P[k], P[k + 1]]); return o; };
    return [...fan(pos), ...fan(neg)];
  }
  function emit(tri, mat) {
    // 面法线（项目坐标）
    const P = tri.map(v => [v[0], -v[2], v[1]]);
    const u = [P[1][0] - P[0][0], P[1][1] - P[0][1], P[1][2] - P[0][2]], w = [P[2][0] - P[0][0], P[2][1] - P[0][1], P[2][2] - P[0][2]];
    const n = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]];
    const L = Math.hypot(...n); if (L < 1e-12) return;
    const c = [0, 1, 2].map(k => (P[0][k] + P[1][k] + P[2][k]) / 3);
    const q = c.map((v, k) => v + n[k] / L * 0.05);
    const lv = levelOf(q[2]);
    let r = roomAt(q[0], q[1], lv);
    if (!r && lv === 'RF' && q[2] < 12.2 && kidTower && inPoly(q[0], q[1], kidTower.polygon)) r = kidTower;
    const pkg = r ? 'shell_' + r.id : 'facade';
    if (!r) nOut++;
    const key = pkg + '|' + matId.get(mat);
    if (!acc.has(key)) acc.set(key, { pkg, mat, v: [] });
    const a = acc.get(key).v; for (const v of tri) for (let k = 0; k < 10; k++) a.push(v[k]);
  }
  function proc(tri, mat, depth) {
    if (depth > 60) { emit(tri, mat); return; }
    const Z = tri.map(v => v[1]);
    for (const zc of ZC) {
      const s = Z.map(z => z - zc);
      if (Math.min(...s) < -1e-4 && Math.max(...s) > 1e-4) { nSplit++; for (const t of splitBy(tri, s)) proc(t, mat, depth + 1); return; }
    }
    const X = tri.map(v => v[0]), Y = tri.map(v => -v[2]);
    const bb = [Math.min(...X), Math.min(...Y), Math.max(...X), Math.max(...Y)];
    const zm = (Math.min(...Z) + Math.max(...Z)) / 2;
    for (const lv of ['F1', 'F2', 'RF']) {
      if (zm < LVZ[lv][0] - 0.3 || zm > LVZ[lv][1] + 0.3) continue;
      for (const e of EDGES[lv]) {
        if (e.bb[0] > bb[2] || e.bb[2] < bb[0] || e.bb[1] > bb[3] || e.bb[3] < bb[1]) continue;
        const s = [0, 1, 2].map(k => (X[k] - e.ax) * e.nx + (Y[k] - e.ay) * e.ny);
        if (Math.min(...s) < -1e-4 && Math.max(...s) > 1e-4) { nSplit++; for (const t of splitBy(tri, s)) proc(t, mat, depth + 1); return; }
      }
    }
    emit(tri, mat);
  }
  const keepWhole = [];
  for (const n of nodes) {
    const m = n.getMesh(); if (!m) continue;
    const ex = n.getExtras() || {};
    const i = idx.get(n);
    if (ex.anim || ex.web_role || n.getSkin()) {
      const W = n.getWorldMatrix(); const c = worldCenter(W, meshLocalBB(m));
      const r = roomAt(c[0], c[1], levelOf(c[2])); const p = r ? 'shell_' + r.id : 'facade';
      meshPkg[i] = p; own[i].add(p); keepWhole.push(n); continue;
    }
    const W = n.getWorldMatrix(); const Ms = instMats(n, W) || [W];
    for (const prim of m.listPrimitives()) {
      if (prim.getMode() !== 4) continue;
      const mat = prim.getMaterial(); if (!matId.has(mat)) matId.set(mat, matId.size);
      const PA = prim.getAttribute('POSITION'), NA = prim.getAttribute('NORMAL'), U0 = prim.getAttribute('TEXCOORD_0'), U1 = prim.getAttribute('TEXCOORD_1');
      if (U1) hasUV1 = true;
      const nv = PA.getCount();
      const pos = [], nrm = [], uv0 = [], uv1 = [];
      for (let k = 0; k < nv; k++) { pos.push(PA.getElement(k, [])); nrm.push(NA ? NA.getElement(k, []) : [0, 1, 0]); uv0.push(U0 ? U0.getElement(k, []) : [0, 0]); uv1.push(U1 ? U1.getElement(k, []) : [0, 0]); }
      const I = prim.getIndices(); const ind = I ? Array.from(I.getArray()) : [...Array(nv).keys()];
      for (const M of Ms) {
        const NM = normalMat(M); const flip = NM.det < 0;
        const V = pos.map((p, k) => {
          const g = xf(M, ...p); const q = nrm[k], m3 = NM.m;
          let nx = m3[0] * q[0] + m3[1] * q[1] + m3[2] * q[2], ny = m3[3] * q[0] + m3[4] * q[1] + m3[5] * q[2], nz = m3[6] * q[0] + m3[7] * q[1] + m3[8] * q[2];
          if (NM.det < 0) { nx = -nx; ny = -ny; nz = -nz; }
          const L = Math.hypot(nx, ny, nz) || 1;
          return [g[0], g[1], g[2], nx / L, ny / L, nz / L, uv0[k][0], uv0[k][1], uv1[k][0], uv1[k][1]];
        });
        for (let t = 0; t + 2 < ind.length; t += 3) {
          nTri++;
          const tri = flip ? [V[ind[t]], V[ind[t + 2]], V[ind[t + 1]]] : [V[ind[t]], V[ind[t + 1]], V[ind[t + 2]]];
          proc(tri, mat, 0);
        }
      }
    }
  }
  guard('切间');
  // 建新节点
  for (const { pkg, mat, v } of acc.values()) {
    const nv = v.length / 10;
    const P = new Float32Array(nv * 3), N = new Float32Array(nv * 3), U = new Float32Array(nv * 2), U1 = hasUV1 ? new Float32Array(nv * 2) : null;
    for (let k = 0; k < nv; k++) {
      P.set([v[10 * k], v[10 * k + 1], v[10 * k + 2]], 3 * k); N.set([v[10 * k + 3], v[10 * k + 4], v[10 * k + 5]], 3 * k);
      U.set([v[10 * k + 6], v[10 * k + 7]], 2 * k); if (U1) U1.set([v[10 * k + 8], v[10 * k + 9]], 2 * k);
    }
    const prim = doc.createPrimitive()
      .setAttribute('POSITION', doc.createAccessor().setType('VEC3').setArray(P).setBuffer(buf))
      .setAttribute('NORMAL', doc.createAccessor().setType('VEC3').setArray(N).setBuffer(buf))
      .setAttribute('TEXCOORD_0', doc.createAccessor().setType('VEC2').setArray(U).setBuffer(buf))
      .setMaterial(mat);
    if (U1) prim.setAttribute('TEXCOORD_1', doc.createAccessor().setType('VEC2').setArray(U1).setBuffer(buf));
    const mname = mat ? mat.getName() : '无材质';
    const node = doc.createNode(`${blk}_${pkg}_${mname}`).setMesh(doc.createMesh(`${blk}_${pkg}_${mname}`).addPrimitive(prim))
      .setExtras({ module: blk, x_part: pkg.startsWith('shell_') ? 'shell' : 'facade', room: pkg.startsWith('shell_') ? pkg.slice(6) : null });
    scene.addChild(node);
    if (!newNodes.has(pkg)) newNodes.set(pkg, []);
    newNodes.get(pkg).push(node);
  }
  shellStats = { 原三角: nTri, 切开次数: nSplit, 归外立面三角: nOut, 包数: newNodes.size, 整件保留: keepWhole.length };
  log('切间', JSON.stringify(shellStats));
}

// 把新节点也编进 own
const allNodes = root.listNodes();
const idx2 = new Map(allNodes.map((n, i) => [n, i]));
const own2 = allNodes.map((n, i) => (i < own.length ? own[i] : new Set()));
for (const [pkg, arr] of newNodes) for (const n of arr) own2[idx2.get(n)].add(pkg);
// 自下而上并：sub[i] = 子树里有哪些包
const sub = allNodes.map(() => null);
function subOf(n) {
  const i = idx2.get(n); if (sub[i]) return sub[i];
  const s = new Set(own2[i]); for (const c of n.listChildren()) for (const p of subOf(c)) s.add(p);
  sub[i] = s; return s;
}
allNodes.forEach(subOf);
const pkgs = new Set(); for (const s of own2) for (const p of s) pkgs.add(p);
log('包', pkgs.size, [...pkgs].sort().join(' '));

// ---------- 每包：拷一份、删不归它的、写出 ----------
const manifest = { 块: blk, 档: tier, 源: path.relative(ROOT, SRC), 外壳切间: shellStats, 室内归间方式: how, 碰撞件不进显示包: colliders, 包: {} };
for (const pkg of [...pkgs].sort()) {
  if (ONLY && !ONLY.has(pkg)) continue;
  const c = cloneDocument(doc);
  const cn = c.getRoot().listNodes();
  if (cn.length !== allNodes.length) throw new Error('拷贝后节点数对不上');
  const drop = [];
  for (let i = 0; i < cn.length; i++) {
    const n = cn[i];
    if (!sub[i].has(pkg)) { drop.push(n); continue; }
    if (n.getMesh()) {
      if (instPkg[i]) {
        const keep = instPkg[i].map((p, k) => (p === pkg ? k : -1)).filter(k => k >= 0);
        const inst = n.getExtension('EXT_mesh_gpu_instancing');
        if (!keep.length) { n.setMesh(null); n.setExtension('EXT_mesh_gpu_instancing', null); }
        else if (keep.length < instPkg[i].length) {
          for (const sem of inst.listSemantics()) {
            const A = inst.getAttribute(sem); const es = A.getElementSize();
            const arr = new Float32Array(keep.length * es); keep.forEach((k, j) => arr.set(A.getElement(k, []), j * es));
            inst.setAttribute(sem, c.createAccessor().setType(A.getType()).setArray(arr).setBuffer(A.getBuffer()));
          }
        }
      } else if (i < own.length && meshPkg[i] !== pkg) { // 原节点：网格不归这个包（外壳原网格都已换成切好的新节点）
        n.setMesh(null); n.setSkin(null); n.setExtension('EXT_mesh_gpu_instancing', null);
      }
    }
    if (n.getExtension('KHR_lights_punctual') && lightPkg[i] !== pkg) n.setExtension('KHR_lights_punctual', null);
  }
  for (const n of drop) n.dispose();
  for (const a of c.getRoot().listAnimations()) {
    for (const ch of a.listChannels()) if (!ch.getTargetNode()) ch.dispose();
    if (!a.listChannels().length) a.dispose();
  }
  await c.transform(prune({ keepLeaves: true, keepAttributes: true, keepIndices: true, keepSolidTextures: true }));
  let tris = 0, meshes = 0;
  for (const n of c.getRoot().listNodes()) {
    const m = n.getMesh(); if (!m) continue; meshes++;
    const inst = n.getExtension('EXT_mesh_gpu_instancing'); const k = inst ? inst.listSemantics().length ? inst.getAttribute(inst.listSemantics()[0]).getCount() : 1 : 1;
    for (const p of m.listPrimitives()) tris += k * ((p.getIndices() ? p.getIndices().getCount() : p.getAttribute('POSITION').getCount()) / 3);
  }
  const dir = path.join(OUT, '块件', pkg); fs.mkdirSync(dir, { recursive: true });
  const f = path.join(dir, `${blk}.${tier}.glb`);
  await io.write(f + '.tmp.glb', c); fs.renameSync(f + '.tmp.glb', f);
  manifest.包[pkg] = { 文件: path.relative(ROOT, f), 网格节点: meshes, 三角: Math.round(tris), 字节: fs.statSync(f).size };
  c.dispose && c.dispose();
  guard(pkg);
}
fs.mkdirSync(path.join(OUT, '清单'), { recursive: true }); fs.mkdirSync(path.join(OUT, '改名'), { recursive: true });
fs.writeFileSync(path.join(OUT, '清单', `${blk}.${tier}.json`), JSON.stringify(manifest, null, 1));
fs.writeFileSync(path.join(OUT, '改名', `${blk}.${tier}.json`), JSON.stringify(renames, null, 0));
log('写完', Object.keys(manifest.包).length, '包，内存 GiB', guard('完').toFixed(2));
