// 合装：按现盘各块桌面 glb 重算每件的世界包围盒（项目坐标），给 碰撞.mjs 用。
// 不碰第一段的 合装/检查/glb物体.json（那是第一段的证据），写到 合装/导出/件包围盒.json，格式一样。
// 带骨骼的件跳过（位置由骨骼定）。实例逐份算。用法：nice -n 10 node 盒子.mjs
import fs from 'node:fs';
import path from 'node:path';
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';

const ROOT = (process.env.CASTLE_ROOT || decodeURIComponent(new URL('../..', import.meta.url).pathname).replace(/\/$/, ''));
const BLOCKS = 'SHELL_A SHELL_B SITE_A SITE_B SITE_C ZOO ROOF RAIN F2L F2RA F2RB ATR F1A F1B F1C FTN KID PLAY'.split(' ');
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS);
function mul(a, b) { const o = new Array(16); for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) { let s = 0; for (let k = 0; k < 4; k++) s += a[k * 4 + j] * b[i * 4 + k]; o[i * 4 + j] = s; } return o; }
function trs(t, r, s) {
  t = t || [0, 0, 0]; r = r || [0, 0, 0, 1]; s = s || [1, 1, 1];
  const [x, y, z, w] = r, xx = x * x, yy = y * y, zz = z * z, xy = x * y, xz = x * z, yz = y * z, wx = w * x, wy = w * y, wz = w * z;
  return [(1 - 2 * (yy + zz)) * s[0], 2 * (xy + wz) * s[0], 2 * (xz - wy) * s[0], 0, 2 * (xy - wz) * s[1], (1 - 2 * (xx + zz)) * s[1], 2 * (yz + wx) * s[1], 0,
    2 * (xz + wy) * s[2], 2 * (yz - wx) * s[2], (1 - 2 * (xx + yy)) * s[2], 0, t[0], t[1], t[2], 1];
}
const INSIDE = new Set(['F1A', 'F1B', 'F1C', 'F2L', 'F2RA', 'F2RB', 'KID', 'ATR', 'RAIN', 'ROOF']);
const 室外分片 = new Set(['PLAY', 'ZOO', 'SITE_A']); // 圈形围栏、棚子、谷仓、篱笆：外框会把里面整个封死
// 室内的大件（并料的、占地大的、门框拱门这类中间空的）不能拿一个大外框去挡人，会把整间房或门洞堵死。
// 按连在一起的面分成一片一片：小片、实心盒用自己的外框；大而空的用真三角。给 碰撞.mjs 用。
function pieces(m, M) {
  const V = [], T = [], par = [], key = new Map();
  const find = i => { while (par[i] !== i) i = par[i] = par[par[i]]; return i; };
  for (const p of m.listPrimitives()) {
    if (p.getMode() !== 4) continue;
    const A = p.getAttribute('POSITION'); if (!A) continue; const n = A.getCount(), id = new Array(n), e = [];
    for (let i = 0; i < n; i++) {
      A.getElement(i, e); const g = [M[0] * e[0] + M[4] * e[1] + M[8] * e[2] + M[12], M[1] * e[0] + M[5] * e[1] + M[9] * e[2] + M[13], M[2] * e[0] + M[6] * e[1] + M[10] * e[2] + M[14]];
      const P = [g[0], -g[2], g[1]], k = P.map(v => Math.round(v * 1000)).join(',');
      if (!key.has(k)) { key.set(k, V.length); par.push(V.length); V.push(P); } id[i] = key.get(k);
    }
    const I = p.getIndices(), c = I ? I.getCount() : n;
    for (let i = 0; i + 2 < c; i += 3) { const t = [0, 1, 2].map(k => id[I ? I.getScalar(i + k) : i + k]); T.push(t); const a = find(t[0]); par[find(t[1])] = a; par[find(t[2])] = find(a); }
  }
  const G = new Map();
  for (const t of T) { const r = find(t[0]); let g = G.get(r); if (!g) G.set(r, g = { bb: [1e9, 1e9, 1e9, -1e9, -1e9, -1e9], t: [] }); g.t.push(t); for (const i of t) for (let q = 0; q < 3; q++) { g.bb[q] = Math.min(g.bb[q], V[i][q]); g.bb[q + 3] = Math.max(g.bb[q + 3], V[i][q]); } }
  const dim = b => [b[3] - b[0], b[4] - b[1], b[5] - b[2]], r3 = v => +v.toFixed(3), big = [], small = [];
  for (const g of G.values()) { const d = dim(g.bb).sort((x, y) => y - x); (g.t.length > 12 && d[1] > 0.5 ? big : small).push(g); }
  // 小片：挨着的并成一个盒，并完不许明显变胖
  const S = small.map(g => g.bb), vol = b => dim(b).reduce((x, y) => x * Math.max(y, 0.03), 1);
  S.sort((a, b) => a[0] - b[0]);
  for (let again = S.length < 6000; again;) { again = false; for (let i = 0; i < S.length; i++) for (let j = i + 1; j < S.length && S[j][0] < S[i][3] + 0.06;) { const a = S[i], b = S[j];
    if (b[1] < a[4] + 0.06 && b[4] > a[1] - 0.06 && b[2] < a[5] + 0.06 && b[5] > a[2] - 0.06) { const u = [0, 1, 2].map(q => Math.min(a[q], b[q])).concat([3, 4, 5].map(q => Math.max(a[q], b[q]))); if (vol(u) <= 1.15 * (vol(a) + vol(b)) || Math.max(...dim(u)) < 0.35) { S[i] = u; S.splice(j, 1); again = true; continue; } } j++; } S.sort((a, b) => a[0] - b[0]); }
  return S.map(b => ({ bb: b.map(r3) })).concat(big.map(g => ({ bb: g.bb.map(r3), 真: g.t.flatMap(t => t.flatMap(i => V[i].map(r3))) })));
}
const out = [];
for (const blk of BLOCKS) {
  const doc = await io.read(path.join(ROOT, 'blender/out', blk + '.glb'));
  for (const n of doc.getRoot().listNodes()) {
    const m = n.getMesh(); if (!m || n.getSkin()) continue;
    const lb = [Infinity, Infinity, Infinity, -Infinity, -Infinity, -Infinity]; let tris = 0;
    for (const p of m.listPrimitives()) {
      const A = p.getAttribute('POSITION'); if (!A) continue; const a = A.getMin([]), b = A.getMax([]);
      for (let k = 0; k < 3; k++) { lb[k] = Math.min(lb[k], a[k]); lb[k + 3] = Math.max(lb[k + 3], b[k]); }
      tris += (p.getIndices() ? p.getIndices().getCount() : A.getCount()) / 3;
    }
    const W = n.getWorldMatrix(); const inst = n.getExtension('EXT_mesh_gpu_instancing');
    let Ms = [W];
    if (inst) {
      const T = inst.getAttribute('TRANSLATION'), R = inst.getAttribute('ROTATION'), S = inst.getAttribute('SCALE');
      const c = (T || R || S).getCount(); Ms = [];
      for (let k = 0; k < c; k++) Ms.push(mul(W, trs(T && T.getElement(k, []), R && R.getElement(k, []), S && S.getElement(k, []))));
    }
    Ms.forEach((M, k) => {
      const bb = [Infinity, Infinity, Infinity, -Infinity, -Infinity, -Infinity];
      for (const x of [lb[0], lb[3]]) for (const y of [lb[1], lb[4]]) for (const z of [lb[2], lb[5]]) {
        const g = [M[0] * x + M[4] * y + M[8] * z + M[12], M[1] * x + M[5] * y + M[9] * z + M[13], M[2] * x + M[6] * y + M[10] * z + M[14]];
        const P = [g[0], -g[2], g[1]];
        for (let q = 0; q < 3; q++) { bb[q] = Math.min(bb[q], P[q]); bb[q + 3] = Math.max(bb[q + 3], P[q]); }
      }
      const o = { 块: blk, 名: n.getName() + (inst ? `#${k}` : ''), 节点: n.getName(), 网格: m.getName(), 三角: Math.round(tris), bb: bb.map(v => +v.toFixed(3)) };
      const w = bb[3] - bb[0], h = bb[4] - bb[1], z = bb[5] - bb[2];
      if (INSIDE.has(blk) && tris > 12 && (/合并/.test(o.名) || (w > 0.8 && h > 0.8) || (z > 1.9 && Math.max(w, h) > 0.9))) o.片 = pieces(m, M);
      else if (室外分片.has(blk) && tris > 12 && tris < 40000 && Math.max(w, h) > 1.2) o.片 = pieces(m, M);
      out.push(o);
    });
  }
}
const f = path.join(ROOT, '合装/导出/件包围盒.json');
fs.writeFileSync(f + '.tmp', JSON.stringify(out)); fs.renameSync(f + '.tmp', f);
console.log('件', out.length);
