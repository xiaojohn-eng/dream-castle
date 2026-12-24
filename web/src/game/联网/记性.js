// 这台设备记着：哪间房、选的谁、站在哪、朝哪、什么时候。30 分钟内再进同一间房，不用重选，直接站回原处。
// 每间房的凭证另记一份，记三十天、最多二十间：家长隔天再来，服务端才认得他是开房那位。凭证只在进房时交给服务端，不写进网址，也不给别人看。
// 只存在这台设备自己的浏览器里，不传出去；只有编号和位置，没有名字、没有网络地址。开发页（带 at=、solo=1 的）只记在那一个窗口里，好开两个窗口测。
import * as THREE from 'three';
import { inPoly } from '../身体.js';
import { roam } from './走得开.js';
const KEY = 'castle-房', PASS = 'castle-凭证', LONG = 30 * 86400e3, MANY = 20, _p = new THREE.Vector3(), _d = new THREE.Vector3(), _q = new THREE.Quaternion(), r2 = (x) => Math.round(x * 100) / 100;
export const STAY = 30 * 60e3;
const box = (dev) => (dev ? sessionStorage : localStorage);
export function recall(code, dev) { try { const s = JSON.parse(box(dev).getItem(KEY) || 'null'), d = Date.now() - s.at; return code && s.code === code && d > -60e3 && d < STAY ? s : null; } catch { return null; } }
/** 没带房号来的：这台设备最后待的那间，过了 30 分钟就不算 */
export function last(dev) { try { return recall(JSON.parse(box(dev).getItem(KEY) || 'null')?.code, dev); } catch { return null; } }
export function remember(s, dev) { try { box(dev).setItem(KEY, JSON.stringify({ ...s, at: Date.now() })); } catch { /* 存不了就算了 */ } try { keep(s, dev); } catch { /* 存不了就算了 */ } }
const all = (dev) => { try { const q = JSON.parse(box(dev).getItem(PASS)); return q && typeof q === 'object' && !Array.isArray(q) ? q : {}; } catch { return {}; } }, good = (q) => Array.isArray(q?.tok) && q.tok.length === 16 && Date.now() - q.at < LONG;
/** 这间房的凭证，三十天内来过才有。没有就是 null */
export function pass(code, dev) { const q = code && all(dev)[code]; return good(q) ? q.tok : null; }
/** 凭证没变，一分钟才重记一回时间；多过二十间，最久没去的先丢 */
function keep(s, dev) { if (!s?.code || s.tok?.length !== 16) return; const L = all(dev), q = L[s.code], d = Date.now() - q?.at; if (d >= 0 && d < 60e3 && String(q.tok) === String(s.tok)) return; L[s.code] = { tok: [...s.tok], at: Date.now() }; const C = Object.keys(L).filter((c) => good(L[c])).sort((a, b) => L[b].at - L[a].at).slice(0, MANY); box(dev).setItem(PASS, JSON.stringify(Object.fromEntries(C.map((c) => [c, L[c]])))); }
/** 现在在哪：[x, y, z, 朝向, 镜头朝向]。坐着玩的，记下来以后站的地方；坐在车上的，车开走了也不会掉下来 */
export function where(g) {
  const b = g.body, s = g.toys?.sit; let p = [b.x, b.y, b.z], yaw = b.yaw; if (s) { try { s.pose(_p, _q); const e = s.exit(_p); p = [e[0], e[1], e[2]]; yaw = e[3] ?? yaw; } catch { /* 用自己的位置 */ } }
  return [r2(p[0]), r2(p[1]), r2(p[2]), r2(yaw), r2(g.cam?.yaw ?? yaw + Math.PI)];
}
/** 站得住的地方：先看原处；在水里、空中、东西里面，就一圈圈往外找最近的平地，先找中间没有墙隔着的。都没有就回 null */
export function footing(g, x, y, z) { const f = near(g, x, y, z); return f && roam(g, ...f) ? f : null; /* 困在屋顶上下不来的，不回那儿，回起点 */ }
function near(g, x, y, z) {
  const c = g.col, W = g.body?.waters || [], wet = (X, Y, Z) => W.find((w) => w.y > Y - 0.02 && w.y < Y + 3 && inPoly(X, Z, w.poly)), low = c.down(x, y + 0.9, z, 80); let Y = low ? low.y : y; const pool = wet(x, Y, z); if (pool) Y = pool.y;
  let deep = 1.5; const at = (X, Z, up) => { const h = c.down(X, Y + up, Z, up + deep); return h && h.ny > 0.9 && !wet(X, h.y, Z) ? h.y : null; };
  const free = (X, Z, up) => { const h = at(X, Z, up); if (h == null) return null; for (const k of [0.42, 0.74]) if (c.deepest(X, h + k, Z, 0.35)) return null; for (const o of g.body?.others || []) if (Math.hypot(o.x - X, o.z - Z) < 0.7 && Math.abs(o.y - h) < 1.1) return null; return h; };
  const h0 = free(x, z, 0.9); if (h0 != null) return [x, h0, z]; const eye = new THREE.Vector3(x, Y + 0.8, z);
  for (const [see, d] of [[true, 1.5], [false, 1.5], [false, 14]]) { deep = d; /* 最后一轮：旁边都没有，就找低处的（站在喷泉高高的水盘里） */ for (let r = 0.4; r < 15; r += 0.4) for (let i = 0, n = Math.ceil(r * 7); i < n; i++) { const a = (i / n) * Math.PI * 2, s = Math.sin(a), k = Math.cos(a), X = x + s * r, Z = z + k * r, h = free(X, Z, 1.9); if (h == null) continue; if (see && c.ray(eye, _d.set(s, 0, k), r, true) < r - 0.05) continue; let flat = true; for (const [u, v] of [[0.45, 0], [-0.45, 0], [0, 0.45], [0, -0.45]]) { const q = at(X + u, Z + v, 1.9); if (q == null || Math.abs(q - h) > 0.2) { flat = false; break; } } if (flat) return [X, h, Z]; } }
  return null;
}
