// 从各块 GLB 自动算游戏用的碰撞形状。18 块换了新模型，重跑一条命令就行：
//   cd web && nice -n 10 node src/game/工具/算碰撞.mjs
// 读：blender/out/<块>-手机.glb（没有就读 <块>.glb）、SHELL_A-碰撞.glb、SHELL_B-碰撞.glb
// 写：web/src/game/数据/world-col.bin（形状）、world-col.json（目录、门、水、统计）
// 怎么定形状：
//   外壳、地面、墙        → 三角（多的先减面，误差 ≤2 厘米）
//   实心的家具            → 柱：底面 4～8 边形 + 上下高度（盒子就是 4 边的柱）
//   中空或高低不平的大件  → 三角（双层床、沙发、凉亭、滑梯），误差 ≤3 厘米
//   花草、灯、画、水、鱼、动物、过山车、会转的 → 不挡
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { MeshoptSimplifier } from 'three/addons/libs/meshopt_simplifier.module.js';
import { readGlb, worldGeoms } from './读块.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url)), WEB = path.resolve(HERE, '../../..'), ROOT = path.resolve(WEB, '..');
const OUT = path.join(ROOT, 'blender/out'), DST = path.join(HERE, '../数据');
const ARG = Object.fromEntries(process.argv.slice(2).map((a) => a.replace(/^--/, '').split('=')));
await MeshoptSimplifier.ready;

const BLOCKS = ['ATR', 'F1A', 'F1B', 'F1C', 'F2L', 'F2RA', 'F2RB', 'KID', 'RAIN', 'ROOF', 'SITE_A', 'SITE_B', 'SITE_C', 'FTN', 'PLAY', 'ZOO'];
const INDOOR = new Set(['ATR', 'F1A', 'F1B', 'F1C', 'F2L', 'F2RA', 'F2RB', 'KID', 'RAIN', 'ROOF']);
const FLOOR = { F1: 0.15, F2: 4.95, RF: 10.35 };
// 三层以外、人站得到的高台：[名, 面高, x0, x1, z0, z1]（three 坐标，米）。没有这张表，高台上的护栏、桌椅会被当成「吊在头顶的东西」丢掉（观星台梯井护栏、望远镜、长凳都这么没的）
const HIGH = [['观星台', 18.0, -5.6, 5.6, -6.6, 2.6], ['孩子房秘密基地', 9.18, 21, 27.2, -3.6, 3.6], ['屋顶泳池接水台', 9.0, -13.3, 13.3, -27.9, -25.2]];
// 楼梯是斜的，没有一个面高：孩子房旋梯这一圈里的件都留；别处的护栏、扶手不管多高都留（中庭大楼梯外圈的玻璃栏板丢过 12 块，人从九米高掉下去）
const STEEP = [['孩子房旋梯', 24.0, 26.2, 0.5, 2.8, 7, 10]], N_RAIL = /护栏|栏杆|扶手|内沿挡边|电梯井(顶)?玻璃/, highKept = {}, cut = [];
// 减面会减没、当盒子会填实、或者总被别的规则丢掉的几件：照看得见的三角收。[块, 件名, 归哪类（F 矮家具：人过不去，镜头看得过去；T 高家具）, 至少留几个三角]
const EXACT = [['ATR', /^ATR_(穹顶玻璃|穹顶座框|排风窗(玻璃盖|座圈|竖框|顶圈))/, 'F', 1500], ['FTN', /^FTN_泳池小屋_隔墙_走道/, 'T', 400], ['F1B', /^F1B_(木桥|兔子草屋)$/, 'F', 900], ['KID', /^KID_台阶扶手$/, 'F', 600], ['SITE_A', /路灯/, 'T', 400]];
const levelOf = (y) => (y < 4.77 ? 'F1' : y < 9.6 ? 'F2' : 'RF');
const STRUCT = 0, FURN = 1, TALL = 2; // 结构（镜头也挡）、矮家具（镜头不挡）、高家具（镜头挡）

const T_SKIP = new Set(['fish', 'animal', 'butterfly', 'bird', 'coaster_car', 'water', 'fountain_water', 'light', 'lamp', 'ceiling', 'hanging', 'elevator_cab', 'elevator_door', 'clock_hand', 'pendulum', 'firefly']);
const N_SKIP = /电梯层门框条|灯|吊顶|顶角线|踢脚|窗帘|纱|帘|幔|画框|挂画|相框|镜子|镜面|砖缝|拼花缝|花瓣|花叶|叶|藤|花束|鲜花|插花|草丛|水草|蝴蝶|萤火|小鸟|鱼群|水柱|喷水|水膜|水帘|滴水|落水|白沫|涟漪|雾|粉笔|招牌字|牌字|彩旗|气球|链条槽|COASTER_|警示边|金线|嵌线|铜线|筒灯|射灯|标牌|指示|开关|插座|贴花|秋千链|花毯|花境$|花拱藤|薰衣草|lavender|瓮花|角钵花|刺绣|花纹|lamp|light|lantern|chandelier|flower|leaf|leaves|grass|orchid|fern|ivy|vine|bird|butterfly/i;
const M_SOFT = /薰衣草|菜叶卡/, M_VEG = /薰衣草|菜叶卡|胡萝卜|白萝卜|萝卜青头|包菜芯|瓜蒂绿|葵花盘|番茄/; // 料名里有前面这些字的当花草；和它长在一起的只能是后面这些菜。混着陶盆、竹架、南瓜的还是硬的
const N_PLANT = /树冠|树叶|树枝|灌木|花丛|花朵|玫瑰|绣球|薰衣草|郁金香|月季|向日葵|樱花|竹|蕨|苔|荷|睡莲|草|bush|shrub|plant|palm|monstera|banana/i;
const N_TREE = /树干|树_|_树|大树|tree|oak|birch|ash|apple|pear|maple|pine|linden/i;
const CARS = new Set(['老爷车', '小巴士', '小电车红', '小电车蓝'].map((s) => 'SITE_B_车_' + s));
const bare = (s) => s.replace(/紫藤架立柱|玫瑰园花钵|树箱|割草机|石灯笼|草地|草坪|草皮|草坡|草丘|草料|香草床|玫瑰拱箱/g, ''); // 名字里带「草」「玫瑰」其实是地、架子、花箱的
const N_FLOOR = /检修板|盖板|箱土|床土|地面|地板|地砖|地毯|草地|草坪|铺装|铺地|小路|车道|广场|平台|坡|土丘|台阶|踏步|踏面|楼板|池底|池岸|沙面|护垫|跌落区|压顶|池沿/;
// 一定留下的：名字里有这些字，或者模型里写明是墙、栏杆、地、台阶、门窗、屋顶的，不当花草、不当小东西丢掉（树屋的墙和栏杆、蝴蝶屋的玻璃墙、玫瑰园的砾石地以前都被名字里的「树」「蝴蝶」「玫瑰」害了）
const N_STAY = /树屋|观景台|栏杆|护栏|墙|门框/, N_STAY_NOT = /墙脚花|画面|墙纸|爬藤|小旗|灯|饰面/, R_STAY = new Set(['wall', 'railing', 'floor', 'stair', 'glass', 'window', 'door', 'pier', 'roof', 'gate', 'fence']);
const N_STEP = /桥面|桥板|栈道(?!.*(绳|龙骨))|踏步石|踏石|汀步|步石|踏板|踏步|台阶|软垫跑道|中心软垫/; // 脚下踩的窄条、薄板：再小再薄也当地面，不然人会陷下去、漏下去
const tame = (s) => s.replace(/蝴蝶屋|花架|花房|藤编(?!.*(坐垫|靠垫|吊灯))|紫藤架立柱|石灯笼|路灯/g, ''); // 名字里带「蝴蝶」「花」其实是房子的
const N_THROUGH = /救生圈|月洞门|门槛|门套|门楣|窗套|线脚|檐口|饰面|腰线|铰链|把手|拉手|竖条|卷草|花环|花边|裙板金框/;

const r5 = (v) => Math.max(-32767, Math.min(32767, Math.round(v * 200))); // 5 毫米一格，±163 米

// ---------- 小几何 ----------
function hull2(pts) { // 单调链凸包
  const p = pts.slice().sort((a, b) => a[0] - b[0] || a[1] - b[1]); const c = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
  const lo = [], up = []; for (const q of p) { while (lo.length > 1 && c(lo.at(-2), lo.at(-1), q) <= 0) lo.pop(); lo.push(q); } for (const q of p.reverse()) { while (up.length > 1 && c(up.at(-2), up.at(-1), q) <= 0) up.pop(); up.push(q); }
  lo.pop(); up.pop(); return lo.concat(up);
}
const area = (h) => { let a = 0; for (let i = 0; i < h.length; i++) { const p = h[i], q = h[(i + 1) % h.length]; a += p[0] * q[1] - q[0] * p[1]; } return Math.abs(a) / 2; };
function minRect(h) { // 最小面积的斜放矩形
  let best = null;
  for (let i = 0; i < h.length; i++) { const p = h[i], q = h[(i + 1) % h.length], L = Math.hypot(q[0] - p[0], q[1] - p[1]); if (L < 1e-6) continue; const ux = (q[0] - p[0]) / L, uy = (q[1] - p[1]) / L; let a0 = 1e9, a1 = -1e9, b0 = 1e9, b1 = -1e9; for (const r of h) { const a = r[0] * ux + r[1] * uy, b = -r[0] * uy + r[1] * ux; a0 = Math.min(a0, a); a1 = Math.max(a1, a); b0 = Math.min(b0, b); b1 = Math.max(b1, b); } const A = (a1 - a0) * (b1 - b0); if (!best || A < best.A) best = { A, ux, uy, a0, a1, b0, b1 }; }
  if (!best) return null; const { ux, uy, a0, a1, b0, b1 } = best; const at = (a, b) => [a * ux - b * uy, a * uy + b * ux];
  return { A: best.A, w: a1 - a0, d: b1 - b0, ux, uy, a0, a1, b0, b1, pts: [at(a0, b0), at(a1, b0), at(a1, b1), at(a0, b1)] };
}
function kgon(h, k = 8) { // 外包 k 边形
  const out = []; const dirs = Array.from({ length: k }, (_, i) => [Math.cos((i / k) * 2 * Math.PI), Math.sin((i / k) * 2 * Math.PI)]); const s = dirs.map((d) => Math.max(...h.map((p) => p[0] * d[0] + p[1] * d[1])));
  for (let i = 0; i < k; i++) { const a = dirs[i], b = dirs[(i + 1) % k], D = a[0] * b[1] - a[1] * b[0]; out.push([(s[i] * b[1] - s[(i + 1) % k] * a[1]) / D, (a[0] * s[(i + 1) % k] - b[0] * s[i]) / D]); }
  return out;
}
/** 俯看格子：每格的最高面、最低面（从三角插值取样） */
function columns(P, I, R, n) {
  const top = new Float32Array(n * n).fill(-1e9), bot = new Float32Array(n * n).fill(1e9), w = R.w || 1e-3, d = R.d || 1e-3;
  const put = (x, y, z) => { const a = x * R.ux + z * R.uy, b = -x * R.uy + z * R.ux; const i = Math.min(n - 1, Math.max(0, Math.floor(((a - R.a0) / w) * n))), j = Math.min(n - 1, Math.max(0, Math.floor(((b - R.b0) / d) * n))); const k = i * n + j; if (y > top[k]) top[k] = y; if (y < bot[k]) bot[k] = y; };
  const cell = Math.min(w, d) / n;
  for (let t = 0; t < I.length; t += 3) {
    const a = I[t] * 3, b = I[t + 1] * 3, c = I[t + 2] * 3; const e = Math.max(Math.hypot(P[a] - P[b], P[a + 2] - P[b + 2]), Math.hypot(P[c] - P[b], P[c + 2] - P[b + 2]), Math.hypot(P[a] - P[c], P[a + 2] - P[c + 2]));
    const m = Math.min(24, Math.max(1, Math.ceil(e / Math.max(cell * 0.6, 0.01))));
    for (let i = 0; i <= m; i++) for (let j = 0; j <= m - i; j++) { const u = i / m, v = j / m, s = 1 - u - v; put(P[a] * s + P[b] * u + P[c] * v, P[a + 1] * s + P[b + 1] * u + P[c + 1] * v, P[a + 2] * s + P[b + 2] * u + P[c + 2] * v); }
  }
  return { top, bot };
}
function simplify(P, I, err, target) {
  // 先按位置合并顶点，再减面
  const map = new Map(), V = [], J = new Uint32Array(I.length); for (let k = 0; k < I.length; k++) { const o = I[k] * 3, key = `${Math.round(P[o] * 500)},${Math.round(P[o + 1] * 500)},${Math.round(P[o + 2] * 500)}`; let id = map.get(key); if (id == null) { id = V.length / 3; V.push(P[o], P[o + 1], P[o + 2]); map.set(key, id); } J[k] = id; }
  let idx = J; const F = Float32Array.from(V); target = Math.max(4, Math.floor(target));
  if (J.length / 3 > target) { const [r] = MeshoptSimplifier.simplify(J, F, 3, target * 3, err, ['ErrorAbsolute']); idx = r; }
  const out = []; for (let t = 0; t < idx.length; t += 3) if (idx[t] !== idx[t + 1] && idx[t + 1] !== idx[t + 2] && idx[t] !== idx[t + 2]) out.push(idx[t], idx[t + 1], idx[t + 2]);
  return { P: F, I: out };
}

/** 减面，但洞不能被抹平：减完比一比三个方向看过去的面积，差多了就减少一点再来，还不行就用原样。观星台、门楼塔的楼梯口就是这样被抹平过的 */
const views = (P, I) => { const A = [0, 0, 0]; for (let t = 0; t < I.length; t += 3) { const a = I[t] * 3, b = I[t + 1] * 3, c = I[t + 2] * 3, ux = P[b] - P[a], uy = P[b + 1] - P[a + 1], uz = P[b + 2] - P[a + 2], vx = P[c] - P[a], vy = P[c + 1] - P[a + 1], vz = P[c + 2] - P[a + 2]; A[0] += Math.abs(uy * vz - uz * vy) / 2; A[1] += Math.abs(uz * vx - ux * vz) / 2; A[2] += Math.abs(ux * vy - uy * vx) / 2; } return A; };
const kept = { 照减: 0, 少减: 0, 原样: 0, 名单: [] };
function keepHoles(name, P, I, err, target) {
  if (/梯|坡面/.test(name)) { kept.原样++; return simplify(P, I, 0, 1e9); } const A = views(P, I); let k = 0;
  for (const m of [1, 3, 8]) { const s = simplify(P, I, err, target * m), B = views(s.P, s.I); if ([0, 1, 2].every((i) => Math.abs(A[i] - B[i]) < 0.12 + A[i] * (i === 1 ? 0.004 : 0.02))) { kept[k ? '少减' : '照减']++; if (k) kept.名单.push(`${name} ${I.length / 3}→${s.I.length / 3}`); return s; } k++; }
  const s = simplify(P, I, err / 8, I.length / 6), B = views(s.P, s.I); if (Math.abs(A[1] - B[1]) < 0.12 + A[1] * 0.004) { kept.少减++; kept.名单.push(`${name} ${I.length / 3}→${s.I.length / 3}`); return s; } kept.原样++; kept.名单.push(`${name} 原样 ${I.length / 3}`); return simplify(P, I, 0, 1e9);
}

// ---------- 收集 ----------
const tris = { [STRUCT]: { P: [], I: [] }, [FURN]: { P: [], I: [] }, [TALL]: { P: [], I: [] } }; // 各类三角
const cyl = []; // 柱
const TDOOR = new Map((JSON.parse(fs.readFileSync(path.join(DST, 'toys.json'), 'utf8')).doors || []).map((d) => [d[0], d])), isDoor = (n) => ['door', 'gate', 'gate_leaf'].includes(n.extras?.anim) || TDOOR.has(n.name); // 没写动画的门按互动表认（先跑 取互动表.mjs）
const ANIMAL = new Set(JSON.parse(fs.readFileSync(path.join(DST, 'toys.json'), 'utf8')).animals || []); // 互动表 type=animal 的件名（取互动表.mjs 挑出来的）
const doors = [], waters = [], stat = {}, big = [];
const RAILS = []; let cur = null; const add = (b, k, n = 1) => { if (cur && !cur.怎么算) cur.怎么算 = k; ((stat[b] ||= {})[k] ||= 0); stat[b][k] += n; };
const lost = [], no = (b, why, n, bb) => { add(b, why); lost.push([b, why, n.name, String(n.extras?.role || ''), ...bb.map((v) => +v.toFixed(3))]); }; // 丢掉的件都记下来，好查有没有丢错：web/算碰撞-丢掉的.json
function pushTri(cls, P, I) { const T = tris[cls], base = T.P.length / 3, m = new Map(); for (const i of I) { let q = m.get(i); if (q == null) { q = base + m.size; m.set(i, q); T.P.push(P[i * 3], P[i * 3 + 1], P[i * 3 + 2]); } T.I.push(q); } }
/** 细条拼的面：0.25 米一格看哪里有条子，连成长条铺平。返回三角数 */
function lay(P, I) {
  const G = 0.25, on = new Map(), key = (i, k) => i * 4096 + k; for (let t = 0; t < I.length; t += 3) { const q = [I[t] * 3, I[t + 1] * 3, I[t + 2] * 3], y = Math.max(...q.map((o) => P[o + 1])), xs = q.map((o) => P[o]), zs = q.map((o) => P[o + 2]); for (let i = Math.floor((Math.min(...xs) + 256) / G); i <= Math.floor((Math.max(...xs) + 256) / G); i++) for (let k = Math.floor((Math.min(...zs) + 256) / G); k <= Math.floor((Math.max(...zs) + 256) / G); k++) { const x = (i + 0.5) * G - 256, z = (k + 0.5) * G - 256; let near = false; for (let a = 0; a < 3 && !near; a++) { const o = q[a], u = q[(a + 1) % 3], dx = P[u] - P[o], dz = P[u + 2] - P[o + 2], L = dx * dx + dz * dz, f = L ? Math.max(0, Math.min(1, ((x - P[o]) * dx + (z - P[o + 2]) * dz) / L)) : 0; near = Math.hypot(P[o] + dx * f - x, P[o + 2] + dz * f - z) < 0.2; } if (!near) { const c = [0, 1, 2].map((a) => { const o = q[a], u = q[(a + 1) % 3]; return (P[u] - P[o]) * (z - P[o + 2]) - (P[u + 2] - P[o + 2]) * (x - P[o]); }); near = c.every((v) => v >= 0) || c.every((v) => v <= 0); } if (near && y > (on.get(key(i, k)) ?? -99)) on.set(key(i, k), y); } }
  const V = [], J = [], rows = new Map(); for (const [q, y] of on) { const i = Math.floor(q / 4096); (rows.get(i) || rows.set(i, []).get(i)).push([q % 4096, y]); }
  const quad = (i, k0, k1, y) => { const b = V.length / 3, x0 = i * G - 256, x1 = x0 + G, z0 = k0 * G - 256, z1 = (k1 + 1) * G - 256; V.push(x0, y, z0, x1, y, z0, x1, y, z1, x0, y, z1); J.push(b, b + 2, b + 1, b, b + 3, b + 2); };
  for (const [i, L] of rows) { L.sort((a, b) => a[0] - b[0]); let s = 0; for (let n = 1; n <= L.length; n++) if (n === L.length || L[n][0] !== L[n - 1][0] + 1 || Math.abs(L[n][1] - L[s][1]) > 0.04) { quad(i, L[s][0], L[n - 1][0], L[s][1]); s = n; } }
  pushTri(STRUCT, V, J); return J.length / 3;
}
/** 好多棵树的树干并成了一件：按连着的面分开，一棵一根柱。回 [x, z, 半径, 底, 顶] */
function trunks(P, I) {
  const id = new Map(), at = new Int32Array(P.length / 3), f = []; const root = (a) => { while (f[a] !== a) a = f[a] = f[f[a]]; return a; };
  for (let k = 0; k < at.length; k++) { const q = `${Math.round(P[k * 3] * 100)},${Math.round(P[k * 3 + 1] * 100)},${Math.round(P[k * 3 + 2] * 100)}`; let v = id.get(q); if (v === undefined) { id.set(q, (v = f.length)); f.push(v); } at[k] = v; }
  for (let t = 0; t < I.length; t += 3) { const a = root(at[I[t]]); f[root(at[I[t + 1]])] = a; f[root(at[I[t + 2]])] = a; }
  const C = new Map(); for (let k = 0; k < at.length; k++) { const r = root(at[k]); (C.get(r) || C.set(r, []).get(r)).push(k); } const out = [];
  for (const L of C.values()) { let lo = 1e9, hi = -1e9; for (const k of L) { lo = Math.min(lo, P[k * 3 + 1]); hi = Math.max(hi, P[k * 3 + 1]); } if (hi - lo < 1.4) continue; let xs = L.filter((k) => P[k * 3 + 1] < lo + 1.4 && P[k * 3 + 1] > lo + 0.25); if (xs.length < 3) xs = L.filter((k) => P[k * 3 + 1] < lo + 1.4); if (xs.length < 3) continue; const m = (a, q) => a.sort((u, v) => u - v)[Math.floor((a.length - 1) * q)], X = xs.map((k) => P[k * 3]), Z = xs.map((k) => P[k * 3 + 2]), x = (m(X, 0.05) + m(X, 0.95)) / 2, z = (m(Z, 0.05) + m(Z, 0.95)) / 2, r = Math.min(0.6, Math.max(0.12, (m(X, 0.95) - m(X, 0.05) + m(Z, 0.95) - m(Z, 0.05)) / 4)), o = out.find((q) => Math.hypot(q[0] - x, q[1] - z) < 0.35); if (o) { o[2] = Math.max(o[2], r); o[3] = Math.min(o[3], lo); continue; } out.push([x, z, r, lo, lo + Math.min(hi - lo, 4.2)]); }
  return out;
}
function bbox(P) { const b = [1e9, 1e9, 1e9, -1e9, -1e9, -1e9]; for (let k = 0; k < P.length; k += 3) for (let a = 0; a < 3; a++) { if (P[k + a] < b[a]) b[a] = P[k + a]; if (P[k + a] > b[a + 3]) b[a + 3] = P[k + a]; } return b; }

const walls = [], seen = []; // 先收着，等门扇拿到了，看有没有墙忘了开门洞
for (const f of ['SHELL_A-碰撞', 'SHELL_B-碰撞']) {
  const G = await readGlb(path.join(OUT, f + '.glb'));
  for (const n of G.nodes) for (const g of worldGeoms(G, n)) walls.push({ f, name: n.name, P: g.P, I: g.I, bb: bbox(g.P) });
  G.close();
}
const overDoor = (bb) => doors.some((d) => { const x = d.poly.reduce((s, p) => s + p[0], 0) / 4, z = d.poly.reduce((s, p) => s + p[1], 0) / 4; return x > bb[0] - 0.12 && x < bb[3] + 0.12 && z > bb[2] - 0.12 && z < bb[5] + 0.12 && bb[1] < d.y0 + 1.1 && bb[4] > d.y0 + 0.2; }); // 这一件跨着某扇门
// 门：每扇门取自己和孩子的顶点，按关着的样子记一个斜放盒子
function doorsOf(G, b, want) {
  const kids = new Map(); G.nodes.forEach((n) => { if (n.parent >= 0) (kids.get(n.parent) || kids.set(n.parent, []).get(n.parent)).push(n); });
  for (const n of G.nodes) {
    if (!want(n)) continue;
    const pts = [], ys = []; const st = [n]; while (st.length) { const q = st.pop(); for (const g of worldGeoms(G, q)) for (let k = 0; k < g.P.length; k += 3) { pts.push([g.P[k], g.P[k + 2]]); ys.push(g.P[k + 1]); } for (const c of kids.get(q.i) || []) st.push(c); }
    if (!pts.length) { add(b, '门·没有网格'); continue; }
    const R = minRect(hull2(pts)); let lo = 1e9, hi = -1e9; for (const y of ys) { if (y < lo) lo = y; if (y > hi) hi = y; } if (!R) continue;
    doors.push({ node: n.name, block: b, label: n.extras.label_zh || '', origin: [n.world[12], n.world[13], n.world[14]].map((v) => +v.toFixed(3)), y0: +lo.toFixed(3), y1: +hi.toFixed(3), poly: R.pts.map((p) => p.map((v) => +v.toFixed(3))), w: +Math.max(R.w, R.d).toFixed(2), t: +Math.min(R.w, R.d).toFixed(2), x: Object.fromEntries(Object.entries(n.extras).filter(([k]) => /^(x_|hinge|open|move|label)/.test(k))) }); add(b, '门');
  }
}
// 看得见的外壳里有、碰撞件里没有的大件：从外壳里收进来，算墙。样「柱」= 收成实心柱（万一挤进去也推得出来），「原样」= 照三角收。碰撞件里自己有了同名的就不收。下一批往这里加一行就行
const MORE = [{ 块: 'SHELL_A', re: /^SHELL_A_门楼塔_小角塔_\d+$/, 样: '柱', 说: '观星台四个小角塔' }, { 块: 'SHELL_B', re: /^SHELL_B_正门门面$/, 样: '原样', 说: '正门门面' }, { 块: 'SHELL_B', re: /^SHELL_B_檐口$/, 样: '原样', 说: '外墙檐口' }, { 块: 'SHELL_B', re: /构件_SHELL_B_老虎窗$/, 样: '原样', 说: '屋顶四个老虎窗' }];
function more(G, b) {
  for (const M of MORE.filter((q) => q.块 === b)) { if (walls.some((w) => M.re.test(w.name) || w.name.includes(M.re.source.replace(/^\^|\\d\+\$$/g, '').replace(/^SHELL_[AB]_/, '')))) { console.log('外壳补收', M.说, '碰撞件里已经有，不收'); continue; } let n = 0;
    for (const q of G.nodes) { if (q.mesh == null || !(M.re.test(q.name) || M.re.test(q.meshName || ''))) continue; const P = [], I = []; for (const g of worldGeoms(G, q)) { const k = P.length / 3; for (const v of g.P) P.push(v); for (const v of g.I) I.push(v + k); } if (!P.length) continue; const bb = bbox(P), pts = Array.from({ length: P.length / 3 }, (_, k) => [P[k * 3], P[k * 3 + 2]]), cx = (bb[0] + bb[3]) / 2, cz = (bb[2] + bb[5]) / 2, 粗 = [0.1, 0.5, 0.9].map((f) => { const y = bb[1] + (bb[4] - bb[1]) * f; let r = 0; for (let t = 0; t < I.length; t += 3) for (let k = 0; k < 3; k++) { const a = I[t + k] * 3, c = I[t + ((k + 1) % 3)] * 3, d = P[c + 1] - P[a + 1]; if (Math.abs(d) < 1e-6 || (P[a + 1] - y) * (P[c + 1] - y) > 0) continue; const u = (y - P[a + 1]) / d; r = Math.max(r, Math.hypot(P[a] + (P[c] - P[a]) * u - cx, P[a + 2] + (P[c + 2] - P[a + 2]) * u - cz)); } return +r.toFixed(2); });
      if (M.样 === '柱') { cyl.push({ c: STRUCT, y0: bb[1], y1: bb[4], p: kgon(hull2(pts), 12), b }); add(b, '外壳补收的柱'); } else { const k = keepHoles(q.name, P, I, 0.012, 900); pushTri(STRUCT, k.P, k.I); add(b, '外壳补收的三角', k.I.length / 3); } n++; console.log('外壳补收', q.name, M.样, bb.map((v) => v.toFixed(2)).join(' '), '下中上半径', 粗.join(' ')); }
    if (!n) console.log('外壳补收', M.说, '没找到，名字变了？'); }
}
// 外墙的门扇：墙和门框用只读碰撞件，门扇从看得见的模型里拿（名字 _扇 / _扇左 / _扇右）。旧模型里没有，就是 0 扇，不报错
for (const b of ['SHELL_A', 'SHELL_B']) {
  const file = ['-手机.glb', '.glb'].map((e) => path.join(OUT, b + e)).find((f) => fs.existsSync(f)); if (!file) continue;
  const G = await readGlb(file), n0 = doors.length; doorsOf(G, b, (n) => n.extras.anim === 'door' && /_扇[左右]?$/.test(n.name) && !n.inst); if (b === 'SHELL_A') for (const n of G.nodes) if (n.mesh != null && /_墙_/.test(n.name)) for (const g of worldGeoms(G, n)) seen.push({ name: n.name, P: g.P, I: g.I, bb: bbox(g.P) }); more(G, b); G.close(); console.log(b, '门扇', doors.length - n0);
}
// 碰撞件里的墙有时忘了开门洞（看得见的墙是开了的）：门扇正中打一条线，被墙挡住就换成看得见的那面墙
const blocks = (g, a, d) => { const P = g.P, I = g.I; for (let t = 0; t < I.length; t += 3) { const o = [I[t] * 3, I[t + 1] * 3, I[t + 2] * 3], e = [P[o[1]] - P[o[0]], P[o[1] + 1] - P[o[0] + 1], P[o[1] + 2] - P[o[0] + 2]], q = [P[o[2]] - P[o[0]], P[o[2] + 1] - P[o[0] + 1], P[o[2] + 2] - P[o[0] + 2]], h = [d[1] * q[2] - d[2] * q[1], d[2] * q[0] - d[0] * q[2], d[0] * q[1] - d[1] * q[0]], k = e[0] * h[0] + e[1] * h[1] + e[2] * h[2]; if (Math.abs(k) < 1e-9) continue; const s = [a[0] - P[o[0]], a[1] - P[o[0] + 1], a[2] - P[o[0] + 2]], u = (s[0] * h[0] + s[1] * h[1] + s[2] * h[2]) / k; if (u < 0 || u > 1) continue; const w = [s[1] * e[2] - s[2] * e[1], s[2] * e[0] - s[0] * e[2], s[0] * e[1] - s[1] * e[0]], v = (d[0] * w[0] + d[1] * w[1] + d[2] * w[2]) / k; if (v < 0 || u + v > 1) continue; const f = (q[0] * w[0] + q[1] * w[1] + q[2] * w[2]) / k; if (f >= 0 && f <= 1) return true; } return false; };
for (const d of doors) {
  const p = d.poly, cx = (p[0][0] + p[2][0]) / 2, cz = (p[0][1] + p[2][1]) / 2, e0 = [p[1][0] - p[0][0], p[1][1] - p[0][1]], e1 = [p[2][0] - p[1][0], p[2][1] - p[1][1]], e = Math.hypot(...e0) > Math.hypot(...e1) ? e0 : e1, l = Math.hypot(...e), nx = -e[1] / l, nz = e[0] / l, y = d.y0 + 1.1, A = [cx - nx * 0.45, y, cz - nz * 0.45], V = [nx * 0.9, 0, nz * 0.9], over = (w) => cx > w.bb[0] - 0.5 && cx < w.bb[3] + 0.5 && cz > w.bb[2] - 0.5 && cz < w.bb[5] + 0.5 && y > w.bb[1] && y < w.bb[4];
  for (const w of walls) if (!w.done && over(w) && blocks(w, A, V)) { const k = seen.find((q) => over(q) && Math.abs(q.bb[0] - w.bb[0]) + Math.abs(q.bb[3] - w.bb[3]) + Math.abs(q.bb[2] - w.bb[2]) + Math.abs(q.bb[5] - w.bb[5]) < 0.5); const good = k && !blocks(k, A, V); console.log('门后是实墙', d.node, w.name, good ? '换成看得见的 ' + k.name : k ? '看得见的也是实墙，不动' : '没找到对应的墙，不动'); if (good) { w.P = k.P; w.I = k.I; w.done = true; } }
}
for (const w of walls) { const low = /_碰撞_护栏_/.test(w.name), s = keepHoles(w.name, w.P, w.I, 0.01, 60); pushTri(low ? FURN : STRUCT, s.P, s.I); add(w.f, low ? '护栏三角' : '结构三角', s.I.length / 3); if (low) console.log('护栏', w.name, '人过不去，镜头看得过去', w.bb.map((v) => v.toFixed(2)).join(' ')); }
/** 立着的薄片底下有没有人过得去的口子：顺着长边 2.5 厘米一格，从脚底 8 厘米到 1.2 米都没东西的算空，回最宽一段空的有多宽（米） */
function gapOf(P, I, R) {
  const along = R.w >= R.d, L = along ? R.w : R.d, a0 = along ? R.a0 : R.b0, C = 0.025, n = Math.max(1, Math.ceil(L / C)), hit = new Uint8Array(n); let y0 = 1e9; for (let k = 1; k < P.length; k += 3) y0 = Math.min(y0, P[k]); const lo = y0 + 0.08, hi = y0 + 1.2;
  for (let t = 0; t < I.length; t += 3) { const v = [0, 1, 2].map((k) => { const q = I[t + k] * 3, x = P[q], z = P[q + 2]; return [(along ? x * R.ux + z * R.uy : -x * R.uy + z * R.ux) - a0, P[q + 1]]; }); let m = 1e9, M = -1e9; for (let k = 0; k < 3; k++) { const [a, y] = v[k], [b, w] = v[(k + 1) % 3]; if (y >= lo && y <= hi) { m = Math.min(m, a); M = Math.max(M, a); } for (const h of [lo, hi]) if ((y - h) * (w - h) < 0) { const u = a + ((b - a) * (h - y)) / (w - y); m = Math.min(m, u); M = Math.max(M, u); } } if (M >= m) for (let k = Math.max(0, Math.floor(m / C)); k <= Math.min(n - 1, Math.floor(M / C)); k++) hit[k] = 1; }
  let best = 0, run = 0; for (let k = 0; k < n; k++) { run = hit[k] ? 0 : run + 1; best = Math.max(best, run); } return best * C;
}
// 高过 1.6 米的 railing 件都记下来：最后怎么算的，有没有被填死
// 模型里挡着门、还没挪的件：碰撞先让开。模型挪好了这条自己就不起作用
const CLEAR = [{ re: /^F2L_看雨林长凳_0/, x: [-18.9], to: -17.1 }];
for (const b of ARG.only ? ARG.only.split(',') : BLOCKS) {
  const file = ['-手机.glb', '.glb'].map((e) => path.join(OUT, b + e)).find((f) => fs.existsSync(f)); if (!file) { add(b, '没有模型文件'); continue; }
  const G = await readGlb(file), indoor = INDOOR.has(b);
  const kids = new Map(); G.nodes.forEach((n) => { if (n.parent >= 0) (kids.get(n.parent) || kids.set(n.parent, []).get(n.parent)).push(n); });
  const doorDone = new Set(); for (const n of G.nodes) { const dn = n.up.find(isDoor); if (dn) doorDone.add(dn.name); }
  doorsOf(G, b, (n) => doorDone.has(n.name) && isDoor(n)); // 门先记下来，后面好认哪些墙和围栏上开着门洞
  for (const n of G.nodes) {
    const tag = [], nm = [n.name, n.meshName].join(' '); for (const q of n.up) for (const k of ['anim', 'role', 'web_role', 'x_kind']) if (q.extras?.[k]) tag.push(String(q.extras[k]));
    const own = [n.extras.role, n.extras.web_role, n.extras.anim].filter(Boolean).map(String);
    // 水：记下水面，不当硬东西
    if (n.mesh != null && (tag.includes('water') || /WATER/.test(n.name)) && !tag.includes('fountain_water') && !tag.includes('fish')) { for (const g of worldGeoms(G, n)) { const bb = bbox(g.P); if (bb[3] - bb[0] > 1.2 && bb[5] - bb[2] > 1.2) { const h = []; for (let k = 0; k < g.P.length; k += 3) if (g.P[k + 1] > bb[4] - 0.25) h.push([g.P[k], g.P[k + 2]]); waters.push({ node: `${n.name}`, block: b, y: +bb[4].toFixed(3), poly: hull2(h.map((p) => [Math.round(p[0] * 100) / 100, Math.round(p[1] * 100) / 100])) }); } } add(b, '水面'); continue; }
    if (tag.includes('role=never')) continue;
    // 门：开合由游戏管，单独记
    const dn = n.up.find(isDoor); if (dn) continue;
    if (n.mesh != null && [n, ...n.up].some((q) => ANIMAL.has(q.name) || /^ANIM_/.test(q.name))) { for (const g of worldGeoms(G, n)) no(b, '不挡·动物', n, bbox(g.P)); continue; } // 会走开的动物，身子不留在碰撞里
    if (n.mesh != null && [n, ...n.up].some((q) => CARS.has(q.name))) { for (const g of worldGeoms(G, n)) no(b, '不挡·能开的车', n, bbox(g.P)); continue; } // 四辆能开的车：开车.js 自己带着会动的硬盒子
    if (n.mesh == null) continue;
    const ex = EXACT.find((q) => q[0] === b && (q[1].test(n.name) || q[1].test(n.meshName || ''))); if (ex) { let k = 0; for (const g of worldGeoms(G, n)) { const s = simplify(g.P, g.I, 0.008, ex[3]); pushTri(ex[2] === 'T' ? TALL : FURN, s.P, s.I); k += s.I.length / 3; add(b, '点名照原样', s.I.length / 3); } console.log('照原样', n.name, n.meshName || '', k); continue; }
    if (!own.includes('collider') && tag.some((t) => T_SKIP.has(t))) { for (const g of worldGeoms(G, n)) no(b, '不挡·会动或悬空', n, bbox(g.P)); continue; }
    const spin = tag.includes('spin');
    const isCol = tag.includes('collider');
    if (isCol && b === 'PLAY' && !/树干/.test(nm)) { add(b, '不用·粗盒子（按原件算）'); continue; }
    if (/^F2L_合并_F2_CORR_W_(橡木家具|软垫)/.test(n.name)) { add(b, '不用·走廊合并件（长凳另有自己的件）'); continue; }
    for (const g of worldGeoms(G, n)) {
      for (const c of CLEAR) if (c.re.test(n.name)) { let k = 0; for (let q = 0; q < g.P.length; q += 3) if (g.P[q] > c.x[0] && g.P[q] < c.to) { g.P[q] = c.to; k++; } if (k) console.log('门口让开', n.name, '西头收到 x', c.to); }
      const bb = bbox(g.P), sx = bb[3] - bb[0], sy = bb[4] - bb[1], sz = bb[5] - bb[2], big2 = Math.max(sx, sz); cur = null; if (own.includes('railing') && sy > 1.6) RAILS.push((cur = { 块: b, 名: n.name, 在: [(bb[0] + bb[3]) / 2, -(bb[2] + bb[5]) / 2, bb[1]].map((v) => +v.toFixed(2)), 大: [sx, sz, sy].map((v) => +v.toFixed(2)), 口: null, 怎么算: '' }));
      if (!isCol && g.mats?.length && g.mats.some((m) => M_SOFT.test(m)) && g.mats.every((m) => M_VEG.test(m))) { no(b, '不挡·花草', n, bb); continue; } // 件名是编号、看不出是花的，按料名认：菜床北头那 47 丛薰衣草、菜叶卡，人能走过去
      if (isCol) { const s = simplify(g.P, g.I, 0.015, 40); pushTri(STRUCT, s.P, s.I); add(b, '结构三角', s.I.length / 3); continue; }
      if (spin && !/底盘|转盘/.test(nm)) { no(b, '不挡·会转', n, bb); continue; }
      const lv = indoor ? levelOf(bb[1] + Math.min(sy, 1) / 2) : null, mx = (bb[0] + bb[3]) / 2, mz = (bb[2] + bb[5]) / 2, hi = indoor ? HIGH.find((q) => bb[1] > q[1] - 0.25 && mx > q[2] && mx < q[3] && mz > q[4] && mz < q[5]) : null, fl = indoor ? Math.max(FLOOR[lv], hi ? hi[1] : 0) : 0;
      const stay = !own.includes('plant') && !N_STAY_NOT.test(n.name) && (N_STAY.test(n.name) || own.some((q) => R_STAY.has(q))), step = !/灯/.test(n.name) && (own.includes('stair') || N_STEP.test(n.name)) && sy < 0.4 && big2 > 0.25;
      const flush = indoor && lv !== 'F1' && Math.abs(bb[4] - fl) < 0.04 && big2 > 0.3 && !N_SKIP.test(nm); // 楼上跟地面齐平的板，都当地面，免得漏下去
      const floorish = flush || step || own.includes('floor') || (N_FLOOR.test(nm) && sy < 1.6 && big2 > 0.6);
      if (/水下.*格栅/.test(nm)) { if (g.I.length < 1200) { const s = simplify(g.P, g.I, 0.015, 200); pushTri(STRUCT, s.P, s.I); add(b, '水下格栅铺面', s.I.length / 3); } else add(b, '水下格栅铺面', lay(g.P, g.I)); continue; } // 池里保护人的格栅：条子太细，按格子铺成平面
      if (floorish && (step || own.includes('floor') || !N_PLANT.test(bare(n.name)))) {
        if (/格栅|碎砖|刺绣/.test(nm)) { no(b, '不挡·装饰地面', n, bb); continue; }
        const s = keepHoles(n.name, g.P, g.I, 0.015, Math.max(12, g.I.length / 12)); pushTri(STRUCT, s.P, s.I); add(b, '地面三角', s.I.length / 3); continue;
      }
      if (N_SKIP.test(tame(nm)) && !/灯柱|灯杆|花盆|花箱|花架|花坛|花钵/.test(nm)) { no(b, '不挡·装饰', n, bb); continue; }
      if (N_THROUGH.test(nm.replace(/线脚_檐口|檐口/g, ''))) { no(b, '不挡·贴墙装饰', n, bb); continue; }
      if (indoor && bb[1] > FLOOR[lv] + 2.3) { const st = STEEP.find((q) => mx > q[1] && mx < q[2] && mz > q[3] && mz < q[4] && bb[1] > q[5] && bb[1] < q[6]), why = own.includes('railing') || N_RAIL.test(n.name) ? '护栏扶手' : st ? st[0] : hi && bb[1] <= fl + 2.3 ? hi[0] : null; if (!why) { no(b, '不挡·高处', n, bb); continue; } const k = `${why}：${b} ${n.name.replace(/[_.]?\d+$/, '')}`; highKept[k] = (highKept[k] || 0) + 1; }
      const plant = own.includes('plant') || N_PLANT.test(bare(nm)), hedge = own.includes('hedge') || /绿篱|绿墙|迷宫/.test(nm), tree = N_TREE.test(bare(nm));
      if (/树干/.test(n.name) && big2 > 20) { const k = trunks(g.P, g.I); for (const [x, z, r, y0, y1] of k) cyl.push({ c: TALL, y0, y1, p: Array.from({ length: 6 }, (_, i) => [x + r * Math.cos((i * Math.PI) / 3), z + r * Math.sin((i * Math.PI) / 3)]), b }); add(b, '合并的树干分开', k.length); continue; }
      if ((plant || tree) && !hedge && !(stay && !/树干|树根|树枝|树冠/.test(n.name))) { // 树只留树干，矮花草穿得过
        if (sy < 2.2 || big2 > 20) { no(b, '不挡·花草', n, bb); continue; }
        const y0 = bb[1] + 0.35, y1 = bb[1] + 1.3, xs = [], zs = []; for (let k = 0; k < g.P.length; k += 3) if (g.P[k + 1] >= y0 && g.P[k + 1] <= y1) { xs.push(g.P[k]); zs.push(g.P[k + 2]); }
        if (xs.length < 3 && tree) { const y = bb[1] + 0.8, P = g.P, I = g.I; xs.length = zs.length = 0; for (let t = 0; t < I.length; t += 3) for (let k = 0; k < 3; k++) { const a = I[t + k] * 3, c = I[t + ((k + 1) % 3)] * 3, d = P[c + 1] - P[a + 1]; if (Math.abs(d) < 1e-6 || (P[a + 1] - y) * (P[c + 1] - y) > 0) continue; const u = (y - P[a + 1]) / d; xs.push(P[a] + (P[c] - P[a]) * u); zs.push(P[a + 2] + (P[c + 2] - P[a + 2]) * u); } const wide = (v) => Math.max(...v) - Math.min(...v); if (xs.length < 3 || wide(xs) > 1.2 || wide(zs) > 1.2) xs.length = 0; else { cut.push(`${n.name} ${((Math.max(...xs) + Math.min(...xs)) / 2).toFixed(1)},${((Math.max(...zs) + Math.min(...zs)) / 2).toFixed(1)}`); add(b, '横切量出的树干'); } } // 树干中段一个顶点都没有（椴树、停车场的树），以前就这么漏了
        if (xs.length < 3) { no(b, '不挡·花草', n, bb); continue; }
        xs.sort((a, c) => a - c); zs.sort((a, c) => a - c); const q = (a, f) => a[Math.min(a.length - 1, Math.floor(a.length * f))]; const cx = q(xs, 0.5), cz = q(zs, 0.5), r = Math.min(0.45, Math.max(0.12, (q(xs, 0.9) - q(xs, 0.1) + q(zs, 0.9) - q(zs, 0.1)) / 4));
        cyl.push({ c: TALL, y0: bb[1], y1: bb[1] + Math.min(sy, 3.2), p: kgon([[cx - r, cz], [cx + r, cz], [cx, cz - r], [cx, cz + r]].flat().length ? Array.from({ length: 8 }, (_, i) => [cx + r * Math.cos((i * Math.PI) / 4), cz + r * Math.sin((i * Math.PI) / 4)]) : [], 6), b }); add(b, '树干柱'); continue;
      }
      const vol = Math.max(sx, 0.02) * Math.max(sy, 0.02) * Math.max(sz, 0.02);
      if (Math.max(sx, sy, sz) < 0.32 || (vol < 0.012 && sy < 0.8 && !(stay && own.some((q) => R_STAY.has(q)) && !/抓手/.test(n.name))) || (sy < 0.06 && bb[1] < fl + 0.08)) { no(b, '不挡·小东西', n, bb); continue; }
      if (sy < 0.12 && bb[1] < fl + 0.1 && !indoor) { const s = simplify(g.P, g.I, 0.015, 60); pushTri(STRUCT, s.P, s.I); add(b, '薄片当地面', s.I.length / 3); continue; }
      const H = hull2(Array.from({ length: g.P.length / 3 }, (_, k) => [g.P[k * 3], g.P[k * 3 + 2]])), R = minRect(H);
      const cls = own.includes('wall') || own.includes('pier') || own.includes('roof') ? STRUCT : sy > 1.7 && bb[1] + sy > fl + 1.9 ? TALL : FURN;
      const gap = R && sy > 1.6 && big2 > 1 && Math.min(R.w, R.d) < 0.12 ? gapOf(g.P, g.I, R) : 0; if (cur && R) cur.口 = +(gap || gapOf(g.P, g.I, R)).toFixed(2);
      if (R && !indoor && own.includes('wall') && Math.min(R.w, R.d) < 0.3 && big2 > 0.8 && sy > 1.2) { const s = simplify(g.P, g.I, 0.01, 200); pushTri(STRUCT, s.P, s.I); add(b, '屋外的薄墙按原样', s.I.length / 3); continue; } // 树屋的墙开着门洞和窗，当成盒子就封死了
      if (R && (R.w < 0.02 || R.d < 0.02 || own.includes('railing')) && overDoor(bb)) { const s = simplify(g.P, g.I, 0.02, 400); pushTri(cls, s.P, s.I); add(b, '带门洞的墙和围栏', s.I.length / 3); continue; }
      if (!R || R.w < 0.02 || R.d < 0.02 || (own.includes('railing') && Math.min(R.w, R.d) < 0.12 && Math.max(R.w, R.d) < 14)) { // 薄片：栏杆、玻璃、铁丝网。加厚到 8 厘米的盒子
        if (!R) { no(b, '不挡·小东西', n, bb); continue; }
        if (gap >= 0.7) { const s = simplify(g.P, g.I, 0.02, 160); pushTri(cls, s.P, s.I); add(b, '有口子的薄片按原样', s.I.length / 3); continue; } // 玫瑰拱门的铁架写着 railing，以前填成一整扇实墙，把北花园大路堵了。底下有人过得去的口子就留着，不看名字
        if (!own.includes('railing') && sy > 1.6 && big2 > 1) { let A = 0; const P = g.P, I = g.I, nx = R.w < R.d ? R.ux : -R.uy, nz = R.w < R.d ? R.uy : R.ux; for (let t = 0; t < I.length; t += 3) { const a = I[t] * 3, q = I[t + 1] * 3, c = I[t + 2] * 3, ux = P[q] - P[a], uy = P[q + 1] - P[a + 1], uz = P[q + 2] - P[a + 2], vx = P[c] - P[a], vy = P[c + 1] - P[a + 1], vz = P[c + 2] - P[a + 2]; A += Math.abs((uy * vz - uz * vy) * nx + (ux * vy - uy * vx) * nz) / 2; } if (A / (Math.max(R.w, R.d) * sy) < 0.7) { const s = simplify(P, I, 0.02, 160); pushTri(cls, s.P, s.I); add(b, '有洞的薄片按原样', s.I.length / 3); continue; } } // 圈、拱、门框：当成盒子会把洞封死
        const g2 = 0.04, th = (a0, a1) => (a1 - a0 < 0.08 ? [(a0 + a1) / 2 - g2, (a0 + a1) / 2 + g2] : [a0, a1]); const [a0, a1] = th(R.a0, R.a1), [b0, b1] = th(R.b0, R.b1), at = (a, c) => [a * R.ux - c * R.uy, a * R.uy + c * R.ux];
        const y1 = own.includes('railing') && sy < 1.6 && sy > 0.5 ? bb[4] : bb[4];
        cyl.push({ c: cls === STRUCT ? STRUCT : FURN, y0: own.includes('railing') && bb[1] < fl + 1.1 ? Math.min(bb[1], fl) : bb[1], y1, p: [at(a0, b0), at(a1, b0), at(a1, b1), at(a0, b1)], b, rail: own.includes('railing') && sy < 0.16 ? bb : null }); add(b, '薄片盒子'); continue;
      }
      if (big2 > 1.4 && ((own.includes('wall') && big2 > 3) || overDoor(bb))) { const s = simplify(g.P, g.I, 0.02, big2 > 6 ? 400 : 120); pushTri(cls, s.P, s.I); add(b, '带门洞的墙和围栏', s.I.length / 3); continue; } // 整条墙、整排围栏当成一个盒子会把门洞封死，按原样算
      const N = 10, C = columns(g.P, g.I, R, N); let cov = 0, flat = 0, under = 0; for (let k = 0; k < N * N; k++) if (C.top[k] > -1e8) { cov++; if (C.top[k] > bb[4] - Math.max(0.12, sy * 0.12)) flat++; if (C.bot[k] > bb[1] + 0.95) under++; }
      const cf = cov / (N * N), solid = cf > 0.6 && flat / cov > 0.72 && under / cov < 0.3; const round = area(H) / R.A < 0.86;
      if ((solid && !(/合并/.test(n.name) && big2 > 1.4)) || (big2 < 0.75 && sy < 1.1) || (Math.max(R.w, R.d) < 0.5)) { cyl.push({ c: cls, y0: bb[1] < fl + 0.35 ? Math.min(bb[1], fl) : bb[1], y1: bb[4], p: round ? kgon(H, 8) : R.pts, b }); add(b, round ? '圆柱' : '盒子'); continue; }
      const s = simplify(g.P, g.I, 0.03, big2 > 6 ? 260 : 90); pushTri(cls, s.P, s.I); add(b, '家具三角', s.I.length / 3); if (s.I.length / 3 > 400) big.push(`${n.name} ${s.I.length / 3}`);
    }
  }
  G.close(); console.log(b, JSON.stringify(stat[b]));
}

// 栏杆只有上下两根横杆的，中间填实：小人缩着身子也不该从中间挤出去
{ const R = cyl.filter((c) => c.rail), mid = (c, k) => (c.rail[k] + c.rail[k + 3]) / 2; let n = 0; for (const c of R) { const d = R.filter((q) => q !== c && c.rail[1] - q.rail[1] > 0.4 && c.rail[1] - q.rail[1] < 1.3 && Math.abs(mid(q, 0) - mid(c, 0)) < 0.15 && Math.abs(mid(q, 2) - mid(c, 2)) < 0.15).sort((a, b) => a.rail[1] - b.rail[1])[0]; if (d) { c.y0 = d.rail[1]; n++; } } console.log('栏杆上下杆之间填实', n, '段'); }

// ---------- 补地：模型那边还缺的地，先放一层看不见的面托住人。模型补上了（量到有地）就自己不放 ----------
const HOLES = [{ name: '大喷泉到环路', c: [0, 46], r0: 8.3, r1: 11.4, y: 0.0 }];
for (const h of HOLES) {
  const T = tris[STRUCT], at = (x, z) => { let y = -99; for (let k = 0; k < T.I.length; k += 3) { const [a, b, c] = [T.I[k] * 3, T.I[k + 1] * 3, T.I[k + 2] * 3], ax = T.P[a], az = T.P[a + 2], bx = T.P[b], bz = T.P[b + 2], cx = T.P[c], cz = T.P[c + 2], d = (bz - cz) * (ax - cx) + (cx - bx) * (az - cz); if (Math.abs(d) < 1e-9) continue; const u = ((bz - cz) * (x - cx) + (cx - bx) * (z - cz)) / d, v = ((cz - az) * (x - cx) + (ax - cx) * (z - cz)) / d; if (u < 0 || v < 0 || u + v > 1) continue; const q = u * T.P[a + 1] + v * T.P[b + 1] + (1 - u - v) * T.P[c + 1]; if (q < 2.2 && q > y) y = q; } return y; };
  let bad = 0; const N = 48; for (let i = 0; i < N; i++) { const t = ((i + 0.37) / N) * Math.PI * 2, r = h.r0 + 0.3 + (h.r1 - h.r0 - 0.6) * ((i % 5) / 4); if (at(h.c[0] + Math.cos(t) * r, h.c[1] + Math.sin(t) * r) < h.y - 0.2) bad++; }
  if (bad < 3) { console.log('补地', h.name, '模型里已经有地，不放'); continue; }
  const P = [], I = [], M = 64; for (let i = 0; i < M; i++) { const t = (i / M) * Math.PI * 2; for (const r of [h.r0, h.r1]) P.push(h.c[0] + Math.cos(t) * r, h.y, h.c[1] + Math.sin(t) * r); const a = i * 2, b = ((i + 1) % M) * 2; I.push(a, b, a + 1, b, b + 1, a + 1); } pushTri(STRUCT, P, I); console.log('补地', h.name, `缺 ${bad}/${N} 处，放了一圈看不见的面`);
}

// 穿过木台的两根大树干：建模脚本 SITE_C.py 里有位置，树是整棵摆进去的，件表里认不出树干，人会从台子的洞里掉下去。认出来了就自己不放
for (const t of [{ name: '树屋大橡树', x: 100, z: -110, r: 1.04, y1: 6 }, { name: '观景台橡树', x: 102.5, z: -121, r: 0.72, y1: 6 }]) {
  if (cyl.some((c) => c.y1 > 3.3 && c.y0 < 2.4 && Math.hypot(c.p.reduce((k, p) => k + p[0], 0) / c.p.length - t.x, c.p.reduce((k, p) => k + p[1], 0) / c.p.length - t.z) < 0.5)) { console.log('树干', t.name, '模型里已经有，不放'); continue; }
  cyl.push({ c: TALL, y0: 0, y1: t.y1, p: Array.from({ length: 8 }, (_, i) => [t.x + t.r * Math.cos(((i + 0.5) * Math.PI) / 4), t.z + t.r * Math.sin(((i + 0.5) * Math.PI) / 4)]), b: 'SITE_C' }); console.log('树干', t.name, '补了一根柱');
}

// 门洞底下：墙厚那一条常常没有地（看得见的门槛是墙的一部分）。从门这边量到那边，缺了就垫一块
{
  const T = tris[STRUCT]; let n = 0; for (const d of doors) { if (!/^SHELL_/.test(d.block)) continue; const y = [0.15, 4.95, 10.35].find((q) => Math.abs(q - d.y0) < 0.12); if (y == null) continue; const p = d.poly, cx = (p[0][0] + p[2][0]) / 2, cz = (p[0][1] + p[2][1]) / 2, e0 = [p[1][0] - p[0][0], p[1][1] - p[0][1]], e1 = [p[2][0] - p[1][0], p[2][1] - p[1][1]], [e, l] = Math.hypot(...e0) > Math.hypot(...e1) ? [e0, Math.hypot(...e0)] : [e1, Math.hypot(...e1)], ux = e[0] / l, uz = e[1] / l;
    const has = (x, z) => { for (let k = 0; k < T.I.length; k += 3) { const a = T.I[k] * 3, b = T.I[k + 1] * 3, c = T.I[k + 2] * 3, ax = T.P[a], az = T.P[a + 2], bx = T.P[b], bz = T.P[b + 2], qx = T.P[c], qz = T.P[c + 2]; if (Math.min(ax, bx, qx) > x || Math.max(ax, bx, qx) < x || Math.min(az, bz, qz) > z || Math.max(az, bz, qz) < z) continue; const D = (bz - qz) * (ax - qx) + (qx - bx) * (az - qz); if (Math.abs(D) < 1e-9) continue; const u = ((bz - qz) * (x - qx) + (qx - bx) * (z - qz)) / D, v = ((qz - az) * (x - qx) + (ax - qx) * (z - qz)) / D; if (u < 0 || v < 0 || u + v > 1) continue; const h = u * T.P[a + 1] + v * T.P[b + 1] + (1 - u - v) * T.P[c + 1]; if (h > y - 0.25 && h < y + 0.12) return true; } return false; };
    let miss = 0, far = 0; for (let k = -7; k <= 7; k++) for (const f of [-0.3, 0, 0.3]) if (!has(cx - uz * k * 0.07 + ux * l * f, cz + ux * k * 0.07 + uz * l * f)) { miss++; far = Math.max(far, Math.abs(k) * 0.07); }
    if (!miss) continue; const w = far + 0.08, b = T.P.length / 3, L = l / 2 + 0.1; for (const [a, c] of [[-L, -w], [L, -w], [L, w], [-L, w]]) T.P.push(cx + ux * a - uz * c, y, cz + uz * a + ux * c); T.I.push(b, b + 2, b + 1, b, b + 3, b + 2); n++; add('SHELL_B', '门洞垫地'); }
  console.log('门洞底下垫地', n, '处');
}

// ---------- 细转梯：量出每一级在几度、多高，给 转梯.js 用 ----------
const spirals = [];
for (const b of BLOCKS) {
  const file = ['-手机.glb', '.glb'].map((e) => path.join(OUT, b + e)).find((f) => fs.existsSync(f)); if (!file || (ARG.only && !ARG.only.split(',').includes(b))) continue; const G = await readGlb(file);
  for (const n of G.nodes) { if (n.mesh == null || !/旋梯.*中柱/.test(n.name)) continue; const rail = G.nodes.find((q) => q.mesh != null && q.name === n.name.replace('中柱', '扶手')); if (!rail) continue;
    const c0 = bbox([...worldGeoms(G, n)].flatMap((g) => [...g.P])), h0 = bbox([...worldGeoms(G, rail)].flatMap((g) => [...g.P])), c = [(c0[0] + c0[3]) / 2, (c0[2] + c0[5]) / 2], R = Math.max(h0[3] - h0[0], h0[5] - h0[2]) / 2, rc = (c0[3] - c0[0]) / 2, r = (rc + R - 0.03) / 2, y0 = c0[1], T = [];
    for (const q of G.nodes) { if (q.mesh == null || /扶手|中柱|护栏|灯/.test(q.name)) continue; for (const g of worldGeoms(G, q)) { const bb = bbox(g.P); if (bb[0] > c[0] + 1.6 || bb[3] < c[0] - 1.6 || bb[2] > c[1] + 1.6 || bb[5] < c[1] - 1.6) continue; for (let t = 0; t < g.I.length; t += 3) T.push([0, 1, 2].map((k) => [0, 1, 2].map((m) => g.P[g.I[t + k] * 3 + m]))); } }
    const hits = (a, rr) => { const x = c[0] + Math.cos(a) * rr, z = c[1] + Math.sin(a) * rr, H = []; for (const [A, B, C] of T) { const d = (B[2] - C[2]) * (A[0] - C[0]) + (C[0] - B[0]) * (A[2] - C[2]); if (Math.abs(d) < 1e-7) continue; const u = ((B[2] - C[2]) * (x - C[0]) + (C[0] - B[0]) * (z - C[2])) / d, v = ((C[2] - A[2]) * (x - C[0]) + (A[0] - C[0]) * (z - C[2])) / d; if (u < 0 || v < 0 || u + v > 1) continue; H.push(u * A[1] + v * B[1] + (1 - u - v) * C[1]); } return H.sort((p, q) => p - q); };
    const S = []; for (let k = 0; k < 120; k++) { const a = (k / 120) * Math.PI * 2; for (const y of hits(a, r)) if (y > y0 + 0.08) { const s = S.find((q) => Math.abs(q.y - y) < 0.015); if (s) { s.x += Math.cos(a); s.z += Math.sin(a); s.n++; } else S.push({ y, x: Math.cos(a), z: Math.sin(a), n: 1 }); } }
    const L = S.filter((s) => s.n >= 3).map((s) => ({ y: s.y, a: Math.atan2(s.z, s.x) })).sort((p, q) => p.y - q.y), top = L.filter((s) => !L.some((q) => q.y > s.y + 0.005 && q.y < s.y + 0.07)), w = (a) => Math.atan2(Math.sin(a), Math.cos(a)), chain = [top.find((s) => s.y < y0 + 0.36)]; if (!chain[0]) { console.log('转梯', n.name, '没找到第一级'); continue; }
    for (;;) { const l = chain.at(-1), q = top.find((s) => s.y > l.y + 0.08 && s.y < l.y + 0.36 && Math.abs(w(s.a - l.a)) < 0.9 && Math.abs(w(s.a - l.a)) > 0.05); if (!q) break; chain.push({ y: q.y, a: l.a + w(q.a - l.a) }); }
    const N = chain.length, dA = N > 1 ? (chain[N - 1].a - chain[0].a) / (N - 1) : 0, end = chain[N - 1].a + dA, up = hits(end, R + 0.4).filter((y) => y > chain[N - 1].y + 0.03 && y < chain[N - 1].y + 0.4), y1 = up.at(-1); if (N < 5 || y1 == null) { console.log('转梯', n.name, '只找到', N, '级，上头的地', y1); continue; }
    spirals.push({ node: n.name, block: b, c: c.map((v) => +v.toFixed(3)), r: +r.toFixed(3), R: +R.toFixed(3), y0: +y0.toFixed(3), y1: +y1.toFixed(3), pts: [[chain[0].a - dA, y0], ...chain.map((s) => [s.a, s.y]), [end, y1]].map((p) => p.map((v) => +v.toFixed(3))) }); console.log('转梯', n.name, N, '级', `从 ${y0.toFixed(2)} 到 ${y1.toFixed(2)}，转 ${(((end - chain[0].a + dA) * 180) / Math.PI).toFixed(0)}°，走的半径 ${r.toFixed(2)}`); }
  G.close();
}
console.log('减面时保住洞', kept.照减, '件照减，', kept.少减, '件少减，', kept.原样, '件原样；', kept.名单.sort((a, b) => +b.match(/(\d+)$/)[1] - +a.match(/(\d+)$/)[1]).slice(0, 30).join('；'));

// ---------- 写 ----------
// 布局（小端）：[三类三角：顶点数 u32、索引数 u32]×3，[柱数 u32]，然后依次：每类 顶点 i16×3（5 毫米一格），补齐到 4，索引 u32；柱：类 u8、边数 u8、y0 i16、y1 i16、点 i16×2×边数
const head = new Uint32Array(8); head[0] = 0x31434747; const parts = [];
[STRUCT, FURN, TALL].forEach((c, k) => { const T = tris[c]; head[1 + k * 2] = T.P.length / 3; head[2 + k * 2] = T.I.length; const v = new Int16Array(Math.ceil(T.P.length / 2) * 2); T.P.forEach((x, i) => { v[i] = r5(x); }); parts.push(Buffer.from(v.buffer), Buffer.from(Uint32Array.from(T.I).buffer)); });
head[7] = cyl.length; const cb = []; for (const c of cyl) { const w = new Int16Array(3 + c.p.length * 2); w[0] = c.c | (c.p.length << 8); w[1] = r5(c.y0); w[2] = r5(c.y1); c.p.forEach((p, i) => { w[3 + i * 2] = r5(p[0]); w[4 + i * 2] = r5(p[1]); }); cb.push(Buffer.from(w.buffer)); }
const bin = Buffer.concat([Buffer.from(head.buffer), ...parts, ...cb]);
const zlib = await import('node:zlib'); const gz = zlib.gzipSync(bin, { level: 9 }).length;
const tag = ARG.out || 'world-col'; fs.mkdirSync(DST, { recursive: true });
const put = (f, d) => { fs.writeFileSync(f + '.new', d); fs.renameSync(f + '.new', f); };
put(path.join(DST, tag + '.bin'), bin);
for (const [k, d] of TDOOR) { const q = doors.find((x) => x.node === k); if (!q) { console.log('互动表的门没找到', k); continue; } const e = Math.min(...q.poly.map((p, i) => { const r = q.poly[(i + 1) % 4]; return Math.hypot((p[0] + r[0]) / 2 - d[1], (p[1] + r[1]) / 2 - d[2]); })); if (e > 0.2) console.log('合页离门边远', k, e.toFixed(2), '宽', q.w); }
const total = { 结构三角: tris[0].I.length / 3, 矮家具三角: tris[1].I.length / 3, 高家具三角: tris[2].I.length / 3, 柱: cyl.length, 门: doors.length, 水面: waters.length, 字节: bin.length, gzip: gz, sha8: crypto.createHash('sha256').update(bin).digest('hex').slice(0, 8) };
put(path.join(DST, tag + '.json'), JSON.stringify({ total, doors, waters, spirals }));
put(path.join(WEB, '算碰撞-统计.json'), JSON.stringify({ total, stat, big, 高栏杆: RAILS }, null, 1));
put(path.join(WEB, '算碰撞-丢掉的.json'), JSON.stringify(lost)); console.log('丢掉的件', lost.length); console.log('横切量出的树干', cut.length, cut.join(' ｜ ')); console.log('高处留下', Object.entries(highKept).map(([k, v]) => `${k}×${v}`).join(' ｜ '));
console.log(total); { const 填 = (q) => q.口 >= 0.7 && /盒子|圆柱/.test(q.怎么算); console.log('高过 1.6 米的 railing', RAILS.length, '件；有人过得去的口子', RAILS.filter((q) => q.口 >= 0.7).length, '件；有口子却填死的', RAILS.filter(填).length); for (const q of RAILS) if (q.口 >= 0.7 || /盒子/.test(q.怎么算)) console.log('  栏', 填(q) ? '★填死' : q.口 >= 0.7 ? '留洞' : '没口子', q.块, q.名, '在', q.在.join(','), '大', q.大.join('×'), '口', q.口, q.怎么算); } if (big.length) console.log('三角偏多的件', big.length, big.slice(0, 12).join('；'));
