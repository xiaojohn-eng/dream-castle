// 手上：谁手里拿着什么、挂在哪、放下、扔出去、别人也看得见。吃东西、拿喷壶、拿手小东西、抱枕头，都用这一份。
// 底座加一行：this.mods.push(handsMod());   放在 splashMod() 后面、抱扔和别的要用手的前面。之后到处用 g.hands。
//
//   g.hands.look(号, {...})        先登记样子（号 1–191，见下面 SH_KIND）。make() 回一个 three 的东西，中心在原点，脸朝 +Z
//   g.hands.take(号)               拿。号 < 1000：自己变一个出来（甜筒、喷壶）；号 ≥ 1000：世界里那一份（要先 unit() 登记）。回 false 就是没拿成
//   g.hands.drop()                 放。自己变出来的就收起来，世界里的轻轻放在脚前
//   g.hands.toss({ yaw, v, up })   扔。朝哪（弧度）、多快（米/秒，1–14.7）、往上翘多少（弧度）；不写就往脸朝的方向扔
//   g.hands.what(几号人)           问。不写就是问自己。回 null 或 { no, kind, look, by }
//   g.hands.watch.push((事, 样, 几号人) => {})   事：拿 放 扔 落 水 归 没抢到
//
// 一个人同时只拿一样。谁先拿到听服务端的：先当拿到了演，服务端说不是你的，就松开（网慢时手感也快）。
// 不发新的事件，全用物件状态（网规.js 的 OBJ），所以晚进来的人也看得到。
import * as THREE from 'three';
import { S, STEP, inPoly } from './身体.js';
import { OP } from './网规.js';

export const SH_KIND = { 吃喝: [1, 39], 随身: [40, 79], 别的: [80, 99], 抱扔: [100, 179], 搭手: [180, 187] }; // 样子的号，大家分着用，别撞
export const SH_ME = 3100, SH_PER = 8, SH_WORLD = 1000; // 自己变出来的东西：3100 + 几号人 × 8 + 第几个
export const SH = { HOME: 0, FLY: 192, FLY_N: 56, REST: 248, WET: 249, LOST: 250, PASS: 251, LIFT: 252 }; // 没人拿着时，值是哪种。1–191 是「在手上，什么样子」
const shG = 20, shTAU = Math.PI * 2, shE0 = -0.6, shEK = 2.0 / 254, shV0 = 1, shVK = 0.25;
const shV = () => new THREE.Vector3(), shA = shV(), shB = shV(), shC = shV(), shQ = new THREE.Quaternion(), shR = new THREE.Quaternion(), shW = new THREE.Quaternion(), shY = new THREE.Vector3(0, 1, 0);
const shNow = () => performance.now(), shWrap = (a) => Math.atan2(Math.sin(a), Math.cos(a));

/** 朝向和另一个小数，挤进物件状态的朝向那两个字节里 */
export const shPack = (yaw, low) => { let v = (((Math.round((yaw / shTAU) * 256) & 255) << 8) | (low & 255)) & 0xffff; if (v > 32767) v -= 65536; if (v === -32768) v = -32767; return v / 10000; };
export const shOpen = (f) => { const v = Math.round((f || 0) * 10000) & 0xffff; return [shWrap(((v >> 8) / 256) * shTAU), v & 255]; };
const shCut = (v) => Math.round(v * 200) / 200;
/** 扔出去的那一下，先化成网上传的那几个数，自己也照这几个数算，所以大家算出来一样 */
export function shAim(x, y, z, yaw, v, up) { const i = Math.max(0, Math.min(SH.FLY_N - 1, Math.round((v - shV0) / shVK))), e = Math.max(1, Math.min(255, 1 + Math.round((up - shE0) / shEK))); return { val: SH.FLY + i, pos: [shCut(x), shCut(y), shCut(z), shPack(yaw, e)] }; }
export function shRead(val, pos) { const [yaw, e] = shOpen(pos[3]); return { x: pos[0], y: pos[1], z: pos[2], yaw, v: shV0 + (val - SH.FLY) * shVK, up: shE0 + (e - 1) * shEK }; }

/** 一样东西飞出去：一个球，碰墙、碰地、碰家具都会弹。只用 碰撞.js，不碰画面，Node 里也能跑 */
export class ShFly {
  /** a：shRead 出来的；k：{ r 多粗, e 弹多少, roll 在地上滚多远（越小越远）, float } */
  constructor(w, a, k = {}, env = {}) {
    this.w = w; this.r = Math.max(0.09, Math.min(0.26, k.r || 0.18)); this.e = k.e ?? 0.2; this.mu = k.mu ?? 0.5; this.roll = k.roll ?? 9; this.waters = env.waters || []; this.bounds = env.bounds || null; this.lift = env.lift || null;
    const c = Math.cos(a.up) * a.v; Object.assign(this, { x: a.x, y: a.y, z: a.z, vx: Math.sin(a.yaw) * c, vy: Math.sin(a.up) * a.v, vz: Math.cos(a.yaw) * c, t: 0, n: 0, still: 0, out: null, P: [a.x, a.y, a.z], K: [] }); this.con = { x: 0, y: 0, z: 0, d: 0, inside: false };
  }
  step() {
    if (this.out) return; const r = this.r, w = this.w, sp = Math.hypot(this.vx, this.vy, this.vz), n = Math.max(1, Math.ceil((sp * STEP) / (r * 0.5))), h = STEP / n; let on = false, bang = 0;
    for (let s = 0; s < n; s++) {
      this.vy -= shG * h; this.x += this.vx * h; this.y += this.vy * h; this.z += this.vz * h;
      for (let i = 0; i < 4; i++) {
        this.con.inside = false; const c = w.deepest(this.x, this.y, this.z, r, this.con); if (!c) break; let dx = this.x - c.x, dy = this.y - c.y, dz = this.z - c.z, d = Math.hypot(dx, dy, dz);
        if (c.inside) { dx = -dx; dz = -dz; dy = 0; d = Math.hypot(dx, dz); if (d < 1e-6) { this.x += 0.02; continue; } const q = (d + r) / d; this.x += dx * q; this.z += dz * q; } else { if (d < 1e-6) { this.y += 0.02; continue; } const q = (r - d + 0.0005) / d; this.x += dx * q; this.y += dy * q; this.z += dz * q; }
        const f = this.touch(dx / d, dy / d, dz / d); bang = Math.max(bang, f); if (dy / d > 0.6) on = true;
      }
      const f = this.vy < 0 && w.groundFallback ? w.groundFallback(this.x, this.z, this.y + 1) : null; if (f != null && this.y - r < f) { this.y = f + r; bang = Math.max(bang, this.touch(0, 1, 0)); on = true; }
      if (on) { const v = Math.hypot(this.vx, this.vz), k = v > 1e-6 ? Math.max(0, v - this.roll * h) / v : 0; this.vx *= k; this.vz *= k; }
    }
    this.t += STEP; this.n++; this.P.push(this.x, this.y, this.z); if (bang > 1.6) this.K.push([this.n, bang]);
    const q = this.wet(); if (q) return this.end(SH.WET, q.y); const b = this.bounds; if ((b && (this.x < b[0] || this.x > b[2] || this.z < b[1] || this.z > b[3])) || this.y < -3) return this.end(SH.LOST, Math.max(-3, this.y - r));
    this.still = on && Math.hypot(this.vx, this.vy, this.vz) < 0.45 ? this.still + 1 : 0; if (this.still > 4 || this.t > 4) { const g = w.down(this.x, this.y + 0.02, this.z, 14), m = g?.m && g.m === this.lift ? g.m : null; this.end(m ? SH.LIFT : SH.REST, g ? g.y : this.y - r, m); }
  }
  touch(nx, ny, nz) { const into = -(this.vx * nx + this.vy * ny + this.vz * nz); if (into <= 0) return 0; const k = into * (1 + (into > 1.1 ? this.e : 0)); this.vx += nx * k; this.vy += ny * k; this.vz += nz * k; const vn = this.vx * nx + this.vy * ny + this.vz * nz, tx = this.vx - vn * nx, ty = this.vy - vn * ny, tz = this.vz - vn * nz, t = Math.hypot(tx, ty, tz), c = Math.min(t, into * this.mu); if (t > 1e-6) { this.vx -= (tx / t) * c; this.vy -= (ty / t) * c; this.vz -= (tz / t) * c; } return into; }
  wet() { for (const q of this.waters) if (this.y - this.r * 0.9 < q.y && this.y > q.y - 2.6 && inPoly(this.x, this.z, q.poly)) return q; return null; }
  end(k, y, m = null) { this.out = { k, x: this.x, y, z: this.z, m }; }
  run() { while (!this.out) this.step(); return this.out; }
  /** t 秒时在哪 */
  at(t, v) { const L = this.P.length / 3 - 1, f = Math.max(0, Math.min(L, t / STEP)), i = Math.min(L, Math.floor(f)), j = Math.min(L, i + 1), k = f - i, P = this.P; return v.set(P[i * 3] + (P[j * 3] - P[i * 3]) * k, P[i * 3 + 1] + (P[j * 3 + 1] - P[i * 3 + 1]) * k, P[i * 3 + 2] + (P[j * 3 + 2] - P[i * 3 + 2]) * k); }
}

/** 一份东西 */
class ShUnit {
  constructor(no, o) { Object.assign(this, { no, kind: 0, home: null, back: 60, by: 255, st: '家', pos: shV(), q: new THREE.Quaternion(), off: shV(), rest: null, restT: 0, sim: null, ft: 0, spin: 0, echo: [], o3: null, seen: false, tell: null, build: null, show: false, guess: false, gone: false, alpha: 1 }, o); }
}

export function handsMod() { return new Hands(); }
export class Hands {
  constructor() { this.looks = new Map(); this.units = new Map(); this.held = new Map(); this.live = new Set(); this.watch = []; this.takeT = this.tossT = -1e9; this.wind = null; this.log = []; }
  init(g) {
    this.g = g; g.hands = this; this.net = g.net; this.root = new THREE.Group(); this.root.name = '手上的东西'; g.world?.scene?.add(this.root); g.net.watch.push((k, o) => this.changed(k, o));
    this.bye = () => { const u = this.what(); if (u && this.net.on) this.net.objOp(u.no, OP.FREE, SH.HOME); }; if (typeof addEventListener === 'function') addEventListener('pagehide', this.bye); // 关网页那一下，先把东西还回去
  }
  // ---------- 登记 ----------
  /** 样子。o：{ name, make(), on: 'carry' 抱胸前 | 'hand' 右手拿, at: [右, 上, 前] 再挪多少, rot: [x, y, z], r 多粗, h 半高, e 弹多少, roll, slow 拿着跑多快（1 是照常）, act, snd: { take, toss, land }, spin } */
  look(k, o) { if (!(k > 0 && k < 192)) throw new Error(`手上：样子的号要在 1 到 191，给的是 ${k}`); if (this.looks.has(k)) console.warn('手上：样子的号撞了', k, this.looks.get(k).name, o.name); this.looks.set(k, { name: '', on: 'carry', at: [0, 0, 0], rot: [0, 0, 0], r: 0.15, h: 0.12, e: 0.2, roll: 9, mu: 0.5, slow: 1, spin: 5, snd: {}, ...o }); return k; }
  /** 世界里的一份：no 物件号（互动表里的），o：{ kind, home: [x, y 底面, z], back 几秒没人管就回家, build() 自己的样子, tell(在家吗, 样) } */
  unit(no, o) { const u = new ShUnit(no, o); this.units.set(no, u); if (u.home) this.goHome(u, true); const s = this.net?.objs.get(no); if (s) this.apply(u, s, true); return u; }
  // ---------- 拿、放、扔、问 ----------
  get me() { return this.net.slot; }
  what(slot = this.me) { return this.held.get(slot) || null; }
  /** 这一份现在拿得起来吗 */
  can(u) { return !!u && !u.gone && u.by === 255 && (u.st === '家' || u.st === '歇' || u.st === '水' || u.st === '递') && !(u.st === '家' && !u.home); }
  take(x) {
    const me = this.me; if (this.what() || this.wind) return false; let u; if (x >= SH_WORLD) { u = this.units.get(x); if (!this.can(u)) return false; }
    else { if (!this.looks.has(x)) return false; let no = -1; for (let i = 0; i < SH_PER; i++) { const n = SH_ME + (me & 7) * SH_PER + i, q = this.net.objs.get(n); if (!q || (q.owner === 255 && !this.lying(q))) { no = n; break; } } if (no < 0) return false; u = this.own(no, x); }
    this.takeT = shNow(); this.grip(u, me); this.send(u, OP.CLAIM, u.kind, null, me); this.say(u, 'take'); this.fire('拿', u, me); return u;
  }
  drop() {
    const u = this.what(); if (!u) return false; this.wind = null; if (!u.home) { this.free(u, SH.HOME); this.goHome(u); this.fire('放', u, this.me); return true; }
    const p = this.spot(u), y = this.g.view?.yaw ?? this.g.body.yaw; this.free(u, p.k, [p.x, p.y, p.z, shPack(y, u.kind)]); this.lay(u, p.k, p.x, p.y, p.z, y); this.fire('放', u, this.me); return true;
  }
  /** 扔：手往后收一下（0.15 秒）再出手。now 为真就马上出手 */
  toss(a = {}, now = false) { const u = this.what(); if (!u || this.wind) return false; if (now) return this.go(u, a); this.tossT = shNow(); this.wind = { u, a, at: this.tossT + 150 }; return true; }
  /** 递给几号人 */
  give(to) { const u = this.what(), o = this.net.who.get(to); if (!u || !o || this.what(to)) return false; const b = this.g.body, x = (b.x + o.m.x) / 2, z = (b.z + o.m.z) / 2, q = this.g.col.down(x, b.y + 1, z, 3), p = [x, q ? q.y : b.y, z]; this.free(u, SH.PASS, [...p, shPack(b.yaw, to)]); this.lay(u, SH.PASS, ...p, b.yaw, to); this.tossT = shNow() - 200; this.fire('递', u, this.me); return true; }
  /** 换方向再飞一次（砸到人、碰到东西弹开）。谁算的谁叫；别人那里跟着变 */
  bounce(u, a) { const q = shAim(a.x, a.y, a.z, a.yaw, a.v, a.up); u.guess = false; const f = this.fly(u, q), o = f.run(); this.send(u, OP.SET, q.val, q.pos, 255); this.send(u, OP.SET, o.k, this.pack(o, u, a.yaw), 255); u.rest = this.lie(o.k, o.x, o.y, o.z, a.yaw); }
  /** 先猜着弹开（等对方那台说准了再对上） */
  guess(u, a) { const q = shAim(a.x, a.y, a.z, a.yaw, a.v, a.up), r = u.rest; this.fly(u, q).run(); u.rest = r; u.guess = true; }

  // ---------- 里头的 ----------
  go(u, a) {
    this.wind = null; const m = this.g.view || this.g.body, b = this.g.body, k = this.looks.get(u.kind) || {}, y = m.y + Math.max(0.45, Math.min(0.85, u.pos.y - m.y || 0.6)), q = shAim(m.x, y, m.z, a.yaw ?? b.yaw, a.v ?? 9.5, a.up ?? 0.42); if (k.heavy && !a.free) q.val = Math.min(q.val, SH.FLY + 14);
    this.send(u, OP.SET, q.val, q.pos, this.me); this.held.delete(this.me); const f = this.fly(u, q), o = f.run(), yaw = shRead(q.val, q.pos).yaw; this.free(u, o.k, this.pack(o, u, yaw)); u.rest = this.lie(o.k, o.x, o.y, o.z, yaw); u.from = this.me; this.say(u, 'toss'); this.fire('扔', u, this.me); return true;
  }
  pack(o, u, yaw) { return [o.x, o.k === SH.LIFT ? o.y - (this.g.toys?.lift?.y ?? 0) : o.y, o.z, shPack(yaw, u.kind)]; }
  send(u, op, val, data, owner) { u.echo.push({ val, owner, at: shNow() }); if (u.echo.length > 12) u.echo.shift(); this.net.objOp(u.no, op, val, data || undefined); }
  free(u, k, data) { this.held.delete(this.me); u.by = 255; this.send(u, OP.FREE, k, data, 255); }
  fire(k, u, s) { this.log.push([Math.round(this.net.clock()), k, u.no, s]); if (this.log.length > 80) this.log.shift(); for (const f of this.watch) f(k, u, s); }
  own(no, kind) { let u = this.units.get(no); if (!u) this.units.set(no, (u = new ShUnit(no, { back: 30 }))); if (u.kind !== kind) { this.strip(u); u.kind = kind; } return u; }
  lying(q) { return q.val >= SH.FLY && q.val !== SH.LOST && ((this.net.clock() - q.t) | 0) < 30000; }
  grip(u, s) { const was = this.held.get(s); if (was && was !== u) { this.held.delete(s); was.by = 255; if (was.home) this.goHome(was); else { was.st = '家'; this.see(was, false); } } if (u.by !== 255 && u.by !== s) this.held.delete(u.by); const vis = this.see(u, true), at = this.place(u, s); if (vis && at) u.off.copy(u.pos).sub(shA); else u.off.set(0, 0, 0); u.by = s; u.st = '手'; u.sim = null; u.guess = false; u.rest = null; u.age = 0; this.held.set(s, u); u.tell?.(false, u); this.live.add(u); }
  fly(u, q) {
    const a = shRead(q.val, q.pos), k = this.looks.get(u.kind) || {}, f = new ShFly(this.g.col, a, k, { waters: this.g.meta?.waters || this.g.body?.waters, bounds: this.g.body?.bounds, lift: this.g.toys?.lift?.floor }); if (u.by !== 255) this.held.delete(u.by); if (!u.show) u.pos.set(a.x, a.y, a.z); this.see(u, true); u.off.copy(u.pos).sub(shA.set(a.x, a.y, a.z)); if (u.off.length() > 4) u.off.set(0, 0, 0); u.by = 255; u.st = '飞'; u.sim = f; u.ft = 0; u.kn = 0; u.yaw = a.yaw; u.hit = null; u.tell?.(false, u); this.live.add(u);
    let n = 0, old = null; for (const x of this.live) if (x.st === '飞') { n++; if (x !== u && (!old || x.ft > old.ft)) old = x; } if (n > 24 && old) { old.sim.run(); this.arrive(old); } return f;
  }
  lie(k, x, y, z, yaw, to) { return { k, x, y, z, yaw, to, at: this.net.clock() }; }
  /** 躺在那儿（或者浮着、正递过去） */
  lay(u, k, x, y, z, yaw, to) { if (!u.show) { u.pos.set(x, y + this.half(u), z); u.off.set(0, 0, 0); } const from = shB.copy(u.pos); this.see(u, true); u.by = 255; u.sim = null; u.rest = this.lie(k, x, y, z, yaw, to); u.st = k === SH.PASS ? '递' : k === SH.WET || k === SH.LOST ? '水' : '歇'; this.base(u, shA); u.off.copy(from).sub(shA); u.tell?.(false, u); this.live.add(u); }
  goHome(u, quiet) { u.by = 255; u.sim = null; u.rest = null; u.st = '家'; /* u.echo 别清：放下以前说的话还在路上，清了会当成又拿起来，闪回手里 */ u.guess = false; u.from = null; this.live.delete(u); this.see(u, false); if (u.home) u.pos.set(u.home[0], u.home[1] + this.half(u), u.home[2]); u.tell?.(true, u); if (!quiet) this.fire('归', u, 255); }
  half(u) { return u.h ?? this.looks.get(u.kind)?.h ?? 0.12; }
  /** 歇着时中心在哪 */
  base(u, v) { const r = u.rest, L = this.g.toys?.lift; return v.set(r.x, (r.k === SH.LIFT && L ? (L.draw ?? L.y) + (r.rel ?? 0) : r.y) + this.half(u) - (r.k === SH.WET ? this.half(u) * 0.8 : 0), r.z); }
  // ---------- 服务端说的 ----------
  changed(k, o) {
    if (k === '同步') { const mine = this.what(); this.held.clear(); for (const u of this.units.values()) { u.echo.length = 0; const s = this.net.objs.get(u.no); if (s) this.apply(u, s, true); else if (u.st !== '家' || u.show) this.goHome(u, true); } for (const s of this.net.objs.values()) if (!this.units.has(s.id)) this.stray(s, true); if (mine && !this.what() && mine.by === 255) this.take(mine.no < SH_ME ? mine.no : mine.kind); return; } // 断线接回来、刚开好房：手里的接着拿
    if (!o) return; const u = this.units.get(o.id); if (u) this.apply(u, o, false); else this.stray(o, false);
  }
  /** 别人自己变出来的东西 */
  stray(o, sync) { if (o.id < SH_ME || o.id >= SH_ME + 100) return; const kind = o.val > 0 && o.val < SH.FLY ? o.val : o.pos && o.val >= SH.REST ? shOpen(o.pos[3])[1] : 0; if (!kind || o.val === SH.HOME) return; this.apply(this.own(o.id, kind), o, sync); }
  apply(u, o, sync) {
    const me = this.me, v = o.val, t = shNow(); if (!sync) { while (u.echo.length && t - u.echo[0].at > 9000) u.echo.shift(); const i = u.echo.findIndex((q) => q.val === v && q.owner === o.owner); if (i >= 0) { u.echo.splice(0, i + 1); if (u.echo.length || o.owner !== me || u.by === me) return; } else u.echo.length = 0; } // 自己刚说的话传回来了，不用再演一遍
    if (v >= SH.FLY && v < SH.FLY + SH.FLY_N) { if (sync) { if (o.owner === 255 && o.pos) { if (((this.net.clock() - o.t) | 0) > this.stay(u, SH.REST)) this.goHome(u, true); else { u.rest = null; this.fly(u, { val: v, pos: o.pos }).run(); u.ft = 99; } } return; } if (!u.guess && o.pos) { u.from = u.by !== 255 ? u.by : u.from; const s = u.by; u.rest = null; this.fly(u, { val: v, pos: o.pos }); if (s !== 255) { this.say(u, 'toss'); this.fire('扔', u, s); } } return; }
    if (o.owner !== 255) { if (!u.home && v > 0 && v < SH.FLY && u.kind !== v) { this.strip(u); u.kind = v; } if (u.by === o.owner) return; const lost = u.by === me && o.owner !== me; this.grip(u, o.owner); if (lost) this.fire('没抢到', u, o.owner); else if (!sync) { if (o.owner !== me) this.say(u, 'take'); this.fire('拿', u, o.owner); } return; }
    const was = u.by; if (was !== 255) this.held.delete(was); if (v < SH.REST || !o.pos) { if (u.st !== '家' || u.show) this.goHome(u, sync); return; } // 拿着的人走了，或者说好放回去
    const [yaw, low] = shOpen(o.pos[3]), age = (this.net.clock() - o.t) | 0; if (sync && age > this.stay(u, v)) { this.goHome(u, true); return; }
    const r = this.lie(v, o.pos[0], o.pos[1], o.pos[2], yaw, low); r.rel = v === SH.LIFT ? o.pos[1] : 0; r.at = o.t; if (u.st === '飞') { u.rest = r; return; } if (sync) this.see(u, false); this.lay(u, v, r.x, r.y, r.z, yaw, low); u.rest = r; if (!sync) this.fire(v === SH.PASS ? '递' : '放', u, was);
    if (v === SH.PASS && low === me && !sync && !this.what()) this.take(u.no);
  }
  /** 多久没人管就回家（毫秒） */
  stay(u, k) { const l = this.looks.get(u.kind); return k === SH.WET ? (l?.float ? u.back * 1000 : 2600) : k === SH.LOST ? 900 : u.back * 1000; }
  // ---------- 样子 ----------
  see(u, on) { const was = u.show; u.show = on; if (on && !u.o3) { u.o3 = u.build?.(u) || this.looks.get(u.kind)?.make?.(u) || null; if (u.o3) { this.root?.add(u.o3); if (this.g.world?.T?.shadow) u.o3.traverse?.((o) => { if (o.isMesh) o.castShadow = !this.g.world.inside; }); } } if (u.o3) { u.o3.visible = on; if (!on && u.build) this.strip(u); } return was; }
  strip(u) { if (!u.o3) return; u.o3.removeFromParent?.(); if (u.o3.userData?.own) u.o3.traverse((o) => o.geometry?.dispose?.()); u.o3 = null; }
  av(s) { return s === this.me ? this.g.me : this.net.who.get(s)?.av; }
  M(s) { return s === this.me ? this.g.view || this.g.body : this.net.who.get(s)?.m; }
  /** 挂在 s 号人身上时，中心在哪（shA）、朝哪（shQ） */
  place(u, s) {
    const av = this.av(s), k = this.looks.get(u.kind), m = this.M(s); if (!k || !m) return false; const n = k.on === 'hand' ? 'sock_handR' : 'sock_carry', b = av?.b?.[n], o = av?.model; const [ax, ay, az] = k.at;
    if (b && o && av.rest?.[n]) { b.updateWorldMatrix(true, false); shA.setFromMatrixPosition(b.matrixWorld); b.getWorldQuaternion(shQ); o.getWorldQuaternion(shW); if (k.on === 'hand') { shR.copy(shW).invert().multiply(shQ).multiply(av.rest[n].wi); shQ.copy(shW).multiply(shR); } else shQ.copy(shW); } else { shQ.setFromAxisAngle(shY, m.yaw); shA.set(m.x, m.y + 0.55, m.z).add(shC.set(0, 0, 0.285).applyQuaternion(shQ)); }
    const c2 = u.mate != null && this.M(u.mate); if (c2) { shA.set((m.x + c2.x) / 2, (m.y + c2.y) / 2 + 0.5, (m.z + c2.z) / 2); return true; } // 两个人抬：东西在两人中间
    const d = k.on === 'hand' ? 0 : Math.max(0, (u.d ?? k.d ?? k.r) - 0.06); shA.add(shC.set(ax, ay, az + d).applyQuaternion(shQ)); if (k.rot[0] || k.rot[1] || k.rot[2]) shQ.multiply(shR.setFromEuler(new THREE.Euler(...k.rot))); return true;
  }
  /** 轻轻放在哪：脸前面半米，桌上、地上都行；前面是墙就放脚边 */
  spot(u) {
    const m = this.g.view || this.g.body, c = this.g.col, yaw = this.g.body.yaw, r = Math.min(0.26, this.looks.get(u.kind)?.r || 0.15), wet = (x, y, z) => (this.g.meta?.waters || []).find((q) => y < q.y - 0.02 && y > q.y - 2.6 && inPoly(x, z, q.poly));
    for (const d of [0.62, 0.48, 0.36, 0.1]) { const x = m.x + Math.sin(yaw) * d, z = m.z + Math.cos(yaw) * d; shA.set(m.x, m.y + 0.95, m.z); shB.set(Math.sin(yaw), 0, Math.cos(yaw)); if (d > 0.2 && c.ray && c.ray(shA, shB, d + r) < d + r) continue; const q = c.down(x, m.y + 1.15, z, 3.2); if (!q || q.ny < 0.7) continue; if (q.y > m.y + 0.2 && c.deepest(x, q.y + r + 0.04, z, r * 0.8)) continue; const w = wet(x, q.y, z), L = this.g.toys?.lift; if (w) return { k: SH.WET, x, y: w.y, z }; if (q.m && L && q.m === L.floor) return { k: SH.LIFT, x, y: 0, z }; return { k: SH.REST, x, y: q.y, z }; } return { k: SH.REST, x: m.x, y: m.y, z: m.z };
  }
  say(u, w, vol = 1) { const n = this.looks.get(u.kind)?.snd?.[w] ?? { take: '抱起', toss: '扔出', land: '噗' }[w], s = this.g.sound?.snd; if (!n || !s) return; const mine = u.by === this.me || (w === 'toss' && u.from === this.me); s.play(n, mine ? { vol } : { vol, at: { x: u.pos.x, y: u.pos.y, z: u.pos.z } }); }

  // ---------- 底座每帧叫 ----------
  input(I, inp) {
    const u = this.what(), b = this.g.body, k = u && this.looks.get(u.kind); if (k && k.on !== 'hand') { if (inp.roll) inp.roll = false; b.canAct = false; this.lock = true; } else if (this.lock) { b.canAct = true; this.lock = false; }
    const s = k ? this.pace?.(u, k) ?? k.slow : 1; if (this.slow != null && b.speedMul === this.slow) b.speedMul = 1; this.slow = null; if (s < 1) this.slow = b.speedMul = Math.min(b.speedMul, s); void I;
  }
  view(m) {
    const t = shNow(), u = this.what(), k = u && this.looks.get(u.kind); if (t - this.tossT < 460) { if (m.st !== S.HELD || !m.act) m.act = 'throw'; return; } if (!k) return; const mv = Math.hypot(m.vx, m.vz) > 0.25; if (k.act) { if (!m.act) m.act = typeof k.act === 'function' ? k.act(mv) : k.act; return; } if (k.on === 'hand') { if (t - this.takeT < 420 && !m.act && m.st === S.GROUND) m.act = 'grab'; return; }
    if (m.act === 'ride' && !this.g.toys?.sit?.kind) return; if (m.act && !/^(grab|ride|idle|walk|run)$/.test(m.act)) return; if (m.st === S.HELD) { if (m.act === 'ride') m.act = 'sit'; return; } if (m.st === S.TUMBLE || m.st === S.GETUP || m.st === S.SWIM) return; if (t - this.takeT < 420 && !mv) { m.act = 'grab'; return; } m.act = mv && m.st === S.GROUND ? 'carry_run' : 'carry_idle';
  }
  event(k) { if (k === 'bonk') { const u = this.what(); if (u && this.looks.get(u.kind)?.on !== 'hand') { this.wind = null; const b = this.g.body, s = Math.hypot(b.vx, b.vz); this.go(u, { yaw: s > 0.3 ? Math.atan2(b.vx, b.vz) + 2.2 : b.yaw, v: 3.4, up: 1.0 }); } } } // 被撞翻了，手里的东西也飞出去
  frame(dt) {
    if (this.wind && shNow() >= this.wind.at) { const w = this.wind; this.wind = null; if (this.what() === w.u) this.go(w.u, w.a); } if (this.wind && this.wind.u !== this.what()) this.wind = null;
    this.quick(this.g.me, this.g.view?.act, 'me'); for (const [s, o] of this.net.who || []) if (o.drawn) this.quick(o.av, o.m.act, s);
    for (const u of this.live) this.tick(u, dt);
  }
  /** 扔的动作前半段是攒劲，跳过去一点，出手那一下才对得上 */
  quick(av, act, s) { const w = (this.acts ||= new Map()), a = act === 'throw'; if (a && w.get(s) !== act && av?.cur && av.curN === 'throw') { av.cur.time = Math.max(av.cur.time, 0.15); w.set(s, act); } else if (!a) w.set(s, act); }
  /** 躺稳了的睡着：位置不再每帧算，只隔四分之一秒看看该不该回家。有人拿、碰、挪它（rest、off、样子、姿势变了）就醒 */
  asleep(u, dt) {
    if (!u.zz || u.zz !== u.rest || u.st !== '歇' || u.zo !== u.o3 || u.zk !== u.rest.k || u.zu !== u.up || u.off.x || u.off.y || u.off.z) { u.zz = null; return false; } if ((u.zt -= dt) > 0) return true; u.zt = 0.25; const o = u.zp, r = u.rest; if (u.pos.x !== o[0] || u.pos.y !== o[1] || u.pos.z !== o[2] || r.x !== o[3] || r.y !== o[4] || r.z !== o[5] || r.yaw !== o[6] || u.h !== o[7]) { u.zz = null; return false; } if (((this.net.clock() - r.at) | 0) > this.stay(u, r.k)) { u.zz = null; this.goHome(u); } return true;
  }
  tick(u, dt) {
    if (this.asleep(u, dt)) return;
    const e = Math.exp(-11 * dt); u.off.multiplyScalar(e); let spin = false;
    if (u.st === '手') {
      const o = u.by === this.me ? null : this.net.who.get(u.by), away = o && (o.off || o.lost || o.drawn === false); if ((u.by !== this.me && !o) || (away && (u.age = (u.age || 0) + dt) > 4)) { if (u.show) { this.see(u, false); u.tell?.(true, u); } return; } if (!away) { if (!u.show) { this.see(u, true); u.tell?.(false, u); } u.age = 0; } if (!this.place(u, u.by)) return; u.pos.copy(shA).add(u.off); u.q.slerp(shQ, 1 - Math.exp(-16 * dt)); // 拿着的人断线了：东西先回原处给大家看，他回来就又在他手里
      const av = this.av(u.by); if (u.o3) u.o3.visible = av?.g?.visible !== false && !(u.by === this.me && av?.squash && av.squash.visible === false);
    } else if (u.st === '飞') {
      const f = u.sim; u.ft += dt; while (!f.out && f.t < u.ft) f.step(); f.at(u.ft, u.pos).add(u.off); while (u.kn < f.K.length && f.K[u.kn][0] * STEP <= u.ft) { this.say(u, 'land', Math.min(1, f.K[u.kn][1] / 7)); this.knock?.(u, f.K[u.kn][1]); u.kn++; }
      const k = this.looks.get(u.kind), left = f.out ? (f.n * STEP - u.ft) / 0.25 : 1, w = (k?.spin ?? 5) * Math.min(1, Math.max(0, left)); spin = w > 0.3; if (spin) u.q.premultiply(shR.setFromAxisAngle(shC.set(Math.cos(u.yaw), 0, -Math.sin(u.yaw)), w * dt)); if (f.out && u.ft >= f.n * STEP) this.arrive(u);
    } else if (u.rest) {
      const r = u.rest, age = (this.net.clock() - r.at) | 0; if (r.k === SH.PASS) { const v = age < 1500 && this.M(r.to); if (v) { shA.set(v.x, v.y + 0.62, v.z); if (Math.hypot(v.x - u.pos.x, v.z - u.pos.z) > 0.42) u.pos.lerp(shA, 1 - Math.exp(-7 * dt)); } else { r.k = SH.REST; u.st = '歇'; this.base(u, shA); u.off.copy(u.pos).sub(shA); } }
      if (r.k !== SH.PASS) { this.base(u, u.pos).add(u.off); const d = u.off.length(); if (d > 0.4) u.pos.y += Math.min(0.5, d * 0.16); if (r.k === SH.WET) { u.pos.y += Math.sin(age / 330 + u.no) * 0.025; } } if (age > this.stay(u, r.k)) { this.goHome(u); return; }
    }
    if (!spin && u.st !== '手') { const y = u.rest?.yaw ?? 0; shQ.setFromAxisAngle(shY, y); if (u.up) shQ.multiply(u.up); u.q.slerp(shQ, 1 - Math.exp(-14 * dt)); if (u.st === '歇' && u.rest?.k === SH.REST && u.off.lengthSq() < 1e-8 && Math.abs(u.q.dot(shQ)) > 0.9999999) { const r = u.rest; u.off.set(0, 0, 0); this.base(u, u.pos); u.q.copy(shQ); u.zz = r; u.zo = u.o3; u.zk = r.k; u.zu = u.up; u.zt = 0.25; u.zp = [u.pos.x, u.pos.y, u.pos.z, r.x, r.y, r.z, r.yaw, u.h]; } } if (u.o3) { u.o3.position.copy(u.pos); u.o3.quaternion.copy(u.q); }
  }
  arrive(u) { const o = u.sim.out, r = u.rest || this.lie(o.k, o.x, o.y, o.z, u.yaw); u.sim = null; u.guess = false; u.rest = r; u.st = r.k === SH.WET || r.k === SH.LOST ? '水' : '歇'; if (r.k === SH.LIFT && r.rel == null) r.rel = o.y - (this.g.toys?.lift?.y ?? 0); this.base(u, shA); u.off.copy(u.pos).sub(shA); this.fire(r.k === SH.WET ? '水' : '落', u, u.from ?? 255); }
  dispose() { if (typeof removeEventListener === 'function') removeEventListener('pagehide', this.bye); this.bye?.(); for (const u of this.units.values()) this.strip(u); this.root?.removeFromParent(); this.held.clear(); this.live.clear(); if (this.g?.hands === this) delete this.g.hands; }
}
