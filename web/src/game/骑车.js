// 骑车：两辆孩子自行车、一辆滑板车，骑上就走；两辆独轮车，一个人推，一个人坐在斗里。
// 底座加两行（游戏.js）：import { rideMod } from './骑车.js';   this.mods.push(rideMod());   紧跟在 driveMod() 后面。
//
// 走法、位子、别人怎么看、掉线、乱报位置，全用 开车.js 那一套（这里继承它的 Drive 和 CvCar）：谁骑谁算，别人从骑的人坐的地方倒推车在哪。
// 这里只管不一样的：不上台阶、下坡快一点、转弯车身斜、轮子车把脚踏、手脚放哪、车铃、推车、斗里装东西。
// 往上推就走，往下推倒着走；「扑」是车铃；「互动」或「跳」下车。车停在哪就在哪，90 秒没人骑自己回原位。
// 件名、停在哪、尺寸都在 数据/骑车.json，由 qa/游戏/骑车/取表.py 从模型里取。轮子和车把分开的新模型一到，自己认：<件名>_轮前、_轮后、_车把；没有就整辆动。
import * as THREE from 'three';
import { S, inPoly } from './身体.js';
import { OP } from './网规.js';
import { MovingBox } from './碰撞.js';
import { hasMotion } from './人物.js';
import { mergeStatic } from './合并.js';
import { Drive, CvCar, CV_RULE, cvClear } from './开车.js';
import { SH, shPack } from './手上.js';
import RK from './数据/骑车.json';

/** 比汽车严一点的规矩：台阶上不去（一级 0.15 米就停），坡太陡不去 */
export const RK_RULE = { step: 0.14, drop: 0.32, slope: 0.3, accel: 4.5, near: 1.5, lean: 0.4, load: 2000, tilt: 0.4, fwd: 0.05, arm: 1.4, bar: 0.5, pay: 20, gain: 8, sum: 1 }; // pay、gain 别人推着我走，挪动的账最多攒几米、每秒补几米（推车最快每秒 6 米，网卡三秒也够；汽车是 30 和 20）；好人走的路最多是 6 ×（过了几秒 + 卡了几秒），20 和 8 盖得住；sum 报错的时间攒够几秒就请我下车； tilt 骑车时身子往前趴多少，fwd 往前坐多少，arm 胳膊最多伸长几倍，bar 车把最多转多少
const rkV = () => new THREE.Vector3(), rkQ = () => new THREE.Quaternion(), A = rkV(), B = rkV(), C = rkV(), D = rkV(), E = rkV(), F = rkV(), P = rkV(), N = rkV(), I1 = new THREE.Vector3(1, 1, 1), X1 = new THREE.Vector3(1, 0, 0), Y1 = new THREE.Vector3(0, 1, 0), Z1 = new THREE.Vector3(0, 0, 1), Q1 = rkQ(), Q2 = rkQ(), Q3 = rkQ(), Q4 = rkQ(), M1 = new THREE.Matrix4(), M2 = new THREE.Matrix4(), EU = new THREE.Euler();
const rkNow = () => performance.now(), rkWrap = (a) => Math.atan2(Math.sin(a), Math.cos(a)), rkCl = (v, a, b) => Math.max(a, Math.min(b, v)), rkName = (n) => THREE.PropertyBinding.sanitizeNodeName(n || '');
const rkSit = (() => { try { return hasMotion('sit') ? 0 : 0.24; } catch { return 0.24; } })(); // 座面到小人原点差多少，和 玩具.js 一样
/** 表里一辆车，补成 开车.js 认得的样子 */
export const rkCar = (c) => { const k = RK.kinds[c.kind], [w, h, l] = k.wp; return { ...k, ...c, cnt: 1, wheel: [], wp: [[w, h, l], [-w, h, l], [w, h, -l], [-w, h, -l]], seats: k.seats.map((s) => ({ ...s })), v0: k.speed }; };

/** 怎么走：和小电车一样，只是更窄、不上台阶、下坡快上坡慢、不会自己往停车位里摆 */
export class RkCar extends CvCar {
  constructor(d, w, env) { super(d, w, env); if (d.kind === 'barrow') this.pts.push([0, 0.75, -0.95, 0.28]); } // 推车的人也占地方
  near() { return null; }
  place(...a) { super.place(...a); this.seen = null; this.nap = false; }
  /** 出没出围墙、进没进屋和水：离屋子和水都远的，不用一条边一条边地算 */
  no(X, y, Z, w = this.wall) {
    this.bbs ||= [this.house, ...this.waters.map((q) => q.poly)].map((p) => { let a = 1e9, b = 1e9, c = -1e9, d = -1e9; for (const q of p) { a = Math.min(a, q[0]); c = Math.max(c, q[0]); b = Math.min(b, q[1]); d = Math.max(d, q[1]); } return [a, b, c, d]; });
    if (X < w[0] + 0.6 || X > w[2] - 0.6 || Z < w[1] + 0.6 || Z > w[3] - 0.6) return true; for (const q of this.bbs) if (X >= q[0] && X <= q[2] && Z >= q[1] && Z <= q[3]) return super.no(X, y, Z, w); return false;
  }
  /** 轮子脚下：自行车、滑板车只探前后两处，独轮车探前轮和两只脚；汽车那边探四处。都偏开正中一点：旧碰撞里原位上还剩着一点轮子底 */
  wheels(x, y, z, yaw, lite) {
    const R = CV_RULE, s = Math.sin(yaw), c = Math.cos(yaw), g = (this.g4 ||= { ok: true, y: 0, tp: 0, tr: 0 }), [a, , l] = this.d.wp[0], two = this.d.kind !== 'barrow', H = (this.h3 ||= [0, 0, 0]); g.ok = true;
    for (let i = 0; i < (two ? 2 : 3); i++) { const px = two ? (i ? -a : a) : !i ? a / 2 : i > 1 ? -a : a, pz = i ? -l : l, q = this.w.down(x + px * c + pz * s, y + 0.9, z - px * s + pz * c, 2.4, this.hit); if (!q) { g.ok = false; H[i] = y; continue; } if (q.y - y > R.step || y - q.y > R.drop || q.ny < 0.7) g.ok = false; H[i] = rkCl(q.y, y - 0.6, y + 0.35); }
    const r = two ? H[1] : (H[1] + H[2]) / 2; g.y = (H[0] + r) / 2; g.tp = (H[0] - r) / this.L; g.tr = two ? 0 : (H[1] - H[2]) / this.W; if (Math.abs(g.tp) > R.slope && Math.abs(g.tp) > Math.abs(this.tp)) g.ok = false; if (!lite && g.ok && this.out(x, g.y, z, yaw)) g.ok = false; return g;
  }
  /** 往前看一眼很费算。刚看过、前面还空着、把也没怎么动，就先不看；最多歇 8 步，挪了多远都从看到的远近里扣掉 */
  glance(mx, my, dt) {
    this.calls = 0; this.eye = true; this.dt2 = dt * 2; if (!this.assist || this.ai & 1) return; const p = this.seen, v = Math.abs(this.v), dir = v > 0.3 ? Math.sign(this.v) : my < 0 ? -1 : 1; if (p && p.dir === dir && this.adir === dir && p.n < 8 && Math.abs(p.mx - mx) < 0.2 && this.arcs[0].free - p.d >= 1.3 + v * 0.75) { this.ai++; p.n++; } else this.seen = { dir, mx, d: 0, n: 0 };
  }
  /** 前面有东西挡着时：单数步看旁边六条弯里的一条，双数步看正前面，正前面看一回歇一回（歇的时候扣掉走过的路）。旁边的弯只要够不够宽，不用看那么远 */
  look(turn, dir, far) {
    if (!this.eye) return super.look(turn, dir, far); const even = !(this.ai & 1), front = even && !this.calls++; if (even && !front) { const a = this.arcs[1 + ((this.ai >> 1) % 6)]; if (a.free < 9) return a.free; }
    if (!front) return super.look(turn, dir, Math.max(1.4, far - 0.9)); const f = this.arcs[0].free; if (this.nap && f < 9 && Math.abs(turn - this.t0) < 0.15) { this.nap = false; return Math.max(0, f - Math.abs(this.v) * this.dt2); } this.nap = true; this.t0 = turn; return super.look(turn, dir, far);
  }
  way(dir) { this.eye = false; return super.way(dir); }
  step(mx, my, dt) {
    const R = CV_RULE, k = [R.step, R.drop, R.slope, R.accel], d = this.d; R.step = RK_RULE.step; R.drop = RK_RULE.drop; R.slope = RK_RULE.slope; R.accel = RK_RULE.accel; d.speed = d.v0 * (1 + rkCl(-this.tp * 1.5, -0.25, 0.35)); this.glance(mx, my, dt); if (this.seen) this.seen.d += Math.abs(this.v) * dt; try { super.step(mx, my, dt); } finally { [R.step, R.drop, R.slope, R.accel] = k; d.speed = d.v0; }
  }
}

/** 一条胳膊或一条腿：三根骨头，末端放到指定的地方；够不着就伸长一点点，再不够就朝那边伸直 */
class RkLimb {
  constructor(av, up, lo, end, tip) { this.av = av; this.up = av.b[up]; this.lo = av.b[lo]; this.end = av.b[end]; this.tip = av.b[tip] || this.end; this.rest = av.rest?.[end]; this.ok = !!(this.up && this.lo && this.end); this.L = [this.up, this.lo, this.end]; this.k = null; }
  undo() { if (!this.k) return; this.L.forEach((b, i) => { b.quaternion.copy(this.k[i][0]); b.position.copy(this.k[i][1]); }); this.k = null; }
  at(o, v) { return v.setFromMatrixPosition(o.matrixWorld); }
  swing(b, from, to) { Q1.setFromUnitVectors(from.normalize(), to.normalize()); b.parent.matrixWorld.decompose(P, Q2, N); Q3.copy(Q2).invert(); b.quaternion.premultiply(Q3.multiply(Q1).multiply(Q2)); b.updateWorldMatrix(false, true); }
  /** T 放到哪，pole 肘、膝往哪边拐，far 最多伸长几倍，flat 脚掌照这个方向放平 */
  to(T, pole, far = 1.3, flat = null) {
    this.k = this.L.map((b) => [b.quaternion.clone(), b.position.clone()]); this.up.updateWorldMatrix(true, true); const s = this.at(this.up, A); let la = this.at(this.lo, B).distanceTo(s), lb = this.at(this.tip, C).distanceTo(B); const d0 = T.distanceTo(s), k = Math.min(far, d0 / ((la + lb) * 0.985));
    if (k > 1) { this.lo.position.multiplyScalar(k); this.end.position.multiplyScalar(k); this.up.updateWorldMatrix(true, true); la = this.at(this.lo, B).distanceTo(s); lb = this.at(this.tip, C).distanceTo(B); }
    const d = rkCl(d0, Math.abs(la - lb) + 0.01, (la + lb) * 0.999), n = D.copy(T).sub(s).normalize(), e = E.copy(pole); e.addScaledVector(n, -e.dot(n)); if (e.lengthSq() < 1e-4) e.set(0, 1, 0); e.normalize(); const c = rkCl((la * la + d * d - lb * lb) / (2 * la * d), -1, 1), h = Math.sqrt(1 - c * c), s0 = s.clone(), el = F.copy(s0).addScaledVector(n, c * la).addScaledVector(e, h * la), end = s0.clone().addScaledVector(n, d);
    this.swing(this.up, this.at(this.lo, B).sub(s0), el.sub(s0)); for (let i = 0; i < 2; i++) { const l = this.at(this.lo, B).clone(); this.swing(this.lo, this.at(this.tip, C).sub(l), D.copy(end).sub(l)); }
    if (flat && this.rest) { this.end.parent.getWorldQuaternion(Q2); this.end.quaternion.copy(Q2.invert()).multiply(flat).multiply(this.rest.w); this.end.updateWorldMatrix(false, true); }
  }
}

/** 骑车时身子往前趴，头抬回来一点，眼睛看着前面的路 */
class RkNod {
  constructor(av) { this.av = av; this.up = av.b.head || av.b.neck; this.ok = !!this.up; this.k = null; }
  undo() { if (this.k) { this.up.quaternion.copy(this.k); this.k = null; } }
  /** x 车身往右那根轴（世界里） */
  to(x, a) { const b = this.up; this.k = b.quaternion.clone(); b.parent.updateWorldMatrix(true, false); b.parent.getWorldQuaternion(Q2); b.quaternion.premultiply(Q1.setFromAxisAngle(A.copy(x).applyQuaternion(Q2.invert()).normalize(), a)); b.updateWorldMatrix(false, true); }
}

/** 一辆车在画面上、在网上的样子（格子和 开车.js 的 CvUnit 一样，多几样自己的） */
class RkUnit {
  constructor(d, g) {
    this.d = d; this.no = d.no; this.car = new RkCar(d, g.col, { waters: g.meta?.waters || g.body.waters || [] }); const c = this.car, h = d.home, ah = d.ahead || 0; /* 模型里车尾贴着墙的，往前挪一点，推车的人才站得下 */ if (ah) c.place(h[0] + Math.sin(c.yaw) * ah, h[1], h[2] + Math.cos(c.yaw) * ah, c.yaw); this.home = { x: c.x, y: c.y, z: c.z, yaw: c.yaw }; this.base = { ...this.home }; this.X = { ...this.home, tp: 0, tr: 0 }; this.e = [0, 0, 0, 0]; this.v = this.kap = this.spin = this.str = 0; this.src = '停'; this.who = 255; this.lock = true; this.since = 0; this.pos = null; this.honk = 0; this.seats = []; this.on = false; this.stamp = -1; this.trip = 0; this.vx = this.vz = 0; this.away = false;
    const b = d.box; this.box = new MovingBox('车' + d.no, 0, 0, 1, 0, b[3], (b[5] - b[2]) / 2, 0); this.box.noCam = true; this.box.on = false; c.box = this.box; this.lean = this.lift = this.sway = this.sv = 0; this.foot = 0; this.kick = 0; this.parts = []; this.P = rkV(); this.Q = rkQ(); this.M = new THREE.Matrix4(); this.fresh = true;
  }
}

export function rideMod() { return new Ride(); }
export class Ride extends Drive {
  constructor() { super(); this.limbs = new Map(); this.qm = rkQ(); this.bells = []; this.cost = 0; }
  init(g) {
    this.g = g; g.ride = this; this.net = g.net; const T = (this.T = g.toys), K = g.world?.keepNames, me = this;
    for (const c of RK.cars) { const d = rkCar(c); if (K) for (const n of d.node) for (const e of ['', '_身', '_轮前', '_轮后', '_车把']) { K.add(n + e); K.add(rkName(n + e)); } const u = new RkUnit(d, g); this.units.push(u); g.col.addMoving(u.box); this.shape(u); this.seats(u); this.boxAt(u); }
    this.cleared = 0; this.by = new Map(this.units.map((u) => [u.no, u])); this.rideOf = new Map(this.units.filter((u) => u.d.ride).map((u) => [u.d.ride, u])); g.net.watch.push((k, o) => this.changed(k, o)); g.world?.hooks?.push(() => this.bind()); this.bind();
    if (T) {
      const leave = T.leave, pose = T.poseRider; T.leave = function (q) { me.before(q); return leave.call(this, q); };
      T.poseRider = function (slot, M) { pose.call(this, slot, M); const s = this.bySlot.get(slot); if (s?.kind === 'car' && me.by.has(s.cc)) me.sitWell(me.by.get(s.cc), s.seatN, M, M.q4); }; // 别人骑着：身子跟着车斜；推车的人两条腿照走
    }
    if (g.hud?.tip) { const H = g.hud, tip = H.tip; H.tip = function (t) { return tip.call(this, t === '下来' && me.mine()?.d.kind === 'barrow' ? '松手' : t); }; }
    this.bye = () => { const u = this.mine(); if (u && this.net.on) { this.tell(u); this.net.objOp(u.no, OP.FREE); } }; if (typeof addEventListener === 'function') addEventListener('pagehide', this.bye); for (const u of this.units) this.sync(u);
  }
  // ---------- 位子 ----------
  seats(u) {
    const T = this.T, d = u.d; if (!T?.seat) return; const barrow = d.kind === 'barrow', stand = d.kind === 'scooter';
    d.seats.forEach((t, i) => {
      const l = i ? new THREE.Vector3(t.l[0], t.l[1] - rkSit, t.l[2]) : this.l0(u), s = T.seat({ id: i ? d.ride : d.no, kind: 'car', cc: d.no, seatN: i, label: i ? '坐进' + RK.kinds[d.kind].name : d.prompt[0] + RK.kinds[d.kind].name /* 骑自行车、骑滑板车、推独轮车：钮上的小图照车名认，见 界面.js */, scale: 1, reach: 2, far: 9, center: new THREE.Vector3(), cam: { dist: 5, pitch: 0.3 }, act: () => (i ? 'sit' : barrow ? (Math.abs(u.v) > 0.25 ? 'push' : 'idle') : stand ? 'idle' : 'sit'), zone: (b) => this.zone(u, s, b), pose: (p, q) => { this.now(u); if (i) { this.on3(u, l, p); q.copy(u.Q).multiply(Q4.setFromAxisAngle(Z1, u.sway)); } else { this.put(u, l, p); this.turn(u, q); } }, exit: () => this.exit(u, i) }); u.seats.push(s);
    });
  }
  l0(u) { if (!u.l0) { const l = u.d.seats[0].l; u.l0 = new THREE.Vector3(l[0], l[1] - (u.d.kind === 'bike' ? rkSit : 0), l[2]); } return u.l0; }
  /** 独轮车：站在把手那头是推，站在斗边、车头是坐 */
  zone(u, s, b) {
    if (!u.on || Math.abs(u.v) > CV_RULE.moving || Math.abs(b.y - u.X.y) > 1.2 || this.own(s.id) !== 255) return 9; const d = this.off(u, b.x, b.z); if (d > RK_RULE.near) return 9;
    if (u.seats.length > 1) { const X = u.X, back = (b.x - X.x) * Math.sin(X.yaw) + (b.z - X.z) * Math.cos(X.yaw) < -0.45; if (back !== !s.seatN) return 9; if (s.seatN && this.cargo(u)) return 9; } const a = Number.isFinite(b.yaw) ? 1 - Math.cos(b.yaw - Math.atan2(u.X.x - b.x, u.X.z - b.z)) : 0; return Math.min(0.99, (Math.max(0, d) / RK_RULE.near) * 0.8 + 0.05 + a * 0.07); // 几辆挨着放：离得差不多时，脸朝哪辆就上哪辆
  }
  /** 车身现在的样子摆好以后，车上一点在世界哪儿（斜着、翘着都算） */
  on3(u, l, p) { return p.copy(l).applyMatrix4(u.M); }
  turn(u, q) { return q.setFromEuler(EU.set(-Math.atan(u.X.tp), u.X.yaw, 0, 'YXZ')); }
  /** 小人摆到车上：骑车的跟着车斜、身子往前趴一点；推车的站直了走 */
  sitWell(u, n, m, q) {
    if (n || !u) return; if (u.d.kind === 'barrow') { q.setFromAxisAngle(Y1, u.X.yaw); m.vx = u.vx; m.vz = u.vz; if (m.act === 'push' && Math.abs(u.v) < 0.25) m.act = 'idle'; }
    else { this.on3(u, this.l0(u), A); m.x = A.x; m.y = A.y; m.z = A.z; q.copy(u.Q); if (u.d.kind === 'bike') { q.multiply(Q4.setFromAxisAngle(X1, RK_RULE.tilt)); m.x += Math.sin(u.X.yaw) * RK_RULE.fwd; m.z += Math.cos(u.X.yaw) * RK_RULE.fwd; } }
    m.q = q;
  }
  // ---------- 网上 ----------
  peek(o, dt) { const d = this.g.drive; return d?.peek ? d.peek(o, dt) : super.peek(o, dt); }
  changed(k, o) { if (k !== '同步' && o) { const u = this.rideOf.get(o.id); if (u) { if (o.owner !== u.pas) { if (o.owner !== 255 && u.on) this.snd('坐下', this.in() === u ? null : u, 0.7); u.pas = o.owner; } return; } } super.changed(k, o); }
  /** 原位空着吗。几辆车挨着放，停在自己原位的邻居不算占着 */
  freeHome(u) {
    const h = u.home, near = (q, r) => q !== u && q.on && Math.hypot(q.X.x - h.x, q.X.z - h.z) < r; if (this.units.some((q) => near(q, 0.9) && Math.hypot(q.X.x - q.home.x, q.X.z - q.home.z) > 0.05) || this.g.drive?.units?.some((q) => near(q, 2))) return false;
    const b = this.g.body, r = u.d.box[5] + 0.35; return ![b, ...b.others].some((p) => !p.ghost && p.st !== S.HELD && Math.hypot(p.x - h.x, p.z - h.z) < r && Math.abs(p.y - h.y) < 2);
  }
  /** 骑的人掉线了：他的轨迹要是已经收走，就用我最后看到车在哪 */
  lastOf(slot, u) { return super.lastOf(slot, u) || (u.by === slot ? { ...u.base, y: u.X.y } : null); }
  next() {} // 推车的人走了，坐着的人就坐着等，不会一下子变成推车的
  // ---------- 每帧：车在哪、斜多少 ----------
  /** 别人报的地方行不行：开车那几样以外，再加一样，不许进水。网卡时两点连成直线会擦过池边，所以算 1，多等一会儿 */
  cant(u, p) { let n = super.cant(u, p); if (!n) for (const q of u.car.waters) if (Math.abs(q.y - p.y) < 0.7 && inPoly(p.x, p.z, q.poly)) { n = 1; break; } return (u.no2 = n); }
  locate(u, dt) {
    const X = u.X, b = u.base; if (u.calm && u.who === 255 && !u.fresh && b.x === X.x && b.z === X.z && b.yaw === X.yaw && ++u.calm < 30) { u.vx = u.vz = 0; return; } // 停着没人动的车，半秒才细看一次（到没到 90 秒）
    const R = CV_RULE, k = [R.pay, R.gain]; R.pay = RK_RULE.pay; R.gain = RK_RULE.gain; try { super.locate(u, dt); } finally { [R.pay, R.gain] = k; } u.calm = 1;
    // 来回小步跳的，一会儿对一会儿错，开车那边每次都从头数。这里攒着，对四秒才消一秒：到了去不得的地方，错一秒记一秒；账花光了，好人不会这样，错一秒记三秒。擦过屋角、池边的不攒，那是网卡，开车那边会多等一会儿
    if (u.src !== '我' && this.in() === u) { u.sum = Math.max(0, (u.sum || 0) + (!u.badT || u.no2 === 1 ? -dt / 4 : u.no2 ? dt : dt * 3)); if (u.sum > RK_RULE.sum) { u.sum = 0; this.out = u; } } else u.sum = 0;
    if (u.src[0] === '他') u.by = +u.src.slice(1); else if (u.src === '我') u.by = -1; this.shape(u, dt); }
  shape(u, dt = 0) {
    const X = u.X, d = u.d, k = d.kind, a = u.v * u.v * u.kap, g = (r) => 1 - Math.exp(-r * dt), busy = u.who !== 255; if (!dt) { this.turn(u, u.Q); u.M.compose(u.P.set(X.x, X.y, X.z), u.Q, I1); return; }
    if (u.src === '停' && u.flat && !busy && Math.abs(u.lean) + Math.abs(u.lift) + Math.abs(u.sway) + Math.abs(u.sv) < 1e-3) { const s = `${X.x},${X.y},${X.z},${X.yaw}`; if (u.stay === s) { u.fresh = false; return; } u.stay = s; } else u.stay = null; u.fresh = true;
    const lean = k === 'barrow' ? 0 : rkCl(Math.atan(a / 9.8) * 0.9, -RK_RULE.lean, RK_RULE.lean); u.lean += (lean - u.lean) * g(8); u.lift += ((k === 'barrow' && busy ? 0.1 : 0) - u.lift) * g(7);
    if (k === 'barrow') { for (let t = Math.min(dt, 0.1); t > 1e-5; t -= 1 / 60) { const h = Math.min(t, 1 / 60); u.sv += (rkCl(a, -9, 9) * 1.5 + Math.sin(u.trip * 5) * Math.min(1, Math.abs(u.v)) * 0.8 - u.sway * 60 - u.sv * 5) * h; u.sway = rkCl(u.sway + u.sv * h, -0.3, 0.3); } } // 斗里的人随着弯晃一晃；路上一颠一颠
    this.turn(u, Q1); u.Q.setFromEuler(EU.set(-Math.atan(X.tp) + u.lift, X.yaw, -u.lean + u.sway * 0.12, 'YXZ')); u.P.set(X.x, X.y, X.z); if (u.lift > 1e-4) { A.fromArray(d.front); B.copy(A).applyQuaternion(u.Q); A.applyQuaternion(Q1).sub(B); u.P.add(A); } /* 抬把手是绕着轮子抬 */ u.M.compose(u.P, u.Q, I1);
    const ds = Math.sin(X.yaw) * u.vx + Math.cos(X.yaw) * u.vz; if (k === 'bike' && ds * u.X.tp > -0.25) u.foot += ds * dt * 2.1; /* 下坡就不蹬了 */ if (k === 'scooter') { const on = busy && Math.abs(u.v) > 0.3 && Math.abs(u.v) < 5.2; u.kick += ((on ? 1 : 0) - u.kick) * g(6); u.foot += dt * 5.5; }
  }
  // ---------- 手柄 ----------
  input(I, inp) {
    for (const l of this.limbs.values()) l.undo(); if (inp.jump && this.in()) this.hop = true; super.input(I, inp); this.want = null; // 没抢到就站着，不自动换别的位子
  }
  step(dt, inp) {
    if (this.hop) { this.hop = false; if (this.in()) this.T.leave(); } const t0 = rkNow(); super.step(dt, inp); this.cost = rkNow() - t0; const u = this.mine(), n = u && this.cargo(u); if (n && this.g.hands && Math.hypot(u.X.x - (u.la?.[0] ?? 1e9), u.X.z - (u.la?.[1] ?? 1e9)) > 0.3 && rkNow() - (u.lt || -1e9) > RK_RULE.load) this.lay(u, n);
  }
  before(quiet) { const u = this.mine(), n = u && this.cargo(u); super.before(quiet); if (n && !quiet) this.lay(u, n); }
  hello() { const t = this.g.input?.touch, k = this.mine()?.d.kind; this.g.hud?.toast?.(k === 'barrow' ? (t ? '往上推就走，斗里能坐一个人' : 'W 往前推，斗里能坐一个人') : t ? '往上推就骑，按「跳」下来' : 'W 往前骑，C 按车铃，空格下来', 3600); }
  view(m) { super.view(m); const s = this.T?.sit; if (s?.kind === 'car' && this.by.has(s.cc)) this.sitWell(this.by.get(s.cc), s.seatN, m, this.qm.identity()); }
  // ---------- 斗里装东西 ----------
  /** 斗里现在是哪一份东西（手上.js 的一份）；没有就空 */
  cargo(u) { if (!u.d.load) return null; const o = this.net.objs.get(u.d.load), n = o?.val && o.pos ? this.g.hands?.units?.get(Math.round(o.pos[0] * 200)) : null; return n && n.by === 255 && n.st === '歇' ? n : null; }
  tray(u) { return this.on3(u, A.fromArray(u.d.tray), B); }
  /** 告诉大家东西跟着车到了哪：每两秒一次，松手时一次。晚进来的人也看得到它在斗里 */
  lay(u, n) { const H = this.g.hands, p = this.tray(u); u.lt = rkNow(); u.la = [u.X.x, u.X.z]; H.send(n, OP.SET, SH.REST, [p.x, p.y, p.z, shPack(u.X.yaw, n.kind)], 255); if (n.rest) n.rest.at = this.net.clock(); }
  /** 两只手要扶把：抱着的东西放进斗里；斗里有人、有东西，或者骑的是自行车，就放在旁边 */
  empty(u) {
    const H = this.g.hands, n = H?.what?.(); if (!n) return; if (u.d.load && n.home && H.send && !this.cargo(u) && this.own(u.d.ride) === 255) { const p = this.tray(u).clone(); H.spot = () => ({ k: SH.REST, x: p.x, y: p.y, z: p.z }); try { H.drop(); } finally { delete H.spot; } this.net.objOp(u.d.load, OP.SET, 1, [n.no / 200, 0, 0, 0]); u.lt = rkNow(); this.g.hud?.toast?.('放进斗里啦', 1800); return; }
    super.empty(u);
  }
  carry() { const H = this.g.hands; if (!H?.units) return; for (const u of this.units) { if (!u.d.load) continue; const n = this.cargo(u); if (!n) { const o = this.net.objs.get(u.d.load), q = o?.val && o.pos ? H.units.get(Math.round(o.pos[0] * 200)) : null; if (q && q.by === this.net.slot && rkNow() - (u.ct || -1e9) > 1000) { u.ct = rkNow(); this.net.objOp(u.d.load, OP.SET, 0); } continue; } const p = this.tray(u); if (n.rest) { n.rest.x = p.x; n.rest.y = p.y; n.rest.z = p.z; n.rest.yaw = u.X.yaw; } n.off?.set(0, 0, 0); n.pos.set(p.x, p.y + (H.half?.(n) ?? 0.12), p.z); if (n.o3) { n.o3.position.copy(n.pos); n.o3.quaternion.copy(u.Q); } } }
  // ---------- 画 ----------
  /** 包下来了：把车认下来；轮子、车把有单独的就记住，不管是挂在车下面还是跟车并排 */
  bind() {
    const W = this.g.world, L = W?.movers || []; if (!L.length || L.length === this.nM) return; this.nM = L.length; const clear = [];
    for (const u of this.units) {
      const names = u.d.node.map(rkName); let m = null, base = ''; for (const n of names) { for (const q of L) { const k = rkName(q.o.name); if ((k === n || k === n + '_身') && (!m || q.pkg !== W.pk?.groups?.first)) m = q; } if (m) { base = n; break; } } if (!m || m.o === u.o) continue; let o = m.o;
      if (o.isMesh && o.parent && o.children.length) { const w = new THREE.Group(); w.name = o.name; w.userData = o.userData; w.position.copy(o.position); w.quaternion.copy(o.quaternion); w.scale.copy(o.scale); o.parent.add(w); w.add(o); for (const c of [...o.children]) w.add(c); o.position.set(0, 0, 0); o.quaternion.identity(); o.scale.set(1, 1, 1); m.o = o = w; } // 车身自己是一块网格、轮子挂在它下面：先套一层壳，不然合并时轮子会丢
      u.o = o; m.far = Math.max(m.far || 0, 70); if (!u.on) { u.on = true; const f = u.d.full, e = u.d.kind === 'barrow' ? 0.1 : 0; /* 独轮车原来的碰撞是个更胖的壳 */ clear.push({ home: u.d.home, box: [f[0] - e, f[1], f[2] - e, f[3] + e, f[4], f[5] + e] }); u.flat = false; } o.updateWorldMatrix(true, true);
      const find = (e) => { let r = null; o.traverse((q) => { if (!r && q !== o && names.some((n) => rkName(q.name) === n + e)) r = q; }); return r || L.find((q) => names.some((n) => rkName(q.o.name) === n + e))?.o || null; }, own = ['_轮前', '_轮后', '_车把'].map(find), inside = (q) => { for (let p = q; p; p = p.parent) if (p === o) return true; return false; };
      try { if (W.material && own.some((q) => q && inside(q))) { const mat = (b) => W.material(b, false), K = new Set(own.filter(Boolean)), lite = W.T?.light === 'lite'; mergeStatic(o, { keep: (q) => K.has(q), material: mat, lite }, null); for (const q of K) if (!q.isMesh && inside(q)) mergeStatic(q, { keep: (x) => K.has(x), material: mat, lite }, null); } } catch (e) { console.warn('车没合成，照原样画', e); }
      if (W.T?.shadow) for (const q of [o, ...own]) q?.traverse((x) => { if (x.isMesh) { x.castShadow = true; x.receiveShadow = true; } }); o.updateWorldMatrix(true, true);
      const H = new THREE.Matrix4().compose(A.set(...u.d.home.slice(0, 3)), Q1.setFromAxisAngle(Y1, (u.d.home[3] * Math.PI) / 180), I1), Hi = H.clone().invert(), inv = (q) => (q.parent ? q.parent.matrixWorld.clone().invert() : new THREE.Matrix4()); u.pi = inv(o); u.m0 = Hi.clone().multiply(o.matrixWorld);
      u.parts = own.map((q, i) => { if (!q) return null; q.updateWorldMatrix(true, true); const bar = own[2] && q !== own[2] && (() => { for (let p = q.parent; p; p = p.parent) if (p === own[2]) return true; return false; })(); return { o: q, i, bar, in: inside(q), A: inv(q).multiply(H), pi: inv(q), B: Hi.clone().multiply(q.matrixWorld) }; }); u.fresh = true; this.boxAt(u);
    }
    if (clear.length) { this.cleared += cvClear(this.g.col, clear); for (const u of this.units) u.flat = false; }
  }
  /** 车把转多少。慢的时候转得开，快的时候只动一点 */
  bar(u) { return rkCl(u.str * 1.7, -RK_RULE.bar, RK_RULE.bar); }
  steer(u, a, m) { const [p, x] = u.d.steer; A.fromArray(p); return m.makeTranslation(A.x, A.y, A.z).multiply(M1.makeRotationAxis(B.fromArray(x).normalize(), a)).multiply(M1.makeTranslation(-A.x, -A.y, -A.z)); }
  draw(u) {
    if (!u.o || (!u.fresh && u.drawn)) return; u.drawn = true; M2.copy(u.pi).multiply(u.M).multiply(u.m0).decompose(u.o.position, u.o.quaternion, u.o.scale); const a = this.bar(u), S1 = u.d.steer && this.steer(u, a, (this.ms ||= new THREE.Matrix4()));
    for (const p of u.parts) { if (!p) continue; const R = (this.mr ||= new THREE.Matrix4()).identity(); if (p.i !== 1 && S1 && !p.bar) R.copy(S1); if (p.i < 2) { const c = p.i ? u.d.rear : u.d.front; R.multiply(M1.makeTranslation(c[0], c[1], c[2])).multiply(M1.makeRotationX(u.spin % (Math.PI * 2))).multiply(M1.makeTranslation(-c[0], -c[1], -c[2])); } if (p.in) M2.copy(p.A); else M2.copy(p.pi).multiply(u.M); M2.multiply(R).multiply(p.B).decompose(p.o.position, p.o.quaternion, p.o.scale); }
    u.o.updateMatrixWorld(true); for (const p of u.parts) if (p && !p.in) p.o.updateMatrixWorld(true);
  }
  /** 小人的手脚：手落在车把上；骑车的脚打圈，滑板车右脚一下一下蹬地；坐斗里的两手扶着斗边 */
  hands(u) {
    if (!u.on) return; for (const s of u.seats) {
      const w = this.own(s.id); if (w === 255) continue; const me = w === this.net.slot, av = me ? this.g.me : this.net.who.get(w)?.av; if (!av?.ready || !av.b?.upperarm_L || av.g?.visible === false || (me ? this.T.sit : this.T.bySlot?.get(w)) !== s || (!me && !this.seen(u))) continue; const act = av.curN, wave = act && !/^(sit|idle|idle_look|push)$/.test(act), k = u.d.kind, limb = (n, ...b) => { const id = w + n; let l = this.limbs.get(id); if (!l || l.av !== av || l.up !== av.b[b[0]]) this.limbs.set(id, (l = new RkLimb(av, ...b))); l.undo(); return l; };
      if (k === 'bike' && !wave) { const id = w + '头'; let l = this.limbs.get(id); if (!l || l.av !== av || l.up !== (av.b.head || av.b.neck)) this.limbs.set(id, (l = new RkNod(av))); l.undo(); if (l.ok) l.to(N.set(1, 0, 0).applyQuaternion(u.Q), -RK_RULE.tilt * 0.75); }
      for (const h of ['L', 'R']) {
        const z = h === 'L' ? 1 : -1; if (!wave) { const l = limb('手' + h, `upperarm_${h}`, `lowerarm_${h}`, `hand_${h}`, `sock_hand${h}`); if (l.ok) { const g = s.seatN ? [0.3, 0.57, 0.12] : u.d.grip; C.set(g[0] * z, g[1], g[2]); if (!s.seatN && u.d.steer) C.applyMatrix4(this.steer(u, this.bar(u), M2)); const T = this.on3(u, C, rkV()); l.to(T, N.set(z * 0.7, -0.75, -0.25).applyQuaternion(u.Q).clone(), RK_RULE.arm); } }
        if (s.seatN || k === 'barrow') continue; const l = limb('脚' + h, `thigh_${h}`, `shin_${h}`, `foot_${h}`, `foot_${h}`); if (!l.ok) continue;
        if (k === 'bike') { const [x, y, d, r] = u.d.crank, a = u.foot + (z > 0 ? 0 : Math.PI); this.leg(u, l, z * x, y + 0.05, d, Math.cos(a) * r, Math.sin(a) * r, z); } else if (z < 0 && u.kick > 0.02) { const a = u.foot, f = Math.sin(a), up = Math.max(0, Math.cos(a)) * 0.1; const T = this.on3(u, C.set(-0.13, 0.095 + 0.045 + (up - 0.095) * u.kick, 0.02 + f * 0.22 * u.kick), rkV()); l.to(T, N.set(-0.1, 0.1, 1).applyQuaternion(u.Q).clone(), 1.12, u.Q); }
      }
    }
  }
  /** 脚踏那个圈：腿短够不着，就把圈往上挪到够得着的地方，看着照样在蹬 */
  leg(u, l, x, y, z, dy, dz, side) { l.up.updateWorldMatrix(true, true); const hip = l.at(l.up, rkV()), full = l.at(l.lo, B).distanceTo(hip) + l.at(l.end, C).distanceTo(B), T = this.on3(u, C.set(x, y, z), rkV()), d = T.distanceTo(hip), r = u.d.crank[3], most = full * 1.08 - r; if (d > most) T.sub(hip).multiplyScalar(most / d).add(hip); T.add(N.set(0, dy, dz).applyQuaternion(u.Q)); l.to(T, N.set(side * 0.25, 0.35, 1).applyQuaternion(u.Q).clone(), 1.1, u.Q); }
  frame(dt) {
    const H = this.g.hud, m = this.mine(), snd = this.g.sound?.snd, kind = m?.d.kind || ''; if (kind !== (this.ui || '')) { this.ui = kind; H?.hud?.classList?.toggle('cv-on', !!kind); const v = H?.q?.('.g-btns .v'); if (v) v.textContent = !kind ? '扑' : kind === 'barrow' ? '耶呼' : '车铃'; }
    for (const u of this.units) { this.now(u); this.draw(u); this.hands(u); if (snd?.rolling) { const on = u.on && Math.abs(u.v) > 0.5; if (on || u.loud) snd.rolling('车' + u.no, on, Math.abs(u.v), u.X); u.loud = on; } } this.doors(); this.carry();
  }
  /** 骑到车库、工具间的门跟前，门自己开：手扶着把，按不了门。大铁门和屋里的门不管 */
  doors() {
    const m = this.mine(), D = this.T?.doors; if (!m || !D?.length) return; this.yard ||= D.filter((q) => /^SITE_B_/.test(q.L[0].node)); if (!m.car.soft.length) m.car.soft = this.yard.flatMap((q) => q.L.map((f) => f.box));
    this.gates = this.yard.filter((q) => Math.hypot(q.cx - m.X.x, q.cz - m.X.z) < (q.heavy ? 9 : 3.6)); if (this.gates.length) super.doors(); else m.car.gate = 99;
  }
  beep(u) { this.bells.push([u.no, rkNow()]); if (this.bells.length > 20) this.bells.shift(); this.snd(u.d.kind === 'barrow' ? '耶呼' : '叮铃', this.in() === u ? null : u, 1); }
  snd(n, u, vol) { if (/^汽车/.test(n)) return; super.snd(n, u, vol); }
  dispose() { if (typeof removeEventListener === 'function') removeEventListener('pagehide', this.bye); const s = this.g.sound?.snd; for (const u of this.units) { this.g.col.removeMoving(u.box); s?.rolling?.('车' + u.no, false); } }
}
