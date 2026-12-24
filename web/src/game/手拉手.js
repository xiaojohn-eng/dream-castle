// 牵手和背人。站近按「抱」就牵上，先伸手的人带路，后面的人松开摇杆也跟着走；谁按「跳」谁松手。小的在大的背后点「背我」，大的点「背起来」，就背起来。
// 接在 一起玩.js 里（net 是 Together）。账和走位在 联网/牵手.js；这里管画面、按钮、手臂对位、坐车时坐旁边。
// 每台设备都照自己看到的「前面那个人」来摆后面的人，所以网再慢，手也是连着的。
import * as THREE from 'three';
import './手拉手.css';
import { S } from './身体.js';
import { FEEL } from './手感.js';
import { OP } from './网规.js';
import { Links, Follow, RULE, HAND, PIGGY, okAt } from './联网/牵手.js';
const LED = { pay: 10, gain: 12, hop: 6, high: 1, wall: 400, shy: 15000 }; // 带我走的人，见 odd()。不对劲松了手，二十秒里他再伸手也不理
export { HAND, PIGGY };
const V = () => new THREE.Vector3(), _a = V(), _b = V(), _c = V(), _d = V(), _e = V(), _p = V(), _t = V(), _u = V(), _q = new THREE.Quaternion(), _w = new THREE.Quaternion(), _i = new THREE.Quaternion(), _y = new THREE.Vector3(0, 1, 0), _x = new THREE.Vector3(1, 0, 0);
const at = (o, v) => v.setFromMatrixPosition(o.matrixWorld), wrap = (a) => Math.atan2(Math.sin(a), Math.cos(a));
const SLOW = 0.85, LONG = 1.55, SIZE = new WeakMap(), BASE = { sx: 0.145, sy: 0.54, arm: 0.233, back: 0.175, hip: 0.315, top: 1.1 }; // 背着人的速度；手臂最多拉长几成（个子差得多、又排成一条线时才用到）
/** 肩多宽多高、手臂多长、背有多厚、人多高：都从他自己的骨架读（站直那个样子），换了人不用改这里 */
export function size(av) {
  const o = av?.model; if (!o || !av.ready) return BASE; let q = SIZE.get(o); if (q) return q; const P = (n) => { let k = av.b[n]; if (!k) return null; const v = V(); while (k && k !== o) { const r = av.rest?.[k.name.replace(/[.:]/g, '')]; v.multiply(k.scale).applyQuaternion(r ? r.q : k.quaternion).add(r ? r.p : k.position); k = k.parent; } return v.multiply(o.scale).applyQuaternion(o.quaternion).add(o.position); };
  const s = P('upperarm_L'), e = P('lowerarm_L'), h = P('sock_handL') || P('hand_L'), b = P('sock_back'), p = P('hips'), t = P('sock_head'); q = s && e && h ? { sx: Math.abs(s.x), sy: s.y, arm: s.distanceTo(e) + e.distanceTo(h), back: b ? Math.abs(b.z) : 0.175, hip: p ? p.y : s.y * 0.58, top: t ? t.y : av.top || 1.1 } : BASE; SIZE.set(o, q); return q;
}
/** 骨头在世界里转一下：让 from 这个方向变成 to */
function swing(b, from, to) { _q.setFromUnitVectors(from.normalize(), to.normalize()); b.parent.getWorldQuaternion(_w); _i.copy(_w).invert(); b.quaternion.premultiply(_i.multiply(_q).multiply(_w)); b.updateWorldMatrix(false, true); }

/** 一个人的一只手臂：肩、肘、手三根骨头。动作放完以后再转，下一帧开头还回去 */
class Arm {
  constructor(av, s) { this.av = av; this.s = s; this.up = av.b[`upperarm_${s}`]; this.lo = av.b[`lowerarm_${s}`]; this.ha = av.b[`hand_${s}`]; this.palm = av.b[`sock_hand${s}`]; this.ok = !!(this.up && this.lo && this.ha && this.palm); this.L = [this.up, this.lo, this.ha]; this.k = null; }
  save() { if (!this.k) this.k = this.L.map((b) => [b.quaternion.clone(), b.position.clone()]); }
  undo() { if (this.k) { this.L.forEach((b, i) => { b.quaternion.copy(this.k[i][0]); b.position.copy(this.k[i][1]); }); this.k = null; } }
  look() { this.up.updateWorldMatrix(true, true); at(this.up, (this.S ||= V())); at(this.lo, _a); at(this.palm, _b); this.la = _a.distanceTo(this.S); this.lb = _b.distanceTo(_a); this.r = this.la + this.lb; return this; }
  /** 手心伸到 T */
  to(T, w) {
    this.save(); const r = this.av.rest; if (r?.[`hand_${this.s}`]) this.ha.quaternion.slerp(r[`hand_${this.s}`].q, w); this.look(); at(this.palm, _t); _t.lerp(T, w); const D0 = _t.distanceTo(this.S), k = Math.min(LONG, D0 / (this.r * 0.985)); if (k > 1) { this.lo.position.multiplyScalar(k); this.ha.position.multiplyScalar(1 + (k - 1) * 1.45); this.look(); }
    const D = Math.min(Math.max(_t.distanceTo(this.S), Math.abs(this.la - this.lb) + 0.01), this.r * 0.999), dir = _c.copy(_t).sub(this.S).normalize(), g = this.av.g; _d.set(this.s === 'L' ? 0.5 : -0.5, -0.8, -0.45).applyQuaternion(g.quaternion); _d.addScaledVector(dir, -_d.dot(dir)); if (_d.lengthSq() < 1e-4) _d.set(0, -1, 0); _d.normalize(); // 胳膊肘往下、往外弯
    const c = Math.max(-1, Math.min(1, (this.la * this.la + D * D - this.lb * this.lb) / (2 * this.la * D))), s = Math.sqrt(1 - c * c); _e.copy(this.S).addScaledVector(dir, c * this.la).addScaledVector(_d, s * this.la); const el = _e.clone(); at(this.lo, _a); swing(this.up, _a.sub(this.S), _u.copy(el).sub(this.S));
    for (let i = 0; i < 2; i++) { at(this.lo, _a); at(this.palm, _b); swing(this.lo, _b.sub(_a), _u.copy(_t).sub(_a)); }
    let left = 0.12; for (let i = 0; i < 3; i++) { at(this.palm, _b); _u.copy(_t).sub(_b); const e = _u.length(); if (e < 0.002 || left <= 0) break; _u.setLength(Math.min(e, left)); left -= Math.min(e, left); _a.copy(_b).add(_u); this.lo.worldToLocal(_a); this.lo.worldToLocal(_b); this.ha.position.add(_a.sub(_b)); this.ha.updateWorldMatrix(false, true); } // 跳起来、急停时身子会压扁拉长，骨头长短跟着变，剩下的一点点由手腕补上
  }
  /** 够不着就只伸到这么远（手臂的几倍长） */
  reach(T, k) { this.look(); const d = T.distanceTo(this.S), m = this.r * k; if (d > m) T.sub(this.S).multiplyScalar(m / d).add(this.S); return T; }
  hand(v) { this.palm.updateWorldMatrix(true, false); return at(this.palm, v); }
}

export class Hold {
  constructor(net, send) {
    this.net = net; this.g = net.g; this.links = new Links(send); this.links.can = () => { const b = this.g.body; return this.mode != null || ((b.st === S.GROUND || b.st === S.AIR || b.st === S.SWIM) && !this.g.toys?.sit && !this.g.toys?.want); }; this.links.near = (a, b, d) => { const p = this.M(a), q = this.M(b); return !!p && !!q && p.y > -50 && q.y > -50 && Math.hypot(p.x - q.x, p.z - q.z) <= d + 1e-6 && Math.abs(p.y - q.y) <= (d > RULE.ARM ? d : RULE.HIGH) + 1e-6; }; this.ropes = new Map(); this.arms = new Map(); this.gaps = new Map(); this.fix = new Map(); this.st = null; this.mode = null; this.was = ''; this.log = []; this.mul = false; this.tq = 0; this.tube = new Map(); this.bob = new Map(); this.hugs = new Map();
    const el = (this.el = document.createElement('div')); el.className = 'g-hold'; this.g.hud.hud.append(el); const q = (s) => this.g.hud.q(`.g-btns ${s}`); this.btn = { g: q('.g'), j: q('.j') };
  }
  get me() { return this.net.slot; }
  get t() { return performance.now(); }
  M(s) { return s === this.me ? this.g.view : this.net.who.get(s)?.m; }
  av(s) { return s === this.me ? this.g.me : this.net.who.get(s)?.av; }
  size(s) { return size(this.av(s)); }
  has(s, n) { return !!this.av(s)?.clips?.[n]; } // 这个动作做好了没有
  call(s) { return this.net.nick(s); }
  alive(s) { if (s === this.me) return this.net.on && !(this.net.cutT && this.t - this.net.cutT > 1200); const o = this.net.who.get(s); return !!o && !o.off && !o.lost; }
  seat(s) { const T = this.g.toys; return (s === this.me ? T?.sit : null) || T?.bySlot?.get(s) || null; }
  /** 和我在一起的人（牵着、背着）：互相不挡 */
  mate(s) { const L = this.links; return L.chain(this.me).includes(s) || L.carrier(s) === this.me || L.carrier(this.me) === s; }
  // ---------- 找人 ----------
  /** 能牵的人：站着、1.2 米内、中间没有墙、没坐着、手里没抱东西 */
  find() {
    const b = this.g.body, L = this.links; if (!this.net.on || !b || this.seat(this.me) || this.g.toys?.want || L.ride.has(this.me) || !(b.st === S.GROUND || this.mode === 'tow')) return null; const v = this.g.view || b; if (/^carry/.test(v.act || '')) return null; const mine = L.chain(this.me); let best = null, k = 9;
    for (const [s, o] of this.net.who) { const m = o.m; if (o.off || !o.seen || m.y < -50 || m.st === S.HELD || L.ride.has(s) || mine.includes(s) || /^carry/.test(m.act || '') || this.seat(s)) continue; const d = Math.hypot(m.x - v.x, m.z - v.z); if (d > RULE.NEAR || Math.abs(m.y - v.y) > RULE.DY || d >= k) continue; if (!this.sees(v, m)) continue; k = d; best = s; }
    return best;
  }
  /** 两个人中间没有墙、栏杆 */
  sees(p, q) { const dx = q.x - p.x, dz = q.z - p.z, d = Math.hypot(dx, dz); if (d < 0.05) return true; for (const h of [0.45, 0.7]) { _a.set(p.x, p.y + h, p.z); _b.set(dx, q.y - p.y, dz); const l = _b.length(); _b.divideScalar(l); if (this.g.col.ray(_a, _b, l) < l - 0.02) return false; } return true; }
  /** 我站在谁背后、能让他背 */
  back() {
    const b = this.g.body, L = this.links; if (!this.net.on || !b || this.seat(this.me) || this.g.toys?.want || L.ride.has(this.me) || L.rider(this.me) != null || !(b.st === S.GROUND || this.mode === 'tow')) return null; const v = this.g.view || b; let best = null, k = RULE.BACK;
    for (const [s, o] of this.net.who) { const m = o.m; if (o.off || !o.seen || m.st === S.HELD || this.seat(s) || L.ride.has(s) || L.rider(s) != null) continue; /* 小孩也能背大人 */ const dx = v.x - m.x, dz = v.z - m.z, d = Math.hypot(dx, dz); if (d > k || Math.abs(m.y - v.y) > RULE.DY || (Math.sin(m.yaw) * dx + Math.cos(m.yaw) * dz) / Math.max(d, 1e-3) > -0.35 || !this.sees(v, m)) continue; k = d; best = s; }
    return best;
  }
  /** 谁在等我背 */
  asker() { const L = this.links, t = this.t, v = this.g.view; if (!this.net.on || L.rider(this.me) != null || L.ride.has(this.me) || this.seat(this.me) || !v) return null; for (const [a, q] of L.ask) { if (q.to !== this.me || t - q.at > RULE.ASK || !this.alive(a)) continue; const m = this.M(a); if (m && Math.hypot(m.x - v.x, m.z - v.z) < 2.2 && Math.abs(m.y - v.y) < 1.2) return a; } return null; }
  // ---------- 按键 ----------
  /** 按了「抱」：归我管就回 true */
  grab() { const L = this.links; if (L.rider(this.me) != null) { L.off(this.t); return true; } const q = this.find(); if (q == null) return L.busy(this.me) || L.ride.has(this.me); return L.press(q, this.t); }
  /** 按了「互动」 */
  use(busy) { const L = this.links, a = this.asker(); if (a != null) { L.agree(a, this.t); return true; } if (busy) return false; const s = this.back(); if (s == null) return false; L.wish(s, this.t); this.wishT = this.t; this.g.hud.toast(`等${this.call(s)}点一下「背起来」`, 2600); return true; }
  /** 屏幕下面那行字、右边那颗按钮 */
  tip(t) { if (this.asker() != null) return '背起来'; if (t) return t; return this.bk != null && !(this.t - (this.wishT || -1e9) < 2600) ? '背我' : t; }
  input(I, inp) {
    void I; const L = this.links, b = this.g.body, me = this.me; L.me = me;
    if (inp.jump) { if (L.ride.has(me)) { L.off(this.t); this.hop = true; inp.jump = false; } else if (L.busy(me)) { const f = L.to(me) != null; L.letGo(this.t); this.snd('牵手', 0.5); if (f) inp.jump = false; } }
    const load = L.rider(me) != null, slow = load || (this.net.on && L.busy(me) && L.chain(me).some((s) => L.rider(s) != null)), tied = load || L.busy(me); // 速度跟慢的那个；牵着、背着时不扑不滚
    if (slow || tied) { b.speedMul = slow ? SLOW : 1; b.canAct = false; inp.dive = false; inp.roll = false; this.mul = true; } else if (this.mul) { b.speedMul = 1; b.canAct = true; this.mul = false; }
  }
  // ---------- 每帧：先我自己（画之前），再别人 ----------
  /** 我自己：跟着走，或者趴在背上 */
  view(m, dt) {
    for (const a of this.arms.values()) a.undo(); const L = this.links, b = this.g.body, me = (L.me = this.me), T = this.g.toys; this.st = null; if (this.net.on) L.tick(this.t, (s) => this.alive(s)); const seat = this.seat(me); this.ref = null;
    const c = L.carrier(me), f = L.to(me), up = c ?? f, l = up != null ? this.M(up) : null, sit = up != null && !!this.seat(up); if (seat) { this.rope = null; this.mode = this.mode ? 'seat' : null; return; }
    if (this.mode === 'seat') this.mode = null;
    const air = up != null && l && l.y >= -50 && !sit && !okAt(this.g, l.x, l.y, l.z); this.air = air ? this.air || performance.now() : 0; // 出了围墙、脚下六米里没有地：四分之一秒还这样，就不跟了
    const odd = up != null && l && l.y >= -50 && !sit ? this.odd(l, up) : ((this.led = null), 0);
    if (up != null && l && l.y >= -50 && !sit && (l.y < RULE.LOW || (air && performance.now() - this.air > 250) || Math.hypot(l.x - b.x, l.y - b.y, l.z - b.z) >= RULE.FAR || odd === 1)) { if (c != null) L.off(this.t); else L.letGo(this.t); if (odd === 1 && c == null) L.deaf.set(up, this.t + LED.shy); this.led = null; this.stand(); Object.assign(m, { x: b.x, y: b.y, z: b.z, yaw: b.yaw, st: b.st, q: null }); return; } // 他一下子到了老远、钻到地底：松手，我留在原地
    if (up == null || !l || l.y < -50) { if (this.mode) { this.stand(); Object.assign(m, { x: b.x, y: b.y, z: b.z, yaw: b.yaw, st: b.st, q: null }); } if (!m.act && !seat) m.act = this.pose(me, m); return; } if (!(b.st === S.HELD && this.mode) && b.st !== S.HELD) { b.set(S.HELD); b.rail = null; b.water = null; b.ground = false; b.plat = null; b.stepOff = 0; this.rope = null; }
    if (odd === 2 && this.mode && this.mode !== 'seat') { this.put(m, b.x, b.y, b.z, b.yaw, 0, 0, 0); m.st = c != null ? S.HELD : S.GROUND; this.st = c != null ? null : S.GROUND; return; } // 他刚穿过一道墙：先站住，看他会不会从门口露出来
    if (c != null) { this.mode = 'ride'; if (sit) return; const p = this.onBack(l, c, me); this.put(m, p.x, p.y, p.z, l.yaw, l.vx, l.vz, 0); m.st = S.HELD; m.act = this.up(me); m.actT = 0.2; m.q = this.tilt(l.yaw); this.ref = { s: c, dx: p.x - l.x, dy: p.y - l.y, dz: p.z - l.z }; this.look(l, dt); return; }
    this.mode = 'tow'; if (!this.rope) { this.rope = new Follow(this.g.col, { x: b.x, y: b.y, z: b.z, yaw: b.yaw }); } if (sit) { m.st = S.GROUND; this.st = S.GROUND; this.put(m, b.x, b.y, b.z, b.yaw, 0, 0, 0); return; }
    const p = this.rope.step(dt, l, this.shape(me, f)); this.put(m, p.x, p.y, p.z, p.yaw, p.vx, p.vz, p.vy); m.st = p.st; m.q = null; m.act = this.pose(me, p); this.st = p.st; this.ref = { s: f, dx: p.x - l.x, dy: p.y - l.y, dz: p.z - l.z }; this.look(p, dt);
  }
  /** 带我走的人对不对劲。1 该松手：挪得比跑快很多、一下高出 1 米、穿墙过去不露面；2 先站住等他；0 没事。
   *  挪动记账：能攒 10 米，每秒补 12 米（跑是每秒 5 米多；网卡三秒，画面上他最快每秒 16 米赶回来，也够）。一下子跳走的另扣 6 米。往下掉不算 */
  odd(l, s) {
    const t = performance.now(), q = this.led; if (!q || q.s !== s) { this.led = { s, x: l.x, y: l.y, z: l.z, t, pay: LED.pay, wall: 0 }; return 0; }
    const a = { x: q.x, y: q.y, z: q.z }, gap = (t - q.t) / 1000, up = l.y - q.y, d = Math.hypot(l.x - q.x, Math.max(0, up), l.z - q.z); q.x = l.x; q.y = l.y; q.z = l.z; q.t = t; q.pay = Math.max(Math.min(LED.pay, q.pay + gap * LED.gain), gap * 12) - d - (d > 1.5 + gap * 12 ? LED.hop : 0);
    if (q.pay < 0 || up > LED.high + gap * 8) return 1; if (!this.open(a, l)) q.wall ||= t; if (!q.wall) return 0; if (this.open(this.g.body, l)) { q.wall = 0; return 0; } return t - q.wall > LED.wall ? 1 : 2;
  }
  /** 两处中间没有墙。门、矮家具不算 */
  open(a, b) { const c = this.g.col, dx = b.x - a.x, dy = b.y - a.y, dz = b.z - a.z, l = Math.hypot(dx, dy, dz); if (l < 0.02 || !c?.ray) return true; const M = c.moving; c.moving = []; try { return c.ray({ x: a.x, y: a.y + 0.6, z: a.z }, { x: dx / l, y: dy / l, z: dz / l }, l, true) >= l - 0.01; } finally { c.moving = M; } }
  put(m, x, y, z, yaw, vx, vz, vy) { const b = this.g.body; b.x = b.px = m.x = x; b.y = b.py = m.y = y; b.z = b.pz = m.z = z; b.yaw = b.pyaw = m.yaw = yaw; b.vx = m.vx = vx; b.vz = m.vz = vz; b.vy = m.vy = vy; }
  /** 镜头慢慢转到身后（平常走路也这样） */
  look(p, dt) { const c = this.g.cam; if (!c || c.idle < FEEL.camFollowDelay || Math.hypot(p.vx, p.vz) < 1.5) return; const off = wrap(p.yaw + Math.PI - c.yaw), a = Math.abs(off); if (a < 2.9) c.yaw = wrap(c.yaw + off * (1 - Math.exp(-FEEL.camFollow * dt)) * Math.min(1, a / 0.35)); }
  /** 排得多宽：两个人并排走；人多了收窄一点，不占满路 */
  shape(s, f) { const n = this.links.chain(s).length, A = this.size(f), B = this.size(s), R = A.arm + B.arm, dy = Math.abs(A.sy - B.sy), h = Math.max(0.08, Math.min(Math.sqrt(Math.max(0, (0.92 * R) ** 2 - dy * dy)), 0.6 * R)), wide = Math.max(0.42, A.sx + B.sx + h) * (n > 6 ? 0.8 : 1); return { wide, gap: Math.max(0.48, wide * 0.86), flip: n < 3 }; } // 高矮差得多就靠近一点，手才够得着
  /** 用哪个动作：三个新动作（hold_hand、carry_back、on_back）到了自动用上；没到先用站、走、跑、骑。跑起来时要有带 _run 的才换，不然脚会滑 */
  pose(s, m) { const L = this.links, n = L.rider(s) != null ? 'carry_back' : L.busy(s) ? 'hold_hand' : null; if (!n || m.st !== S.GROUND) return null; const k = Math.hypot(m.vx, m.vz) > 0.25 ? `${n}_run` : n; return this.has(s, k) ? k : null; }
  up(s) { return this.has(s, 'on_back') ? 'on_back' : 'ride'; }
  /** 松手、下来以后：站在旁边的空地上，不卡墙。还在半空、水里的，照原来的快慢自己落 */
  stand() {
    const b = this.g.body, T = this.g.toys, ride = this.mode === 'ride', u = ride ? this.ride0 : null; let st = this.rope?.p.st ?? S.GROUND, at = [b.x, b.y, b.z], v = [b.vx, b.vy, b.vz]; this.mode = null; this.rope = null; this.ride0 = null; if (T?.sit || T?.want) return;
    if (u) { at = this.land(u, b.yaw, [0.75, 0.55]); st = u.st; v = u.v; } else if (st !== S.AIR && st !== S.SWIM && [0.42, 0.74].some((h) => this.g.col.deepest(b.x, b.y + h, b.z, 0.3))) at = this.land({ x: b.x, y: b.y, z: b.z, st }, b.yaw, [0.15, 0.3, 0.5]);
    b.place(at[0], at[1] + 0.02, at[2], b.yaw); if (st === S.AIR || st === S.SWIM) { b.vx = v[0]; b.vy = v[1]; b.vz = v[2]; } if (ride) { b.pyaw = b.yaw; this.net.cut(); }
  }
  /** 站哪：先背后，再两边、前面。要没有墙隔着、脚下有地、身子不碰墙；都不行就站他脚下那块地，那里一定站得下。不往远处找，免得跑到墙那边、阳台上 */
  land(u, yaw, R) { const c = this.g.col, fly = u.st === S.AIR || u.st === S.SWIM; for (const r of fly ? [0.5, 0.35] : R) for (const a of [Math.PI, 2.2, -2.2, 1.57, -1.57, 0]) { const x = u.x + Math.sin(yaw + a) * r, z = u.z + Math.cos(yaw + a) * r, h = fly ? null : c.down(x, u.y + 0.7, z, 1.4); if (!fly && (!h || h.ny < 0.7)) continue; const y = fly ? u.y : h.y; if ([0.42, 0.74].some((k) => c.deepest(x, y + k, z, 0.3)) || !this.sees(u, { x, y, z })) continue; return [x, y, z]; } return [u.x, u.y, u.z]; }
  /** 趴在背上的位置 */
  onBack(l, c, a) { const A = this.size(a), C = this.size(c), up = Math.max(0.16, C.sy - A.sy * 1.2), back = Math.max(C.back + 0.16 * (A.top / 1.1) + Math.max(0, A.top - C.top) * 0.3, 0.34 * (C.top - C.sy + A.top - A.sy)); /* 头大，隔远一点才不叠 */ /* 肩膀比背他的人低一点点；大人趴在小孩背上，脚也离地 */ if (a === this.me) this.ride0 = { x: l.x, y: l.y, z: l.z, st: l.st, v: [l.vx || 0, l.vy || 0, l.vz || 0] }; return { x: l.x - Math.sin(l.yaw) * back, y: l.y + up, z: l.z - Math.cos(l.yaw) * back }; }
  tilt(yaw) { return (this.tl ||= new THREE.Quaternion()).setFromAxisAngle(_y, yaw).multiply(_i.setFromAxisAngle(_x, 0.03)); }
  /** 别人：按前面那人在我这儿的位置摆（一起玩.js 算完大家的位置以后叫） */
  place(dt) {
    const L = this.links, live = new Set(); for (const s of this.heads()) for (const k of L.chain(s).slice(1)) { if (k === this.me) continue; const o = this.net.who.get(k), l = this.M(L.to(k)); if (!o || !l || !o.seen || o.off || l.y < -50 || o.m.q || this.seat(k) || this.seat(L.to(k))) continue; let r = this.ropes.get(k); if (!r) { const m = o.m, q = this.fix.get(k); this.ropes.set(k, (r = new Follow(this.g.col, q ? { x: m.x + q.x, y: m.y + q.y, z: m.z + q.z, yaw: m.yaw } : m))); } live.add(k); const p = r.step(dt, l, this.shape(k, L.to(k))); if (o.m.st !== p.st && o.st !== p.st) { o.st = p.st; o.m.t = 0; } Object.assign(o.m, { x: p.x, y: p.y, z: p.z, yaw: p.yaw, vx: p.vx, vy: p.vy, vz: p.vz, st: p.st, act: this.pose(k, p), q: null }); }
    for (const [k, r] of this.ropes) if (!live.has(k)) { this.ropes.delete(k); const m = this.net.who.get(k)?.m; if (m && !m.q && m.st !== S.HELD) this.fix.set(k, { x: r.p.x - m.x, y: r.p.y - m.y, z: r.p.z - m.z, t: 0 }); }
    for (const [k, q] of this.fix) { const m = this.net.who.get(k)?.m; q.t += dt; if (!m || q.t > 0.45 || live.has(k) || m.q || Math.hypot(q.x, q.y, q.z) > 6) { this.fix.delete(k); continue; } const e = 1 - q.t / 0.45, w = e * e * (3 - 2 * e); m.x += q.x * w; m.y += q.y * w; m.z += q.z * w; } // 松手：从牵着的地方平平地接回他自己的地方，不跳
    for (const [k, q] of L.ride) { if (k === this.me) continue; const o = this.net.who.get(k), l = this.M(q.to); if (!o || !l || o.off || this.seat(k) || this.seat(q.to)) continue; const p = this.onBack(l, q.to, k); Object.assign(o.m, { x: p.x, y: p.y, z: p.z, yaw: l.yaw, vx: l.vx, vy: 0, vz: l.vz, st: S.HELD, act: this.up(k), q: (o.tq ||= new THREE.Quaternion()).copy(this.tilt(l.yaw)) }); }
  }
  /** 带路的、背人的：他自己走，只换动作 */
  lead() { const L = this.links; for (const [s, o] of this.net.who) if (!o.m.act && !o.m.q && L.to(s) == null && (L.busy(s) || L.rider(s) != null)) o.m.act = this.pose(s, o.m); }
  heads() { const L = this.links, H = new Set(); for (const k of L.front.keys()) H.add(L.chain(k)[0]); return H; }
  /** 大家都摆好以后：手对上手，背上的人贴着背，按钮改字 */
  frame(dt) {
    const L = this.links, g = this.g, t = this.t, me = this.me; if (this.ref) { const l = this.M(this.ref.s); if (l) { g.me.g.position.set(l.x + this.ref.dx, l.y + this.ref.dy, l.z + this.ref.dz); if (this.mode === 'tow') { const q = g.col.down(l.x + this.ref.dx, g.me.g.position.y + 0.5, l.z + this.ref.dz, 6); g.me.ground(q ? q.y : g.view.y, q ? Math.max(0, 1 - (g.view.y - q.y) / 4) : 0); } } }
    for (const [k, q] of L.ride) { const a = this.av(k), c = this.av(q.to); if (!a?.g || !c?.b?.chest || this.seat(k) || this.seat(q.to)) continue; c.b.chest.updateWorldMatrix(true, false); const h = at(c.b.chest, _a).y - c.g.position.y, o = this.bob.get(k) ?? h; this.bob.set(k, o + (h - o) * (1 - Math.exp(-2 * dt))); a.g.position.y += h - o; } this.tubes(); this.grip = new Set();
    this.hands(dt); this.hug(dt); if ((this.tq -= dt) <= 0) { this.tq = 0.1; this.seats(t); this.cand = this.find(); this.bk = this.back(); } this.words(t, me);
  }
  /** 每一对手 */
  hands(dt) {
    const L = this.links, on = new Set(); for (const h of this.heads()) { const C = L.chain(h); for (const k of C.slice(1)) { const f = L.to(k), a = this.av(f), b = this.av(k); if (!a?.ready || !b?.ready || !a.b.upperarm_L || !b.b.upperarm_L) continue; const r = k === this.me ? this.rope : this.ropes.get(k), id = `${k}>${f}`; let q = this.gaps.get(id); if (!q) this.gaps.set(id, (q = { w: 0, d: null, side: 1 })); on.add(id); const side = r && r.side < 0 ? -1 : 1; if (side !== q.side) { q.w = Math.max(0, q.w - dt * 10); if (q.w === 0) q.side = side; }
      const A = this.arm(f, q.side > 0 ? 'R' : 'L'), B = this.arm(k, q.side > 0 ? 'L' : 'R'); if (!A.ok || !B.ok) continue; A.undo(); B.undo(); A.look(); B.look(); const D = A.S.distanceTo(B.S), R = A.r + B.r, near = D < R * (LONG - 0.02); if (side === q.side) q.w = Math.max(0, Math.min(1, q.w + (near ? dt * 6 : -dt * 6))); q.far = D / R; if (q.w <= 0) { q.d = null; continue; }
      _p.copy(A.S).lerp(B.S, A.r / R); let drop = 0; for (let i = 0; i < 12; i++) { _t.copy(_p); _t.y -= drop + 0.02; if (_t.distanceTo(A.S) > A.r * 0.93 || _t.distanceTo(B.S) > B.r * 0.93) break; drop += 0.02; } _p.y -= drop; this.grip.add(`${f}${A.s}`).add(`${k}${B.s}`); const T = (q.T ||= V()).copy(_p), w = q.w * q.w * (3 - 2 * q.w); A.to(T, w); B.to(T, w); q.d = A.hand(_a).distanceTo(B.hand(_b)); } }
    for (const k of this.gaps.keys()) if (!on.has(k)) this.gaps.delete(k);
  }
  /** 背人：大的两手往后托住小的腿，小的两手搭在他肩上。carry_back、on_back 到了就不用这样凑 */
  hug(dt) {
    const L = this.links, on = new Set(); for (const [k, q] of L.ride) { const c = q.to, a = this.av(k), b = this.av(c); if (!a?.ready || !b?.ready || !a.b.upperarm_L || !b.b.upperarm_L || this.seat(k) || this.seat(c)) continue; on.add(k); const w0 = Math.min(1, (this.hugs.get(k) || 0) + dt * 5), w = w0 * w0 * (3 - 2 * w0), C = this.size(c), A = this.size(k); this.hugs.set(k, w0); a.b.hips?.updateWorldMatrix(true, true); b.b.hips?.updateWorldMatrix(true, true);
      for (const s of ['L', 'R']) { const f = s === 'L' ? 1 : -1; if (!this.has(c, 'carry_back') && a.b[`shin_${s}`] && !this.grip.has(`${c}${s}`)) { const m = this.arm(c, s); if (m.ok) { m.undo(); at(a.b[`shin_${s}`], _p); _p.y -= 0.03; m.to(m.reach(_p.clone(), 1.12), w); } } if (!this.has(k, 'on_back')) { const m = this.arm(k, s); if (m.ok) { m.undo(); at(b.b[`upperarm_${s}`], _p); _p.add(_u.set(-f * C.sx * 0.25, 0.03, -C.back * 0.45).applyQuaternion(b.g.quaternion)); m.to(m.reach(_p.clone(), 1.12), w); } } } }
    for (const k of this.hugs.keys()) if (!on.has(k)) this.hugs.delete(k);
  }
  arm(s, x) { const av = this.av(s), k = `${s}${x}`; let a = this.arms.get(k); if (!a || a.av !== av || a.up !== av.b[`upperarm_${x}`]) this.arms.set(k, (a = new Arm(av, x))); return a; }
  /** 背人时，大人的图纸筒先收起来 */
  tubes() { const L = this.links, on = new Set([...L.ride.values()].map((q) => q.to)); for (const s of on) { const av = this.av(s); if (!av?.model || this.tube.get(s)?.model === av.model) continue; const N = (av.tubes || []).map((q) => q.m).filter((o) => o?.visible); if (!N.length) av.model.traverse((o) => { if (/筒|tube/i.test(o.name) && o.visible) N.push(o); }); for (const o of N) o.visible = false; this.tube.set(s, { model: av.model, N }); } for (const [s, q] of this.tube) if (!on.has(s)) { for (const o of q.N) o.visible = true; this.tube.delete(s); } }
  // ---------- 带路的人坐上去了：我坐旁边 ----------
  kin(a, b) { if (a.kind !== b.kind) return false; if (a.kind === 'co') return true; if (a.kind === 'spin') { const k = (i) => (i < 140 ? 1 : i < 160 ? 2 : 3); return k(a.id) === k(b.id); } return Math.hypot(a.center.x - b.center.x, a.center.z - b.center.z) < 2.6 && Math.abs(a.center.y - b.center.y) < 0.7; }
  seats(t) {
    const L = this.links, T = this.g.toys, me = this.me; if (!T || !this.net.on) return; const c = L.carrier(me); if (c != null) { if (this.seat(c)) { L.off(t); L.put(me, c, t, true); L.tell(t); this.stand(); } return; } // 背我的人要坐下：我先下来，再坐他旁边
    if (L.to(me) == null) { this.sess = null; return; } const C = L.chain(me), i = C.indexOf(me); let h = null; for (let k = i - 1; k >= 0 && h == null; k--) if (this.seat(C[k])) h = C[k]; const st = h != null ? this.seat(h) : null;
    if (!st) { if (this.sess && T.sit && T.sit.id === this.sess.got) { const l = T.sit.lock?.(_p); if (!l) T.leave(); } if (!T.sit) this.sess = null; return; }
    const p0 = V(), q0 = new THREE.Quaternion(), me0 = this.g.body, off = (p) => Math.hypot(p.x - me0.x, p.y - me0.y, p.z - me0.z); st.pose(p0, q0); if (!T.sit && off(p0) > RULE.FAR) { L.letGo(t); this.sess = null; return; } // 他坐到八米以外去了：松手，我留在这里
    if (!this.sess || this.sess.h !== h) this.sess = { h, got: null, n: 0, at: 0, out: 0 }; const s = this.sess; if (T.sit) { s.got = T.sit.id; s.out = 0; return; } if (s.got != null) { s.out ||= t; if (t - s.out > 1500) L.letGo(t); return; } if (T.want || t - s.at < 350) return;
    const free = [...T.seats.values()].filter((x) => this.kin(st, x) && T.own(x.id) === 255 && (x.pose(_p, q0), off(_p) <= RULE.FAR)).map((x) => { x.pose(_p, q0); return [x, x.car != null ? Math.abs(x.car - st.car) * 10 + _p.distanceTo(p0) : _p.distanceTo(p0)]; }).sort((a, b) => a[1] - b[1] || a[0].id - b[0].id), k = C.slice(1, i).filter((x) => x !== h && !this.seat(x)).length, go = free[k]?.[0];
    if (!go || s.n >= 5) { L.letGo(t); this.g.hud.toast('旁边坐满啦，在这里等一下', 3200); this.sess = null; return; } s.n++; s.at = t; const b = this.g.body; T.from = { id: go.id, at: [b.x, b.y, b.z, b.yaw] }; T.want = go; this.net.objOp(go.id, OP.CLAIM);
  }
  // ---------- 字、声音 ----------
  words(t, me) {
    const L = this.links, up = L.to(me), c = L.carrier(me), r = L.rider(me), busy = L.busy(me), hot = this.cand != null, G = r != null ? '放下' : hot ? '牵手' : '抱', J = c != null ? '下来' : busy ? '松手' : '跳'; if (this.btn.g && this.btn.g.textContent !== G) this.btn.g.textContent = G; this.btn.g?.classList.toggle('hot', hot || r != null); if (this.btn.j && this.btn.j.textContent !== J) this.btn.j.textContent = J;
    const say = c != null ? ['空格', '下来'] : hot && !busy ? ['F', `牵${this.call(this.cand)}的手`] : busy ? ['空格', '松手'] : r != null ? ['F', '放下来'] : null, k = say ? say.join('|') : ''; if (k !== this.tipK) { this.tipK = k; if (say) { this.el.innerHTML = ''; const b = document.createElement('b'); b.textContent = say[0]; this.el.append(b, say[1]); } this.el.classList.toggle('on', !!say); }
    const ask = this.asker(); if (ask != null && ask !== this.askWas) this.g.hud.toast(`${this.call(ask)}想让你背，点一下「背起来」`, 5000); this.askWas = ask;
    const all = [...L.front].map(([a, q]) => `牵${a}>${q.to}`).concat([...L.ride].map(([a, q]) => `背${a}>${q.to}`)), was = this.pairs || []; for (const x of all) if (!was.includes(x)) this.on(x, true); for (const x of was) if (!all.includes(x)) this.on(x, false); this.pairs = all; void up;
  }
  on(x, v) {
    const k = x[0], [a, b] = x.slice(1).split('>').map(Number), me = this.me, p = this.M(b) || this.M(a), T = (s, ms = 2600) => this.g.hud.toast(s, ms); this.log.push({ x, v, t: Math.round(this.net.clock()) }); if (this.log.length > 60) this.log.shift(); if (v && p) { this.snd(k === '牵' ? '牵手' : '抱起', 1, p); if (k === '背') this.g.sound?.snd?.play?.('笑', { at: { x: p.x, y: p.y + 1, z: p.z } }); }
    if (v && k === '牵' && a === me) T(`${this.call(b)}牵着你走，${this.g.input?.touch ? '点「松手」' : '按空格松手'}`, 3600); else if (v && k === '牵' && b === me) T(`牵上${this.call(a)}啦，${this.links.to(me) == null ? '你带路' : '一起走'}`); else if (v && k === '背' && a === me) T(`${this.call(b)}背着你，${this.g.input?.touch ? '点「下来」' : '按空格下来'}`, 3600); else if (v && k === '背' && b === me) T(`背上${this.call(a)}啦`); else if (!v && k === '牵' && b === me && !this.links.ride.has(a)) T(`${this.call(a)}松手啦`);
  }
  snd(n, vol = 1, p) { this.g.sound?.snd?.play?.(n, p ? { vol, at: { x: p.x, y: p.y + 0.7, z: p.z } } : { vol }); }
  // ---------- 收发、收摊 ----------
  got(from, k, u) { this.links.me = this.me; this.links.got(from, k, u, this.t); }
  join() { const L = this.links; if (L.to(this.me) != null || L.ride.has(this.me)) L.tell(this.t); }
  drop(s) { this.links.drop(s, this.t); this.ropes.delete(s); this.fix.delete(s); for (const k of [...this.arms.keys()]) if (+k[0] === s) this.arms.delete(k); }
  clear() { for (const a of this.arms.values()) a.undo(); this.links.clear(); this.ropes.clear(); this.fix.clear(); this.gaps.clear(); this.sess = null; if (this.mode && this.mode !== 'seat' && this.g.body?.st === S.HELD) this.stand(); this.mode = null; this.st = null; this.ref = null; }
  dispose() { this.clear(); this.el.remove(); }
}
