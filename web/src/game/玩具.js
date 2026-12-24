// 能玩的东西：过山车、会转的、门、三百来个能坐能躺的地方、弹跳面（后两样的数在 数据/toys.json，从 道具互动表.json 挑出来）。谁坐哪个位子、门开没开、车几点开的，都听服务端的；
// 车和门的位置按大家共用的钟算，所以每个人看到的都在同一个地方。
import * as THREE from 'three';
import { OP } from './网规.js';
import { S } from './身体.js';
import { MovingBox } from './碰撞.js';
import { EMOTES } from './界面.js';
import { FEEL } from './手感.js';
import { Lift } from './电梯.js';
import { Spiral, Stairs } from './转梯.js';
import { hasMotion } from './人物.js';
import TOYS from './数据/toys.json';

const ID = { CO: 100, CO_SEAT: 101, DOOR: 400 }; // 物件号：大家必须一样，只能加，别改
const DEP = 6; // 有人上车后几秒开
const SIT = hasMotion('sit') ? 0 : 0.24, LIE = hasMotion('lie') ? 0 : 0.22; // 座面到小人原点差多少：有动作时原点就在座面上，没有时原点在两脚之间
const V = () => new THREE.Vector3(), UP = new THREE.Vector3(0, 1, 0), _p = V(), _q = V(), _m = new THREE.Matrix4(), _r = new THREE.Quaternion(), _s = V(), Z = new THREE.Vector3(0, 0, 1), _q4 = new THREE.Quaternion(), _f = V(), yawOf = (q) => { _f.set(0, 0, 1).applyQuaternion(q); return Math.atan2(_f.x, _f.z); };

const clean = (n) => THREE.PropertyBinding.sanitizeNodeName(n); // 模型读进来时名字里的点会去掉，两边都照这样比

const AUTO = /城堡正门|法式落地门|SHELL_B_外门|儿童区门扇|咖啡杯围栏门|宠物院门|泳池[东南]门|^ZOO_双重门[13]/; // 走近自己开的门：量出来带路虚线会穿过的，屋外和通花园的那些
const TAME = new WeakSet(); // 已经看住的认领
export class Toys {
  constructor() { this.sit = null; this.bySlot = new Map(); this.doors = []; this.co = null; this.seats = new Map(); this.emote = null; }
  /** 旁边能干什么。别的玩法认领「互动」时放进来的是 { get t() { 按下去做的事 } }：平时谁来读 t 都只回空字，只有真按了「互动」才算按下 */
  get near() { return this.nr || null; }
  set near(n) { this.nr = n; const d = n && !TAME.has(n) && Object.getOwnPropertyDescriptor(n, 't'); if (!d?.get) return; TAME.add(n); Object.defineProperty(n, 't', { configurable: true, enumerable: true, get: () => (this.using ? d.get.call(n) : '') }); }
  async init(g) {
    this.g = g; this.net = g.net; g.toys = this; g.net.watch.push((k, o) => this.changed(k, o)); const A = g.world.sceneDef.anim || {};
    try { const f = A.coaster?.file; if (f) this.makeCoaster(await (await fetch(f)).json()); } catch (e) { console.warn('过山车数据读不了', e); }
    if (import.meta.env?.DEV && g.params.play === 'new') await (await import('./工具/试新件.js')).default(g, A);
    this.makeSpins(A.spins); g.hud.onEmote = (a) => this.play(a); g.hud.onSay = (i) => { g.net.say(i); g.hud.emotes(false); };
    this.makeDoors(g.meta.doors || []); this.makeSeats(); if (A.elevator?.cab?.x_center) this.lift = new Lift(g, g.net, A.elevator.cab); this.spirals = (g.meta.spirals || []).map((d) => new (d.stone ? Stairs : Spiral)(d, g.col)).filter((s) => s.ok); this.makeCars(); this.makeSwings(); g.world.hooks.push(() => { this.makeCars(); this.bindSwings(); }); g.body.bounce = (q) => this.pad(q);
  }
  // ---------- 门：走近按 E 开、再按关；人都走远了 3 秒后自己关。城堡正门、通花园的门、花园里带路虚线会穿过的小门不用按：走到 2.5 米内自己开，人都走远 6 秒后自己关。屋里的门还是按一下；正跟着虚线走的时候，线穿过的那扇也自己开。双扇的两扇算一樘，一起动 ----------
  makeDoors(list) {
    const B = new Map(), seen = [], base = (n) => n.replace(/(?:[_.]|_扇)(左|右|L|R|\d+)$/, ''), pair = (n, x, z, l) => { const b = base(n), m = seen.find((q) => q[0] === b && Math.hypot(q[1] - x, q[2] - z) < l * 1.35); if (m) return m[3]; seen.push([b, x, z, n]); return n; }; // 名字只差左右、又挨着的，算一樘
    list.forEach((d, i) => {
      const xs = d.poly.map((p) => p[0]), zs = d.poly.map((p) => p[1]), cx = xs.reduce((a, b) => a + b) / 4, cz = zs.reduce((a, b) => a + b) / 4, e0 = [xs[1] - xs[0], zs[1] - zs[0]], e1 = [xs[2] - xs[1], zs[2] - zs[1]], l0 = Math.hypot(...e0), l1 = Math.hypot(...e1), [e, l, t] = l0 > l1 ? [e0, l0, l1] : [e1, l1, l0];
      const box = this.g.col.addMoving(new MovingBox(d.node, cx, d.y0 - 0.1, d.y1, cz, l / 2, Math.max(0.05, t / 2), Math.atan2(e[1], e[0]))); box.noCam = true; /* 门扇不顶镜头：进了门、门在背后关上，镜头还在老地方，门在小人四周变半透 */ if (/（开着）/.test(d.x?.label_zh || '')) return; /* 模型里本来就开着的：门扇照样挡，人从旁边的门洞走，不用按 */
      const k = d.x?.x_opening || pair(d.node, cx, cz, l); let q = B.get(k); if (!q) B.set(k, (q = { id: ID.DOOR + i, y0: d.y0, L: [], mine: false, open: false, near: 0, left: 0, heavy: /^GATE_LEAF|车库门/.test(d.node), auto: d.y0 < 1 && AUTO.test(d.node), line: false, val: 0, k0: 0, t0: 0 })); q.L.push({ node: d.node, box, cx, cz, l, ex: e[0] / 2, ez: e[1] / 2 });
    });
    this.doors = [...B.values()]; this.doorBy = new Map(); for (const q of this.doors) { q.cx = q.L.reduce((a, b) => a + b.cx, 0) / q.L.length; q.cz = q.L.reduce((a, b) => a + b.cz, 0) / q.L.length; q.r = Math.max(1.5, ...q.L.map((b) => Math.hypot(b.cx - q.cx, b.cz - q.cz) + b.l / 2 + 0.7)); q.far = Math.max(2.5, q.r + 0.5); this.doorBy.set(q.id, q); }
  }
  stepDoors() {
    const b = this.g.body, now = performance.now(), D = this.g.world.anims?.doors; if (D && D.size !== this.nD) { this.nD = D.size; const N = new Map(); for (const s of D.values()) N.set(clean(s.d.node), s); for (const q of this.doors) for (const f of q.L) f.st = N.get(clean(f.node)); }
    const line = this.g.map?.goal?.r?.p || null; if (line !== this.line) { this.line = line; for (const q of this.doors) q.line = !!line && !/^GATE_LEAF/.test(q.L[0].node) && this.onLine(q, line); }
    for (const q of this.doors) {
      const self = q.auto || q.line, r = self ? q.far : q.r, dist = Math.abs(b.y - q.y0) < 2.2 ? Math.hypot(b.x - q.cx, b.z - q.cz) : 99, at = dist < (q.mine ? r + 0.6 : r); q.dist = dist;
      if (at && !q.mine) { q.mine = true; q.left = 0; this.net.objOp(q.id, OP.NEAR, 1); } else if (!at && q.mine) { q.mine = false; q.left = now; this.net.objOp(q.id, OP.NEAR, 0); }
      if (self && at && !q.open && now - (q.askT || -1e9) > 400) { q.askT = now; this.net.objOp(q.id, OP.SET, 1); } // 不用按的门：走近就开
      if (q.near && !q.mine && q.left) q.left = now; else if (q.auto && q.open && !q.near && !q.mine && !q.left) q.left = now; // 门边还有人就不算走远；最后那人掉线了，也有人记着关
      if (q.open && q.left && !q.mine && !q.near && now - q.left > (q.auto ? 6000 : 3000)) { q.left = 0; this.net.objOp(q.id, OP.SET, 0); } // 最后走开的人把门带上
      if (q.heavy) { const k = this.doorK(q); for (const f of q.L) { f.box.on = k < 0.5; if (f.st && Math.abs(f.st.want - k) > 1e-6) { f.st.want = k; f.st.open = k + (k > 0.5 ? -1e-5 : 1e-5); } } continue; } // 又大又沉的门：开到几成照大家共用的钟算，门扇自己不赶
      for (const f of q.L) { f.box.on = !q.open; if (f.st) f.st.want = q.open ? 1 : 0; }
    }
  }
  /** 带路虚线穿不穿过这樘门（线上的点是 [x, 高或空, z, 哪一层的地面高]） */
  onLine(q, P) { const X = (ax, az, bx, bz, cx, cz) => (bx - ax) * (cz - az) - (bz - az) * (cx - ax); for (let i = 1; i < P.length; i++) { const a = P[i - 1], b = P[i]; if (Math.abs(a[3] - q.y0) > 1.2) continue; for (const f of q.L) { const x0 = f.cx - f.ex, z0 = f.cz - f.ez, x1 = f.cx + f.ex, z1 = f.cz + f.ez; if (X(a[0], a[2], b[0], b[2], x0, z0) * X(a[0], a[2], b[0], b[2], x1, z1) < 0 && X(x0, z0, x1, z1, a[0], a[2]) * X(x0, z0, x1, z1, b[0], b[2]) < 0) return true; } } return false; }
  /** 大门开到几成（0 关 1 全开）。值 1 是一个人推，1.6 秒；值 2 是两个人推，0.7 秒 */
  doorK(q, T = this.net.clock()) { const k = q.k0 + ((q.val ? 1 : -1) * Math.max(0, (T - q.t0) | 0)) / 1000 / (q.val === 2 ? 0.7 : q.val ? 1.6 : 1.2); return Math.max(0, Math.min(1, k)); }
  setDoor(q, o, fresh) { const v = o?.val || 0; if (q.heavy && (fresh || v !== q.val)) { q.k0 = fresh ? (v ? 1 : 0) : this.doorK(q, o.t); q.t0 = o?.t || 0; q.val = v; } q.open = !!v; q.near = o?.near || 0; }
  /** 门边还有别的人在？有就算两个人一起推 */
  mates(q) { let n = 0; for (const o of this.net.who?.values() || []) if (o.drawn && !o.off && Math.abs(o.m.y - q.y0) < 2.2 && Math.hypot(o.m.x - q.cx, o.m.z - q.cz) < q.r + 0.3) n++; return n; }
  pushGate(q) { const now = performance.now(); if (q.open && this.doorK(q) < 1) { if (q.val === 1 && now - (q.mineT || -1e9) > 1700) { this.net.objOp(q.id, OP.SET, 2); this.play('push', 0.7); this.g.hud.toast('一起推，开啦！'); } return; } if (q.open) { this.net.objOp(q.id, OP.SET, 0); return; } const two = this.mates(q) > 0; q.mineT = now; this.net.objOp(q.id, OP.SET, two ? 2 : 1); this.play('push', two ? 0.7 : 1.6); this.g.hud.toast(two ? '一起推，开啦！' : '好沉呀！两个人推更快'); }
  // ---------- 秋千：荡多高、荡到哪都照共用的钟算，大家看到的一样。按跳荡高一点，旁边的人推一把更高，不管它就慢慢小下来 ----------
  makeSwings() {
    this.swings = (TOYS.swings || []).map((d) => {
      const a = (d.yaw * Math.PI) / 180, w = { id: d.id, nodes: new Set(d.nodes.map(clean)), ropes: new Set(d.ropes.map(clean)), piv: new THREE.Vector3(...d.pivot), ax: new THREE.Vector3(Math.cos(a), 0, -Math.sin(a)), lo: d.deg[0], hi: d.deg[1], T: 2 * Math.PI * Math.sqrt(Math.max(0.6, d.pivot[1] - d.seats[0][3]) / 9.81), q: new THREE.Quaternion(), m: new THREE.Matrix4(), parts: [], amp: 0, still: true, seats: [] };
      for (const [id, label, x, y, z, yaw, k] of d.seats) { const at = new THREE.Vector3(x, y - SIT * k, z), b = (yaw * Math.PI) / 180, q0 = new THREE.Quaternion().setFromAxisAngle(UP, b); w.seats.push(this.seat({ id, kind: 'swing', swing: w, label, reach: 1.6, scale: k, center: at, far: 3.2, cam: { dist: 5, pitch: 0.26 }, act: () => 'sit', pose: (p, q) => { p.copy(at).sub(w.piv).applyQuaternion(w.q).add(w.piv); q.copy(w.q).multiply(q0); }, exit: () => [x + Math.sin(b) * 1.1, 0.1, z + Math.cos(b) * 1.1, b] })); }
      return w;
    }); this.bindSwings();
  }
  /** 包下来了，把座板和链子认下来；没有单独的件（被并进大块里了）就只坐着，不荡 */
  bindSwings() {
    const L = this.g.world.movers || []; if (!this.swings || L.length === this.nSw) return; this.nSw = L.length; const c = V();
    for (const { o } of L) { const n = clean(o.name).replace(/_身$/, '').replace(/~\d+(_\d+)?$/, ''); /* 手机档拆成几份的，一起荡 */ for (const w of this.swings) { if (w.parts.some((f) => f.o === o)) break; const own = w.nodes.has(n); if (!own && !w.ropes.has(n)) continue; o.updateWorldMatrix(true, false); if (!own) { new THREE.Box3().setFromObject(o).getCenter(c); if (Math.hypot(c.x - w.piv.x, c.z - w.piv.z) > 0.45) continue; } w.parts.push({ o, own, m0: o.matrixWorld.clone(), inv: o.parent.matrixWorld.clone().invert() }); if (own) w.can = true; break; } }
  }
  /** 这会儿该荡几度 */
  swingA(w, T = this.net.clock()) { if (!w.can) return 0; const o = this.net.objs.get(w.id), v = (o?.val || 0) / 4, s = o ? Math.max(0, (T - o.t) | 0) / 1000 : 0; if (w.seats.some((q) => this.own(q.id) !== 255)) return w.lo + Math.max(0, v - w.lo) * Math.exp(-s / 16); const A = v * Math.exp(-s / 2.2); return A < 0.4 ? 0 : A; }
  kickSwing(w, add) { const now = performance.now(); if (!w.can || now - (this.kickT || 0) < 550) return false; this.kickT = now; const A = this.swingA(w); this.net.objOp(w.id, OP.SET, Math.round(Math.min(w.hi, A + add) * 4)); if (A > w.hi - 2) this.g.hud.toast('最高啦！'); return true; }
  shove(w) { if (!this.kickSwing(w, 8)) return; this.play('push', 0.6); }
  poseSwings(dt) {
    const t = this.net.clock() / 1000; for (const w of this.swings || []) {
      const A = this.swingA(w); w.amp += (A - w.amp) * (1 - Math.exp(-dt * (A > w.amp ? 1.1 : 0.5))); if (!A && w.amp < 0.15) w.amp = 0; if (!w.amp && w.still) continue; w.still = !w.amp; const a = ((w.amp * Math.PI) / 180) * Math.sin((t / w.T) * Math.PI * 2 + w.id * 1.7); w.q.setFromAxisAngle(w.ax, a); w.ang = a;
      _m.makeRotationFromQuaternion(w.q); w.m.makeTranslation(w.piv.x, w.piv.y, w.piv.z).multiply(_m); _m.makeTranslation(-w.piv.x, -w.piv.y, -w.piv.z); w.m.multiply(_m); for (const f of w.parts) { _m.copy(f.inv).multiply(w.m).multiply(f.m0); _m.decompose(f.o.position, f.o.quaternion, f.o.scale); }
    }
  }
  // ---------- 能坐能躺的 ----------
  makeSeats() {
    const flat = (id) => id >= 1854 && id <= 1856; // 「趴下看」平躺，躺椅半躺。2003 到 2008 模型里是屋顶的六张软垫躺椅，有靠背，也算躺椅；以后真有床，把号加在这里
    for (const [id, label, pose, x, y, z, yaw, k, ex, ey, ez] of TOYS.seats) { const a = (yaw * Math.PI) / 180, lie = pose === 'lie', at = new THREE.Vector3(x, y - (lie ? LIE : SIT) * k, z), q0 = new THREE.Quaternion().setFromAxisAngle(UP, a); this.seat({ id, kind: 'seat', label, reach: 1.25, scale: k, center: at, far: 1.6, act: () => (!lie ? 'sit' : flat(id) ? 'lie_flat' : 'lie'), pose: (p, q) => { p.copy(at); q.copy(q0); }, exit: () => [ex, ey, ez, a] }); }
  }
  /** 小汽车：模型里有这个节点了，才放上位子 */
  makeCars() { const have = new Set((this.g.world.movers || []).map((m) => clean(m.o.name))); for (const [id, label, pose, x, y, z, yaw, k, node] of TOYS.cars || []) { if (this.seats.has(id) || !have.has(clean(node))) continue; const a = (yaw * Math.PI) / 180, at = new THREE.Vector3(x, y - SIT * k, z), q0 = new THREE.Quaternion().setFromAxisAngle(UP, a); this.seat({ id, kind: 'seat', label, reach: 2.6, scale: k, center: at, far: 3, act: () => (pose === 'ride' ? 'ride' : 'sit'), pose: (p, q) => { p.copy(at); q.copy(q0); }, exit: () => [x + Math.cos(a) * 1.5, y, z - Math.sin(a) * 1.5, a] }); } }
  /** 踩到会弹的面：弹多高；落地前后按跳就一次比一次高 */
  pad(b) { for (const [x, y, z, w, d, lo, hi, soft] of TOYS.pads) { if (Math.abs(b.x - x) > w / 2 + 0.1 || Math.abs(b.z - z) > d / 2 + 0.1 || Math.abs(b.y - y) > 0.5) continue; const hit = performance.now() - (this.jumpAt || 0) < 260; if (b.landV < 2 && !hit) return (this.pc = 0); this.pc = hit ? Math.min(hi, (this.pc || lo) + 0.4) : soft && this.pc ? this.pc * 0.45 : lo; if (this.pc < 0.22) return (this.pc = 0); return Math.sqrt(2 * FEEL.gravityUp * this.pc); } this.pc = 0; return 0; }
  own(id) { return this.net.objs.get(id)?.owner ?? 255; }
  /** 一个位子：id, kind, label, pose(p, q) 写出坐着的地方和朝向, act() 用哪个动作, scale, reach 多近能坐, exit() 下来站哪, lock() 不能下时说的话, cam 坐着时镜头 */
  seat(s) { this.seats.set(s.id, s); return s; }
  changed(k, o) {
    this.bySlot.clear(); for (const s of this.seats.values()) { const w = this.own(s.id); if (w !== 255) this.bySlot.set(w, s); }
    if (k === '同步') { for (const q of this.doors) { const o2 = this.net.objs.get(q.id); q.mine = false; this.setDoor(q, o2, true); } const mine = this.bySlot.get(this.net.slot); if (mine && !this.sit) this.net.objOp(mine.id, OP.FREE); if (this.sit && mine !== this.sit) { const s = this.sit; if (this.own(s.id) === 255) this.net.objOp(s.id, OP.CLAIM); else this.leave(true); } return; }
    if (!o) return; const dq = this.doorBy.get(o.id); if (dq) { this.setDoor(dq, o); return; } if (this.sit?.swing?.id === o.id && performance.now() - (this.kickT || 0) > 700 && o.val) { this.g.hud.toast('推了你一把，荡高啦！'); this.g.sound?.snd?.play('耶呼'); }
    if (this.want && o.id === this.want.id) { const s = this.want; this.want = null; if (o.owner === this.net.slot) this.board(s); else this.g.hud.toast('这个位子有人啦'); } else if (this.sit && o.id === this.sit.id && o.owner !== this.net.slot) this.leave(true);
  }
  // ---------- 会转的：木马、摩天轮、咖啡杯（数据在 scene.json 的 anim.spins，新游乐场包才有） ----------
  makeSpins(list) {
    const L = (list || []).filter((d) => /木马_.+_\d+$|座舱_\d+$|咖啡杯_杯_\d+$/.test(d.node) && Array.isArray(d.pos || d.box)).sort((a, b) => (a.node < b.node ? -1 : 1)); let h = 0, c = 0, u = 0; const ax = { x: new THREE.Vector3(1, 0, 0), y: new THREE.Vector3(0, 0, -1), z: UP };
    for (const d of L) {
      const C = new THREE.Vector3(d.x_spin_center[0], d.x_spin_center[2], -d.x_spin_center[1]), A = ax[d.x_spin_axis], w = (d.x_rpm / 60) * Math.PI * 2, ph = ((d.x_phase_deg || 0) * Math.PI) / 180, bob = (d.x_bob_m || 0) / 2, T = d.x_bob_period_s || 3; const P0 = d.box ? new THREE.Vector3((d.box[0] + d.box[3]) / 2, d.box[2], -(d.box[1] + d.box[4]) / 2) : new THREE.Vector3(d.pos[0], d.pos[2], -d.pos[1]);
      const mk = (id, label, rest, yaw, up, act, zone, lock) => this.seat({ id, kind: 'spin', rest, label, zone, scale: 0.92, act: () => act, cam: /木马_/.test(d.node) ? { dist: 3.9, pitch: 0.12, side: 1.25 } : /座舱/.test(d.node) ? { dist: 2.7, pitch: 0.16, side: -Math.PI / 2, open: true } : { dist: 5.4, pitch: 0.3 }, center: C, far: 14, pose: (p, q) => { const t = this.net.clock() / 1000, a = (t * w) % (Math.PI * 2); _r.setFromAxisAngle(A, a); if (up) { _s.copy(up).sub(C); p.copy(_s).applyQuaternion(_r).sub(_s).add(rest); q.setFromAxisAngle(UP, yaw); } else { p.copy(rest).sub(C).applyQuaternion(_r).add(C); if (bob) p.y += bob * Math.sin((t / T) * Math.PI * 2 + ph); q.setFromAxisAngle(UP, yaw).premultiply(_r); } }, exit: (p) => [p.x, 0.1, p.z, 0], lock });
      const by = (rx, rz) => (b) => (b.y < 3 ? Math.hypot((b.x - C.x) / rx, (b.z - C.z) / rz) : 9); // 站在旁边路上就能上：离中心几成，小于 1 就算到了
      if (/木马_/.test(d.node)) { const yw = Math.atan2(P0.z - C.z, -(P0.x - C.x)); mk(120 + h++, '骑木马', new THREE.Vector3(P0.x - Math.sin(yw) * 0.2, P0.y + 0.24 - SIT * 0.92, P0.z - Math.cos(yw) * 0.2), yw, null, 'ride', by(5.8, 5.8)); } // 马头朝转的方向；人往马尾坐 0.2 米，让开立杆
      else if (/座舱/.test(d.node)) mk(140 + c++, '坐摩天轮', new THREE.Vector3(P0.x, P0.y - 0.95 - SIT * 0.8, P0.z + 0.19), Math.PI, P0, 'sit', by(3.6, 4.8)).scale = 0.8; // 舱里两条凳子在 z ±0.28、凳面在原点下 0.95 米；坐其中一条的前半边，脸朝另一条。舱小，人缩一点，头不顶出栏杆
      else { const mid = d.box ? P0 : null; for (const k of [-1, 1]) { const s = mk(160 + u++, '坐咖啡杯', mid ? P0.clone().add(new THREE.Vector3(0.36 * k, 0.55 - SIT * 0.92, 0)) : V(), (-Math.PI / 2) * k, null, 'sit', by(4.6, 4.6)); if (!mid) { const go = s.pose, rest = s.rest; let ok = false; s.pose = (p, q) => { if (!ok) { const b = this.restBox(d.node); if (b) { b.getCenter(rest); rest.x += 0.36 * k; rest.y = b.min.y + 0.55 - SIT * 0.92; ok = true; } } go(p, q); if (!ok) p.y = -99; }; } } }
    }
  }
  /** 转起来之前，这一件在哪（包下来以后才知道） */
  restBox(name) { for (const g of this.g.world.anims?.spins?.groups.values() || []) for (const it of g.items) if (it.name === name) { const b = new THREE.Box3(), inv = it.node.matrixWorld.clone().invert(); it.node.traverse((o) => { if (!o.isMesh) return; if (!o.geometry.boundingBox) o.geometry.computeBoundingBox(); b.union(o.geometry.boundingBox.clone().applyMatrix4(it.m0.clone().multiply(inv.clone().multiply(o.matrixWorld)))); }); return b.isEmpty() ? null : b; } return null; }
  // ---------- 过山车 ----------
  makeCoaster(c) {
    const pts = c.track.map((p) => new THREE.Vector3(p[0], p[2], -p[1])), curve = new THREE.CatmullRomCurve3(pts, true, 'centripetal'); curve.arcLengthDivisions = 1400; const len = curve.getLength(), L = c.length_m, n = pts.length, s0 = c.car_front_s_m_at_station, sp = c.speed_mps, sm = c.s_m;
    const at = (a, s) => { s = ((s % L) + L) % L; let i = 0, j = n - 1; while (i < j) { const m = (i + j + 1) >> 1; if (sm[m] <= s) i = m; else j = m - 1; } const e = i + 1 < n ? sm[i + 1] : L, k = (s - sm[i]) / Math.max(1e-6, e - sm[i]); return a[i] + (a[(i + 1) % n] - a[i]) * k; };
    const T = [0], D = [0], ds = 0.25; for (let s = 0, t = 0; s < L; s += ds) { const left = L - s, v = Math.max(0.35, Math.min(Math.max(1.5, at(sp, s0 + s)), 0.4 + s * 0.9, 0.35 + left * 0.7)); t += ds / v; T.push(t); D.push(Math.min(L, s + ds)); } // 起步慢慢加，进站慢慢停
    const lap = T.at(-1), dist = (t) => { let i = 0, j = T.length - 1; while (i < j - 1) { const m = (i + j) >> 1; if (T[m] <= t) i = m; else j = m; } return D[i] + (D[j] - D[i]) * Math.min(1, Math.max(0, (t - T[i]) / (T[j] - T[i]))); };
    const me = this, seats = []; for (let i = 0; i < 4; i++) for (const x of [-0.29, 0.29]) { const l = new THREE.Vector3(x, 0.60 - SIT * 0.84, -0.10); seats.push(this.seat({ id: ID.CO_SEAT + seats.length, kind: 'co', label: '坐过山车', car: i, zone: (b) => (b.x > -48.4 && b.x < -37.5 && b.z > 51.5 && b.z < 79.5 && b.y < 3 ? 0.55 : 9), scale: 0.84, cam: { dist: 6.2, pitch: 0.34 }, act() { return me.rideAct(i, this); }, pose: (p, q) => { p.copy(l).applyMatrix4(this.co.M[i]); q.copy(this.co.Q[i]); }, exit: (p) => (Math.hypot(p.x + 46, p.z - 64) < 14 ? [-44.35, 1, p.z, Math.PI / 2] : [-44.35, 1, 64, Math.PI / 2]), lock: () => (this.co.phase === 'run' ? `转完这圈再下，还有 ${Math.ceil(this.co.left)} 秒` : null) })); }
    this.co = { L, len, s0, lap, dist, seats, spacing: c.car_spacing_m, bank: c.bank_signed_deg, at, curve, s: s0, phase: 'idle', left: 0, M: [0, 1, 2, 3].map(() => new THREE.Matrix4()), Q: [0, 1, 2, 3].map(() => new THREE.Quaternion()) }; this.pose();
  }
  pose() {
    const c = this.co, r = this.net?.objs.get(ID.CO); let s = 0; c.phase = 'idle'; c.left = 0;
    if (r?.val) { const e = ((this.net.clock() - r.t) | 0) / 1000 - DEP; if (e < 0) { c.phase = 'count'; c.left = -e; } else if (e < c.lap) { c.phase = 'run'; s = c.dist(e); c.left = c.lap - e; c.el = e; } }
    c.s = c.s0 + s; const U = (x) => ((((x / c.L) * c.len) % c.len) + c.len) % c.len / c.len;
    for (let i = 0; i < 4; i++) { const x = c.s - i * c.spacing; c.curve.getPointAt(U(x), _p); c.curve.getPointAt(U(x + 1.2), _q); _m.lookAt(_q, _p, UP); c.Q[i].setFromRotationMatrix(_m); _r.setFromAxisAngle(Z, (-c.at(c.bank, x) * Math.PI) / 180); c.Q[i].multiply(_r); c.M[i].compose(_p, c.Q[i], _s.set(1, 1, 1)); }
    const A = this.g.world.anims?.coaster; if (A) { if (!A.mine) { A.mine = true; A.update = () => {}; } A.cars.forEach((car, i) => { if (!c.M[i]) return; const P = car.parent; if (P) { P.updateWorldMatrix(true, false); _m.copy(P.matrixWorld).invert().multiply(c.M[i]); _m.decompose(car.position, car.quaternion, _s); } }); }
  }
  board(s) { const b = this.g.body; if (this.from?.id !== s.id) this.from = null; this.sit = s; this.emote = null; b.set(S.HELD); b.vx = b.vy = b.vz = 0; b.ground = false; if (s.cam) { s.pose(_p, _q4); this.g.cam.ride = { yaw: yawOf(_q4), slope: 0, roof: s.kind === 'co', ...s.cam }; this.g.cam.idle = 0.5; } if (s.kind === 'co') { if (this.co.phase === 'idle') this.net.objOp(ID.CO, OP.START, Math.ceil(DEP + this.co.lap + 1)); this.g.hud.toast('坐稳啦，马上出发！'); } else if (s.swing?.can) this.g.hud.toast('按跳，荡得更高！'); }
  leave(quiet) { const s = this.sit; if (!s) return; this.sit = null; this.g.cam.ride = null; const b = this.g.body; s.pose(_p, _q4); if (!quiet) this.net.objOp(s.id, OP.FREE); const f = this.from, e = f ? f.at : s.exit(_p), p = this.spot(e[0], e[1], e[2]); this.from = null; b.place(p[0], p[1] + 0.02, p[2], e[3] ?? b.yaw); this.net.cut(); }
  /** 站得下人的地方：先看原处，被挡了就一圈圈往外找最近的空地 */
  spot(x, y, z) {
    const c = this.g.col, free = (X, Z) => { const h = c.down(X, y + 1.3, Z, 2.6); if (!h || h.ny < 0.7) return null; const Y = h.y; for (const q of [0.42, 0.74]) if (c.deepest(X, Y + q, Z, 0.35)) return null; for (const o of this.g.body.others) if (Math.hypot(o.x - X, o.z - Z) < 0.6 && Math.abs(o.y - Y) < 1.1) return null; return [X, Y, Z]; };
    for (let r = 0; r < 6; r += 0.45) for (let i = 0, n = r ? Math.ceil(r * 9) : 1; i < n; i++) { const a = (i / n) * Math.PI * 2, p = free(x + Math.cos(a) * r, z + Math.sin(a) * r); if (p) return p; } const h = c.down(x, y + 1.7, z, 4); return [x, h ? h.y : y, z];
  }
  /** 别人坐着时，位置从座位来，不从网上来 */
  poseRider(slot, M) { const s = this.bySlot.get(slot); if (!s) { M.q = null; M.scale = 1; M.sitAct = null; return; } s.pose(_p, (M.q4 ||= new THREE.Quaternion())); M.x = _p.x; M.y = _p.y; M.z = _p.z; M.q = M.q4; M.scale = s.scale || 1; M.st = S.HELD; M.vx = M.vy = M.vz = 0; const A = s.act(); M.sitAct = A === 'hands_up' ? 'ride' : A; M.act = M.act && M.act !== 'idle' ? M.act : A; M.yaw = yawOf(M.q); } // 坐着挥手、举手，别人也看得见
  /** 坐过山车：平时自己举几次手；按着「跳」就一直举，松手再举一秒 */
  rideAct(car, seat) { const c = this.co; if (c.phase === 'run' && seat && this.sit === seat && performance.now() < (this.armsT || 0)) return 'hands_up'; /* 按跳：两只手举过头顶 */ return c.phase === 'run' && c.el > 14 && c.el < c.lap - 9 && ((c.el * 0.5 + car * 0.13) % 3) < 2 ? 'ride' : 'sit'; }
  // ---------- 每一步 ----------
  step(dt, inp) { this.lift?.step(); if (!this.sit) for (const s of this.spirals) if (s.catch(this.g.body, inp)) break; }
  input(I, inp) {
    if (this.sit?.kind === 'co' && this.co.phase === 'run' && (inp.jump || inp.jumpHeld)) this.armsT = performance.now() + 1000;
    if (inp.jump) { this.jumpAt = performance.now(); if (this.sit?.swing && this.kickSwing(this.sit.swing, 5)) this.g.sound?.snd?.play('秋千'); } if (I.take('use')) this.use(); if (I.take('emote')) { if (this.g.hud.emotes()) I.unlock(); } const n = I.take('digit'); if (n && EMOTES[n - 1]) this.play(EMOTES[n - 1][0]); if (I.take('grab')) this.play('grab', 0.6);
    if (this.emote) { const E = this.emote; if ((inp.jump && !this.sit?.swing) || inp.dive || inp.roll || Math.hypot(inp.x, inp.z) > 0.3 || performance.now() > E.until) this.emote = null; }
  }
  play(act, sec = 4.5) { if (this.g.body.st !== S.GROUND && !this.sit) return; this.emote = { act, t0: performance.now(), until: performance.now() + sec * 1000 }; this.g.hud.emotes(false); if (act === 'laugh') this.g.sound?.snd?.body?.('laugh'); }
  use() { if (this.sit) { this.sit.pose(_p, _q4); const l = this.sit.lock?.(_p); if (l) this.g.hud.toast(l); else this.leave(); return; } const n = this.near; if (!n) return; if (n.seat) { const b = this.g.body; this.from = { id: n.seat.id, at: [b.x, b.y, b.z, b.yaw] }; this.want = n.seat; this.net.objOp(n.seat.id, OP.CLAIM); } else if (n.go != null) this.lift.go(n.go); else if (n.push) this.shove(n.push); else if (n.door?.heavy) this.pushGate(n.door); else if (n.door) this.net.objOp(n.door.id, OP.SET, n.door.open ? 0 : 1); else { this.using = true; let t = ''; try { t = n.t; } finally { this.using = false; } if (t) this.g.hud.toast(t); } }
  view(m, dt = 0.016) {
    m.q = null; m.scale = 1; m.sitAct = null; this.poseSwings(dt); const was = this.co?.phase; if (this.co) this.pose(); const S2 = this.g.world.anims?.spins; if (S2 && !S2.mine) { S2.mine = true; S2.update = () => { const cam = this.g.world.camera.position, t = this.net.clock() / 1000; for (const g of S2.groups.values()) { if (cam.distanceTo(g.center) > 130) continue; g.t = t; S2.pose(g); } }; }
    if (this.emote) { m.act = this.emote.act; m.actT = (performance.now() - this.emote.t0) / 1000; } const s = this.sit; if (!s) return; const b = this.g.body;
    if (s.kind === 'co' && was === 'run' && this.co.phase !== 'run') { this.leave(); this.g.hud.toast('到站啦！'); Object.assign(m, { x: b.x, y: b.y, z: b.z, yaw: b.yaw, st: b.st }); return; }
    s.pose(_p, _q4); if (_p.y < -50) { this.from = { id: s.id, at: [b.x, b.y, b.z, b.yaw] }; this.leave(); Object.assign(m, { x: b.x, y: b.y, z: b.z, yaw: b.yaw, st: b.st }); return; } /* 坐的那件还没露面（刚打开页面就占着座）：留在原地 */ b.x = b.px = _p.x; b.y = b.py = _p.y; b.z = b.pz = _p.z; b.yaw = b.pyaw = yawOf(_q4); Object.assign(m, { x: _p.x, y: _p.y, z: _p.z, yaw: b.yaw, q: _q4, scale: s.scale || 1, vx: 0, vy: 0, vz: 0, st: S.HELD, act: m.act || s.act() }); { const A = s.act(); m.sitAct = A === 'hands_up' ? 'ride' : A; } /* 坐着做表情：只动上半身，小人.js 拼 */ const R = this.g.cam.ride; if (R) { R.yaw = b.yaw; R.slope = s.swing ? 0 : _q.set(0, 0, 1).applyQuaternion(_q4).y; R.roof = s.kind === 'co' && Math.abs(_p.x + 46) < 3 && _p.z > 50 && _p.z < 80; }
  }
  frame(dt) {
    const g = this.g, b = g.body, hud = g.hud; this.stepDoors(); this.near = null; let tip = ''; if (!!this.sit !== this.satUi) hud.hud.classList.toggle('sit', (this.satUi = !!this.sit));
    if (this.sit) { const c = this.co; if (this.sit.kind !== 'co') { this.sit.pose(_p, _q4); tip = this.sit.lock?.(_p) ? '' : '下来'; } else if (c.phase === 'count') tip = `下车（${Math.ceil(c.left)} 秒后出发）`; else if (c.phase === 'idle') tip = '下车'; }
    else if ((!b.rail || b.rail.hold) && (b.st === S.GROUND || b.st === S.AIR)) {
      let best = 9, st = null, full = false, pu = null, pd = 9; for (const s of this.seats.values()) { if (s.center && Math.hypot(s.center.x - b.x, s.center.z - b.z) > s.far) continue; const zn = s.zone?.(b); if (zn >= 1) continue; if (s.swing) _p.copy(s.center); else s.pose(_p, _q4); if (_p.y < -50) continue; /* 咖啡杯还没露面：先不让坐 */ const d = Math.hypot(_p.x - b.x, _p.z - b.z), dy = Math.abs(_p.y - b.y); if (!s.zone && (d > s.reach || dy > 1.5)) continue; if (this.own(s.id) !== 255) { full = true; if (s.swing?.can && d < pd) { pd = d; pu = s.swing; } continue; } const k = s.zone ? zn + (d + dy) * 0.002 : d / s.reach; if (k < best) { best = k; st = s; } } // 坐着玩的：站在旁边路上就给最近的空位
      const c = this.co; if (st?.kind === 'co' && c.phase === 'run') { st = null; } if (!st && c?.phase === 'run' && c.seats[0].zone(b) < 1) { this.near = { t: `车还有 ${Math.ceil(c.left)} 秒回来` }; tip = this.near.t; } else if (st) { this.near = { seat: st }; tip = st.kind === 'co' && c.phase === 'count' ? `坐过山车（${Math.ceil(c.left)} 秒后出发）` : st.label; } else if (pu) { this.near = { push: pu }; tip = '推一把'; } else if (full) { this.near = { t: '这里坐满啦' }; }
      if (!st?.zone) for (const q of this.doors) { if (q.auto || q.line || q.dist >= q.r) continue; const face = ((q.cx - b.x) * Math.sin(b.yaw) + (q.cz - b.z) * Math.cos(b.yaw)) / Math.max(0.15, q.dist), k = (q.dist / q.r) * (face > 0.8 ? 0.55 : 1); /* 脸正对着门：先给门，椅子再近也不抢，不然关在小屋里出不去 */ if (st && k >= best) continue; if (!st && this.near?.door && k >= best) continue; best = k; st = null; this.near = { door: q }; tip = q.heavy ? (q.open ? (this.doorK(q) < 1 ? (q.val === 1 && performance.now() - (q.mineT || -1e9) > 1700 ? '一起推' : '') : '关门') : this.mates(q) ? '一起推门' : '推门') : q.open ? '关门' : '开门'; }
    }
    const L = !this.sit && this.lift?.near(b); if (L) { this.near = L; tip = L.tip; } this.lift?.frame(); hud.tip(tip);
  }
}
