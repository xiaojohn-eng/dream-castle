// 图纸就是地图：人人背着一只皮筒，插着城堡蓝图。按右上角的皮筒（电脑按 M），抽出来双手展开。去过的地方涂上颜色；家里人是小头像；点一下，地上出铅笔虚线带路。
// 底座加一行：this.mods.push(mapMod());   数在 数据/图纸.json。
// 只用现成的口子：g.body 自己、g.net.who 家里人、g.toys.bySlot 谁坐在哪。拿没拿着图纸用物件号 3100 + 座次 × 8（手上小道具的第 0 样）。
import * as THREE from 'three';
import './图纸.css';
import { S as ST } from './身体.js';
import { ACTS } from './小人.js';
import 爬 from './数据/爬和躲.json'; import 补 from './数据/补漏.json'; // 只借两座滑梯、几架爬梯在哪
import { PEOPLE } from './人物.js';
import { OP } from './网规.js';
import DATA_URL from './数据/图纸.json?url';

const KEY = 'castle-图纸', STAY = 3, HELD_NO = (slot) => 3100 + slot * 8, STATION = { x: -40.9, y: 0, z: 64 };
const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), el = (tag, cls, html = '') => { const e = document.createElement(tag); e.className = cls; e.innerHTML = html; return e; };
const inPoly = (x, z, p) => { let c = false; for (let i = 0, j = p.length - 2; i < p.length; j = i, i += 2) if (p[i + 1] > z !== p[j + 1] > z && x < ((p[j] - p[i]) * (z - p[i + 1])) / (p[j + 1] - p[i + 1]) + p[i]) c = !c; return c; };

// ==================== 小画：33 个地方的图标、八个小头像。都是自己画的 ====================
const ICON = {
  gate: 'M4 21V7M20 21V7M4 9c4-5 12-5 16 0M8 21V7M12 21V5.5M16 21V7M2.5 21h19', front: 'M12 13a2 2 0 100-4 2 2 0 000 4M11 9C8 3 16 3 13 9M14 10c6-3 6 5 0 2M13 13c2 5-4 5-2 0M10 12c-6 3-6-5 0-2M12 16v6M12 20c2-3 4-3 5-2',
  fountain: 'M3 21h18M5 21c0-3 2-4 7-4s7 1 7 4M12 17V8M12 8c0-4-4-4-5-1M12 8c0-4 4-4 5-1M12 6V2M7 13c0-2 3-3 5-3s5 1 5 3', coaster: 'M2 21c3 0 3-12 7-12s3 9 7 9 3-6 6-6M5 21v-4M9 21V10M13 21v-6M17 21v-3M7 5h6v3H7z',
  fair: 'M12 3a8 8 0 100 16 8 8 0 000-16M12 3v16M4 11h16M6.3 5.3l11.4 11.4M17.7 5.3L6.3 16.7M8 22l4-11 4 11', slide: 'M5 21V4h4v4c3 1 5 11 12 11M5 9h4M5 13h4M5 17h4M9 21V8',
  parking: 'M3 16v-4l3-1 2-4h8l2.5 4 2.5 1v4zM8 11h9M5.5 16a2 2 0 104 0 2 2 0 10-4 0M14.5 16a2 2 0 104 0 2 2 0 10-4 0', garage: 'M3 21V10l9-6 9 6v11M6 21v-8h12v8M6 16h12M6 18.5h12',
  veg: 'M13 9L5 20c-1 1.4 0 1.8 1.4.8L17 13c2-2-2-6-4-4zM15 9c0-3 1-5 3-6M16.5 10c2-2 4-2 5-1M10 14l2 1M8 17l1.5 1', hill: 'M2 20c3-9 8-9 11 0M10 15c3-7 8-7 12 5M5 12V9M5 9c-2-2 0-5 0-5s2 3 0 5M18 9V7M18 7c-2-2 0-4 0-4s2 2 0 4',
  pets: 'M12 12c-3 0-5 3-5 5s2 3 5 2c3 1 5 0 5-2s-2-5-5-5zM5.5 8.5a1.6 2 0 100 4 1.6 2 0 000-4M18.5 8.5a1.6 2 0 100 4 1.6 2 0 000-4M9.5 4a1.6 2.2 0 100 4.4 1.6 2.2 0 000-4.4M14.5 4a1.6 2.2 0 100 4.4 1.6 2.2 0 000-4.4', maze: 'M3 3h18v18H3V7h14v10H7v-6h6v3',
  treehouse: 'M12 22v-8M7 14h10V8l-5-4-5 4zM10.5 14v-3.5h3V14M5 17c-4-3-3-9 1-10M19 17c4-3 3-9-1-10M12 18l4-2', butterfly: 'M12 7v11M12 9C9 3 3 4 4 9c.5 3 4 4 8 3M12 9c3-6 9-5 8 0-.5 3-4 4-8 3M12 13c-4 0-6 2-5 5s4 1 5-3M12 13c4 0 6 2 5 5s-4 1-5-3M12 7l-2-3M12 7l2-3',
  pool: 'M3 11c4-6 10-6 14 0-4 6-10 6-14 0zM17 11l4-4v8zM7.5 10v.1M2 21c2-2 4-2 6 0s4 2 6 0 4-2 6 0', koi: 'M2 14c5-9 15-9 20 0M2 19c5-8 15-8 20 0M2 14v5M22 14v5M7 9v5M12 7.5v5M17 9v5',
  rose: 'M5 21V11a7 7 0 0114 0v10M8.5 21V11a3.5 3.5 0 017 0v10M5 12l-2-1M19 12l2-1M8 5L7 3M16 5l1-2M12 4V2', zoo: 'M6 21v-7c-2-1-2-4 0-5V5l1-2 1.5 2H10v4c0 2 2 2 4 2h4c2 0 2 2 2 4v6M10 21v-4M16 21v-4M8 7v.1',
  foyer: 'M6 21V7c0-5 12-5 12 0v14M3 21h18M12 3.5V21M10 13v.1M14 13v.1', living: 'M4 19v-6a2 2 0 014 0v2h8v-2a2 2 0 014 0v6zM6 11V8a2 2 0 012-2h8a2 2 0 012 2v3M12 6v9',
  dining: 'M12 7a5 5 0 100 10 5 5 0 000-10M4 10v10M2.5 4v4a1.5 1.5 0 003 0V4M4 4v6M20 20V4c-2 1-2.5 5-1.5 8H20', kitchen: 'M5 11h14v7a2 2 0 01-2 2H7a2 2 0 01-2-2zM3 13h2M19 13h2M9 8c0-2 2-2 2-4M14 8c0-2 2-2 2-4',
  playroom: 'M4 6c5 1.5 11 1.5 16 0-1.5 4-1.5 8 0 12-5-1.5-11-1.5-16 0 1.5-4 1.5-8 0-12zM12 9l1 2h2l-1.5 1.5.5 2.2-2-1.2-2 1.2.5-2.2L9 11h2z', cinema: 'M3 6h18v12H3zM10 9.5v5l4.5-2.5zM6 21h12',
  music: 'M9 18V5l10-2v13M9 18a2.5 2 0 10-5 0 2.5 2 0 005 0M19 16a2.5 2 0 10-5 0 2.5 2 0 005 0M9 8l10-2', studio: 'M12 4c-5 0-9 3.4-9 8s4 8 8 8c2 0 2-1.5 1.5-2.5-.6-1.4.4-2.5 2-2.5H18c2 0 3-1.5 3-3.5C21 7 17 4 12 4zM8 9v.1M12 7.5v.1M16 9v.1M7 13v.1',
  jungle: 'M5 20C4 10 9 4 20 4c0 11-6 16-15 13M5 20c3-6 7-9 11-12M9 13v-3.5M12 10.5V7.5M9.5 14H13', parents: 'M3 20v-9M21 20v-5H3M3 18h18M5 15v-3h5v3M15.5 5.5c-1.5-2.5-5-.5-3 2l3 3 3-3c2-2.5-1.5-4.5-3-2z',
  sister: 'M7 14a5 5 0 1010 0 5 5 0 00-10 0M9 10C6 3 9 1 10.5 9.3M15 10c3-7 0-9-1.5-.7M10 13.5v.1M14 13.5v.1M11 16.3c.7.7 1.3.7 2 0', kid: 'M4 9c4-1 6-3 8-6 2 3 4 5 8 6zM6 9v5M18 9v5M12 9v5M3 15c5 0 7-1 9-1s4 1 9 1M6 15v6M18 15v6M10 21v-4h4v4M4 21h16',
  base: 'M12 5L3 21h18zM12 5V1.5l4 1.5-4 1.3M12 12l-3 9h6z', roofpool: 'M7 15V5a2 2 0 014 0M15 15V5a2 2 0 014 0M7 8h8M7 11.5h8M2 18c2-2 4-2 6 0s4 2 6 0 4-2 6 0M2 22c2-2 4-2 6 0s4 2 6 0 4-2 6 0', stars: 'M3 14l12-6 2 4-12 6zM15 8l3-1.5 2 4L17 12M9 16l-3 6M10 15.5l4 6.5M18 1l.8 1.7 1.7.2-1.2 1.2.3 1.8-1.6-.9-1.6 .9.3-1.8L15.500 2.900l1.700-.2z',
};
const svg = (v, body, cls = '') => `<svg class="${cls}" viewBox="0 0 ${v} ${v}" aria-hidden="true">${body}</svg>`;
const icon = (k) => svg(24, `<path d="${ICON[k] || ''}"/>`);
const E = (x, y, a, b, f, r = 0) => `<ellipse cx="${x}" cy="${y}" rx="${a}" ry="${b}" fill="${f}"${r ? ` transform="rotate(${r} ${x} ${y})"` : ''}/>`, P = (d, f, st = '') => `<path d="${d}" fill="${f}" ${st}/>`;
/** 八个小头像：读 数据/开场/<名字>-h.webp（和开场同一个文件夹，图放进来自己就换上，代码不用动）。图没来或读不到，先用素圆头加各人主色的垛口领子 */
const PIC = import.meta.glob('./数据/开场/*-h.webp', { query: '?url', import: 'default', eager: true });
const MAIN = ['#5f9130', '#f2708f', '#2b3d70', '#a78bda', '#b4482f', '#2aa6a6', '#d6a21f', '#f0883a']; // 叶绿 草莓粉 藏青 薰衣草紫 砖红 湖水青 芥末黄 橘橙
export function headSVG(i) { const old = i > 3; return svg(48, E(24, 21.500, 14.500, 14.500, '#fcd2b2') + P(old ? 'M9.200 21.500C8.500 11 15 5 24 5s15.500 6 14.800 16.500c-2.800-1.500-5-5-7-8-5 3.500-13 3.500-17.600 1-1 3-2.600 5.500-5 7z' : 'M9 24C7.500 12 14 5 24 5s16.500 7 15 19c-2.600-2.500-4-6-5-9.500-5.500 2-12 1.500-16-1-2 5.500-5 8.500-9 10.500z', old ? '#d9d9de' : '#4a2f22') + E(18.800, 23, 1.900, 2.600, '#2c1d18') + E(29.200, 23, 1.900, 2.600, '#2c1d18') + E(19.500, 22.100, 0.700, 0.800, '#fff') + E(29.900, 22.100, 0.700, 0.800, '#fff') + E(14.800, 27.500, 2.300, 1.500, '#f5a08c') + E(33.200, 27.500, 2.300, 1.500, '#f5a08c') + P('M21 28.500c1.800 1.900 4.200 1.900 6 0', 'none', 'stroke="#9c4a35" stroke-width="1.500" stroke-linecap="round"') + P('M8.500 46.500L11 34h4.200v3h4.200v-3h9.200v3h4.200v-3H37l2.500 12.500q-15.500 3-31 0z', MAIN[i % 8], 'stroke="#fff6e4" stroke-width="1.300" stroke-linejoin="round"'), 'm-face'); }
/** 把 e 里刚画好的素圆头换成真图；图读好了才换，中途换了人也不会串 */
function face(e, i) { const u = PIC[`./数据/开场/${PEOPLE[i][0]}-h.webp`], s = e.querySelector('.m-face'); if (!u) return; const m = new Image(); m.className = 'm-face'; m.alt = ''; m.draggable = false; m.onload = () => s.replaceWith(m); m.src = u; }
/** 右上角的按钮：小人背上那只皮筒，里面插着城堡蓝图。打开时蓝图抽走（.m-out），只剩皮筒 */
const ROLL = svg(72, `<g transform="rotate(-22 36 38)"><g class="m-out"><path d="M23 9v36h26V9z" fill="#3b78c4"/><path d="M41 9h8v36h-8z" fill="#2a62ab"/><path d="M28 38V25h3v3h3v-9l3-5 3 5v9h3v-3h3v13" fill="none" stroke="#fff" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/><ellipse cx="36" cy="9" rx="13" ry="5" fill="#6ea6e6"/><path d="M27 9.500c2-3.500 16-3.500 16 0 0 2.600-11 2.600-11 .3 0-1.400 5-1.600 6-.3" fill="none" stroke="#1d4d8c" stroke-width="1.700" stroke-linecap="round"/></g><path d="M20 36v25c0 9 32 9 32 0V36z" fill="#8a4f35"/><path d="M43 38v28c5-1 9-2.600 9-5V36z" fill="#6d3b27"/><path d="M20 36c0 7.500 32 7.500 32 0v6c0 7.500-32 7.500-32 0z" fill="#a9683f"/><path d="M22.500 45.500c5 4 22 4 27 0M22.500 58c5 4 22 4 27 0" fill="none" stroke="#f1d3a8" stroke-width="1.300" stroke-dasharray="2.600 2.200"/><circle cx="36" cy="55" r="5.400" fill="#e2b04a" stroke="#8d6420" stroke-width="1.200"/><path d="M36 52.300a1.700 1.700 0 011 3l.7 2.700h-3.400l.7-2.700a1.700 1.700 0 011-3z" fill="#5b3c12"/></g>`);

// ==================== 带路：小格子图上找路，拐弯处拉直，上下楼走玻璃楼梯 ====================
const PERCH = [...Object.values(爬.climb).filter((q) => q.c && q.to && q.foot).map((q) => [q.to, ...[...q.c].reverse().filter((p) => p[1] < q.to[1] - 0.3), q.foot]), ...补.滑.map((q) => [...q.L, q.out.slice(0, 3)])]; // 从高台子上下来的路：爬梯、攀岩板、绳网，两座滑梯
export class Way {
  constructor(d) { this.d = d; this.G = d.grids.map((g) => ({ ...g, bit: Uint8Array.from(atob(g.b), (c) => c.charCodeAt(0)) })); }
  /** 在哪一层：0 花园 1 一层 2 二层 3 屋顶 */
  level(x, y, z) { const near = x > -31 && x < 31 && z > -31 && z < 5; if (near && y > 9.6) return 3; if (near && y > 3.2) return 2; return inPoly(x, z, this.d.castle) ? 1 : 0; }
  ok(g, i, j) { if (i < 0 || j < 0 || i >= g.nx || j >= g.nz) return false; const n = j * g.nx + i; return (g.bit[n >> 3] >> (n & 7)) & 1; }
  /** 紧挨着墙的格：能走，但尽量不走，线就不会蹭着墙角 */
  tight(k) { const g = this.G[k]; if (g.t) return g.t; const t = (g.t = new Uint8Array(g.nx * g.nz)); for (let j = 0; j < g.nz; j++) for (let i = 0; i < g.nx; i++) if (this.ok(g, i, j)) for (let u = -1; u <= 1; u++) for (let v = -1; v <= 1; v++) if (!this.ok(g, i + u, j + v)) t[j * g.nx + i] = 1; return t; }
  /** 最近的能走的格 */
  snap(g, x, z, R = 45) { const i0 = Math.floor((x - g.x0) / g.h), j0 = Math.floor((z - g.z0) / g.h), n = Math.ceil(R / g.h); let b = null, bd = 1e9; for (let r = 0; r <= n && r * g.h < Math.sqrt(bd) * g.h + g.h; r++) for (let a = -r; a <= r; a++) for (const [u, v] of r ? [[a, -r], [a, r], [-r, a], [r, a]] : [[0, 0]]) if (this.ok(g, i0 + u, j0 + v)) { const q = u * u + v * v; if (q < bd) { bd = q; b = [i0 + u, j0 + v]; } } return b; }
  see(g, a, b) { const n = Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / (g.h * 0.45)); for (let k = 1; k < n; k++) { const x = a[0] + ((b[0] - a[0]) * k) / n, z = a[1] + ((b[1] - a[1]) * k) / n; const i = Math.floor((x - g.x0) / g.h), j = Math.floor((z - g.z0) / g.h); if (!this.ok(g, i, j) || g.t[j * g.nx + i]) return false; } return true; }
  /** 两点之间直着走得过去吗（同一层） */
  clear(k, x0, z0, x1, z1) { const g = this.G[k], t = this.tight(k), l = Math.hypot(x1 - x0, z1 - z0), n = Math.ceil(l / (g.h * 0.5)); for (let q = 1; q <= n; q++) { const i = Math.floor((x0 + ((x1 - x0) * q) / n - g.x0) / g.h), j = Math.floor((z0 + ((z1 - z0) * q) / n - g.z0) / g.h); if (!this.ok(g, i, j) || (t[j * g.nx + i] && (l * q) / n > 0.4 && l * (1 - q / n) > 0.4)) return false; } return true; }
  /** 同一层里走过去。走不到就停在离它最近的墙边 */
  walk(k, x0, z0, x1, z1) {
    const g = this.G[k], tt = this.tight(k), A = this.snap(g, x0, z0), B = this.snap(g, x1, z1), c = (i, j) => [g.x0 + (i + 0.5) * g.h, g.z0 + (j + 0.5) * g.h]; if (!A || !B) return { p: [[x0, z0], [x1, z1]], ok: false, m: Math.hypot(x1 - x0, z1 - z0) };
    const N = g.nx * g.nz, C = (this.C ||= {})[k] || (this.C[k] = { g: new Float32Array(N), from: new Int32Array(N) }), cost = C.g.fill(1e9), from = C.from, H = [], hv = []; const push = (n, v) => { let i = H.length; H.push(n); hv.push(v); while (i) { const p = (i - 1) >> 1; if (hv[p] <= v) break; H[i] = H[p]; hv[i] = hv[p]; i = p; } H[i] = n; hv[i] = v; }, pop = () => { const r = H[0], n = H.pop(), v = hv.pop(), L = H.length; if (L) { let i = 0; for (;;) { let q = 2 * i + 1; if (q >= L) break; if (q + 1 < L && hv[q + 1] < hv[q]) q++; if (hv[q] >= v) break; H[i] = H[q]; hv[i] = hv[q]; i = q; } H[i] = n; hv[i] = v; } return r; };
    const h = (i, j) => { const a = Math.abs(i - B[0]), b = Math.abs(j - B[1]); return (Math.max(a, b) + 0.414 * Math.min(a, b)) * 1.12; }, s = A[1] * g.nx + A[0], e = B[1] * g.nx + B[0]; cost[s] = 0; from[s] = -1; push(s, h(...A)); let best = s, bh = h(...A), done = false;
    while (H.length) { const n = pop(); if (n === e) { done = true; break; } const i = n % g.nx, j = (n / g.nx) | 0, c0 = cost[n]; const hn = h(i, j); if (hn < bh) { bh = hn; best = n; } for (let u = -1; u <= 1; u++) for (let v = -1; v <= 1; v++) { if ((!u && !v) || !this.ok(g, i + u, j + v)) continue; if (u && v && (!this.ok(g, i + u, j) || !this.ok(g, i, j + v))) continue; const m = n + v * g.nx + u, q = c0 + (u && v ? 1.414 : 1) * (tt[m] ? 2.2 : 1); if (q < cost[m] - 1e-4) { cost[m] = q; from[m] = n; push(m, q + h(i + u, j + v)); } } }
    const raw = []; for (let n = done ? e : best; n >= 0; n = from[n]) raw.push(c(n % g.nx, (n / g.nx) | 0)); raw.reverse(); const p = [[x0, z0]]; let i = 0; while (i < raw.length - 1) { let j = Math.min(raw.length - 1, i + 160); while (j > i + 1 && !this.see(g, raw[i], raw[j])) j = i + Math.max(1, ((j - i) * 0.7) | 0); p.push(raw[j]); i = j; } if (raw.length < 2) p.push(raw[0]);
    if (done && Math.hypot(p.at(-1)[0] - x1, p.at(-1)[1] - z1) < g.h * 1.5) p[p.length - 1] = [x1, z1]; let m = 0; for (let q = 1; q < p.length; q++) m += Math.hypot(p[q][0] - p[q - 1][0], p[q][1] - p[q - 1][1]); return { p, ok: done && Math.hypot(p.at(-1)[0] - x1, p.at(-1)[1] - z1) < 1.6, m };
  }
  /** 花园和一层之间：挑最顺的一扇外门 */
  ground(a, ka, b, kb) {
    if (ka === kb) { const r = this.walk(ka, a.x, a.z, b.x, b.z); if (r.ok || !ka) return [{ k: ka, ...r }]; }
    const D = this.d.doors.map((d) => [d, Math.hypot(d[0] - a.x, d[1] - a.z) + Math.hypot(d[0] - b.x, d[1] - b.z)]).sort((p, q) => p[1] - q[1]).slice(0, 4); let best = null, bv = 1e9;
    for (const [d] of D) { const p = this.walk(ka, a.x, a.z, d[0], d[1]), q = this.walk(kb, d[0], d[1], b.x, b.z), v = p.m + q.m + (p.ok ? 0 : 300) + (q.ok ? 0 : 300); if (v < bv) { bv = v; best = [{ k: ka, ...p }, { k: kb, ...q }]; } if (p.ok && q.ok) break; } return best;
  }
  /** 高出地面的台子（过山车站台）：四周有栏杆，只能走两头的台阶。to：是不是要去的地方 */
  deck(p, to) { return this.d.decks?.find((q) => p.x > q.b[0] && p.x < q.b[2] && p.z > q.b[1] && p.z < q.b[3] && (to || p.y > q.y - 0.75)); }
  /** 塔里的石梯：人在梯上、在塔顶，就回 { c 哪座, n 第几个点 } */
  tower(p, to) { for (const c of this.d.climbs || []) { const P = c.p, e = P.at(-1); if (p.y > e[1] - 1.2 && Math.hypot(p.x - e[0], p.z - e[2]) < 6) return { c, n: P.length - 1 }; if (to) continue; let n = -1, m = 0.8; P.forEach((q, i) => { const l = Math.hypot(q[0] - p.x, q[1] - p.y, q[2] - p.z); if (l < m) { m = l; n = i; } }); if (n >= 0 && c.gate.every((i) => Math.abs(P[i][1] - p.y) > 0.3)) return { c, n }; } return null; }
  /** 站在滑梯顶、爬梯顶、绳网上头（比这层地面高一截）：先带到滑梯口或梯子口，顺着下来，别直直穿过栏杆。回从那儿到地上的一串点。flat：这台子和楼面一样高（螺旋滑梯顶上），走不通时才问 */
  perch(p, b, flat) {
    const k = this.level(p.x, p.y, p.z); if (!flat && p.y - this.G[k].y < 0.8) return null; let r = null, m = 1e9;
    for (const l of this.d.perches || PERCH) { const s = l[0], e = l.at(-1), n = Math.hypot(p.x - s[0], p.z - s[2]); if (Math.abs(p.y - s[1]) > 0.7 || n > 2.4) continue; const v = n + Math.hypot(e[0] - b.x, e[2] - b.z); if (v < m) { m = v; r = l; } } return r;
  }
  /** 从 a 到 b 的一串点 [x, y 或 null, z]；y 是 null 的到时候往下探地面 */
  route(a, b) {
    const Y = (l) => l.map((q) => [q[0], q[1], q[2], q[1]]), pt = (q) => ({ x: q[0], y: q[1], z: q[2] }), end = [b.x, b.y, b.z], TA = this.tower(a), TB = this.tower(b, 1);
    if (TA || TB) { const { c, n } = TA || TB, P = c.p, cut = (i, j) => (i <= j ? P.slice(i, j + 1) : P.slice(j, i + 1).reverse()); if (TA && TB) return { p: Y([...cut(n, TB.n), end]), ok: true, ka: this.level(a.x, a.y, a.z), kb: 3 }; const o = TA ? b : a, d = pt(P[c.gate[1]]), g = c.gate[this.level(o.x, o.y, o.z) === 3 && this.walk(3, o.x, o.z, d.x, d.z).ok ? 1 : 0]; /* 屋顶那层走得到塔门就从那儿进，不然从二层梯脚走起 */ if (TA) { const r = this.route(pt(P[g]), b); return { ...r, p: [...Y(cut(n, g)), ...r.p], ka: this.level(a.x, a.y, a.z) }; } const r = this.route(a, pt(P[g])); return { ...r, p: [...r.p, ...Y([...cut(g, n), end])], kb: 3 }; }
    const down = (l) => { const r = this.route(pt(l.at(-1)), b); return { ...r, p: [...Y([[a.x, a.y, a.z], ...l]), ...r.p], ka: this.level(a.x, a.y, a.z) }; }, near = Math.abs(a.y - b.y) < 0.7 && Math.hypot(a.x - b.x, a.z - b.z) < 2.4, H = near ? null : this.perch(a, b); if (H) return down(H);
    const DA = this.deck(a), DB = this.deck(b, 1); if (DA && DA === DB) return { p: Y([[a.x, DA.y, a.z], [b.x, DA.y, b.z]]), ok: true, ka: 0, kb: 0 };
    if (DA || DB) { const D = DA || DB, s = DA ? a : b, o = DA ? b : a, e = D.out.map((l) => [l, Math.abs(l[0][2] - s.z) + Math.hypot(l.at(-1)[0] - o.x, l.at(-1)[2] - o.z)]).sort((p, q) => p[1] - q[1])[0][0], l = [[s.x, D.y, s.z], [e[0][0], D.y, s.z], ...e], r = DA ? this.route(pt(e.at(-1)), b) : this.route(a, pt(e.at(-1))); return { ...r, p: DA ? [...Y(l), ...r.p] : [...r.p, ...Y(l.reverse())] }; }
    const ka = this.level(a.x, a.y, a.z), kb = this.level(b.x, b.y, b.z), out = []; let ok = true; const add = (L) => { for (const s of L) { ok &&= s.ok; for (const [x, z] of s.p) out.push([x, null, z, this.G[s.k].y]); } }, up = (l) => l.map((q) => [q[0], q[1], q[2], q[1]]), at = (q) => ({ x: q[0], y: q[1], z: q[2] });
    let la = Math.max(1, ka); const lb = Math.max(1, kb), onStair = Math.hypot(a.x, a.z + 12) < 3.05 && ![0.15, 4.95, 10.35].some((y) => Math.abs(a.y - y) < 0.3) && a.y > 0.4 && a.y < 10.2;
    let cur = a, kc = ka; if (onStair) { const s = this.d.stairs[a.y < 4.95 ? 0 : 1]; let n = 0, bd = 1e9; s.p.forEach((q, i) => { const d = Math.hypot(q[0] - a.x, (q[1] - a.y) * 2, q[2] - a.z); if (d < bd) { bd = d; n = i; } }); const goUp = lb >= s.b, l = goUp ? s.p.slice(n) : s.p.slice(0, n + 1).reverse(); out.push(...up(l)); la = kc = goUp ? s.b : s.a; cur = at(l.at(-1)); }
    while (la !== lb) { const d = lb > la ? 1 : -1, s = this.d.stairs[(d > 0 ? la : la - 1) - 1], l = d > 0 ? s.p : [...s.p].reverse(); add(kc === 0 ? this.ground(cur, 0, at(l[0]), 1) : [{ k: kc, ...this.walk(kc, cur.x, cur.z, l[0][0], l[0][2]) }]); out.push(...up(l)); la += d; kc = la; cur = at(l.at(-1)); }
    add(kc <= 1 && kb <= 1 ? this.ground(cur, kc, b, kb) : [{ k: kc, ...this.walk(kc, cur.x, cur.z, b.x, b.z) }]); if (!ok && !near) { const F = this.perch(a, b, true); if (F) { const r = down(F); if (r.ok) return r; } } return { p: out, ok, ka, kb };
  }
}

// ==================== 地上的铅笔虚线 ====================
const GAP = 1.08, MAX = 170, UP = new THREE.Vector3(0, 1, 0), _m = new THREE.Matrix4(), _q = new THREE.Quaternion(), _p = new THREE.Vector3(), _s = new THREE.Vector3(), ZERO = new THREE.Matrix4().makeScale(0, 0, 0);
class Trail {
  constructor(scene, col) {
    this.col = col; const c = document.createElement('canvas'); c.width = 48; c.height = 128; const g = c.getContext('2d'); g.lineCap = 'round'; g.strokeStyle = 'rgba(255,255,255,.96)'; g.lineWidth = 38; g.beginPath(); g.moveTo(24, 22); g.lineTo(24, 106); g.stroke(); g.strokeStyle = '#1f4fa3'; g.lineWidth = 24; g.beginPath(); g.moveTo(24, 22); g.quadraticCurveTo(27, 64, 23, 106); g.stroke(); g.globalCompositeOperation = 'source-atop'; g.strokeStyle = 'rgba(255,255,255,.34)'; g.lineWidth = 1.4; let s = 3; for (let i = 0; i < 46; i++) { s = (s * 16807) % 2147483647; const y = 8 + (s % 112), x = 14 + ((s >> 7) % 18); g.beginPath(); g.moveTo(x, y); g.lineTo(x + 6, y - 5); g.stroke(); } // 铅笔的沙沙纹
    this.tex = new THREE.CanvasTexture(c); this.tex.colorSpace = THREE.SRGBColorSpace; this.tex.anisotropy = 4; this.geo = new THREE.PlaneGeometry(0.5, 0.74).rotateX(-Math.PI / 2); this.mat = new THREE.MeshBasicMaterial({ map: this.tex, transparent: true, depthWrite: false, fog: false, toneMapped: false, side: THREE.DoubleSide, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4 }); this.mesh = new THREE.InstancedMesh(this.geo, this.mat, MAX); this.mesh.count = 0; this.mesh.frustumCulled = false; this.mesh.renderOrder = 2; this.mesh.name = '铅笔虚线'; scene.add(this.mesh);
    const k = document.createElement('canvas'); k.width = k.height = 96; const a = k.getContext('2d'); a.lineJoin = 'round'; a.beginPath(); a.moveTo(48, 88); a.lineTo(16, 48); a.lineTo(34, 48); a.lineTo(34, 10); a.lineTo(62, 10); a.lineTo(62, 48); a.lineTo(80, 48); a.closePath(); a.lineWidth = 12; a.strokeStyle = '#fff'; a.stroke(); a.fillStyle = '#ffc93c'; a.fill(); a.lineWidth = 4; a.strokeStyle = '#2a4f8f'; a.stroke(); this.aTex = new THREE.CanvasTexture(k); this.aTex.colorSpace = THREE.SRGBColorSpace; this.arrow = new THREE.Sprite(new THREE.SpriteMaterial({ map: this.aTex, transparent: true, depthTest: false, depthWrite: false, fog: false, toneMapped: false })); this.arrow.visible = false; this.arrow.renderOrder = 9; scene.add(this.arrow); this.P = []; this.clear();
  }
  clear() { this.P = []; this.L = []; this.head = 0; this.grown = 0; this.mesh.count = 0; this.arrow.visible = false; }
  /** 铺一条新的。grown 是一上来就画好几根（换路时不从头长） */
  lay(pts, grown = 0) {
    this.L = pts; this.P = []; this.head = 0; let s = GAP * 0.9; for (let i = 1, d0 = 0; i < pts.length && this.P.length < MAX; i++) { const a = pts[i - 1], b = pts[i], l = Math.hypot(b[0] - a[0], b[2] - a[2]); if (l < 1e-4) continue; while (s <= d0 + l && this.P.length < MAX) { const k = (s - d0) / l, x = a[0] + (b[0] - a[0]) * k, z = a[2] + (b[2] - a[2]) * k, base = a[1] != null && b[1] != null ? a[1] + (b[1] - a[1]) * k : a[3], h = this.col.down(x, base + 1.25, z, 2.2), y = h ? h.y : base; this.P.push([x, y + 0.045, z, Math.atan2(b[0] - a[0], b[2] - a[2]), Math.sin(this.P.length * 12.9898) * 0.05]); s += GAP; } d0 += l; }
    this.grown = Math.min(grown, this.P.length); for (let i = 0; i < this.grown; i++) this.put(i, 1); this.mesh.count = this.grown; this.mesh.instanceMatrix.needsUpdate = true;
  }
  put(i, k) { const p = this.P[i]; _m.compose(_p.set(p[0], p[1], p[2]), _q.setFromAxisAngle(UP, p[3] + p[4]), _s.set(k, 1, k)); this.mesh.setMatrixAt(i, _m); }
  /** 走过的收起来，前面的一根根画出去。返回离虚线多远 */
  step(dt, m, clear) {
    if (!this.P.length) return 0; let best = 1e9, n = -1; const to = Math.min(this.P.length, this.head + 7);
    for (let i = this.head; i < to; i++) { const p = this.P[i], dy = Math.abs(p[1] - m.y), l = Math.hypot(p[0] - m.x, p[2] - m.z), d = l + dy; if (d < best) best = d; if (dy < 0.75 && (l < 0.8 || (l < 2 && clear(p)))) n = i; } // 隔着墙的、高出一截的，离得再近也不算走过
    let dirty = false; if (n >= 0) for (; this.head <= n && this.head < this.P.length; this.head++) { this.mesh.setMatrixAt(this.head, ZERO); dirty = true; } if (this.grown < this.P.length) { const g = Math.min(this.P.length, this.grown + Math.max(1, Math.ceil(dt * 90))); for (let i = this.grown; i < g; i++) if (i >= this.head) this.put(i, 1); else this.mesh.setMatrixAt(i, ZERO); this.grown = g; this.mesh.count = g; dirty = true; } if (dirty) this.mesh.instanceMatrix.needsUpdate = true; return best; }
  dispose() { this.mesh.removeFromParent(); this.arrow.removeFromParent(); this.geo.dispose(); this.mat.dispose(); this.tex.dispose(); this.aTex.dispose(); this.arrow.material.dispose(); this.mesh.dispose(); }
}

// ==================== 画图纸：白线一层，蜡笔颜色一层 ====================
const PEN = { wall: [2.7, 1], inner: [1.9, 0.95], mid: [1.5, 0.92], thin: [0.85, 0.6], dash: [1.1, 0.7, [5, 4]], fence: [2.4, 0.95], hedge: [2.5, 0.88] };
const trace = (c, q, X, Z, s) => { c.beginPath(); if (q[1] === 'c') { c.arc(X(q[2]), Z(q[3]), Math.max(0.4, q[4] * s), 0, 7); return; } for (let i = 2; i < q.length; i += 2) c[i === 2 ? 'moveTo' : 'lineTo'](X(q[i]), Z(q[i + 1])); if (q[1] === 'p') c.closePath(); };
function drawLines(c, shapes, X, Z, s) {
  c.lineJoin = 'round'; c.lineCap = 'round'; const W = (a) => `rgba(240,248,255,${a})`;
  for (const q of shapes) {
    const [k, w] = q[0].split(':'); c.setLineDash([]); trace(c, q, X, Z, s);
    if (k === 'path') { c.lineCap = 'butt'; c.strokeStyle = W(0.62); c.lineWidth = Math.max(3, w * s); c.stroke(); c.globalCompositeOperation = 'destination-out'; c.strokeStyle = '#000'; c.lineWidth = Math.max(1.4, w * s - 1.8); c.stroke(); c.globalCompositeOperation = 'source-over'; c.strokeStyle = W(0.07); c.stroke(); c.lineCap = 'round'; continue; }
    if (k === 'rail') { c.setLineDash([1.6, 3.6]); c.lineCap = 'butt'; c.strokeStyle = W(0.85); c.lineWidth = Math.max(5, 2.6 * s); c.stroke(); c.setLineDash([]); c.strokeStyle = W(1); c.lineWidth = Math.max(3.4, 1.5 * s); c.stroke(); c.globalCompositeOperation = 'destination-out'; c.lineWidth = Math.max(1.4, 1.5 * s - 2); c.stroke(); c.globalCompositeOperation = 'source-over'; c.lineCap = 'round'; continue; }
    if (k === 'dot' || k === 'pier') { c.fillStyle = W(k === 'pier' ? 0.95 : 0.8); c.fill(); continue; }
    if (k === 'tree') { c.fillStyle = W(0.07); c.fill(); c.strokeStyle = W(0.72); c.lineWidth = 0.95; c.setLineDash([3.2, 1.8]); c.stroke(); continue; }
    if (k === 'flower') { const x = X(q[2]), y = Z(q[3]), r = Math.max(1.5, q[4] * s * 0.62); c.strokeStyle = W(0.68); c.lineWidth = 0.75; for (let i = 0; i < 5; i++) { const a = i * 1.2566 + q[2]; c.beginPath(); c.arc(x + Math.cos(a) * r, y + Math.sin(a) * r, r * 0.72, 0, 7); c.stroke(); } continue; }
    if (k === 'bed') { c.fillStyle = W(0.055); c.fill(); c.strokeStyle = W(0.9); c.lineWidth = 1.3; c.stroke(); continue; }
    if (k === 'castle') { c.fillStyle = W(0.17); c.fill(); c.strokeStyle = W(1); c.lineWidth = 2.8; c.stroke(); continue; }
    const p = PEN[k] || PEN.thin; c.strokeStyle = W(p[1]); c.lineWidth = p[0]; if (p[2]) c.setLineDash(p[2]); c.stroke();
  }
}
/** 蜡笔一道一道涂上去。t 是涂到几成 */
function crayon(c, pl, X, Z, s, t) {
  for (const a of pl.a) { const q = ['', 'p', ...a]; let x0 = 1e9, x1 = -1e9, z0 = 1e9, z1 = -1e9; for (let i = 0; i < a.length; i += 2) { x0 = Math.min(x0, X(a[i])); x1 = Math.max(x1, X(a[i])); z0 = Math.min(z0, Z(a[i + 1])); z1 = Math.max(z1, Z(a[i + 1])); } c.save(); trace(c, q, X, Z, s); c.clip(); c.globalAlpha = 0.72 * t; c.fillStyle = pl.c; c.fillRect(x0, z0, x1 - x0, z1 - z0); const L = x1 - x0 + z1 - z0, to = L * t; c.lineCap = 'round'; let n = 0; for (let d = 0; d < to; d += 3.6, n++) { const j = Math.sin(n * 7.7 + x0) * 2; c.globalAlpha = 0.5 + 0.3 * Math.sin(n * 3.1); c.strokeStyle = n % 3 ? pl.c : '#fff6df'; c.lineWidth = n % 3 ? 3.4 : 1.1; c.beginPath(); c.moveTo(x0 + d + j, z0 - 2); c.lineTo(x0 + d - (z1 - z0) + j, z1 + 2); c.stroke(); } c.restore(); }
}
class Pane {
  constructor(d, k) { this.d = d; this.k = k; this.root = el('div', 'm-pane'); this.in = el('div', 'm-in'); this.c1 = el('canvas', ''); this.c2 = el('canvas', ''); this.pins = el('div', 'm-pins'); this.heads = el('div', 'm-heads'); this.in.append(this.c1, this.c2, this.pins, this.heads); this.name = el('b', 'm-name', d.names[k]); this.root.append(this.in, this.name); this.x = this.y = 0; this.full = false; this.H = new Map(); for (const p of d.places) if (p.lv === k) { const b = el('button', `m-pin${p.u ? ' up' : ''}`, icon(p.k) + `<span>${p.t.split('|').map((t) => `<i>${t}</i>`).join('')}</span>`); b.dataset.p = p.k; b.tabIndex = -1; b.setAttribute('aria-label', p.n); b.style.setProperty('--c', p.c); p.el = b; this.pins.append(b); } }
  /** 放进 w×h 的框。图钉之间至少 48 像素，太小就放大、能拖着看 */
  size(w, h, done) {
    const b = this.d.box[this.k], bw = b[2] - b[0], bh = b[3] - b[1], fit = Math.min(w / bw, h / bh), min = this.k ? 6 : w < 380 ? 1.86 : 2.2; /* 窄手机：左右各让出半个图钉，过山车和停车场都露全 */ this.w = w; this.h = h; this.fit = fit; this.can = fit < min - 0.02; const s = this.full ? fit : Math.max(fit, min); this.root.style.width = `${w}px`; this.root.style.height = `${h}px`; this.root.classList.toggle('far', this.full && this.can); if (s === this.s) return; this.s = s;
    this.W = bw * s; this.Hh = bh * s; const D = Math.min(2, devicePixelRatio || 1); for (const c of [this.c1, this.c2]) { c.width = Math.round(this.W * D); c.height = Math.round(this.Hh * D); c.style.width = `${this.W}px`; c.style.height = `${this.Hh}px`; } this.D = D; const g = this.c2.getContext('2d'); g.setTransform(D, 0, 0, D, 0, 0); drawLines(g, this.d.shapes[this.k], (x) => (x - b[0]) * s, (z) => (z - b[1]) * s, s); this.paint(done); for (const p of this.d.places) if (p.lv === this.k) { p.el.style.left = `${this.X(p.pin[0])}px`; p.el.style.top = `${this.Z(p.pin[1])}px`; } this.dots();
  }
  /** 一闪一闪的点。L：[[x, z], …]，不写就照原来的重摆一遍 */
  dots(L) { if (L) { this.B?.forEach((q) => q.e.remove()); this.B = L.map((q) => { const e = el('i', 'm-dot'); this.pins.append(e); return { e, q }; }); } for (const { e, q } of this.B || []) { e.style.left = `${this.X(q[0])}px`; e.style.top = `${this.Z(q[1])}px`; } }
  /** 左右边上只露半个的图钉：整张图挪一点，让它露全 */
  /** 钉和字不切半个：先左右挪，再上下挪，离人近的先顾；实在装不下的边上那一两颗先藏起来，手一拖就回来 */
  settle() {
    if (!this.can || this.full) return; const [cx, cy] = [this.w / 2 - this.x, this.h / 2 - this.y], L = this.d.places.filter((p) => p.lv === this.k).map((p) => { const a = this.X(p.pin[0]), b = this.Z(p.pin[1]), l = p.el.lastChild; return { p, a, b, r: Math.max(24, l.offsetWidth / 2 + 2), dn: 14 + (l.offsetHeight || 14), k: 1 + 120 / (40 + Math.hypot(a - cx, b - cy)) }; });
    const cutX = (q) => Math.abs(q.a + this.x) < q.r || Math.abs(q.a + this.x - this.w) < q.r, cutY = (q) => { const y = q.b + this.y, c = (e) => y - 19 < e && y + q.dn > e; return c(0) || c(this.h); }, inX = (q) => q.a + this.x > -q.r && q.a + this.x < this.w + q.r, inY = (q) => q.b + this.y > -q.dn && q.b + this.y < this.h + 19;
    const best = (f, go, m) => { let B = null; for (let i = 0; i <= m && B?.n !== 0; i += 3) for (const s of i ? [i, -i] : [0]) { go(s); const n = L.reduce((o, q) => o + (f(q) ? q.k : 0), 0); if (!B || n < B.n) B = { n, s }; } go(B.s); }, x0 = this.x, y0 = this.y; best((q) => inY(q) && cutX(q), (s) => this.pan(x0 + s, y0), 90); const x1 = this.x; best((q) => inX(q) && cutY(q), (s) => this.pan(x1, y0 + s), 90);
    this.hid = L.filter((q) => (inY(q) && cutX(q)) || (inX(q) && cutY(q))).map((q) => q.p.el); for (const e of this.hid) e.style.visibility = 'hidden';
  }
  X(x) { return (x - this.d.box[this.k][0]) * this.s; } Z(z) { return (z - this.d.box[this.k][1]) * this.s; }
  paint(done) { const g = this.c1.getContext('2d'), b = this.d.box[this.k], s = this.s, st = this.k ? 2 : 10; g.setTransform(this.D, 0, 0, this.D, 0, 0); g.clearRect(0, 0, this.W, this.Hh); g.lineWidth = 0.6; g.strokeStyle = 'rgba(214,234,255,.17)'; g.beginPath(); for (let x = Math.ceil(b[0] / st) * st; x < b[2]; x += st) { g.moveTo(this.X(x), 0); g.lineTo(this.X(x), this.Hh); } for (let z = Math.ceil(b[1] / st) * st; z < b[3]; z += st) { g.moveTo(0, this.Z(z)); g.lineTo(this.W, this.Z(z)); } g.stroke(); for (const p of this.d.places) if (p.lv === this.k) { const t = done(p.k); if (t > 0) crayon(g, p, (x) => this.X(x), (z) => this.Z(z), s, t); p.el.classList.toggle('on', t > 0); } }
  pan(x, y) { if (this.hid) { for (const e of this.hid) e.style.visibility = ''; this.hid = null; } const f = (v, a, b) => (b <= a ? (a - b) / 2 : clamp(v, a - b - 16, 16)); this.x = f(x, this.w, this.W); this.y = f(y, this.h, this.Hh); this.in.style.transform = `translate3d(${this.x}px,${this.y}px,0)`; }
  center(x, z) { this.pan(this.w / 2 - this.X(x), this.h / 2 - this.Z(z)); }
}

// ==================== 回大门口：图纸右下角的大圆钮。按住，圆圈转满半秒，人就回到城堡大门前，脸朝城堡 ====================
const HOME = { sec: 0.5, yaw: Math.PI, at: [[0, 9], [-1.5, 9], [1.5, 9], [-3, 9], [3, 9], [-0.75, 10.6], [0.75, 10.6], [-2.25, 10.6]] }; // 大门前的平地，八个人各站各的
const GATE = svg(84, `<circle cx="42" cy="42" r="40" fill="#fff6df"/><path d="M29 54V31h26v23z" fill="#f1e2c2" stroke="#7a5a3a" stroke-width="2" stroke-linejoin="round"/><path d="M29 31v-5h5v5M39.500 31v-5h5v5M50 31v-5h5v5" fill="#f1e2c2" stroke="#7a5a3a" stroke-width="2" stroke-linejoin="round"/><path d="M17 54V27h12v27zM55 54V27h12v27z" fill="#fbf0d8" stroke="#7a5a3a" stroke-width="2" stroke-linejoin="round"/><path d="M14.500 27L23 13l8.500 14zM52.500 27L61 13l8.500 14z" fill="#4f7fd0" stroke="#2f4f8f" stroke-width="2" stroke-linejoin="round"/><path d="M34 54V44a8 8 0 0116 0v10z" fill="#a5602c" stroke="#6b3a17" stroke-width="2"/><path d="M42 36.500V54" stroke="#6b3a17" stroke-width="1.600"/><circle cx="39.500" cy="47" r="1.200" fill="#ffd24a"/><circle cx="44.500" cy="47" r="1.200" fill="#ffd24a"/><path d="M13 54h58" stroke="#7a5a3a" stroke-width="2.500" stroke-linecap="round"/><text x="42" y="69" text-anchor="middle" font-size="13" font-weight="800" fill="#5a3a1c">回大门口</text><circle cx="42" cy="42" r="38.500" fill="none" stroke="rgba(122,90,58,.22)" stroke-width="5"/><circle class="m-ring" cx="42" cy="42" r="38.500" fill="none" stroke="#ff7f32" stroke-width="6" stroke-linecap="round" pathLength="100" transform="rotate(-90 42 42)"/>`);
const HOME_CSS = `.m-home{position:absolute;right:11px;bottom:11px;width:84px;height:84px;padding:0;border:0;border-radius:50%;background:none;z-index:5;filter:drop-shadow(0 3px 5px rgba(8,24,60,.5));transition:transform .15s;user-select:none;-webkit-user-select:none;-webkit-touch-callout:none}.m-home svg{display:block;width:100%;height:100%;pointer-events:none}.m-home text{font-family:inherit}
.m-ring{opacity:0;stroke-dasharray:0 200;transition:stroke-dasharray .18s ease-out}.m-home.down{transform:scale(1.06)}.m-home.down .m-ring{opacity:1;stroke-dasharray:100 200;transition:stroke-dasharray ${HOME.sec}s linear}
.one:not(.side) .m-strip{height:84px;padding-right:96px;flex-direction:column;justify-content:center;align-items:flex-start;gap:4px}.all .m-foot{padding-right:152px}.all .m-rose{right:100px}
.side:not(.slim) .m-row.in{width:84px;align-items:center;align-self:flex-start;max-height:calc(100% - 92px)}.side.slim .m-paper{padding-bottom:102px}`;

// ==================== 装进游戏 ====================
export function mapMod() {
  let g, d, way, trail, btn, row, box, paper, bar, panesEl, tabs, panes = [], open = false, tab = 0, hand = false, one = true, ready = false; const off = new AbortController(), seen = new Set(), born = new Map(), stay = {}; let goal = null, T = 0, uiT = 0, conf = null, partyDone = false, wasLv = -1, told = 0;
  const heads = new Map(), papers = new Map(); let paperGeo, paperMat;
  const play = (n, o) => g.sound?.snd?.play?.(n, o), toast = (t, ms) => g.hud.toast(t, ms);
  const colorOf = (s) => (s < 0 ? g.net.look?.[0] ?? 0 : g.net.who.get(s)?.av.color ?? 0) % PEOPLE.length;
  /** 叫什么：平时叫「爷爷」；有两个爷爷，才用词表里的名字 */
  const label = (s) => { const c = colorOf(s); let n = colorOf(-1) === c ? 1 : 0; for (const k of g.net.who.keys()) if (colorOf(k) === c) n++; return n > 1 ? g.net.who.get(s)?.av.name || PEOPLE[c][1] : PEOPLE[c][1]; };
  const seatOf = (s) => g.toys?.bySlot?.get(s), pos = (s) => g.net.who.get(s)?.m, there = (s) => { const m = pos(s); return !!m && m.y > -50; };
  const lvl = (m) => way.level(m.x, m.y, m.z);
  const save = () => { try { localStorage.setItem(KEY, JSON.stringify({ v: 1, k: [...seen], full: partyDone })); } catch { /* 手机存不了东西：这次玩的时候还在，关掉就没了 */ } };
  const tint = (k) => (seen.has(k) ? (born.has(k) ? clamp((T - born.get(k)) / 0.9, 0.001, 1) : 1) : 0);

  // ---------- 去过就涂色 ----------
  function visit(dt) { const b = g.body, k = lvl(b); for (const p of d.places) { if (seen.has(p.k)) continue; const inn = Math.hypot(b.x - p.p[0], b.z - p.p[2]) < p.r && (p.lv ? b.y > p.p[1] - 2.4 && b.y < (p.top || p.p[1] + 2.4) : k === 0 && b.y < 10); if (!inn) { stay[p.k] = 0; continue; } if ((stay[p.k] = (stay[p.k] || 0) + dt) < STAY) continue; seen.add(p.k); born.set(p.k, open ? T : Infinity); save(); play('叮'); toast(`图纸涂上一块：${p.n}`, 2400); btn.classList.remove('wig'); void btn.offsetWidth; btn.classList.add('wig'); if (seen.size === d.places.length && !partyDone) { partyDone = true; save(); party(); } count(); } }
  function count() { for (const e of box.querySelectorAll('.m-n')) e.textContent = `涂了 ${seen.size} 块`; }
  function party() { toast('整张图纸都涂满啦！', 5000); play('彩纸炮'); const c = el('canvas', 'm-conf'); g.hud.hud.append(c); const w = (c.width = g.root.clientWidth), h = (c.height = g.root.clientHeight), C = ['#ffcf4d', '#ff8fb0', '#6fd0f5', '#8fdc7a', '#c59cf2', '#fff']; conf = { c, t: 0, L: Array.from({ length: 130 }, (_, i) => ({ x: Math.random() * w, y: -20 - Math.random() * h * 0.7, v: 90 + Math.random() * 110, w: 7 + Math.random() * 7, a: Math.random() * 6, s: 1.2 + Math.random() * 2, c: C[i % 6] })) }; }
  function confetti(dt) { if (!conf) return; conf.t += dt; const c = conf.c.getContext('2d'); c.clearRect(0, 0, conf.c.width, conf.c.height); for (const p of conf.L) { p.y += p.v * dt; p.a += p.s * dt; c.save(); c.translate(p.x + Math.sin(p.a) * 22, p.y); c.rotate(p.a); c.fillStyle = p.c; c.fillRect(-p.w / 2, -p.w / 4, p.w, p.w / 2); c.restore(); } if (conf.t > 6.5) { conf.c.remove(); conf = null; } }

  // ---------- 展开、卷起 ----------
  function set(v) { if (v === open || !ready) return; open = v; btn.setAttribute('aria-expanded', v); btn.classList.toggle('on', v); g.hud.hud.classList.toggle('m-open', v); hold(v); play('窸窣'); if (v) { g.input.unlock?.(); hand = false; tab = lvl(g.body); wasLv = tab; box.hidden = false; for (const [k, t] of born) if (t === Infinity) born.set(k, T + 0.35); count(); layout(); ui(true); if (!told) { told = 1; toast('从皮筒里抽出图纸！点一下，地上就有虚线', 3200); } } else { if (told === 1) { told = 2; if (!goal) toast('图纸插回皮筒啦', 1600); } box.hidden = true; row.classList.remove('in'); g.hud.hud.append(row); g.canvas.focus?.(); } }
  function hold(v) { g.net.objOp?.(HELD_NO(g.net.slot), OP.SET, v ? 1 : 0); }
  /** 让开摇杆和按钮，剩下最大的一块放图纸 */
  function room() {
    const R = g.root.getBoundingClientRect(), W = R.width, H = R.height, ob = [], see = (e) => { const r = e?.getBoundingClientRect(); if (r && r.width > 4 && r.height > 4) ob.push([r.left - R.left, r.top - R.top, r.right - R.left, r.bottom - R.top]); }; if (g.hud.hud.classList.contains('touch')) { see(g.hud.hud.querySelector('.g-joy b')); g.hud.hud.querySelectorAll('.g-btns button').forEach(see); } const cs = getComputedStyle(g.hud.hud), sl = parseFloat(cs.paddingLeft) || 0, sr = parseFloat(cs.paddingRight) || 0, sb = parseFloat(cs.paddingBottom) || 0, st = parseFloat(cs.paddingTop) || 0;
    const b = btn.getBoundingClientRect(), bl = b.left - R.left - 8, bb = b.bottom - R.top + 8, left = ob.filter((o) => o[2] < W * 0.5), right = ob.filter((o) => o[2] >= W * 0.5), top = Math.min(H - 8 - sb, ...ob.map((o) => o[1] - 8)), C = [[Math.max(8 + sl, ...left.map((o) => o[2] + 8)), 8 + st, Math.min(bl, ...right.map((o) => o[0] - 8)), H - 8 - sb], [8 + sl, bb, W - 8 - sr, top], [8 + sl, 8 + st, bl, top]]; return C.sort((p, q) => Math.min(q[2] - q[0] - 60, q[3] - q[1] - 60) - Math.min(p[2] - p[0] - 60, p[3] - p[1] - 60))[0];
  }
  function layout() {
    if (!open) return; let [x0, y0, x1, y1] = room(), w = x1 - x0, h = y1 - y0; one = !(w >= 800 && h >= 470); if (!one) { const n = Math.min(w, h * 1.56); x0 += (w - n) / 2; w = n; } const side = one && h < 430, slim = side && w < 520; /* 又窄又矮：大圆钮放到图下面 */ box.className = `m-map ${one ? 'one' : 'all'}${side ? ' side' : ''}${slim ? ' slim' : ''}`; Object.assign(box.style, { left: `${x0}px`, top: `${y0}px`, width: `${w}px`, height: `${h}px` }); const hs = g.hud.hud.style; hs.setProperty('--mx', `${x0 + (one ? w - 92 : w) / 2}px`); hs.setProperty('--my', `${y0 + h - (one && !side ? 11 : 14)}px`); hs.setProperty('--mw', `${w - (one ? 122 : 240)}px`); /* 话让开右下角的大圆钮 */ row.classList.add('in'); bar.append(row); const n = g.net.who.size, pad = 10;
    if (one) { const iw = w - pad * 2 - (side ? 56 + (slim ? (n ? 62 : 0) : 92) : 0), ih = h - pad * 2 - (side ? (slim ? 92 : 0) : 144 + (n ? 54 * Math.ceil((n * 50) / (w - pad * 2)) : 0)); for (const p of panes) { p.root.hidden = p.k !== tab; if (p.k === tab) p.size(iw, ih, tint); } }
    else { const ih = h - pad * 2 - 58, s = Math.min(ih / 258, (w - pad * 2 - 14) / (266 + 258 * 0.6)), gw = Math.round(266 * s), rw = w - pad * 2 - 14 - gw, rh = Math.floor((ih - 98 - 20) / 3); for (const p of panes) { p.root.hidden = false; p.size(p.k ? rw : gw, p.k ? rh : ih, tint); } }
    tabs.forEach((t, i) => t.classList.toggle('on', i === tab)); for (const p of panes) if (!p.root.hidden) { const m = g.body, k = lvl(m); if (p.can && !p.full && (k === p.k || (p.k === 0 && k > 0))) p.center(m.x, m.z), p.settle(); else p.center((d.box[p.k][0] + d.box[p.k][2]) / 2, (d.box[p.k][1] + d.box[p.k][3]) / 2); p.zoom.hidden = !p.can; p.zoom.textContent = p.full ? '放大' : '全图'; }
  }
  function pick(k) { tab = k; hand = k !== lvl(g.body); layout(); ui(true); }

  // ---------- 小头像 ----------
  function rowUI() {
    const b = g.body, y = g.cam?.yaw || 0, c = Math.cos(y), s = Math.sin(y), my = lvl(b); for (const k of g.net.who.keys()) if (!heads.has(k)) { const e = el('button', 'm-h'); e.dataset.w = k; e.tabIndex = -1; e.onclick = () => go({ w: k }); row.append(e); heads.set(k, { e, c: -1 }); }
    for (const [k, h] of heads) { const o = g.net.who.get(k); if (!o) { h.e.remove(); heads.delete(k); continue; } const col = colorOf(k), nm = label(k); if (h.c !== col) { h.c = col; h.e.innerHTML = `<u></u>${headSVG(col)}<em></em>`; face(h.e, col); h.e.style.setProperty('--r', RING[k % 8]); } if (h.n !== nm) { h.n = nm; h.e.setAttribute('aria-label', `去找${nm}`); h.e.title = nm; } const ok = there(k), m = o.m, dx = m.x - b.x, dz = m.z - b.z, l = ok ? lvl(m) : my, dl = Math.max(1, l) - Math.max(1, my), near = Math.hypot(dx, dz) < 2.5 && !dl; h.e.classList.toggle('off', !!o.off || !ok); h.e.classList.toggle('go', goal?.w === k); const u = h.e.firstChild, em = h.e.lastChild; u.style.display = near || !ok ? 'none' : ''; const ra = Math.atan2(dx * c - dz * s, -dx * s - dz * c); if (Math.abs(ra - (h.ra ?? 9)) > 0.03) { h.ra = ra; u.style.transform = `rotate(${ra.toFixed(2)}rad)`; } const t = !ok ? '' : seatOf(k)?.kind === 'co' ? '坐车' : dl > 0 ? '▲楼上' : dl < 0 ? '▼楼下' : ''; if (h.t !== t) { h.t = t; em.textContent = t; em.className = dl < 0 ? 'dn' : ''; } }
  }
  /** 图上的小头像：尖尖指着真位置；挤在一起就互相推开，用细线牵着 */
  function spots() {
    const all = [[-1, g.view || g.body], ...[...g.net.who.keys()].filter(there).map((k) => [k, pos(k)])], my = lvl(g.body);
    for (const p of panes) {
      if (p.root.hidden) continue; const L = []; for (const [k, m] of all) { const l = lvl(m); const inCastle = l > 0; if (p.k === 0 ? false : !inCastle) continue; const here = p.k === 0 || l === p.k; if (!here && !one) continue; L.push({ k, here, dl: p.k === 0 ? (l > 0 ? l : m.y > 2.2 ? 9 : 0) : l - p.k, tx: p.X(m.x), ty: p.Z(m.z), yaw: m.yaw }); }
      for (const q of L) { let h = p.H.get(q.k); if (!h) { const e = el(q.k < 0 ? 'div' : 'button', `m-at${q.k < 0 ? ' me' : ''}`, '<s></s><span></span><em></em><q></q>'); if (q.k >= 0) { e.dataset.w = q.k; e.tabIndex = -1; } p.heads.append(e); h = { e, c: -1, ox: 0, oy: -36 }; p.H.set(q.k, h); } q.h = h; const c = colorOf(q.k); if (h.c !== c) { h.c = c; h.e.children[1].innerHTML = headSVG(c); face(h.e, c); h.e.style.setProperty('--r', q.k < 0 ? '#ffd24a' : RING[q.k % 8]); if (q.k >= 0) h.e.setAttribute('aria-label', `去找${label(q.k)}`); } h.ox *= 0.8; h.oy += (-36 - h.oy) * 0.2; q.x = q.tx + h.ox + (q.k % 3) * 0.4; q.y = q.ty + h.oy + (q.k % 2) * 0.4; }
      for (let it = 0; it < 24; it++) for (let i = 0; i < L.length; i++) for (let j = i + 1; j < L.length; j++) { const a = L[i], b = L[j]; let dx = b.x - a.x, dy = b.y - a.y, r = Math.hypot(dx, dy); if (r < 0.01) { dx = Math.cos(j * 2.4); dy = Math.sin(j * 2.4); r = 1; } if (r < 49) { const f = ((49 - r) / 2) * 0.7; a.x -= (dx / r) * f; a.y -= (dy / r) * f; b.x += (dx / r) * f; b.y += (dy / r) * f; } }
      const on = new Set(); for (const q of L) { const h = q.h; q.x = clamp(q.x, 25, p.W - 25); q.y = clamp(q.y, 25, p.Hh - 25); h.ox = q.x - q.tx; h.oy = q.y - q.ty; on.add(q.k); const r = Math.hypot(h.ox, h.oy), e = h.e; const s = e.children[0], v = [q.x, q.y, q.yaw * 8]; if (!h.v || v.some((n, i) => Math.abs(n - h.v[i]) > 0.6)) { h.v = v; /* 动了半个像素以上才挪，人站着不动就一点不费力 */ e.style.transform = `translate3d(${q.x.toFixed(1)}px,${q.y.toFixed(1)}px,0)`; s.style.width = `${r.toFixed(1)}px`; s.style.transform = `rotate(${Math.atan2(-h.oy, -h.ox).toFixed(3)}rad)`; e.children[3].style.transform = `translate(${(-h.ox).toFixed(1)}px,${(-h.oy).toFixed(1)}px) rotate(${(Math.PI - q.yaw).toFixed(2)}rad)`; } const t = q.dl === 9 ? '高处' : p.k === 0 ? ['', '一层', '二层', '屋顶'][q.dl] : q.dl > 0 ? '▲楼上' : q.dl < 0 ? '▼楼下' : ''; const tx = q.k >= 0 && seatOf(q.k)?.kind === 'co' ? '坐车' : t; if (h.t !== tx) { h.t = tx; e.children[2].textContent = tx; } e.classList.toggle('gh', !q.here); e.classList.toggle('off', q.k >= 0 && !!g.net.who.get(q.k)?.off); e.classList.toggle('go', goal?.w === q.k); }
      for (const [k, h] of p.H) if (!on.has(k)) { h.e.remove(); p.H.delete(k); }
    }
  }
  let nWho = 0; function ui() { rowUI(); row.hidden = !g.net.who.size; if (!open) return; if (nWho !== g.net.who.size) { nWho = g.net.who.size; layout(); } const k = lvl(g.body); if (k !== wasLv) { wasLv = k; if (one && !hand) { tab = k; layout(); } } spots(); for (const p of d.places) p.el.classList.toggle('go', goal?.p === p); }

  // ---------- 带路 ----------
  /** 要去哪：人坐过山车就去站台等；坐会转的就去它旁边 */
  function aim() { if (goal.p) { const p = goal.p.p; return { x: p[0], y: p[1], z: p[2] }; } const s = seatOf(goal.w), m = pos(goal.w); if (s?.kind === 'co') return STATION; if (s?.kind === 'spin' && s.center) return { x: s.center.x, y: 0, z: s.center.z }; return { x: m.x, y: m.y, z: m.z }; }
  function lead(q) { if (!ready) return; const p = q.k ? d.places.find((x) => x.k === q.k) : null; if (p ? goal?.p === p : goal && goal.w === q.w) { stop(); toast('虚线擦掉啦'); ui(); return; } if (!p && !there(q.w)) { toast('等一下，还没看见他们在哪'); return; } goal = p ? { p, n: p.n } : { w: q.w, n: label(q.w) }; goal.new = true; plan(); play('粉笔'); const up = goal.r ? Math.max(1, goal.r.kb) - Math.max(1, goal.r.ka) : 0, co = goal.w != null && seatOf(goal.w)?.kind === 'co'; if (g.body.st === ST.HELD) toast('下来以后，跟着地上的虚线走'); else if (co) toast(`${goal.n}在坐过山车，去站台等`, 2800); else toast(up > 0 ? `跟着虚线上楼找${goal.n}` : up < 0 ? `跟着虚线下楼找${goal.n}` : p ? `跟着虚线去${goal.n}` : `跟着虚线找${goal.n}`, 2400); ui(); }
  function plan() { const b = g.body; if (b.st === ST.HELD) { goal.wait = true; trail.clear(); return; } goal.wait = false; const a = aim(), r = way.route(b, a); goal.at = a; goal.r = r; goal.T = T; goal.bad = 0; trail.lay(r.p, goal.new ? 0 : 60); goal.new = false; }
  function stop() { goal = null; trail?.clear(); }
  function guide(dt) {
    if (!goal) return; const b = g.body, v = g.view || b; if (goal.w != null && !g.net.who.has(goal.w)) { toast(g.net.on ? `${goal.n}先回家了` : '线断了，马上接回来'); stop(); return; } if (b.st === ST.HELD) { if (!goal.wait) { goal.wait = true; trail.clear(); } return; } if (goal.wait) { plan(); return; }
    const a = goal.w != null && !there(goal.w) ? goal.at : aim(), far = Math.hypot(a.x - b.x, a.z - b.z), hy = Math.abs(a.y - b.y), co = goal.w != null && seatOf(goal.w)?.kind === 'co', end = goal.r.p.at(-1), left = end ? Math.hypot(end[0] - b.x, end[2] - b.z) : 99; const same = hy < 1.6 || (lvl(b) === lvl(a) && !(a.y > 12 && hy > 2.4)); // 塔顶那种高地方，到了楼下不算到
    if (goal.w != null && !co ? far < 2.3 && hy < 1.6 : goal.p ? (far < Math.min(goal.p.r * 0.8, 5) && hy < 2.4 && lvl(b) === (goal.p.lv || 0)) || (left < 1.4 && same && far < goal.p.r) : left < 2 && same) { play('叮'); toast(goal.p ? `到${goal.n}啦！` : co ? `在这儿等${goal.n}，马上就到站` : `找到${goal.n}啦！`, 2600); stop(); return; }
    if (!goal.r.ok && left < 1.6 && same) { play('叮'); toast(`${goal.n}就在前面啦！`, 2600); stop(); return; }
    const d2 = trail.step(dt, v, (q) => way.clear(lvl(v), v.x, v.z, q[0], q[2])); goal.bad = d2 > 3 ? goal.bad + dt : 0; const moved = Math.hypot(a.x - goal.at.x, a.z - goal.at.z) + Math.abs(a.y - goal.at.y) * 2; if (T - goal.T > 1 && b.ground && (goal.bad > 0.5 || moved > Math.max(1.6, Math.min(8, far * 0.12)) || (trail.P.length === MAX && MAX - trail.head < 60) || (goal.r.ka !== lvl(b) && Math.max(1, goal.r.ka) === Math.max(1, goal.r.kb)))) plan();
    const A = trail.arrow, m = goal.w != null && there(goal.w) ? pos(goal.w) : a; A.visible = true; const cm = g.world.camera.position, dd = Math.hypot(cm.x - m.x, cm.y - m.y, cm.z - m.z), k = clamp(dd * 0.05, 0.55, 5); A.scale.setScalar(k); A.position.set(m.x, m.y + 1.75 + k * 0.5 + Math.sin(T * 3) * 0.08 * k, m.z);
  }

  // ---------- 点了地方，关上图纸：镜头半秒转到线头那边（照 带路.js 的样子）。镜头不许动的，屏边放个小箭头 ----------
  let want = false, turn = null, edge = null, mark = null, idle = 0; const wrap = (a) => Math.atan2(Math.sin(a), Math.cos(a)), tip = (n) => trail.P[Math.min(trail.P.length - 1, trail.head + n)], _e = new THREE.Vector3();
  function go(q) { const was = goal; lead(q); want = !!goal && goal !== was; turn = null; hush(); }
  function hush() { edge = null; if (mark) mark.style.display = 'none'; }
  function face2(dt) {
    const c = g.cam; if (!goal) { want = false; turn = null; if (edge) hush(); } if (want && !open && trail.P.length && g.body.st !== ST.HELD) { want = false; const p = tip(5), b = g.body; if (g.settings?.still || c.ride || c.idle < 0.3) edge = { t: 0, see: 0 }; else turn = { a: c.yaw, d: wrap(Math.atan2(p[0] - b.x, p[2] - b.z) + Math.PI - c.yaw), q: c.pitch, up: Math.max(0, c.F.camPitch - c.pitch), t: 0 }; }
    if (turn) { if (c.idle < idle || c.ride) { turn = null; edge = { t: 0, see: 0 }; } else { turn.t = Math.min(1, turn.t + dt / 0.5); const k = turn.t * turn.t * (3 - 2 * turn.t); c.yaw = wrap(turn.a + turn.d * k); c.pitch = turn.q + turn.up * k; if (turn.t >= 1) { turn = null; edge = { t: 0, see: 0 }; } } } idle = c.idle;
    if (!edge) return; const p = tip(4), cm = g.world.camera; edge.t += dt; if (!p || edge.t > 12) { hush(); return; } _e.set(p[0], p[1], p[2]).applyMatrix4(cm.matrixWorldInverse); const L = _e.x < 0, z = _e.z; _e.applyMatrix4(cm.projectionMatrix); const see = z < 0 && Math.abs(_e.x) < 0.85 && Math.abs(_e.y) < 0.95; edge.see = see ? edge.see + dt : 0; if (edge.see > 0.4) { hush(); return; }
    if (!mark) { mark = el('div', 'm-edge', svg(44, '<path d="M6 15h17V6l17 16-17 16v-9H6z" fill="#ffc93c" stroke="#fff" stroke-width="5" stroke-linejoin="round"/><path d="M6 15h17V6l17 16-17 16v-9H6z" fill="#ffc93c" stroke="#2a4f8f" stroke-width="2" stroke-linejoin="round"/>')); g.hud.hud.append(mark); } mark.style.display = !see && edge.t > 0.1 && !open && g.body.st !== ST.HELD ? 'block' : 'none'; mark.classList.toggle('l', L);
  }
  /** 让几处一闪一闪：g.map.blink([[x, z], …])，第三个数可以写高度（楼上的画到那一层去）；blink() 就全收掉 */
  let dotKey = ''; function blink(L) { const k = JSON.stringify(L || []); if (!ready || k === dotKey) return; dotKey = k; for (const p of panes) p.dots((L || []).filter((q) => (q[2] == null ? 0 : way.level(q[0], q[2], q[1])) === p.k)); }

  // ---------- 回大门口 ----------
  let home = null, homeT = 0;
  /** 大圆钮：按住转满半秒才走，松早了就退回去。手指滑出去也算松开 */
  function homeBtn() {
    home = el('button', 'm-home', GATE); home.type = 'button'; home.tabIndex = -1; home.setAttribute('aria-label', '回大门口'); let id = null; const sg = { signal: off.signal }, up = (e) => { if (e && e.pointerId !== id) return; if (homeT) { clearTimeout(homeT); homeT = 0; if (e?.type === 'pointerup') toast('按住不放，圆圈转满就回大门口', 2200); } id = null; home.classList.remove('down'); };
    home.addEventListener('pointerdown', (e) => { e.preventDefault(); e.stopPropagation(); if (homeT || e.button > 0) return; id = e.pointerId; try { home.setPointerCapture(id); } catch { /* */ } home.classList.add('down'); play('选中'); homeT = setTimeout(() => { homeT = 0; id = null; home.classList.remove('down'); goHome(); }, HOME.sec * 1000); }, { ...sg, passive: false });
    home.addEventListener('pointermove', (e) => { if (e.pointerId !== id) return; const r = home.getBoundingClientRect(); if (Math.hypot(e.clientX - r.left - r.width / 2, e.clientY - r.top - r.height / 2) > r.width * 0.75) up(e); }, sg); for (const k of ['pointerup', 'pointercancel', 'lostpointercapture']) home.addEventListener(k, up, sg); home.addEventListener('contextmenu', (e) => e.preventDefault(), sg);
    paper.append(el('style', '', HOME_CSS), home);
  }
  /** 手上的事一件件了结：小游戏算中途走开，滑着的停下，爬着的松手，坐着、骑着、开着的下来，抱着的放在原地，牵着、背着的分开。然后蒙一层白云，落在大门前。哪一步出错都不耽误回家 */
  function goHome() {
    const b = g.body, N = g.net, P = g.play, T = g.toys, t = performance.now(), one = (f) => { try { f(); } catch (e) { console.warn('回大门口', e); } }; set(false); stop(); hush(); want = false; turn = null;
    one(() => { if (P?.f) P.free(); if (P?.r?.me) P.bar.querySelector('.p-quit').onclick(); }); one(() => { if (g.fill?.run) g.fill.end(false); }); one(() => { g.mods.find((m) => m?.cl && m.routes)?.stop(b); });
    one(() => { if (!T) return; const w = T.want; T.want = null; T.emote = null; if (w) N.objOp(w.id, OP.FREE); if (T.sit) T.leave(); }); one(() => { if (g.view) Object.assign(g.view, { x: b.x, y: b.y, z: b.z, yaw: b.yaw }); if (g.hands?.what?.()) g.hands.drop(); }); one(() => { const h = N.hold; h?.links?.letGo?.(h.t ?? t); h?.links?.off?.(h.t ?? t); });
    const L = HOME.at, s = Math.max(0, N.slot | 0), W = [...N.who.values()].filter((o) => o.m && !o.off), p = L.find((_, i) => { const q = L[(s + i) % L.length]; return !W.some((o) => Math.hypot(o.m.x - q[0], o.m.z - q[1]) < 0.7); }), i = p ? L.indexOf(p) : 0, [x, z] = L[(s + i) % L.length], y = g.col?.down?.(x, 2, z, 4)?.y ?? 0.03, done = () => { play('叮'); toast('回到大门口啦！', 2200); };
    if (P?.fly) { P.fly([x, y, z], HOME.yaw, { done }); if (P.f && !P.f.fog) P.f.fog = 0.0001; /* 再近也走白云：别人看见的是这儿不见了、那儿落下来，不是一路飞过去 */ } else { b.place(x, y + 0.02, z, HOME.yaw); g.cam.snap(b, HOME.yaw); N.cut?.(); done(); }
  }

  // ---------- 手里的图纸 ----------
  function sheet() { if (!paperGeo) { const c = document.createElement('canvas'); c.width = 256; c.height = 176; const q = c.getContext('2d'); q.fillStyle = '#2a66b4'; q.fillRect(0, 0, 256, 176); const b = d.box[0], s = 160 / 258; q.save(); q.translate(4, 8); drawLines(q, d.shapes[0].filter((x) => /wall|castle|rail|bed|path/.test(x[0])), (x) => (x - b[0]) * s, (z) => (z - b[1]) * s, s); q.restore(); q.strokeStyle = 'rgba(255,255,255,.85)'; q.lineWidth = 2; for (const y of [10, 66, 122]) q.strokeRect(178, y, 68, 42); const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; paperMat = new THREE.MeshStandardMaterial({ map: t, roughness: 0.85, side: THREE.DoubleSide }); paperGeo = new THREE.PlaneGeometry(0.6, 0.4, 10, 1); const P0 = paperGeo.attributes.position; for (let i = 0; i < P0.count; i++) { const x = P0.getX(i) / 0.3; P0.setZ(i, 0.05 * x * x - (Math.abs(x) > 0.85 ? 0.02 : 0)); } paperGeo.rotateY(Math.PI); paperGeo.computeVertexNormals(); } const m = new THREE.Mesh(paperGeo, paperMat); m.name = '手里的图纸'; return m; }
  /** 从右肩后的皮筒抽出来，绕过肩膀到身前，一边走一边展开；收的时候倒着放回去 */
  function inHand(key, av, on, dt) { let q = papers.get(key); if (q && q.av !== av) { q.m.removeFromParent(); papers.delete(key); q = null; } if (on && !q) { q = { av, m: sheet(), k: 0 }; av.g.add(q.m); papers.set(key, q); } if (!q) return; const k = clamp(q.k + (on ? dt : -dt) / 0.34, 0, 1); q.m.visible = k > 0.02; if (k === q.k) return; q.k = k; const e = k * k * (3 - 2 * k), r = 1 - e; q.m.position.set(-0.3 * r, 0.66 + 0.3 * r + 0.42 * Math.sin(Math.PI * e), 0.4 - 0.68 * r); q.m.rotation.set(0.62 * e, 0, 0.5 * r); q.m.scale.x = 0.14 + 0.86 * e * e; }
  function hands(dt) { inHand(-1, g.me, open && g.body.st === ST.GROUND, dt); for (const [s, o] of g.net.who) inHand(s, o.av, g.net.objs.get(HELD_NO(s))?.val === 1 && o.m.st === ST.GROUND && !o.off, dt); for (const [k, q] of papers) if (k >= 0 && !g.net.who.has(k)) { q.m.removeFromParent(); papers.delete(k); } }

  // ---------- 手指：点、拖 ----------
  function fingers() {
    let q = null; const sg = { signal: off.signal }; panesEl.addEventListener('pointerdown', (e) => { const p = panes.find((x) => x.root.contains(e.target)); if (!p || q || e.target.closest('.m-zoom')) return; q = { id: e.pointerId, p, x: e.clientX, y: e.clientY, px: p.x, py: p.y, t: e.target, far: 0 }; try { panesEl.setPointerCapture(e.pointerId); } catch { /* */ } e.preventDefault(); }, { ...sg, passive: false });
    panesEl.addEventListener('pointermove', (e) => { if (q?.id !== e.pointerId) return; const dx = e.clientX - q.x, dy = e.clientY - q.y; q.far = Math.max(q.far, Math.hypot(dx, dy)); if (q.far > 9) q.p.pan(q.px + dx, q.py + dy); }, sg);
    const up = (e) => { if (q?.id !== e.pointerId) return; const { p, t, far } = q; q = null; if (e.type === 'pointercancel' || far > 9) return; if (p.full && p.can) { const r = p.in.getBoundingClientRect(), b = d.box[p.k], x = b[0] + (e.clientX - r.left) / p.s, z = b[1] + (e.clientY - r.top) / p.s; p.full = false; layout(); p.center(x, z); spots(); return; } const h = t.closest?.('[data-w]'), a = t.closest?.('[data-p]'); if (h) go({ w: +h.dataset.w }); else if (a) go({ k: a.dataset.p }); }; panesEl.addEventListener('pointerup', up, sg); panesEl.addEventListener('pointercancel', up, sg);
  }
  const RING = ['#ff8f5a', '#ff7fa6', '#5ab0ff', '#a98bff', '#5fcf8a', '#ff6f61', '#3fc4c4', '#f2c230'];
  const mod = {
    get open() { return open; }, get goal() { return goal; }, get seen() { return seen; }, way: null, set, lead, stop, blink, goHome,
    async init(game) {
      g = game; g.map = mod; const H = g.hud.hud; btn = el('button', 'm-btn', ROLL); btn.setAttribute('aria-label', '皮筒里的图纸'); btn.setAttribute('aria-expanded', false); btn.tabIndex = -1; row = el('div', 'm-row'); row.hidden = true; box = el('div', 'm-map one'); box.hidden = true; paper = el('div', 'm-paper'); bar = el('div', 'm-bar', '<h3>城堡图纸</h3>'); panesEl = el('div', 'm-panes'); const foot = el('div', 'm-foot', `<b>城堡图纸</b><span>设计：小设计师</span><span class="m-n"></span>${svg(40, '<circle cx="20" cy="20" r="15"/><path d="M20 3v34M3 20h34"/><path d="M20 6l5 14H15z" class="f"/>', 'm-rose')}`); paper.append(bar, panesEl, el('div', 'm-strip', '<b>城堡图纸</b><span class="m-n"></span>')); box.append(paper); homeBtn(); H.append(row, btn, box);
      btn.addEventListener('pointerdown', (e) => { e.preventDefault(); e.stopPropagation(); }, { signal: off.signal, passive: false }); btn.onclick = () => set(!open); addEventListener('keydown', (e) => { if (e.target.closest?.('input,textarea,select') || e.repeat || e.ctrlKey || e.metaKey) return; if (e.code === 'KeyM') { set(!open); e.preventDefault(); } else if (e.code === 'Escape' && open) set(false); }, { signal: off.signal }); addEventListener('resize', () => { if (open) { for (const p of panes) p.full = false; layout(); spots(); } }, { signal: off.signal });
      try { const s = JSON.parse(localStorage.getItem(KEY) || 'null'); for (const k of s?.k || []) seen.add(k); partyDone = !!s?.full; } catch { /* 存不了就从白纸开始 */ }
      g.net.watch?.push((k) => { if (k === '同步') hold(open); });
      fetch(DATA_URL).then((r) => r.json()).then((j) => { if (off.signal.aborted) return; d = j; way = mod.way = new Way(d); trail = mod.trail = new Trail(g.world.scene, g.col); for (const k of [...seen]) if (!d.places.some((p) => p.k === k)) seen.delete(k); panes = d.names.map((_, i) => new Pane(d, i)); const right = el('div', 'm-right'); for (const p of panes) { p.zoom = el('button', 'm-zoom', '全图'); p.zoom.setAttribute('aria-label', '看全图'); p.zoom.onclick = () => { p.full = !p.full; layout(); spots(); }; p.root.append(p.zoom); (p.k ? right : panesEl).append(p.root); } right.append(foot); panesEl.append(right); const tb = el('div', 'm-tabs'); tabs = d.names.map((n, i) => { const t = el('button', '', n); t.tabIndex = -1; t.onclick = () => pick(i); tb.append(t); return t; }); bar.prepend(tb); count(); fingers(); ready = true; }).catch((e) => { console.warn('图纸没读到', e); btn.hidden = true; });
    },
    /** 拿着图纸只能慢慢走；一扑一滚就卷起来 */
    input(I, inp) { if (!open) return; if (inp.dive || inp.roll) { set(false); return; } const l = Math.hypot(inp.x, inp.z); if (l > 0.45) { inp.x *= 0.45 / l; inp.z *= 0.45 / l; } },
    view(m) { if (open && !m.act && m.st === ST.GROUND) { m.act = ACTS.includes('map') ? 'map' : Math.hypot(m.vx, m.vz) > 0.3 ? 'carry_run' : 'carry_idle'; m.actT = T; } },
    frame(dt) { T += dt; if (!ready) return; visit(dt); guide(dt); face2(dt); hands(dt); confetti(dt); if (open) { let an = false; for (const [k, t] of born) if (t !== Infinity) { an = true; if (T - t > 1) { born.delete(k); } } if (an) for (const p of panes) if (!p.root.hidden) p.paint(tint); } if ((uiT += dt) > (open ? 0.12 : 0.2)) { uiT = 0; ui(); } },
    dispose() { off.abort(); clearTimeout(homeT); trail?.dispose(); for (const q of papers.values()) q.m.removeFromParent(); paperGeo?.dispose(); paperMat?.map?.dispose(); paperMat?.dispose(); conf?.c.remove(); btn?.remove(); mark?.remove(); row?.remove(); box?.remove(); },
  }; return mod;
}
