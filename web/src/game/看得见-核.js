// 哪里看得见哪里：给镜头的位置，回「这会儿哪些包、哪些块要画」。隔着墙、被城堡整个挡住的就不用画了。
// 表在 数据/看得见.json，按镜头算（不按人的脚），门都当开着、玻璃和树叶都当透的；拿不准的一律要画。换了模型包、墙、窗、门洞就重算一次：
//     bash qa/游戏/顺不顺/看得见/重算.sh
//
// 怎么用（游戏页在 省力.js 里已经接好；看房页照这样接）：
//     import { 看得见 } from '../game/看得见-看房.js';   // 看房页用这个；游戏页用 看得见.js。读法都在这个文件，只是各带各的表
//     const 眼 = new 看得见((id) => 包 id 现在用的文件名);     // 文件名和表里对不上的包：照画，不藏
//     const r = 眼.问([[x, y, z], [半秒后的 x, y, z]]);        // three 的坐标，y 朝上。朝向不用给：画面外的 three 自己不画
//     r === null        → 这地方没有表，全画
//     眼.靠(点)          → 哪几间房的墙（shell_…）算表时当它挡着光。这些里要是有没画的，就别用表，全画
//     r.包('out_s')     → 这个包要不要画（整包并成一件的用这个）
//     r.块('out_s', 号) → 包里的某一件要不要画；号 = 眼.认件(mesh, 包)，按面数和中心认，认不出的照画（只有和游戏页一样按 36 米分块合并的件才认得出）
import * as THREE from 'three';
const 院 = 8, 室 = 2.5, 高 = 2.7, 层 = { F1: [-0.6, 5.2], F2: [4.6, 10.4], RF: [9.8, 16] }, 高屋 = /HALL|GALLERY|PAVILION|STAIR|TSW|TNW|RAIN|GATE/, 屋 = /^(shell_|furn_)/;
const 邻 = [[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, -1], [0, 0, 1]]; // 正好踩在没算到的边角格：拿隔壁几格凑
/** 院子里一件的指纹：面数和中心。表里找不到这个指纹的件，一律照画 */
const 纹 = (id, o) => { const G = o.geometry, n = (G.userData.段 ? G.userData.段[1] : (G.index || G.attributes.position).count) / 3; G.boundingBox || G.computeBoundingBox(); const b = G.boundingBox, f = (a, c) => Math.round((a + c) * 5); return `${id}|${n},${f(b.min.x, b.max.x)},${f(b.min.y, b.max.y)},${f(b.min.z, b.max.z)}`; };
/** 点到多边形多远，在里面是 0 */
function 远(x, y, p) { let c = false, m = 1e9; for (let i = 0, j = p.length - 1; i < p.length; j = i++) { const ax = p[j][0], ay = p[j][1], bx = p[i][0], by = p[i][1], dx = bx - ax, dy = by - ay; if (by > y !== ay > y && x < ((ax - bx) * (y - by)) / (ay - by) + bx) c = !c; const t = Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy || 1))), d = Math.hypot(ax + dx * t - x, ay + dy * t - y); if (d < m) m = d; } return c ? 0 : m; }
/** 表里每行只存了和前面某一行的差别，拆成一处一行的位图：处 → Uint8Array */
function 拆(T) {
  const n = T.块.length, W = Math.ceil(n / 8), 键 = T.键.split(' '), 前 = T.前.split(' '), 差 = T.差.split(' '), L = [], R = new Map();
  for (let i = 0; i < 键.length; i++) { const 往 = +前[i], a = 往 ? L[i - 往].slice() : new Uint8Array(W), s = 差[i]; let u = -1, g = 0; for (let k = 0; k < s.length; k++) { let c = s.charCodeAt(k); if (c === 126) { g += 80; continue; } if (c === 35) c = 92; else if (c === 33) c = 64; u += g + c - 40 + 1; g = 0; a[u >> 3] ^= 1 << (u & 7); } L.push(a); R.set(键[i], a); }
  return R;
}
const 解 = (b, n) => { const a = new Uint8Array(n); for (let i = 0; i < n; i++) a[i] = (b[i >> 3] >> (i & 7)) & 1; return a; };

export class 看得见 {
  /** 文件(id) → 这个包现在用的文件名（不带也行）；边：离门口、格边多近就两边都算（米） */
  constructor(T, 文件, 边 = 0.6) {
    const 看 = (this.看 = 拆(T)); this.版 = T.版; this.边 = 边; this.n = T.块.length; this.号 = new Map(T.块.map((k, i) => [k, i])); this.表 = new Map(); this.存 = new Map(); this.房 = T.房.map(([id, l, p]) => { const [a, b] = 层[l] || [-1, 16]; return { id, l, p, a, b: 高屋.test(id) ? Math.max(b, a + 10.8) : b, x0: Math.min(...p.map((q) => q[0])), x1: Math.max(...p.map((q) => q[0])), y0: Math.min(...p.map((q) => q[1])), y1: Math.max(...p.map((q) => q[1])) }; });
    const 挡 = (T.挡 || '').split(' '); this.挡 = new Map(T.键.split(' ').map((k, i) => [k, 挡[i] ? 挡[i].split(',').map((n) => 'shell_' + T.房[n][0]) : []])); this.包块 = new Map(); T.块.forEach((k, i) => { const id = k.split('|')[0]; (this.包块.get(id) || this.包块.set(id, []).get(id)).push(i); }); this.旧 = new Set(); this.对(文件);
  }
  /** 哪些包和算表时不是同一份：它自己照画；它要是墙（shell_、facade），从那间屋里看出去也不藏 */
  对(文件) { this.旧.clear(); if (文件) for (const [id, v] of Object.entries(this.版)) { const f = 文件(id); if (f && !v.includes(名(f))) this.旧.add(id); } this.存.clear(); return this.旧; }
  /** 镜头在哪几处（房间号、院子的格）。没有表的地方回 null */
  处(x, y, z, L = []) {
    const Y = -z, e = this.边, 看 = this.看; let 里 = false; for (const r of this.房) { if (x < r.x0 - e || x > r.x1 + e || Y < r.y0 - e || Y > r.y1 + e || y < r.a || y > r.b) continue; const d = 远(x, Y, r.p); if (d < e) { if (d === 0) 里 = true; const i = Math.floor(x / 室), j = Math.floor(Y / 室), k = Math.floor((y - r.a) / 高), q = `${r.id}:${i},${j},${k}`; if (看.has(q)) { if (!L.includes(q)) L.push(q); } else { let n = 0; for (const [a, b, c] of 邻) { const q = `${r.id}:${i + a},${j + b},${k + c}`; if (看.has(q)) { n++; if (!L.includes(q)) L.push(q); } } if (!n && d === 0) return null; } } }
    if (里) return L; const h = y > 5 ? '高' : ''; if (y > 16 || y < -0.7) return null; const E = e * 1.5; let n = 0; for (const dx of [-E, E]) for (const dz of [-E, E]) for (const q of y > 4 && y < 6 ? ['', '高'] : [h]) { const k = `${Math.floor((x + dx) / 院)},${Math.floor((z + dz) / 院)}${q}`; if (L.includes(k)) { n++; continue; } if (!看.has(k)) return null; L.push(k); n++; } return n ? L : null;
  }
  /** 一处看得见的块。那间房的墙换过了就回 null */
  行(k) { let a = this.表.get(k); if (!a) { const s = this.看.get(k); if (!s) return null; this.表.set(k, (a = 解(s, this.n))); } return this.旧.has('shell_' + k.split(':')[0]) || this.旧.has('facade') ? null : a; }
  /** 点：[[x,y,z], …] 现在的，加上马上要去的。回 null 就是全画 */
  问(点) {
    const L = []; for (const p of 点) if (!this.处(p[0], p[1], p[2], L)) return null; L.sort(); const key = L.join(' '); let r = this.存.get(key); if (r !== undefined) return r; let a = null; for (const k of L) { const b = this.行(k); if (!b) { a = null; break; } if (!a) a = b.slice(); else for (let i = 0; i < a.length; i++) a[i] |= b[i]; }
    if (this.存.size > 300) this.存.clear(); r = a ? new 一眼(this, a, key) : null; this.存.set(key, r); return r;
  }
  /** 算表时当它挡着光的那几间房的墙。真画的时候要是有一间没画（还没下完、镜头拉得太远），视线会穿过去，这份表就不能用 */
  靠(点) { const L = []; for (const p of 点) this.处(p[0], p[1], p[2], L); const S = new Set(); for (const k of L) for (const id of this.挡.get(k) || []) S.add(id); return S; }
  /** 院子里这一件在表里排第几。屋里的包整包一起算，回 null；认不出回 -1 */
  认件(mesh, id) { return 屋.test(id) ? null : (this.号.get(纹(id, mesh)) ?? -1); }
}
class 一眼 {
  constructor(眼, a, key) { this.眼 = 眼; this.a = a; this.key = key; this.p = new Map(); }
  包(id) { let v = this.p.get(id); if (v === undefined) { const L = this.眼.包块.get(id); v = !L || this.眼.旧.has(id) || L.some((i) => this.a[i]); this.p.set(id, v); } return v; }
  /** 「墙都挡光」那张表用（看房页；游戏页等底座把墙都画上也能用）。表里看得见的那几间墙里有还没下来、没画的，视线会穿过去，这一下先全画。有(id)：这个包下来了、画着没有 */
  缺(有) { this.墙单 ||= this.眼.房.map((r) => 'shell_' + r.id).filter((id) => { const u = this.眼.号.get(id); return u !== undefined && this.a[u]; }); return !this.墙单.every(有); }
  块(id, 号) { return this.包(id) && (号 == null || 号 < 0 || this.眼.旧.has(id) || !!this.a[号]); }
}
const 名 = (f) => String(f).replace(/^.*\//, '').replace(/[?#].*$/, '').replace(/\.glb$/, '');

/** 游戏的 World 用：照表藏和放。只动每一件的 layers（0 就不画），不碰 visible，和别家的开关不打架。底座两句：stream() 里 理(true)，render() 里 理() */
export class 看景 {
  constructor(T, w) {
    this.w = w; this.on = true; this.全墙 = !T.挡; /* 表里没写「挡」：是把墙都当挡光的那张 */ this.眼 = new 看得见(T, (id) => { const p = w.pk?.byId?.[id]; return p && (p.files?.[w.pk.variant ?? w.T?.pkg] || p.files?.m || p.file); }); this.包 = new Map(); this.排 = []; this.等 = []; this.藏着 = new Map(); this.键 = ''; this.前 = null; this.速 = [0, 0, 0]; this.t = 0; this.数 = { 藏: 0, 件: 0 };
    const x = w.外景; if (x) this.影(x);
  }
  /** 整座庄园的影子、草坪图是照着全园拍的：拍之前全放出来，拍完再藏 */
  影(x) { if (this.照 === x) return; this.照 = x; for (const [o, k] of [[x, 'shoot'], [x.look?.near, 'lawns']]) if (typeof o?.[k] === 'function') { const f = o[k], me = this; o[k] = function (...a) { me.全放(); try { return f.apply(this, a); } finally { me.键 = ''; } }; } }
  放(o) { const k = this.藏着.get(o); if (k === undefined) return; this.藏着.delete(o); if (o.layers.mask === 0) o.layers.mask = k; }
  收(o) { if (this.藏着.has(o) || o.layers.mask === 0) return; this.藏着.set(o, o.layers.mask); o.layers.mask = 0; } // 本来就是 0 的（挡错那边藏起来的坏件）不归这里管
  全放() { for (const o of [...this.藏着.keys()]) this.放(o); this.等.length = 0; this.键 = ''; }
  /** 新到的包：记下里面有哪些件。院子里的件还要认指纹，一帧认几十件，没认好之前照画 */
  认() {
    const w = this.w, G = w.pk?.groups || {}; if (w.外景) this.影(w.外景); for (const [id, g] of Object.entries(G)) { const e = this.包.get(id); if (e && e.g === g && e.m === (w.movers?.length || 0)) continue; if (!this.眼.包块.has(id)) continue; const 动 = new Map((w.movers || []).filter((m) => m.pkg === g).map((m) => [m.o, m])), 屋内 = 屋.test(id), L = [], M = [], old = new Map((e?.g === g ? e.L : []).map((q) => [q.o, q]));
      const walk = (o, mv) => { mv = mv || (!屋内 && 动.get(o)) || null; if (mv && !mv.大) { const b = new THREE.Box3().setFromObject(mv.o), s = b.isEmpty() ? null : b.getSize(new THREE.Vector3()); mv.大 = Math.min(6, Math.max(1.5, s ? s.length() / 2 : 2)); } if (o.isMesh || o.isPoints || o.isLine) { if (mv) M.push({ o, mv }); else { let q = old.get(o); if (!q) { q = { o, id, 号: -1 }; if (屋内) q.号 = null; else this.排.push(q); } L.push(q); } } for (const c of o.children) walk(c, mv); }; walk(g, null); this.包.set(id, { g, L, M, m: w.movers?.length || 0 }); this.键 = ''; }
    for (const [id, e] of this.包) if (G[id] !== e.g) { for (const q of [...e.L, ...e.M]) this.放(q.o); this.包.delete(id); this.键 = ''; }
  }
  理(慢) {
    const w = this.w, c = w.camera; if (!w.pk) return; if (慢) this.认(); if (!this.on) { if (this.藏着.size) this.全放(); return; }
    for (let n = 0; this.排.length && n < 40; n++) { const q = this.排.pop(); q.号 = q.o.isInstancedMesh || !q.o.geometry?.attributes?.position ? -1 : this.眼.认件(q.o, q.id); if (!this.排.length) this.键 = ''; }
    const p = c.position, now = performance.now(), dt = (now - this.t) / 1000; this.t = now; if (this.前 && dt > 0.001) { const V = this.速, k = Math.min(1, dt * 6), P = this.前, far = Math.hypot(p.x - P[0], p.y - P[1], p.z - P[2]) > 6; for (let i = 0; i < 3; i++) { const v = (p.getComponent(i) - P[i]) / dt; V[i] = far || dt > 0.5 ? 0 : V[i] + (v - V[i]) * k; } } (this.前 ||= [0, 0, 0])[0] = p.x; this.前[1] = p.y; this.前[2] = p.z;
    const V = this.速, 点 = [[p.x, p.y, p.z]], G = w.pk.groups; let r = this.眼.问(点); if (r) { const 画着 = (id) => !!G[id]?.visible; if (this.全墙) { if (r.缺(画着)) r = null; } else { r.靠 ||= [...this.眼.靠(点)]; if (!r.靠.every(画着)) r = null; } } /* 该挡光的墙有一间没画：先全画 */ for (const s of [0.17, 0.34, 0.5]) 点.push([p.x + V[0] * s, p.y + V[1] * s, p.z + V[2] * s]); const r2 = this.眼.问(点), key = `${r ? r.key : '全'}|${r2 ? r2.key : '全'}`; // 半秒后要去的地方也先备着
    if (key !== this.键 || 慢) { this.键 = key; this.等.length = 0; const 近 = (m, r) => !r || this.附近(r, m.p, m.大); for (const [id, e] of this.包) { for (const q of e.L) this.定(q.o, !r || r.块(id, q.号), !r2 || r2.块(id, q.号)); if (e.M.length) { let o = null, a, b; for (const q of e.M) { if (q.mv !== o) { o = q.mv; a = 近(o, r); b = 近(o, r2); } this.定(q.o, a, b); } } } this.数.藏 = this.藏着.size; }
    for (let i = 0; i < 4 && this.等.length; i++) this.放(this.等.pop()); // 提前放的一帧最多四件，头一回传给显卡不会顿
  }
  /** 这个包里会动的（带骨头的、会转会跑的）有没有一件正在画。都没画，动画就可以先停着，攒着时间，露面时一次补上 */
  露(g) { for (const e of this.包.values()) if (e.g === g) { e.会动 ||= [...e.L.filter((q) => q.o.isSkinnedMesh).map((q) => q.o), ...e.M.map((q) => q.o)]; return !e.会动.length || e.会动.some((o) => !this.藏着.has(o)); } return true; }
  定(o, 现, 将) { if (现) this.放(o); else if (将) { if (this.藏着.has(o)) this.等.push(o); } else this.收(o); }
  /** 院子里会动的（木马、小车、动物）：它占着的几格（12 米一格，分矮高两层）有一格露面就画；表里没有的格，照画 */
  附近(r, p, R) { const g = 12, k = `${Math.round(p.x)},${Math.round(p.y)},${Math.round(p.z)},${Math.round(R)}`, C = (r.近 ||= new Map()); let v = C.get(k); if (v !== undefined) return v; v = false; const y0 = p.y - R < 4 ? 0 : 1, y1 = p.y + R > 4 ? 1 : 0; for (let i = Math.floor((p.x - R) / g); i <= (p.x + R) / g && !v; i++) for (let j = Math.floor((p.z - R) / g); j <= (p.z + R) / g && !v; j++) for (let h = y0; h <= y1; h++) { const n = this.眼.号.get(`动|${i},${j},${h}`); if (n === undefined || r.a[n]) { v = true; break; } } if (C.size > 2000) C.clear(); C.set(k, v); return v; }
}
