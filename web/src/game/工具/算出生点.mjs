// 八个人同时进来，各站各的：在落点附近的路上找八个位置，脚下是平路，离花坛、长椅、别的人都够远。
// 用法：node src/game/工具/算出生点.mjs          核 数据/出生点.json，有一个不合格就退 1
//       node src/game/工具/算出生点.mjs 找        重新找一遍，写出 数据/出生点.json.new
import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url'; import { ColWorld } from '../碰撞.js'; import { Body, inPoly } from '../身体.js';
const D = path.join(path.dirname(fileURLToPath(import.meta.url)), '../数据'), COL = process.argv.find((a) => a.startsWith('col='))?.slice(4) || 'world-col', bin = fs.readFileSync(path.join(D, COL + '.bin')), meta = JSON.parse(fs.readFileSync(path.join(D, COL + '.json'), 'utf8'));
const w = new ColWorld(bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.length)); w.floorUnder(meta.waters, inPoly);
const BODY = 0.36, GAP = 0.6, C = [0, 66];
/** 脚下多高、一圈里最高最低差多少、最近的东西离身子边上多远 */
function look(x, z, max = 2.5) {
  if (w.deepest(x, 1.2, z, Math.min(BODY + max, 1))) return null; // 先粗看一眼：身边一米就有高的东西，不用细量
  const h0 = w.down(x, 1.5, z, 3); if (!h0) return null; const h = { y: h0.y }; /* down() 每次回同一个盒子，先抄下来 */ let lo = 0, hi = 0, near = max;
  for (let r = 0.12; r <= BODY + max; r += r < 0.5 ? 0.12 : 0.2) for (let i = 0, n = Math.ceil(r * 14); i < n; i++) { const a = (i / n) * Math.PI * 2, q = w.down(x + Math.cos(a) * r, 2.6, z + Math.sin(a) * r, 4), d = q ? q.y - h.y : -9; if (r <= BODY + 0.12) { lo = Math.min(lo, d); hi = Math.max(hi, d); } if (Math.abs(d) > 0.06) near = Math.min(near, r - BODY); }
  let R = 0.1; while (R < BODY + max && !w.deepest(x, h.y + R + 0.12, z, R)) R += 0.05; near = Math.min(near, R - BODY); return { y: h.y, lo, hi, near };
}
/** 真的身体放下去站两秒，看脚停在多高、挪没挪 */
function stand(x, z) { const b = new Body(w, { x, y: 1, z }); b.waters = meta.waters; b.place(x, 0.4, z, Math.PI); for (let i = 0; i < 120; i++) b.step({ x: 0, z: 0, jump: false, dive: false, jumpHeld: false, roll: false }); return { y: b.y, off: Math.hypot(b.x - x, b.z - z), ok: b.ground }; }
if (process.argv[2] === '找') {
  const row = []; for (let x = -6; x <= 6.01; x += 0.5) { const q = look(x, 66, 1.2); row.push(`${x}:${q ? q.y.toFixed(2) + '/' + q.near.toFixed(1) : '空'}`); } console.log('横着看 z=66（高/离东西多远）', row.join(' '));
  const good = []; for (let x = -4.8; x <= 4.81; x += 0.3) for (const z of [64.2, 66, 67.8, 69.6]) { const q = look(x, z, 0.75); if (q && q.near >= GAP + 0.05 && q.hi - q.lo < 0.03) good.push([+x.toFixed(2), +z.toFixed(2), q]); }
  const has = (x, z) => good.find((p) => Math.hypot(p[0] - x, p[1] - z) < 0.2), xs = good.map((p) => p[0]); console.log('能站的格子', good.length, '最左', Math.min(...xs), '最右', Math.max(...xs));
  const W = Math.min(-Math.min(...xs), Math.max(...xs)), step = Math.min(1.6, (W * 2) / 3); let out = []; // 两排，一排四个，前后错开半格，后面的人也看得见城堡
  for (const [n, z] of [[4, C[1]], [4, C[1] + 1.8]]) for (let i = 0; i < n; i++) { const x = (i - 1.5) * step + (z > C[1] ? 0 : 0), p = has(x, z); if (p) out.push([p[0], p[1]]); }
  if (out.length < 8) { out = []; const sort = good.slice().sort((a, b) => Math.hypot(a[0] - C[0], a[1] - C[1]) - Math.hypot(b[0] - C[0], b[1] - C[1])); for (const p of sort) { if (out.length < 8 && out.every((q) => Math.hypot(q[0] - p[0], q[1] - p[1]) >= BODY * 2 + GAP + 0.05)) out.push([p[0], p[1]]); } }
  out.sort((a, b) => Math.hypot(a[0] - C[0], a[1] - C[1]) - Math.hypot(b[0] - C[0], b[1] - C[1])); fs.writeFileSync(path.join(D, '出生点.json.new'), JSON.stringify({ 说明: '八个人同时进来站哪：three 坐标 [x, z]，脸都朝城堡。由 工具/算出生点.mjs 算', at: out })); console.log('找到', out.length, JSON.stringify(out));
}
const f = [path.join(D, '出生点.json.new'), path.join(D, '出生点.json')].find((p) => fs.existsSync(p)), P = JSON.parse(fs.readFileSync(f, 'utf8')).at; let bad = P.length < 8 ? 1 : 0; console.log('核', path.basename(f), '| 第几个 | 项目坐标 x, y | 脚下高 | 路平不平 | 离最近的东西 | 离最近的人 |');
P.forEach(([x, z], i) => { const q = look(x, z), s = stand(x, z), man = Math.min(...P.filter((_, k) => k !== i).map((p) => Math.hypot(p[0] - x, p[1] - z))) - BODY * 2, ok = q && q.near >= GAP && q.hi - q.lo < 0.03 && Math.abs(s.y - q.y) < 0.03 && s.off < 0.02 && s.ok && man >= GAP; if (!ok) bad++; console.log(`| ${i + 1} | ${x.toFixed(2)}, ${(-z).toFixed(2)} | ${s.y.toFixed(2)} | 差 ${((q.hi - q.lo) * 100).toFixed(1)} 厘米 | ${q.near >= 2.45 ? '2.5 米以上' : q.near.toFixed(2) + ' 米'} | ${man.toFixed(2)} 米 | ${ok ? '好' : '不行'}`); });
console.log(bad ? `${bad} 处不行` : '八个位置都好'); process.exit(bad ? 1 : 0);
