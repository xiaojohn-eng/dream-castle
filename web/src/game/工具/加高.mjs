// 高处护栏加高：小人跳 1.4 米，跳着再扑 1.61 米，1.1 米的栏一跳就翻。栏外落差 3 米以上的，在栏上面竖一片看不见的挡。
//   node 加高.mjs <有 world-col.bin/json 的夹子> [写到哪个夹子]     不写第二个就只量不写
// 不看件名，照着碰撞量：站在楼上能站的地方往 16 个方向探，1.3 米内碰到齐腰的东西、外头又空了 3 米以上，那一段就要加。
// 高到「栏里头最高能站的面 + 2.25 米」：长凳、矮桌、泳池沿上起跳也翻不过；2.5 米以外的按抛物线减，5 米以外不算。归矮家具：人过不去，镜头看得过去。
// 为什么是 2.25：跳着再扑，脚底最高 1.61；碰到沿口还会自己往上迈半步，最多 0.38；身子是圆的，还会蹭上去一点。1.75、2.05 都试过，翻得过
// 不加的：外头是水（池边）、爬梯绳网的上下口、转梯、门口、本来就够高的、没有栏的敞口（滑梯口、拱门）。
// 加的都是柱，接在 bin 最后，前面一个字节不动；再跑一遍不会重复加（已经够高就跳过）。
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { fileURLToPath } from 'node:url';
import os from 'node:os';
import { Worker, isMainThread, parentPort, workerData } from 'node:worker_threads';
import { Vector3 } from 'three';
import { ColWorld, FURN } from '../碰撞.js';
import { inPoly } from '../身体.js';

export const 高 = { 落差: 3, 高: 2.25, 边: 5, 够: 1.3, 格: 0.25, 最低: 1.8 };
/** 从多高起探面：城堡里大楼梯下半段也要看（从高处那级飞扑过来够三米）；外头照旧 2.7，树屋平台离地 2.5 米，跳得下去，不加 */
const 矮 = (x, z) => (x > -30 && x < 30 && z > -28 && z < 5 ? 高.最低 : 2.7);
const HERE = path.dirname(fileURLToPath(import.meta.url)), DATA = path.join(HERE, '../数据');
const f2 = (v) => +v.toFixed(2), r5 = (v) => Math.max(-32768, Math.min(32767, Math.round(v * 200)));

/** 爬上去、爬下来的口子，转梯：这几处不许堵 */
function 口子(meta) {
  const L = [], d = JSON.parse(fs.readFileSync(path.join(DATA, '爬和躲.json')));
  for (const [id, q] of Object.entries(d.climb)) { const w = (q.w || 0) + 1.1; for (const p of [q.to, q.foot, ...(q.c || [])]) if (p) L.push({ n: id, x: p[0], y: p[1], z: p[2], r: w }); }
  for (const q of JSON.parse(fs.readFileSync(path.join(DATA, '补漏.json'))).滑 || []) L.push({ n: '滑梯口', x: q.L[0][0], y: q.L[0][1], z: q.L[0][2], r: 1 }); // 滑梯顶上的进口留着原来的矮栏，跳得进；别的几面照加
  for (const s of meta.spirals || []) L.push({ n: '转梯', x: s.c[0], z: s.c[1], r: s.R + 0.3, y0: s.y0 - 0.5, y1: s.y1 - 0.4 }); // 梯身上不加；顶上那一圈护栏照加
  return L;
}

export function 量(bin, meta, o = 高) {
  const buf = bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.length), w = new ColWorld(buf); w.floorUnder(meta.waters, inPoly);
  const O = new Vector3(), V = new Vector3(), ray = (x, y, z, dx, dz, len) => w.ray(O.set(x, y, z), V.set(dx, 0, dz), len), 口 = 口子(meta), 数 = { 能站: 0, 探到: 0, 够高: 0, 没落差: 0, 池: 0, 口子: 0, 门: 0 };
  const 斜 = o.斜 || new Set(), 层 = o.层 || new Map(), key = (i, k) => i * 4096 + k, X0 = -128, Z0 = -138, G = o.格; // 每格上头所有朝上的面
  if (!o.层) for (let i = 0; i <= 256 / G; i++) if (!o.条 || (i >= o.条[0] && i < o.条[1])) for (let k = 0; k <= 248 / G; k++) { const x = X0 + i * G, z = Z0 + k * G, 低 = 矮(x, z); if (o.窗 && (x < o.窗[0] || x > o.窗[1] || z < o.窗[2] || z > o.窗[3])) continue; let y = 27, L = null; for (let n = 0; n < 14; n++) { const h = w.down(x, y, z, y - 低); if (!h) break; const q = h.y; if (q <= 低) break; if (h.ny > 0.72) { (L ||= []).push(q); if (h.ny < 0.97) 斜.add(key(i, k) * 16 + L.length - 1); } y = q - 0.06; } if (L) 层.set(key(i, k), L); }
  if (o.条) return { 层, 斜 };
  const 站得下 = (x, y, z, r) => !w.deepest(x, y + r + 0.36, z, r) && !w.deepest(x, y + 0.8, z, r); // 从半步高以上量：楼梯踏步浅，贴着地量会碰到下一级的立面
  const 到 = o.到 || 走到(w, 层, G, X0, Z0, 站得下, meta, o.来);
  if (o.只到) return { 到 };
  /** (x,z) 这一点要多高：栏里头每一处站得到的面都算，2.5 米内是「面 + 2.25」，再远按抛物线往下减（扑得快，九米每秒）。中间有墙的不算 */
  const 要高 = (x, z, nx, nz, y) => { let m = y + o.高, p = y; const R = o.边, i0 = Math.ceil((x - R - X0) / G), i1 = Math.floor((x + R - X0) / G), k0 = Math.ceil((z - R - Z0) / G), k1 = Math.floor((z + R - Z0) / G); for (let i = i0; i <= i1; i++) for (let k = k0; k <= k1; k++) { const id = i * 4096 + k, L = 层.get(id); if (!L) continue; const px = X0 + i * G, pz = Z0 + k * G, dx = px - x, dz = pz - z, e = Math.hypot(dx, dz), 里 = dx * nx + dz * nz; if (里 < 0.2 || e > R) continue; for (let n = 0; n < L.length; n++) { const q = L[n], h = q + o.高 - 0.2 * Math.max(0, e - 2.5) ** 2; if (q < y + 0.1 || q > y + 2.6 || h <= m + 0.02 || !到.has(id * 16 + n) || !站得下(px, q, pz, 0.16)) continue; if (ray(x + (dx / e) * 0.12, q + 1.5, z + (dz / e) * 0.12, dx / e, dz / e, e - 0.12) < e - 0.2) continue; m = h; p = q; } } return [m, p]; };
  const 点 = [];
  let 第几格 = 0; for (const [id, L] of 层) { if (o.份 && 第几格++ % o.份[1] !== o.份[0]) continue; const i = Math.floor(id / 4096), k = id % 4096, x = X0 + i * G, z = Z0 + k * G; for (let 几 = 0; 几 < L.length; 几++) { const y = L[几];
    if (!到.has(id * 16 + 几) || 斜.has(id * 16 + 几) || !站得下(x, y, z, 0.2)) continue; 数.能站++;
    for (let a = 0; a < 16; a++) { const dx = Math.cos((a * Math.PI) / 8), dz = Math.sin((a * Math.PI) / 8); let d = o.够; for (const h of [0.35, 0.6, 0.95]) d = Math.min(d, ray(x, y + h, z, dx, dz, d)); if (d >= o.够 - 1e-4) continue;
      let top = 0; for (let h = 0.3; h <= 2.55; h += 0.05) { if (ray(x, y + h, z, dx, dz, d + 0.2) < d + 0.19) top = h; else if (h - top > 0.36) break; } if (top < 0.5) continue; if (w.ray(O.set(x, y + 0.3, z), V.set(0, 1, 0), top + 0.32) < top + 0.3) continue; /* 头上不够高，翻不过去：吊顶夹层、矮檐下 */ 数.探到++; let 顶近 = d + 0.2; for (let h = Math.max(0.3, top - 0.3); h <= top + 0.01; h += 0.05) 顶近 = Math.min(顶近, ray(x, y + h, z, dx, dz, d + 0.2)); d = 顶近; // 照栏顶那一截量远近：楼梯上低处先碰到的是前面高一级的立面，照它立会伸进梯道三十厘米
      const hx = x + dx * d, hz = z + dz * d; let 掉 = 0, bx = 0, bz = 0, by = 0; const 外 = ray(x, y + top + 0.12, z, dx, dz, d + 2.6) - d; for (const e of [0.42, 0.8, 1.2, 1.6, 2, 2.5]) /* 栏外常有一圈窄檐，再过去才到底，所以看到 2.5 米 */ { if (外 < e + 0.05) break; const g = w.down(hx + dx * e, y + top + 0.1, hz + dz * e, 40), q = g ? y - g.y : 99; if (q > 掉) { 掉 = q; bx = hx + dx * e; bz = hz + dz * e; by = y - q; } } if (掉 < (meta.spirals?.some((q) => y > q.y1 - 0.4 && y < q.y1 + 1 && Math.hypot(hx - q.c[0], hz - q.c[1]) < q.R + 0.9) ? 2 : o.落差) && !(掉 > o.落差 - 1.3 && 要高(hx, hz, -dx, -dz, y)[1] - y + 掉 >= o.落差)) { /* 栏里头近处有更高的面（楼梯上一级），从那儿跳过来够三米，也加 */ /* 塔顶梯井：掉下去落在梯级上，两米就算 */ 数.没落差++; o.记?.('没落差', x, y, z, hx, hz, d, top); continue; }
      if (meta.waters.some((q) => by < q.y + 0.05 && by > q.y - 1.6 && inPoly(bx, bz, q.poly))) { 数.池++; continue; }
      if (口.some((q) => Math.hypot(hx - q.x, hz - q.z) < q.r && (q.y0 != null ? y > q.y0 && y < q.y1 : Math.abs(y - q.y) < 1.2))) { 数.口子++; o.记?.('口子', x, y, z, hx, hz, d, top); continue; }
      if (meta.doors.some((q) => Math.abs(q.y0 - y) < 0.6 && q.poly.some((p) => Math.hypot(p[0] - hx, p[1] - hz) < 0.3))) { 数.门++; continue; }
      // 栏的走向：左右各偏一点再探，两个碰点连起来
      const s = 0.12, 探边 = (sx, sz) => { let e = 9; for (const h of [top, top - 0.06, top - 0.12, top - 0.18]) if (h > 0.25) e = Math.min(e, ray(sx, y + h, sz, dx, dz, d + 0.4)); return e; }, d1 = 探边(x - dz * s, z + dx * s), d2 = 探边(x + dz * s, z - dx * s); let tx = -dz * 2 * s + dx * (d1 - d2), tz = dx * 2 * s + dz * (d1 - d2); if (Math.max(d1, d2) > d + 0.35) { tx = -dz; tz = dx; } const l = Math.hypot(tx, tz); tx /= l; tz /= l; let nx = -tz, nz = tx; if (nx * dx + nz * dz > 0) { nx = -nx; nz = -nz; }
      const [要, 垫] = 要高(hx, hz, nx, nz, y), 顶 = y + top + 0.05, to = Math.min(要, 顶 + w.ray(O.set(hx + nx * 0.02, 顶, hz + nz * 0.02), V.set(0, 1, 0), 4) - 0.03); /* 不戳穿上一层楼板 */ if (y + top >= to - 0.04) { 数.够高++; o.记?.('够高', x, y, z, hx, hz, d, top); continue; } o.记?.('加', x, y, z, hx, hz, d, top); 点.push({ x: hx - nx * 0.09, z: hz - nz * 0.09, /* 柱厚 8 厘米，整片立在扶手里皮往外 5 厘米：弯的扶手上直段会往里鼓一点，留出来 */ tx, tz, nx, nz, y, y0: y + top - 0.08, y1: to, 垫: 垫 - y });
    } } }
  if (o.份 && !o.收) return { 点, 数 }; if (o.收) for (const q of o.收()) { for (const p of q.点) 点.push(p); for (const n in q.数) 数[n] += q.数[n]; }
  const 滑口 = 口.filter((q) => q.n === '滑梯口'), 碰口 = (s) => 滑口.some((q) => Math.abs(s.y - q.y) < 1.2 && [0, 0.25, 0.5, 0.75, 1].some((t) => Math.hypot(s.p[0][0] + (s.p[1][0] - s.p[0][0]) * t - q.x, s.p[0][1] + (s.p[1][1] - s.p[0][1]) * t - q.z) < q.r)); // 并完以后碰到滑梯口的整段不要，不然相邻的段又把口盖住
  const 段 = 并(点).filter((s) => !碰口(s)), 沿 = 护沿(w); return { 层, 到, 斜, 来: o.来, 段: [...段, ...沿], 点: 点.length, 数: { ...数, 滑梯护沿: 沿.length }, w };
}

/** 人到得了的面：从一米二以下的地起，往四面走、往上跳（跳着扑再迈半步，两米以内）、往下掉，铺开。爬梯、转梯的上头也当起点 */
function 走到(w, 层, G, X0, Z0, 站得下, meta, 来) {
  const 近 = new Set(), S = Math.ceil(2 / G); for (const id of 层.keys()) { const i = Math.floor(id / 4096), k = id % 4096; for (let a = -S; a <= S; a += 2) for (let b = -S; b <= S; b += 2) { 近.add((i + a - ((i + a) & 1)) * 4096 + (k + b - ((k + b) & 1))); } }
  const 面 = new Map(), 取 = (i, k) => { const id = i * 4096 + k; let L = 面.get(id); if (L !== undefined) return L; L = null; if (i >= 0 && k >= 0 && 近.has((i - (i & 1)) * 4096 + (k - (k & 1)))) { L = []; const 高层 = 层.get(id); if (高层) L.push(...高层); const x = X0 + i * G, z = Z0 + k * G; let y = Math.min(矮(x, z), L.length ? L.at(-1) - 0.06 : 99); for (let n = 0; n < 8 && y > -1; n++) { const h = w.down(x, y, z, y + 1.5); if (!h) break; if (h.ny > 0.72) L.push(h.y); y = h.y - 0.06; } } 面.set(id, L); return L; };
  const A = new Vector3(), 上 = new Vector3(0, 1, 0), got = new Set(), st = [], 加 = (i, k, n, y, 从) => { const id = (i * 4096 + k) * 16 + n; if (n > 15 || got.has(id)) return; if (!站得下(X0 + i * G, y, Z0 + k * G, 0.16)) return; got.add(id); 来?.set(id, [从 ?? null, y]); st.push([i, k, y, id]); };
  for (const id of 近) { const i = Math.floor(id / 4096), k = id % 4096, L = 取(i, k); L?.forEach((y, n) => { if (y < 1.2) 加(i, k, n, y); }); }
  const 种 = (x, y, z) => { const i = Math.round((x - X0) / G), k = Math.round((z - Z0) / G); for (let a = -2; a <= 2; a++) for (let b = -2; b <= 2; b++) 取(i + a, k + b)?.forEach((q, n) => { if (Math.abs(q - y) < 0.3) 加(i + a, k + b, n, q); }); };
  for (const q of Object.values(JSON.parse(fs.readFileSync(path.join(DATA, '爬和躲.json'))).climb)) if (q.to) 种(...q.to); for (const s of meta.spirals || []) for (let a = 0; a < 8; a++) 种(s.c[0] + Math.cos(a * 0.785) * (s.R + 0.5), s.y1, s.c[1] + Math.sin(a * 0.785) * (s.R + 0.5));
  while (st.length) { const [i, k, y, 自] = 来 ? st.shift() : st.pop(); for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) { if (!a && !b) continue; const L = 取(i + a, k + b); if (!L) continue; for (let n = 0; n < L.length; n++) { const q = L[n]; if (q > y + 1.98 || got.has(((i + a) * 4096 + k + b) * 16 + n)) continue; const h = Math.max(y, q); if (w.deepest(X0 + (i + a / 2) * G, h + 0.45, Z0 + (k + b / 2) * G, 0.16)) continue; if (L.some((t) => t > q + 0.05 && t < y - 0.05)) continue; if (q > y + 0.4 && w.ray(A.set(X0 + i * G, y + 0.6, Z0 + k * G), 上, q - y + 0.3) < q - y + 0.28) continue; /* 往上跳，头上隔着楼板的不算 */ 加(i + a, k + b, n, q, 自); } } }
  return got;
}

/** 一粒粒的点并成一段段：走向差 6 度内、同一条线、同样高的连起来 */
function 并(P) {
  const G = new Map(); for (const p of P) { let a = Math.atan2(p.tz, p.tx); if (a < 0) a += Math.PI; const q = Math.round((a / Math.PI) * 32) % 32, A = (q * Math.PI) / 32, ux = Math.cos(A), uz = Math.sin(A), c = -p.x * uz + p.z * ux, y1 = Math.ceil(p.y1 * 10 - 0.01) / 10, 里 = -p.nx * uz + p.nz * ux > 0 ? 1 : -1, k = [q, 里, Math.round(c / 0.1), Math.round(p.y0 / 0.2), y1].join(); let g = G.get(k); if (!g) G.set(k, (g = { 里, ux, uz, c: 0, n: 0, y0: 1e9, y1, y: p.y, T: [], 垫: 0 })); g.c += c; g.n++; g.y0 = Math.min(g.y0, p.y0); g.垫 = Math.max(g.垫, p.垫); g.T.push(p.x * ux + p.z * uz); }
  const S = []; for (const g of G.values()) { g.c /= g.n; g.T.sort((a, b) => a - b); let a = g.T[0], b = a; const put = () => S.push({ 里: g.里, ux: g.ux, uz: g.uz, c: g.c, a: a - 0.14, b: b + 0.14, y0: g.y0, y1: g.y1, y: g.y, 垫: g.垫 }); for (const t of g.T) { if (t - b > 0.4) { put(); a = t; } b = t; } put(); }
  S.sort((p, q) => q.b - q.a - (p.b - p.a)); const K = [], at = (s, t) => [s.ux * t - s.uz * s.c, s.uz * t + s.ux * s.c]; // 长的先收；整段落在别人 0.12 米内、又不比别人高的，不要
  for (const s of S) { const n = Math.max(2, Math.ceil((s.b - s.a) / 0.15)); let all = true; for (let i = 0; i <= n && all; i++) { const [x, z] = at(s, s.a + 0.1 + ((s.b - s.a - 0.2) * i) / n); all = K.some((q) => q.y1 > s.y1 - 0.06 && q.y0 < s.y0 + 0.3 && Math.abs(-x * q.uz + z * q.ux - q.c) < 0.12 && x * q.ux + z * q.uz > q.a - 0.02 && x * q.ux + z * q.uz < q.b + 0.02); } if (!all) K.push(s); }
  return K.map((s) => { const o = [-s.uz * 0.04, s.ux * 0.04], [x0, z0] = at(s, s.a), [x1, z1] = at(s, s.b); return { p: [[x0 - o[0], z0 - o[1]], [x1 - o[0], z1 - o[1]], [x1 + o[0], z1 + o[1]], [x0 + o[0], z0 + o[1]]], y0: s.y0, y1: s.y1, y: s.y, 长: s.b - s.a, 垫: s.垫, 里: [-s.uz * s.里, s.ux * s.里] }; });
}

/** 打闹区螺旋滑梯：两边护沿只有 0.25–0.35，人往边上跑会掉 3.5 米。沿着走线把两边补到 1.1 米；顶上进口头 1 米、底下出口末 1 米留开。
    滑道离地 3.4 米以下那段补到 2.25 米：高栏只管 3 米以上，这段跳起来还翻得出去，最多掉 2.89 米。只从底下出口出去 */
export function 护沿(w, 低段 = 2.25) {
  const q = JSON.parse(fs.readFileSync(path.join(DATA, '补漏.json'))).滑.find((k) => k.id === 'F1B.spiral'); if (!q) return []; const L = q.L, n = [0]; for (let i = 1; i < L.length; i++) n.push(n[i - 1] + Math.hypot(L[i][0] - L[i - 1][0], L[i][1] - L[i - 1][1], L[i][2] - L[i - 1][2]));
  const at = (s) => { let i = 1; while (i < n.length - 1 && n[i] < s) i++; const k = (s - n[i - 1]) / (n[i] - n[i - 1]), a = L[i - 1], b = L[i], h = (j) => { const p = L[Math.max(0, j - 1)], c = L[Math.min(L.length - 1, j + 1)], l = Math.hypot(c[0] - p[0], c[2] - p[2]); return [(c[0] - p[0]) / l, (c[2] - p[2]) / l]; }, u = h(i - 1), v = h(i), tx = u[0] + (v[0] - u[0]) * k, tz = u[1] + (v[1] - u[1]) * k, l = Math.hypot(tx, tz), c = l ? [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k] : a; return [...c, tx / l, tz / l]; };
  const O = new Vector3(), V = new Vector3(), out = [], end = n.at(-1) - 1; for (const sg of [-1, 1]) { let prev = null; for (let s = 1; s <= end + 0.001; s += 0.25) { const [x, y0, z, tx, tz] = at(Math.min(s, end)), nx = -tz * sg, nz = tx * sg, g = w.down(x, y0 + 0.3, z, 0.9), y = g ? g.y : y0, 高 = y < 3.4 ? 低段 : 1.1; let d = 0.6, top = 0; for (const h of [0.12, 0.18, 0.24]) d = Math.min(d, w.ray(O.set(x, y + h, z), V.set(nx, 0, nz), 0.6)); if (d > 0.59) { prev = null; continue; } for (let h = 0.1; h < 高; h += 0.05) if (w.ray(O.set(x, y + h, z), V.set(nx, 0, nz), d + 0.12) < d + 0.11) top = h; else break; const cur = { p: [x + nx * (d + 0.04), z + nz * (d + 0.04)], y, top, 高, n: [nx, nz] };
      if (prev && Math.min(prev.top - prev.高, top - 高) < -0.1) { const a = prev.p, b = cur.p, l = Math.hypot(b[0] - a[0], b[1] - a[1]); if (l > 0.03) { const ux = (b[0] - a[0]) / l, uz = (b[1] - a[1]) / l, ox = -uz * 0.03, oz = ux * 0.03, e = 0.03, lo = Math.min(prev.y + prev.top, y + top) - 0.06; let hi = Math.max(prev.y + prev.高, y + 高); hi = Math.min(hi, lo + 0.1 + w.ray(O.set((a[0] + b[0]) / 2, lo + 0.1, (a[1] + b[1]) / 2), V.set(0, 1, 0), 4) - 0.02); if (hi > lo + 0.12) out.push({ p: [[a[0] - ux * e - ox, a[1] - uz * e - oz], [b[0] + ux * e - ox, b[1] + uz * e - oz], [b[0] + ux * e + ox, b[1] + uz * e + oz], [a[0] - ux * e + ox, a[1] - uz * e + oz]], y0: lo, y1: hi, y: Math.min(prev.y, y), 长: l, 垫: 0, 里: [-nx, -nz], 滑梯: 1 }); } }
      prev = cur; } } return out;
}

/** 接在 bin 最后面 */
export function 接(bin, 段) {
  const out = Buffer.from(bin), head = new Uint32Array(8); for (let i = 0; i < 8; i++) head[i] = out.readUInt32LE(i * 4); out.writeUInt32LE(head[7] + 段.length, 28);
  return Buffer.concat([out, ...段.map((c) => { const w = new Int16Array(3 + c.p.length * 2); w[0] = FURN | (c.p.length << 8); w[1] = r5(c.y0); w[2] = r5(c.y1); c.p.forEach((p, i) => { w[3 + i * 2] = r5(p[0]); w[4 + i * 2] = r5(p[1]); }); return Buffer.from(w.buffer); })]);
}

/** 单独一粒点变出来的短柱（0.28 米），走向常常是歪的，会往里凸：立在长的那段身上、又不比它高的就不立 */
export const 去碎 = (段) => { const 长的 = 段.filter((s) => s.长 > 0.35 && s.里), 心 = (s) => [0, 1].map((i) => s.p.reduce((t, p) => t + p[i], 0) / s.p.length); return 段.filter((s) => { if (!s.里 || s.滑梯 || s.长 > 0.3) return true; const c = 心(s); return !长的.some((q) => { const m = 心(q), x = c[0] - m[0], z = c[1] - m[1]; return Math.abs(x * q.里[0] + z * q.里[1]) < 0.12 && Math.abs(z * q.里[0] - x * q.里[1]) < q.长 / 2 && q.y0 < s.y0 + 0.15 && q.y1 > s.y1 - 0.05; }); }); };
/** 分给几个线程：先分条探出每格的面（只探一次，第二遍接着用），再分格子扫。点收回来再并段，结果和一个线程扫的一样 */
const 线程 = Math.max(1, Math.min(8, os.availableParallelism?.() || os.cpus().length)), 派 = (活) => Promise.all(活.map((d) => new Promise((ok, no) => new Worker(fileURLToPath(import.meta.url), { workerData: { 加高的活: d } }).once('message', ok).once('error', no))));
async function 分扫(bin, meta, 前) {
  let 层 = 前?.层, 斜 = 前?.斜; if (!层) { const N = 256 / 高.格 + 1, n = 线程 * 3, Q = Array.from({ length: n }, (_, i) => [Math.floor((N * i) / n), Math.floor((N * (i + 1)) / n)]), R = []; for (let i = 0; i < n; i += 线程) R.push(...(await 派(Q.slice(i, i + 线程).map((条) => ({ bin, meta, 条 }))))); 层 = new Map(); 斜 = new Set(); for (const q of R) { for (const [k, v] of q.层) 层.set(k, v); for (const k of q.斜) 斜.add(k); } }
  const { 到 } = 量(bin, meta, { ...高, 层, 斜, 只到: 1 }), 收 = await 派(Array.from({ length: 线程 }, (_, i) => ({ bin, meta, 层, 斜, 到, 份: [i, 线程] }))); return 量(bin, meta, { ...高, 层, 斜, 到, 份: [1, 0.5], 收: () => 收 }); // 自己一格不扫，只收
}

if (!isMainThread && workerData?.加高的活) { const { bin, meta, ...o } = workerData.加高的活, q = 量(Buffer.from(bin), meta, { ...高, ...o }); parentPort.postMessage(o.条 ? q : { 点: q.点, 数: q.数 }); }
else if (process.argv[1] && fileURLToPath(import.meta.url).normalize() === path.resolve(process.argv[1]).normalize()) {
  const [src, dst] = process.argv.slice(2), t0 = Date.now(), 脚本 = crypto.createHash('sha256').update(fs.readFileSync(fileURLToPath(import.meta.url))).digest('hex').slice(0, 8), bin = fs.readFileSync(path.join(src, 'world-col.bin')), meta = JSON.parse(fs.readFileSync(path.join(src, 'world-col.json'))), 秒 = () => ((Date.now() - t0) / 1000).toFixed(1) + ' 秒';
  const r1 = await 分扫(bin, meta), r2 = await 分扫(接(bin, r1.段), meta, r1), 段 = 去碎([...r1.段, ...r2.段.filter((s) => !s.滑梯)]), 米 = 段.reduce((a, s) => a + s.长, 0); // 第二遍补拐角：头一遍加了以后才看得出还缺哪
  console.log('脚本', 脚本, '加高', 段.length, '段，合', f2(米), '米；头一遍', r1.段.length, '第二遍', r2.段.length, JSON.stringify(r1.数), 秒());
  const Z = new Map(); for (const s of 段) { const k = [Math.round(s.y * 2) / 2, Math.round((s.p[0][0] + s.p[2][0]) / 12) * 6, Math.round((s.p[0][1] + s.p[2][1]) / 12) * 6].join(' '), q = Z.get(k) || [0, 0, 0]; q[0] += s.长; q[1]++; q[2] = Math.max(q[2], s.垫); Z.set(k, q); }
  for (const [k, q] of [...Z].sort((a, b) => b[1][0] - a[1][0]).slice(0, 60)) console.log('  面高 x z', k, '｜', f2(q[0]), '米', q[1], '段，垫脚最高', f2(q[2]));
  if (dst) { const b = 接(bin, 段), zlib = await import('node:zlib'), sha8 = crypto.createHash('sha256').update(b).digest('hex').slice(0, 8), L2 = []; for (const id of r2.到) { const c = Math.floor(id / 16), y = r2.层.get(c)?.[id % 16]; if (y != null && !r2.斜.has(id)) L2.push([Math.floor(c / 4096), c % 4096, f2(y)]); }
    fs.mkdirSync(dst, { recursive: true }); meta.total = { ...meta.total, 柱: (meta.total.柱 || 0) + 段.length, 加高: { 段: 段.length, 米: f2(米), 从: meta.total.sha8 }, 字节: b.length, gzip: zlib.gzipSync(b, { level: 9 }).length, sha8 };
    for (const [n, d] of [['world-col.bin', b], ['world-col.json', JSON.stringify(meta)], ['可到.json', JSON.stringify(L2)], ['加高.json', JSON.stringify(段.map((s) => ({ ...s, p: s.p.map((p) => p.map(f2)), y0: f2(s.y0), y1: f2(s.y1), y: f2(s.y), 长: f2(s.长), 垫: f2(s.垫), 里: s.里.map(f2) })))]]) { fs.writeFileSync(path.join(dst, n + '.new'), d); fs.renameSync(path.join(dst, n + '.new'), path.join(dst, n)); } console.log('写到', dst, sha8, b.length, '字节，多', b.length - bin.length, '；到得了的高处', L2.length, '格', 秒()); }
}
