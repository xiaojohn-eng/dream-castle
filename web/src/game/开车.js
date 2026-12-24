// 开车：老爷车、花园小巴士、红蓝小电车。走近按「互动」上车，第一个上的坐驾驶位；推摇杆走，往后推倒车，松手停，「扑」是喇叭，「互动」下车。
// 底座加两行（游戏.js）：import { driveMod } from './开车.js';   this.mods.push(driveMod());   放在 handsMod()、carryMod() 后面。
//
// 谁算：握方向盘的那台设备算车往哪走，照平常那样发自己的位置；别人从司机的位置倒推出车在哪，车上的人都按车来摆，所以坐着看车不抖。
// 谁坐哪：用底座 玩具.js 的位子（g.toys.seat），先到先得听服务端的。车停在哪，记在驾驶位那个物件的「位置」里，晚进来的人也看得到。
// 不发新的事件：喇叭是驾驶位那个物件的「值」加一。没人坐满 90 秒，大家照共用的钟各自把车放回原位，也不用发。
// 设置里可以关掉帮忙转向：g.drive.assist = false。
// 件名、位置、座位、快慢都在 数据/开车.json，由 qa/游戏/开车/取表.py 从互动表和模型里取。
import * as THREE from 'three';
import { S, STEP, inPoly } from './身体.js';
import { OP } from './网规.js';
import { MovingBox } from './碰撞.js';
import { hasMotion } from './人物.js';
import { mergeStatic } from './合并.js';
import { okAt } from './联网/牵手.js';
import CV from './数据/开车.json';

export const CV_RULE = { idle: 90, near: 1.6, moving: 1.2, step: 0.3, drop: 0.45, slope: 0.36, accel: 5.5, coast: 6.5, brake: 12, grip: 6.5, honk: 350, send: 1000, pay: 30, gain: 11, small: 8, calm: 0.1, high: 2.2, bad: 800, slow: 2500 };
const cvV = () => new THREE.Vector3(), cvA = cvV(), cvB = cvV(), cvC = cvV(), cvD = cvV(), cvE = cvV(), cvF = cvV(), cvP = cvV(), cvZ = cvV(), cvM = new THREE.Matrix4(), cvN = new THREE.Matrix4(), cvQ = new THREE.Quaternion(), cvR = new THREE.Quaternion(), cvW = new THREE.Quaternion(), cvS = cvV(), cvX = new THREE.Vector3(1, 0, 0), cvY = new THREE.Vector3(0, 1, 0), cvU = new THREE.Euler();
const cvNow = () => performance.now(), cvWrap = (a) => Math.atan2(Math.sin(a), Math.cos(a)), cvCl = (v, a, b) => Math.max(a, Math.min(b, v)), cvName = (n) => THREE.PropertyBinding.sanitizeNodeName(n);
const cvSit = (() => { try { return hasMotion('sit') ? 0 : 0.24; } catch { return 0.24; } })(); // 座面到小人原点差多少，和 玩具.js 一样

// 每步要拿一圈小球去碰全世界的硬东西，手机上太贵。地上分 0.5 米的小格（高 0.1 米），第一次走到时查一次「这格附近有没有硬东西」，记住；空的格子以后就不用查了，结果一样
const CV_NONE = [], cvBox = new THREE.Box3(), CV_G = new WeakMap(); let cvAny = false;
const cvIn = { intersectsBounds: (b) => !cvAny && b.intersectsBox(cvBox), intersectsTriangle: (t) => (cvAny = cvAny || cvBox.intersectsTriangle(t)) };
function cvSolid(w, x, y, z, r) {
  let G = CV_G.get(w); if (!G || G.a !== w.trees[0] || G.b !== w.trees[1] || G.n !== w.trees.length || G.k > 40000) CV_G.set(w, (G = { a: w.trees[0], b: w.trees[1], n: w.trees.length, k: 0, m: [] })); const c = Math.ceil(r * 50 - 1e-6), M = (G.m[c] ||= new Map()), i = Math.floor(x * 2), j = Math.floor(y * 10), k = Math.floor(z * 2);
  if (i < -500 || i > 500 || k < -500 || k > 500 || j < -40 || j > 460) return true; const id = ((i + 500) * 1001 + k + 500) * 501 + j + 40; let v = M.get(id); if (v !== undefined) return v; const R = c / 50 + 0.002; cvBox.min.set(i / 2 - R, j / 10 - R, k / 2 - R); cvBox.max.set(i / 2 + 0.5 + R, j / 10 + 0.1 + R, k / 2 + 0.5 + R);
  cvAny = false; for (const t of w.trees) { if (!cvAny) t.shapecast(cvIn); } G.k++; M.set(id, cvAny); return cvAny;
}

/** 一辆车怎么走。只用 碰撞.js，不碰画面，Node 里也能跑。朝向 0 是脸朝 +Z，往左转是加 */
export class CvCar {
  constructor(d, w, env = {}) {
    this.d = d; this.w = w; this.waters = env.waters || []; this.wall = env.wall || CV.wall; this.house = env.house || CV.house; this.assist = true; const b = d.box; this.hw = b[3]; this.f = b[5]; this.bk = -b[2]; this.L = d.wp[0][2] * 2; this.W = d.wp[0][0] * 2;
    const small = this.hw < 0.6, r = small ? 0.2 : 0.26, lo = (small ? 0.17 : 0.24) + r, X = this.hw - r, z0 = b[2] + r, z1 = b[5] - r, n = Math.ceil((z1 - z0) / 0.56), P = (this.pts = []); this.r = r; this.lo = lo;
    for (let i = 0; i <= n; i++) for (const s of [-1, 1]) P.push([s * X, lo, z0 + ((z1 - z0) * i) / n, r]); for (const z of [z0, z1]) for (const x of small ? [0] : [-X / 2, 0, X / 2]) P.push([x, lo, z, r]); // 一圈小球，贴着车身下半截
    const top = b[4] > 2 ? b[4] - r - 0.12 : 0; for (const z of [z0, (z0 + z1) / 2, z1]) for (const s of [-1, 1]) { if (!small) P.push([s * X, 0.98, z, r]); if (top) P.push([s * X, top, z, r]); } if (small) P.push([0, 0.9, d.seats[0].l[2], 0.24]); else P.push([0, 0.98, z1, r], [0, 0.98, z0, r]); // 坐着的人那么高，再来一圈；有顶棚的，顶上也有
    this.con = { x: 0, y: 0, z: 0, d: 0, inside: false }; this.hit = { y: 0, nx: 0, ny: 1, nz: 0, d: 0 }; this.people = []; this.ev = []; this.box = null; this.arcs = [0, 0.4, -0.4, 0.9, -0.9, 1.6, -1.6].map((off) => ({ off, free: 9 })); this.ai = 0; this.place(...d.home.slice(0, 3), (d.home[3] * Math.PI) / 180);
  }
  place(x, y, z, yaw) { Object.assign(this, { x, y, z, yaw, v: 0, st: 0, kap: 0, bias: 0, tp: 0, tr: 0, stuck: 0, auto: null, wait: 0, nudge: false, bad: false, side: 1, tries: 0, at: null, bay: null, got: null, slide: false, old: undefined, road: [] }); for (const a of this.arcs) a.free = 9; for (const q of CV.spots) if (Math.hypot(q[0] - x, q[2] - z) < 1.3) this.got = q; /* 本来就停在车位里的，上车时别自己挪 */ const g = this.wheels(x, y, z, yaw); if (g.ok) this.set(g); this.keep(); }
  keep() { this.px = this.x; this.py = this.y; this.pz = this.z; this.pyaw = this.yaw; }
  set(g) { this.y = g.y; this.tp = g.tp; this.tr = g.tr; }
  /** 最近的硬东西。空格子里只看会动的 */
  hard(x, y, z, r, o) { const w = this.w; if (!w.trees.length || cvSolid(w, x, y, z, r)) return w.deepest(x, y, z, r, o); const T = w.trees; w.trees = CV_NONE; const q = w.deepest(x, y, z, r, o); w.trees = T; return q; }
  /** 四个轮子脚下：多高、前后左右斜多少；悬空、太高、掉进水、进屋、出围墙，都算不行。lite：只要高低，不管行不行 */
  wheels(x, y, z, yaw, lite) {
    const s = Math.sin(yaw), c = Math.cos(yaw), H = [], g = (this.g4 ||= { ok: true, y: 0, tp: 0, tr: 0 }); g.ok = true;
    for (const p of this.d.wp) { const X = x + p[0] * c + p[2] * s, Z = z - p[0] * s + p[2] * c, q = this.w.down(X, y + 0.9, Z, 2.4, this.hit); if (!q) { g.ok = false; H.push(y); continue; } if (q.y - y > CV_RULE.step || y - q.y > CV_RULE.drop || q.ny < 0.7) g.ok = false; H.push(cvCl(q.y, y - 0.6, y + 0.35)); }
    g.y = (H[0] + H[1] + H[2] + H[3]) / 4; const wp = this.d.wp, F = (H[0] + H[1]) / 2, B = (H[2] + H[3]) / 2; void wp; g.tp = (F - B) / this.L; g.tr = (H[0] + H[2] - H[1] - H[3]) / 2 / this.W; if (Math.abs(g.tp) > CV_RULE.slope && Math.abs(g.tp) > Math.abs(this.tp)) g.ok = false; if (!lite && g.ok && this.out(x, g.y, z, yaw)) g.ok = false; return g;
  }
  out(x, y, z, yaw, m = 0.12) { const s = Math.sin(yaw), c = Math.cos(yaw), w = this.wall; for (const lx of [-this.hw - m, this.hw + m]) for (const lz of [-this.bk - m, 0, this.f + m]) { const X = x + lx * c + lz * s, Z = z - lx * s + lz * c; if (this.no(X, y, Z, w)) return true; } return false; }
  no(X, y, Z, w = this.wall) { if (X < w[0] + 0.6 || X > w[2] - 0.6 || Z < w[1] + 0.6 || Z > w[3] - 0.6) return true; if (inPoly(X, Z, this.house)) return true; for (const q of this.waters) if (q.y > y - 0.7 && q.y < y + 0.7 && inPoly(X, Z, q.poly)) return true; return false; }
  /** 这样摆，车身碰到硬东西有多深。L 里记每一处：推开的方向、深浅、在车上哪儿 */
  touch(x, y, z, yaw, L) {
    const s = Math.sin(yaw), c = Math.cos(yaw), o = this.con; let m = 0; L.length = 0;
    for (const p of this.pts) {
      const X = x + p[0] * c + p[2] * s, Z = z - p[0] * s + p[2] * c, Y = y + p[1] + p[2] * this.tp + p[0] * this.tr, r = p[3]; o.inside = false; const q = this.hard(X, Y, Z, r, o); if (!q) continue; let dx = X - q.x, dz = Z - q.z; const dy = Y - q.y; let pen;
      if (q.inside) { dx = -dx; dz = -dz; const d = Math.hypot(dx, dz) || 1e-6; pen = d + r; dx /= d; dz /= d; } else { if (dy > r * 0.8) continue; const h = Math.hypot(dx, dz); pen = (dy > 0 ? r - dy * 1.25 : Math.sqrt(Math.max(0, r * r - dy * dy))) - h; if (pen <= 0) continue; if (h < 1e-3) { const k = this.v < 0 ? 1 : -1; dx = s * k; dz = c * k; } else { dx /= h; dz /= h; } }
      if (pen > m) m = pen; L.push([dx, dz, pen, X - x, Z - z]);
    }
    return m;
  }
  /** 顺着这个弯往前（后）开，多远会碰到东西 */
  look(turn, dir, far) {
    const K = this.kmax(Math.max(2, Math.abs(this.v))) * -turn, h = this.hw < 0.6 ? 0.42 : 0.55, e = dir > 0 ? this.f - this.r : -this.bk + this.r; let x = this.x, z = this.z, a = this.yaw, y = this.y, d = 0;
    while (d < far) {
      a += K * h * dir; x += Math.sin(a) * h * dir; z += Math.cos(a) * h * dir; d += h; const s = Math.sin(a), c = Math.cos(a), X = x + e * s, Z = z + e * c, g = this.w.down(X, y + 0.9, Z, 2.2, this.hit); if (!g || g.ny < 0.7 || g.y - y > CV_RULE.step || y - g.y > CV_RULE.drop || this.no(X + s * 0.3 * dir, g.y, Z + c * 0.3 * dir)) return d - h; y = g.y;
      for (const lx of [-this.hw + this.r - 0.06, 0, this.hw - this.r + 0.06]) { this.con.inside = false; const q = this.hard(X + lx * c, y + this.lo + 0.04, Z - lx * s, this.r + 0.02, this.con); if (q && y + this.lo + 0.04 - q.y < this.r * 0.8) return d - h; }
    }
    return far;
  }
  kmax(v) { return Math.min(1 / this.d.turn, CV_RULE.grip / Math.max(0.01, v * v)); }
  /** 前面最近的人还有多远（顺着弯看）；没有就 99 */
  ahead(dir) { const s = Math.sin(this.yaw), c = Math.cos(this.yaw), E = dir > 0 ? this.f : this.bk; let m = 99; for (const o of this.people) { if (o.ghost || Math.abs(o.y - this.y) > 1.4) continue; const dx = o.x - this.x, dz = o.z - this.z, lz = (dx * s + dz * c) * dir, lx = dx * c - dz * s - (this.kap * lz * lz) / 2; if (lz < E - 0.3 || lz > E + 9 || Math.abs(lx) > this.hw + 0.38) continue; m = Math.min(m, lz - E - 0.36); } return m; }
  /** 离车身最近的人有多远（负数就是压着了） */
  gap(x, z, yaw) { const s = Math.sin(yaw), c = Math.cos(yaw); let m = 99; for (const o of this.people) { if (o.ghost || o.y > this.y + 0.6 || o.y < this.y - 1.4) continue; const dx = o.x - x, dz = o.z - z, lx = Math.abs(dx * c - dz * s) - this.hw, l = dx * s + dz * c, lz = l > 0 ? l - this.f : -l - this.bk; m = Math.min(m, Math.hypot(Math.max(0, lx), Math.max(0, lz)) + Math.min(0, Math.max(lx, lz)) - 0.36); } return m; }
  /** 正开进哪个车位（大致摆正了的才算）。bl：离车位正中还有多远，顺着车头是正 */
  near() {
    if (this.got) { if (Math.hypot(this.x - this.got[0], this.z - this.got[2]) < 2.2) return null; this.got = null; } const s = Math.sin(this.yaw), c = Math.cos(this.yaw); let q = this.bay; const see = (q) => { const dx = q[0] - this.x, dz = q[2] - this.z; if (Math.abs(dx) > 4.6 || Math.abs(dz) > 4.6 || Math.abs(q[1] - this.y) > 0.6) return 9; const k = Math.abs(cvWrap((this.yaw - (q[5] * Math.PI) / 180) * 2)) / 2, l = dx * s + dz * c, w = dx * c - dz * s; if (k > 0.42 || Math.abs(w) > 0.95 || Math.abs(l) > 4.2) return 9; this.bl = l; this.bw = w; return Math.abs(w) + Math.abs(l) * 0.1; };
    if (q && see(q) < 9) return q; q = null; let m = 9; for (const p of CV.spots) { const k = see(p); if (k < m) { m = k; q = p; } } this.bay = q; if (q) see(q); return q;
  }
  /** 松手了，车头已经在车位里：慢慢滑到正中、摆正 */
  settle(q, dt) {
    if (Math.abs(this.bl) > 1.9) return false; const a = ((q[5] * Math.PI) / 180), e = cvWrap((a - this.yaw) * 2) / 2, d = Math.hypot(this.bl, this.bw), m = Math.max(d, Math.abs(e) * 1.6); if (m < 0.03 || (this.sl || 0) > 3.5) { this.got = q; this.bay = null; this.sl = 0; this.v = 0; this.st = 0; this.kap = 0; return false; }
    this.sl = (this.sl || 0) + dt; const sp = Math.min(1.5, 0.25 + m * 1.6), k = Math.min(1, (sp * dt) / m), v0 = this.v, x0 = this.x, z0 = this.z, s = Math.sin(this.yaw), c = Math.cos(this.yaw); const want = this.bl > 0 ? Math.min(sp, 1.5) : -Math.min(sp, 1.5); if (Math.abs(v0) > 1.6 || v0 * want < -0.05) { this.v += cvCl(want - v0, -9 * dt, 9 * dt); if (!this.go1(x0 + s * this.v * dt, z0 + c * this.v * dt, this.yaw)) this.v = 0; return true; }
    const ok = this.go1(x0 + (q[0] - x0) * k, z0 + (q[2] - z0) * k, cvWrap(this.yaw + e * k)); this.st *= 1 - 5 * dt; this.kap = 0; this.v = ((this.x - x0) * s + (this.z - z0) * c) / dt; if (!ok || Math.hypot(this.x - x0, this.z - z0) + Math.abs(e) * k < 2e-4) { this.got = q; this.bay = null; this.v = 0; this.sl = 0; } this.slide = true; return true;
  }
  /** 走一步。mx 右是正，my 上是正。会动的（门、别的车）先挑出近处的，这一步只看它们 */
  step(mx, my, dt = STEP) { const w = this.w, M = w.moving, N = (this.nb ||= []); N.length = 0; for (const m of M) if (Math.abs(m.cx - this.x) < m.r + 16 && Math.abs(m.cz - this.z) < m.r + 16) N.push(m); w.moving = N; try { this.step1(mx, my, dt); } finally { w.moving = M; } }
  step1(mx, my, dt) {
    this.keep(); const R = CV_RULE, d = this.d, box = this.box, was = box?.on; if (box) box.on = false; const mag = Math.min(1, Math.hypot(mx, my)); let go = 0, turn = 0; if (mag > 0.08) { turn = cvCl(mx * 1.1, -1, 1); go = my < -0.35 * mag ? -Math.max(0.5, mag) : my > 0.35 * mag ? Math.max(0.35, mag) : 0.5 * mag; }
    if (this.home > 0) { if (mag > 0.08 && this.rewind(dt)) { if (box) box.on = was; return; } this.home = 0; }
    if (this.auto) { if (mag < 0.08) this.auto = null; else { go = this.auto.go; turn = this.auto.turn; if ((this.auto.t -= dt) <= 0) this.auto = null; } } const dir = Math.abs(this.v) > 0.3 ? Math.sign(this.v) : Math.sign(go) || 1, act = go !== 0 || Math.abs(this.v) > 0.05; this.go = go;
    const bay = this.near(); if (bay && !go && Math.abs(this.v) < 2.6 && this.settle(bay, dt)) { if (box) box.on = was; return; } this.slide = false;
    if (!act) { this.v = 0; this.st += (0 - this.st) * Math.min(1, 6 * dt); this.kap = 0; this.stuck = 0; this.wait = 0; this.nudge = false; if (box) box.on = was; return; }
    // 帮忙转向：七条弯轮着看，一步看一条。直着走会撞，就往看得最远的那边偏
    let cap = 99; const D = this.soft, dn = D.length; if (dn) for (const b of D) { b.was = b.on; b.on = false; } if (this.assist) {
      const need = 1.3 + Math.abs(this.v) * 0.75, A = this.arcs, a0 = A[0]; if (this.adir !== dir) { this.adir = dir; for (const a of A) a.free = 9; } a0.free = this.ai % 2 ? a0.free : this.look(turn, dir, Math.min(9, need + 1)); if (a0.free < need) { const a = A[1 + ((this.ai >> 1) % 6)]; a.free = this.look(cvCl(turn + a.off, -1, 1), dir, Math.min(9, need + 1)); } this.ai++;
      let best = a0, k = Math.min(a0.free, need); if (a0.free < need) for (const a of A) { const q = Math.min(a.free, need) - Math.abs(a.off) * 0.55; if (q > k + 0.35 && a.free < 9.1) { k = q; best = a; } } else for (let i = 1; i < 7; i++) A[i].free = 9; this.bias += ((this.auto ? 0 : best.off) - this.bias) * Math.min(1, 7 * dt); this.pick = best; cap = Math.sqrt(2 * 7 * Math.max(0, Math.max(a0.free, best.free * 0.8) - 0.2)) + 0.7;
    } else this.bias = 0; if (dn) for (const b of D) b.on = b.was; if (this.gate < 90) cap = Math.min(cap, Math.sqrt(14 * Math.max(0, this.gate - 0.35)));
    const ah = this.ahead(dir), pc = ah < 0.3 ? 0 : Math.sqrt(2 * 6 * (ah - 0.3)); this.nudge = false; if (pc < cap) cap = pc; if (ah < 0.9 && go) { this.wait += dt; if (this.wait > 0.6 && ah > 0.04) { cap = Math.max(cap, 0.4); this.nudge = true; } if (this.wait > 0.6) this.nudge = true; } else this.wait = 0; // 有人：先停下，再慢慢挪，人那边自己会让开
    if (bay) { const e = this.bl * dir; cap = Math.min(cap, Math.max(1.5, e > 0 ? 0.9 + e * 1.9 : 0)); } const top = go > 0 ? d.speed * (1 - 0.42 * Math.abs(this.st) ** 2) : d.back; /* 弯打得越大，自己越慢，转得过来 */ let want = go * top; if (Math.abs(want) > cap) want = Math.sign(want) * cap; const down = Math.abs(want) < Math.abs(this.v) || want * this.v < 0, a = down ? (want * this.v < 0 || Math.abs(this.v) > cap ? R.brake : R.coast) : R.accel; if (down && Math.abs(this.v) > 5 && a === R.brake && !this.sk) { this.sk = true; this.ev.push(['brake', 1]); } if (Math.abs(this.v) < 2) this.sk = false; this.v += cvCl(want - this.v, -a * dt, a * dt);
    const st = cvCl(turn + this.bias, -1, 1); this.st += cvCl(st - this.st, -4.5 * dt, 4.5 * dt); this.kap = -this.st * this.kmax(this.v);
    // 走
    const yaw = cvWrap(this.yaw + this.kap * this.v * dt), dx = Math.sin(yaw) * this.v * dt, dz = Math.cos(yaw) * this.v * dt; let ok = this.go1(this.x + dx, this.z + dz, yaw), bump = this.bang; if (!ok && Math.abs(this.v) > 0.05) { ok = this.go1(this.x + dx * 0.4, this.z + dz * 0.4, this.yaw) || this.go1(this.x, this.z, yaw); bump = Math.max(bump, 0.7); }
    if (bump > 0.35) { const v = Math.abs(this.v); if (bump > 0.75 || !ok) { if (v > 1) this.ev.push(['bump', v]); this.v *= v > 1 ? -0.3 : 0; } else this.v *= 1 - 0.5 * bump * dt * 10; }
    // 顶住了走不动：自己往后退一点，换个方向再走
    const A0 = (this.sa ||= [this.x, this.z]); if (Math.hypot(this.x - A0[0], this.z - A0[1]) > 0.25) { A0[0] = this.x; A0[1] = this.z; this.stuck = 0; } /* 看有没有真的挪开；贴着墙来回抖不算走 */ if (go && ah > 0.9 && this.gate > 1.2 && !this.auto) { if ((this.stuck += dt) > (this.assist ? 0.6 : 1.2)) { const p = this.at; if (!p || Math.hypot(p[0] - this.x, p[1] - this.z) > 2.5) { this.at = [this.x, this.z]; this.tries = 0; } if (this.tries < 2) this.auto = this.way(dir); else { this.home = Math.min(8, 1.5 + this.tries); this.tries++; } this.stuck = 0; } } const R0 = this.road, l0 = R0.at(-1); if (!this.bad && !(this.old > 0.006) && (!l0 || Math.hypot(l0[0] - this.x, l0[1] - this.z) > 0.2)) { R0.push([this.x, this.z, this.yaw, this.y]); if (R0.length > 60) R0.shift(); }
    if (box) box.on = was;
  }
  home = 0; soft = []; gate = 99;
  /** 怎么都出不来：沿着自己开来的路慢慢倒回去（来的时候走得通，回去也一定走得通）。后面有人、有别的车就先等着 */
  rewind(dt) {
    let left = 1.6 * dt; const R = this.road; while (left > 1e-5 && R.length) { const p = R[R.length - 1], dx = p[0] - this.x, dz = p[1] - this.z, da = cvWrap(p[2] - this.yaw), d = Math.max(Math.hypot(dx, dz), Math.abs(da) * 0.8); if (d < 0.01) { R.pop(); continue; } const k = Math.min(1, left / d), x = this.x + dx * k, z = this.z + dz * k, a = cvWrap(this.yaw + da * k); if (this.gap(x, z, a) < 0.05 && this.gap(x, z, a) < this.gap(this.x, this.z, this.yaw)) break; if (this.cars(x, z, a) > 0.02) break; this.x = x; this.z = z; this.yaw = a; const g = this.wheels(x, this.y, z, a); this.y += cvCl((g.ok ? g.y : p[3]) - this.y, -0.05, 0.05); if (g.ok) { this.tp = g.tp; this.tr = g.tr; } left -= d * k; }
    const s = Math.hypot(this.x - this.px, this.z - this.pz); this.v = -Math.sign((this.px - this.x) * Math.sin(this.yaw) + (this.pz - this.z) * Math.cos(this.yaw)) * s / dt || 0; this.kap = 0; this.home -= Math.max(s, dt * 0.3); this.old = undefined; this.bad = false; if (this.home <= 0 || !R.length) { this.v = 0; this.home = 0; this.stuck = 0; } return true;
  }
  /** 只看会动的（别的车、关着的门）压进来多深 */
  cars(x, z, a) { const T = this.w.trees, L = (this.lc ||= []); this.w.trees = []; const m = this.touch(x, this.y, z, a, L); this.w.trees = T; return m; }
  /** 顶住了：前后各五条弯都看一遍，挑最空的那条走一小段；上回走过的那条先放一放 */
  way(dir) {
    const l = this.look(-1, dir, 4), r = this.look(1, dir, 4); if (Math.abs(l - r) > 0.4) this.side = l > r ? -1 : 1; else if (this.tries % 2) this.side = -this.side; this.tries++; let best = null, m = -1; for (const g of [-dir, dir]) for (const t of [-1, -0.5, 0, 0.5, 1]) { const f = this.look(t, g, 3.5), k = f + (g === -dir ? 0.6 : 0) + 0.5 * t * (g === -dir ? -this.side : this.side) - (this.was === g * 10 + t ? 1.2 : 0); if (f > 0.3 && k > m) { m = k; best = { t: 0.5 + f * 0.28, go: g * 0.8, turn: t }; } } best ||= { t: 0.8, go: -dir * 0.8, turn: -this.side }; this.was = Math.sign(best.go) * 10 + best.turn; return best;
  }
  /** 试着摆到那儿：碰到就顺着推开，推不开就不去 */
  go1(x, z, yaw) {
    const L = (this.list ||= []), x0 = this.x, z0 = this.z, s = Math.sin(yaw) * Math.sign(this.v || 1), c = Math.cos(yaw) * Math.sign(this.v || 1); this.bang = 0; let y = this.y, pen = 0;
    if (this.old === undefined || this.old > 0.02) this.old = this.touch(x0, y, z0, this.yaw, L); const old = this.old;
    for (let k = 0; k < 5; k++) { pen = this.touch(x, y, z, yaw, L); if (pen < 0.004) break; let px = 0, pz = 0, tq = 0, w = 0; for (const q of L) { const e = q[2]; px += q[0] * e; pz += q[1] * e; tq += (q[4] * q[0] - q[3] * q[1]) * e; w += e; this.bang = Math.max(this.bang, -(q[0] * s + q[1] * c)); } const m = Math.min(pen, 0.12) * 1.02; const l = Math.hypot(px, pz); if (l > 1e-6) { x += (px / l) * m; z += (pz / l) * m; } yaw = cvWrap(yaw + cvCl((tq / w) * m * 0.35, -0.03, 0.03)); }
    if (pen > 0.02 && pen > old - 1e-4) { this.why = '墙'; return false; } const g0 = this.gap(x0, z0, this.yaw), g1 = this.gap(x, z, yaw); if (g1 < 0.02 && g1 < g0 - 1e-4) { this.why = '人'; return false; } const g = this.wheels(x, y, z, yaw); if (!g.ok && !this.bad) { this.why = '地'; return false; } if (g.ok && Math.abs(g.y - y) + Math.abs(g.tp - this.tp) + Math.abs(g.tr - this.tr) > 0.003) { const a = this.tp, b = this.tr; this.tp = g.tp; this.tr = g.tr; const p2 = this.touch(x, g.y, z, yaw, L); if (p2 > 0.02 && p2 > old - 1e-4) { this.tp = a; this.tr = b; this.why = '墙'; return false; } pen = p2; } this.bad = !g.ok; this.old = pen; this.x = x; this.z = z; this.yaw = yaw; if (g.ok) this.set(g); return true;
  }
}

/** 碰撞里要是带着这四辆车自己（停在车位上的样子），先拿掉，不然车一出生就卡在自己身上 */
export function cvClear(col, cars = CV.cars) {
  let n = 0; for (const t of col.trees) { const g = t.geometry, I = g.index.array, P = g.attributes.position.array; let far = -1; for (const d of cars) { const [hx, hy, hz, a0] = d.home, a = (a0 * Math.PI) / 180, s = Math.sin(a), c = Math.cos(a), b = d.box, inn = (v) => { const dx = P[v * 3] - hx, dy = P[v * 3 + 1] - hy, dz = P[v * 3 + 2] - hz; if (Math.abs(dx) > 3.2 || Math.abs(dz) > 3.2) return false; const lx = dx * c - dz * s, lz = dx * s + dz * c; return lx > b[0] - 0.12 && lx < b[3] + 0.12 && lz > b[2] - 0.12 && lz < b[5] + 0.12 && dy > -0.06 && dy < b[4] + 0.15; };
    for (let i = 0; i < I.length; i += 3) { if (!inn(I[i]) || !inn(I[i + 1]) || !inn(I[i + 2])) { if (far < 0) far = I[i]; continue; } if (Math.max(P[I[i] * 3 + 1], P[I[i + 1] * 3 + 1], P[I[i + 2] * 3 + 1]) < hy + 0.07) continue; I[i] = I[i + 1] = I[i + 2] = far < 0 ? 0 : far; n++; } } }
  return n;
}

const CV_PANE = new THREE.MeshLambertMaterial({ name: '车窗', color: 0xbfdcE6, transparent: true, opacity: 0.22, side: THREE.DoubleSide, depthWrite: false }); // 四辆车共用一张透明的皮

/** 一只手臂够到方向盘上：肩、肘、手三根骨头（算法照 手拉手.js 的 Arm） */
class CvArm {
  constructor(av, s) { this.s = s; this.av = av; this.up = av.b[`upperarm_${s}`]; this.lo = av.b[`lowerarm_${s}`]; this.ha = av.b[`hand_${s}`]; this.palm = av.b[`sock_hand${s}`] || this.ha; this.ok = !!(this.up && this.lo && this.ha); this.L = [this.up, this.lo, this.ha]; this.k = null; }
  undo() { if (this.k) { this.L.forEach((b, i) => { b.quaternion.copy(this.k[i][0]); b.position.copy(this.k[i][1]); }); this.k = null; } }
  at(o, v) { return v.setFromMatrixPosition(o.matrixWorld); }
  swing(b, from, to) { cvQ.setFromUnitVectors(from.normalize(), to.normalize()); b.parent.matrixWorld.decompose(cvP, cvW, cvZ); /* 上面刚算好过，不用再从头往上算一遍 */ cvR.copy(cvW).invert(); b.quaternion.premultiply(cvR.multiply(cvQ).multiply(cvW)); b.updateWorldMatrix(false, true); }
  to(T, q) {
    if (!this.k) this.k = this.L.map((b) => [b.quaternion.clone(), b.position.clone()]); this.up.updateWorldMatrix(true, true); const S0 = this.at(this.up, cvA); let la = this.at(this.lo, cvB).distanceTo(S0), lb = this.at(this.palm, cvC).distanceTo(cvB); const D0 = T.distanceTo(S0), k = Math.min(1.45, D0 / ((la + lb) * 0.985));
    if (k > 1) { this.lo.position.multiplyScalar(k); this.ha.position.multiplyScalar(k); this.up.updateWorldMatrix(true, true); la = this.at(this.lo, cvB).distanceTo(S0); lb = this.at(this.palm, cvC).distanceTo(cvB); } const D = Math.min(Math.max(D0, Math.abs(la - lb) + 0.01), (la + lb) * 0.999), n = cvD.copy(T).sub(S0).normalize(), e = cvE.set(this.s === 'L' ? 0.6 : -0.6, -0.8, -0.1).applyQuaternion(q); e.addScaledVector(n, -e.dot(n)); if (e.lengthSq() < 1e-4) e.set(0, -1, 0); e.normalize();
    const c = cvCl((la * la + D * D - lb * lb) / (2 * la * D), -1, 1), s = Math.sqrt(1 - c * c), el = cvF.copy(S0).addScaledVector(n, c * la).addScaledVector(e, s * la), end = cvS.copy(S0).addScaledVector(n, D), s0 = S0.clone(), p = end.clone(); this.swing(this.up, this.at(this.lo, cvB).sub(s0), el.sub(s0)); for (let i = 0; i < 2; i++) { const l = this.at(this.lo, cvB).clone(); this.swing(this.lo, this.at(this.palm, cvC).sub(l), cvD.copy(p).sub(l)); }
  }
}

/** 一辆车在画面上、在网上的样子 */
class CvUnit {
  constructor(d, g) { this.d = d; this.no = d.no; this.car = new CvCar(d, g.col, { waters: g.meta?.waters || g.body.waters || [] }); this.home = { x: this.car.x, y: this.car.y, z: this.car.z, yaw: this.car.yaw }; this.base = { ...this.home }; this.X = { ...this.home, tp: this.car.tp, tr: this.car.tr }; this.e = [0, 0, 0, 0]; this.v = 0; this.kap = 0; this.spin = 0; this.str = 0; this.src = '停'; this.who = 255; this.lock = true; this.since = 0; this.pos = null; this.honk = 0; this.seats = []; this.on = false; this.stamp = -1; this.spot = null; this.still = 0; this.trip = 0; this.parts = null; this.vx = this.vz = 0; this.away = false; const b = d.box; this.box = new MovingBox('车' + d.no, 0, 0, 1, 0, d.box[3], (b[5] - b[2]) / 2, 0); this.box.noCam = true; this.box.on = false; this.car.box = this.box; }
}

export function driveMod() { return new Drive(); }
export class Drive {
  constructor() { this.assist = true; this.units = []; this.stamp = 0; this.last = 0; this.arms = new Map(); this.heard = []; this.dt = 1 / 60; }
  init(g) {
    this.g = g; g.drive = this; this.net = g.net; const T = (this.T = g.toys), K = g.world?.keepNames; this.cleared = 0; // 新包里的轮子、方向盘要单独留着
    for (const d of CV.cars) { if (K) for (const n of [d.node, ...d.wheel, d.steer]) { K.add(n); K.add(cvName(n)); } const u = new CvUnit(d, g); this.units.push(u); g.col.addMoving(u.box); this.seats(u); this.boxAt(u); }
    this.by = new Map(this.units.map((u) => [u.no, u])); g.net.watch.push((k, o) => this.changed(k, o)); g.world?.hooks?.push(() => this.bind()); this.bind();
    if (T) { const me = this, leave = T.leave; T.leave = function (q) { me.before(q); return leave.call(this, q); }; } if (g.hud?.tip) { const H = g.hud, tip = H.tip; H.tip = function (t) { return tip.call(this, t === '下来' && T?.sit?.kind === 'car' ? '下车' : t); }; }
    if (typeof document !== 'undefined' && document.head) { const s = (this.css = document.createElement('style')); s.textContent = '.g-hud.sit.cv-on .g-btns .v{display:block}'; document.head.append(s); } // 坐着时「扑」会藏起来，开车的人要留着它当喇叭
    this.bye = () => { const u = this.mine(); if (u && this.net.on) { this.tell(u); this.net.objOp(u.no, OP.FREE); } }; if (typeof addEventListener === 'function') addEventListener('pagehide', this.bye); for (const u of this.units) this.sync(u);
  }
  // ---------- 位子 ----------
  seats(u) {
    const T = this.T, d = u.d; if (!T?.seat) return; d.seats.forEach((t, i) => {
      const l = i ? new THREE.Vector3(t.l[0], t.l[1] - cvSit, t.l[2]) : this.l0(u), center = new THREE.Vector3(); const s = T.seat({ id: d.no + i, kind: 'car', cc: d.no, seatN: i, label: d.prompt, scale: 1, reach: 2, far: 9, center, cam: { dist: d.seats.length > 1 ? 7.4 : 5.6, pitch: 0.3 }, act: () => 'sit', zone: (b) => this.zone(u, s, b), pose: (p, q) => { this.now(u); this.put(u, l, p); this.turn(u, q); }, exit: () => this.exit(u, i) }); u.seats.push(s);
    });
  }
  own(id) { return this.net.objs.get(id)?.owner ?? 255; }
  /** 站在车边、车停着，才给上；一次只给一个位子：驾驶位先，再往后排 */
  zone(u, s, b) { if (!u.on || Math.abs(u.v) > CV_RULE.moving || Math.abs(b.y - u.X.y) > 1.2) return 9; const d = this.off(u, b.x, b.z); if (d > CV_RULE.near) return 9; const L = u.seats, own = this.own(s.id); if (own === 255 && L.find((q) => this.own(q.id) === 255) !== s) return 9; return Math.min(0.99, (Math.max(0, d) / CV_RULE.near) * 0.9 + 0.05); }
  /** 离车身多远 */
  off(u, x, z) { const X = u.X, dx = x - X.x, dz = z - X.z, s = Math.sin(X.yaw), c = Math.cos(X.yaw), b = u.d.box, lx = dx * c - dz * s, lz = dx * s + dz * c; return Math.hypot(Math.max(0, Math.abs(lx) - b[3]), Math.max(0, lz - b[5], b[2] - lz)); }
  put(u, l, p) { const X = u.X, s = Math.sin(X.yaw), c = Math.cos(X.yaw), y = l.y + l.z * X.tp + l.x * X.tr; return p.set(X.x + l.x * c + l.z * s, X.y + y, X.z - l.x * s + l.z * c); }
  turn(u, q) { return q.setFromEuler(cvU.set(-Math.atan(u.X.tp), u.X.yaw, Math.atan(u.X.tr), 'YXZ')); }
  /** 下车站哪：自己那边、另一边、车后、车前；要站得下、中间没隔着墙、不在水里 */
  exit(u, i) {
    const X = u.X, C = this.g.col, b = u.d.box, t = u.d.seats[i], side = Math.sign(t.out[0] - t.l[0]) || 1, w = b[3] + 0.5, was = u.box.on; let r = null; for (const [lx, lz] of [[side * w, t.l[2]], [-side * w, t.l[2]], [side * w, t.l[2] - 0.9], [-side * w, t.l[2] - 0.9], [side * w, t.l[2] + 0.9], [-side * w, t.l[2] + 0.9], [0, b[2] - 0.5], [0, b[5] + 0.5], [side * (w + 0.7), t.l[2]], [-side * (w + 0.7), t.l[2]]]) {
      this.put(u, cvA.set(lx, 0, lz), cvB); const h = C.down(cvB.x, X.y + 1.1, cvB.z, 2.2); if (!h || h.ny < 0.8 || Math.abs(h.y - X.y) > 0.5) continue; const y = h.y; if ([0.42, 0.74].some((k) => C.deepest(cvB.x, y + k, cvB.z, 0.35)) || u.car.no(cvB.x, y, cvB.z)) continue; if (this.g.body.others.some((o) => !o.ghost && Math.hypot(o.x - cvB.x, o.z - cvB.z) < 0.6 && Math.abs(o.y - y) < 1)) continue;
      u.box.on = false; this.put(u, cvC.set(0, 0.75, lz), cvD); cvE.set(cvB.x, y + 0.75, cvB.z).sub(cvD); const L = cvE.length(), free = C.ray(cvD, cvE.divideScalar(L), L, false) > L - 0.05; u.box.on = was; if (!free) continue; r = [cvB.x, y, cvB.z, X.yaw]; break;
    }
    if (r) return r; this.put(u, cvA.set(side * w, 0, t.l[2]), cvB); return [cvB.x, X.y, cvB.z, X.yaw];
  }
  /** 我握着方向盘的那辆 */
  mine() { const s = this.T?.sit; return s?.kind === 'car' && s.seatN === 0 ? this.by.get(s.cc) : null; }
  in() { const s = this.T?.sit; return s?.kind === 'car' ? this.by.get(s.cc) : null; }
  before(quiet) { const u = this.mine(); if (!u) return; const c = u.car; c.v = 0; c.keep(); u.base = { x: c.x, y: c.y, z: c.z, yaw: c.yaw }; if (!quiet) this.tell(u); }
  // ---------- 网上 ----------
  tell(u, val) { const c = u.car, o = this.net.objs.get(u.no); u.told = cvNow(); u.toldAt = [c.x, c.z, c.yaw]; this.net.objOp(u.no, OP.SET, val ?? o?.val ?? 0, [c.x, c.y, c.z, c.yaw]); }
  sync(u) { const o = this.net.objs.get(u.no); u.who = o?.owner ?? 255; u.lock = true; u.honk = o?.val || 0; if (o?.pos) { u.pos = o.pos; u.base = { x: o.pos[0], y: o.pos[1], z: o.pos[2], yaw: o.pos[3] }; } else if (this.mine() !== u) u.base = { ...u.home }; u.src = ''; }
  changed(k, o) {
    if (k === '同步') { for (const u of this.units) this.sync(u); this.shift = null; return; } if (!o) return; const T = this.T, u = this.units.find((q) => o.id >= q.no && o.id < q.no + q.d.cnt); if (!u) return; const me = this.net.slot, n = o.id - u.no;
    if (this.want && o.id === this.want.id) { const s = this.want; this.want = null; if (o.owner !== me && T && !T.sit && !T.want) { const f = u.seats.find((q) => this.own(q.id) === 255); if (f) { const b = this.g.body; T.from = { id: f.id, at: [b.x, b.y, b.z, b.yaw] }; T.want = f; this.want = f; this.net.objOp(f.id, OP.CLAIM); this.g.hud?.toast?.(s.seatN ? '往旁边坐一个' : '有人开车啦，你坐旁边'); } } } // 一起抢：没抢到的自动坐旁边
    if (this.shift && o.id === this.shift.to.id) { const { to, from } = this.shift; this.shift = null; if (o.owner === me && T.sit === from) { T.sit = to; this.net.objOp(from.id, OP.FREE); this.take(u); this.g.hud?.toast?.('换你开车啦！', 2600); } }
    if (u.on && o.owner !== (u.had ||= {})[n]) { if (u.had[n] !== undefined || o.owner !== 255) this.snd('汽车关门', this.in() === u ? null : u, 0.7); u.had[n] = o.owner; } if (n) return; const was = u.who; u.who = o.owner;
    if (o.owner !== 255 && o.val && o.val !== u.honk) this.beep(u); u.honk = o.val || 0;
    if (was !== o.owner) { u.since = cvNow(); u.lock = false; if (o.owner === 255 && was !== me) { const L = this.lastOf(was, u), p = o.pos, far = L && (!p || Math.hypot(L.x - p[0], L.z - p[2]) > 0.4); u.base = far ? L : p ? { x: p[0], y: p[1], z: p[2], yaw: p[3] } : { ...u.X }; if (far && this.first()) { Object.assign(u.car, u.base); this.tell(u, 0); } u.pos = o.pos; return; } if (o.owner === me) this.take(u); }
    if (o.pos && (!u.pos || o.pos.some((v, i) => Math.abs(v - u.pos[i]) > 0.002))) { u.pos = o.pos; if (o.owner === 255) u.base = { x: o.pos[0], y: o.pos[1], z: o.pos[2], yaw: o.pos[3] }; }
  }
  /** 司机最后报的车在哪 */
  lastOf(slot, u) { const q = this.net.who.get(slot)?.track?.q?.at?.(-1); if (!q || q.st !== S.HELD) return null; const p = this.back(u, q); return Math.hypot(p.x - u.X.x, p.z - u.X.z) < 25 ? { ...p, y: u.X.y } : null; }
  first() { const me = this.net.slot; for (const [s, o] of this.net.who) if (s < me && !o.off) return false; return true; }
  /** 从司机坐的地方倒推车在哪 */
  back(u, m) { const l = u.seats[0] ? this.l0(u) : cvA.set(0, 0, 0), s = Math.sin(m.yaw), c = Math.cos(m.yaw); return { x: m.x - l.x * c - l.z * s, y: m.y - l.y, z: m.z + l.x * s - l.z * c, yaw: m.yaw }; }
  l0(u) { if (!u.l0) { const w = u.d.sp, l = u.d.seats[0].l; u.l0 = new THREE.Vector3(l[0], l[1] - cvSit, l[2] + cvCl(w[2] - l[2] - 0.17, 0, 0.3)); /* 往前坐一点，手才够得着盘 */ } return u.l0; }
  /** 接过方向盘：车从现在看到的地方开 */
  take(u) { const X = u.X; u.car.place(X.x, X.y, X.z, X.yaw); u.toldAt = null; u.car.assist = this.assist; }
  // ---------- 每帧：先定车在哪 ----------
  now(u) { if (u.stamp === this.stamp) return; u.stamp = this.stamp; this.locate(u, this.dt); }
  /** 司机的轨迹再往前推这一帧（和 联网.js 的 Track.step 一样算，不改它的数） */
  peek(o, dt) {
    const t = o?.track; if (!t?.q?.length || !t.at) return null; const n = this.net.net?.now?.() ?? this.net.clock(), goal = n - t.delay; let p = t.play; if (p == null || Math.abs(goal - p) > 1200) p = goal; else p += dt * 1000 * (1 + cvCl((goal - p - dt * 1000) / 350, -0.3, 0.4)); let i = t.q.length - 1; while (i > 0 && ((t.q[i].t - p) | 0) > 0) i--; if (t.q[i].st !== S.HELD) return null; const b = t.q[i + 1], m = b && b.st !== S.HELD ? { ...t.q[i], vx: 0, vz: 0 } : t.at(p), k = Math.exp(-9 * dt); if (t.ey !== undefined && t.step && !(b && b.st !== S.HELD)) { const c = Object.assign(Object.create(Object.getPrototypeOf(t)), t); for (const f of ['q', 'lat', 'need', 'e', 'v']) c[f] = [...t[f]]; const r = c.step(dt, n); return r && r.st === S.HELD ? { x: r.x, y: r.y, z: r.z, yaw: r.yaw, vx: r.vx, vz: r.vz } : null; } return { x: m.x + t.e[0] * k, y: m.y, z: m.z + t.e[2] * k, yaw: m.yaw + (t.ey ?? t.e[3]) * k, vx: m.vx, vz: m.vz };
  }
  idle(u) { let last = null; const T = this.net.clock(); for (const s of u.seats) { const o = this.net.objs.get(s.id); if (!o) continue; if (o.owner !== 255) return -1; const a = (T - o.t) | 0; if (last === null || a < last) last = a; } return last === null ? 1e9 : last / 1000; }
  locate(u, dt) {
    const X = u.X, me = this.net.slot, ox = X.x, oz = X.z, oyaw = X.yaw; let src = '停', to = u.base, vx = 0, vz = 0;
    if (this.mine() === u && this.own(u.no) === me) { const c = u.car, k = cvCl((this.g.acc ?? 0) / STEP, 0, 1), f = this.g.acc === undefined ? 1 : k; src = '我'; to = { x: c.px + (c.x - c.px) * f, y: c.py + (c.y - c.py) * f, z: c.pz + (c.z - c.pz) * f, yaw: c.pyaw + cvWrap(c.yaw - c.pyaw) * f }; vx = Math.sin(c.yaw) * c.v; vz = Math.cos(c.yaw) * c.v; u.base = { x: c.x, y: c.y, z: c.z, yaw: c.yaw }; }
    else if (u.who !== 255 && u.who !== me) { const o = this.net.who.get(u.who), m = this.peek(o, dt); if (m) { const p = this.back(u, m); if (!u.lock && (Math.hypot(p.x - u.base.x, p.z - u.base.z) < 0.35 || cvNow() - u.since > 1500)) u.lock = true; if (u.lock) { src = '他' + u.who; to = p; if (!o.off && !o.lost) { vx = m.vx; vz = m.vz; } u.base = { x: p.x, y: X.y, z: p.z, yaw: p.yaw }; } } }
    else if (u.away || Math.hypot(u.base.x - u.home.x, u.base.z - u.home.z) > 0.05 || Math.abs(cvWrap(u.base.yaw - u.home.yaw)) > 0.02) { if (this.idle(u) > CV_RULE.idle && this.freeHome(u)) { u.base = { ...u.home }; u.src = ''; u.e.fill(0); Object.assign(X, u.home, { tp: 0, tr: 0 }); u.car.place(X.x, X.y, X.z, X.yaw); to = u.base; } }
    // 司机报的地方信不信得过，坐车的自己查：出了围墙、离地一米以上、在屋里、在高处（车开得到的地最高 1.2 米），车就停在上一个好地方。挪动要记账：每秒补 11 米（车最快每秒 9 米），平时只攒 8 米；听不见司机了才接着攒，最多 30 米（网卡三秒，追上来也够）。小步连着跳、来回跳都不够扣。错的时间攒着算，对一下不清零，攒够 0.8 秒我就下车，下在车旁边
    // 只是穿过屋角的，多等一会儿（2.5 秒）：网卡时两点连成直线也会这样，不怪司机
    if (src === '我') { u.badT = u.bads = 0; u.paid = null; } else { const rid = this.mine() !== u && (this.in() === u ? !!(u.rode = cvNow()) : cvNow() - (u.rode ?? -1e9) < 400); /* 刚下来那一下也算，不然人还没站稳车就跑了，会下到老远 */ const t = cvNow(), gap = (t - (u.payT ?? t)) / 1000, A = (u.paid ||= { x: ox, y: X.y, z: oz }), go = Math.hypot(to.x - A.x, to.y - A.y, to.z - A.z) /* 从上回认下的地方量；X 还带着慢慢收的偏差，从它量会重复扣 */, no = this.cant(u, to); u.payT = t; if (!rid) { u.pay = CV_RULE.small; u.bads = 0; } const has = Math.max(u.pay + gap * CV_RULE.gain, gap * 12), top = go < 0.02 && cvNow() - (this.net.who.get(u.who)?.hear ?? 0) > 600 ? CV_RULE.pay : Math.max(CV_RULE.small, u.pay), far = rid && go > has; /* gap：自己这边卡了一下、切走过，照真过了多久算 */ u.pay = Math.min(top, far ? has : has - go); if (no || far) { u.badT ||= t; u.bads += Math.min(gap, 0.25) * 1000 * (no === 1 && !far ? CV_RULE.bad / CV_RULE.slow : 1); to = u.base = { x: ox, y: X.y, z: oz, yaw: oyaw }; src = '停'; vx = vz = 0; u.e.fill(0); if (this.in() === u && rid && u.bads > CV_RULE.bad) this.out = u; } else { u.badT = 0; u.bads = Math.max(0, u.bads - gap * 1000 * CV_RULE.calm); /* 好好开着，慢慢消：好司机偶尔网抖一下，不会越攒越多 */ } A.x = to.x; A.y = to.y; A.z = to.z; }
    if (src !== u.src) { const d = Math.hypot(ox - to.x, oz - to.z); if (u.src !== '' && d < 5) { u.e[0] = ox - to.x; u.e[2] = oz - to.z; u.e[3] = cvWrap(oyaw - to.yaw); } else u.e.fill(0); u.src = src; if (d >= 5 || u.stampY === undefined) { X.y = to.y; u.stampY = 1; } }
    const k = Math.exp(-8 * dt); u.e[0] *= k; u.e[2] *= k; u.e[3] *= k; X.x = to.x + u.e[0]; X.z = to.z + u.e[2]; X.yaw = cvWrap(to.yaw + u.e[3]);
    // 车身高低、斜不斜：各台照自己脚下的地算，慢慢跟
    const mv = Math.hypot(X.x - ox, X.z - oz); if (mv > 1e-4 || src !== '停' || !u.flat) { const on = u.box.on; u.box.on = false; const c = u.car, g = src === '我' ? { y: to.y, tp: c.tp, tr: c.tr } : this.floor(u, Math.abs(X.y - to.y) > 1.5 ? to.y : X.y), a = 1 - Math.exp(-15 * dt); u.box.on = on; X.y += (g.y - X.y) * a; X.tp += (g.tp - X.tp) * a; X.tr += (g.tr - X.tr) * a; u.flat = src === '停' && Math.abs(g.y - X.y) < 0.001 && Math.abs(g.tp - X.tp) < 0.001; }
    const s = Math.sin(X.yaw), c = Math.cos(X.yaw), ds = (X.x - ox) * s + (X.z - oz) * c; u.v = src === '停' ? 0 : vx * s + vz * c; u.vx = vx; u.vz = vz; if (Math.abs(ds) < 2) { u.spin += ds / u.d.wr; u.trip += Math.abs(ds); } const w = src === '我' ? u.car.kap : Math.abs(ds) > 0.004 ? cvCl(cvWrap(X.yaw - oyaw) / ds, -1 / u.d.turn, 1 / u.d.turn) : u.kap * Math.exp(-3 * dt); u.kap += (w - u.kap) * (1 - Math.exp(-12 * dt)); u.str = src === '我' ? cvCl(Math.atan(u.car.kap * u.car.L), -0.55, 0.55) * 0.5 - u.car.st * 0.24 : cvCl(Math.atan(u.kap * u.car.L), -0.55, 0.55);
    u.away = Math.hypot(X.x - u.home.x, X.z - u.home.z) > 0.3; this.boxAt(u); for (let i = 0; i < u.seats.length; i++) { const l = u.d.seats[i].l; this.put(u, cvA.set(l[0], l[1], l[2]), u.seats[i].center); }
  }
  /** 车在这儿行不行。0 行；1 在屋里；2 出围墙、离地一米以上、比车开得到的地高 */
  cant(u, p) { const h = okAt(this.g, p.x, p.y, p.z, 1.1, 2.1) && this.g.col.down(p.x, p.y + 1.1, p.z, 2.1); return !h || h.y > CV_RULE.high ? 2 : inPoly(p.x, p.z, u.car.house) ? 1 : 0; }
  /** 车脚下的地：走开 0.15 米（离得远的 0.4 米）才再探一次 */
  floor(u, y) { const X = u.X, G = (u.fl ||= { x: 1e9, z: 0, yaw: 0, y: 0, tp: 0, tr: 0, src: '' }), p = this.g.world?.camera?.position, d = p && Math.hypot(p.x - X.x, p.z - X.z) > 25 ? 0.4 : 0.15; if (G.src === u.src && u.src !== '停' && Math.abs(X.x - G.x) + Math.abs(X.z - G.z) < d && Math.abs(cvWrap(X.yaw - G.yaw)) < 0.08 && Math.abs(X.y - G.y) < 0.5) return G; const g = u.car.wheels(X.x, y, X.z, X.yaw, true); G.x = X.x; G.z = X.z; G.yaw = X.yaw; G.y = g.y; G.tp = g.tp; G.tr = g.tr; G.src = u.src; return G; }
  boxAt(u) { const X = u.X, b = u.d.box, o = u.box, m = (b[2] + b[5]) / 2, s = Math.sin(X.yaw), c = Math.cos(X.yaw); o.set(X.x + m * s, X.y - 0.1, X.y + Math.min(b[4], b[4] > 2 ? b[4] : 0.95), X.z + m * c, b[3], (b[5] - b[2]) / 2, -X.yaw); o.vx = u.vx; o.vz = u.vz; o.vy = 0; o.on = u.on; }
  /** 原来的位子空着吗（别的车没占着、没有人站在里面） */
  freeHome(u) { const h = u.home, r = u.d.box[5]; for (const q of this.units) if (q !== u && Math.hypot(q.X.x - h.x, q.X.z - h.z) < 1.6 + r * 0.6) return false; const b = this.g.body, P = [b, ...b.others]; return !P.some((p) => !p.ghost && p.st !== S.HELD && Math.hypot(p.x - h.x, p.z - h.z) < r + 0.4 && Math.abs(p.y - h.y) < 2); }
  // ---------- 手柄 ----------
  input(I, inp) {
    this.stamp++; const t = this.g.last || cvNow(); this.dt = cvCl((t - (this.last || t)) / 1000, 0.001, 0.25) || 1 / 60; this.last = t; for (const a of this.arms.values()) a.undo(); const T = this.T, w = T?.want; if (w?.kind === 'car') this.want = w; void I;
    const u = this.mine(); if (u) { if (inp.dive && cvNow() - (this.hT || -1e9) > CV_RULE.honk) { this.hT = cvNow(); const v = ((this.net.objs.get(u.no)?.val || 0) % 250) + 1; this.tell(u, v); } } if (this.in()) inp.dive = inp.roll = inp.jump = inp.jumpHeld = false;
  }
  step(dt, inp) {
    const T = this.T, b = this.g.body, u = this.mine(); if (this.in()) T.from = null; // 车开走了，下车不回原来那儿
    if (this.out) { const o = this.out; this.out = null; if (this.in() === o && !u) { T.leave(); this.g.hud?.toast?.('车停下啦，先下来走走', 3200); } }
    if (u && this.own(u.no) === this.net.slot) { const c = u.car; if (this.drv !== u) { this.drv = u; if (Math.hypot(c.x - u.X.x, c.z - u.X.z) > 0.02 || Math.abs(cvWrap(c.yaw - u.X.yaw)) > 0.01) this.take(u); this.empty(u); this.hello(); } c.assist = this.assist; c.people = b.others; const rest = !c.v; c.step(inp.mx || 0, inp.my || 0, dt); const n = c.nudge && Math.abs(c.v) < 0.45 ? 0.45 * Math.sign(c.go || 1) : c.v; b.vx = Math.sin(c.yaw) * n; b.vz = Math.cos(c.yaw) * n; b.vy = 0; for (const [k, v] of c.ev.splice(0)) { if (k === 'bump') { this.snd('咚', null, cvCl(v / 7, 0.3, 1)); if (this.g.cam) this.g.cam.shake = 0.1; } else this.snd('汽车刹车', null, 0.5); }
      const at = u.toldAt, far = !at || Math.hypot(at[0] - c.x, at[1] - c.z) > 0.05 || Math.abs(cvWrap(at[2] - c.yaw)) > 0.02; if (far && ((!c.v && !rest) || cvNow() - (u.told || -1e9) > CV_RULE.send)) this.tell(u); }
    else this.drv = null; if (b.st !== S.HELD) this.aside(b, dt); this.next();
  }
  /** 开车要两只手：抱着的东西先放到车旁边。坐后面的人不用放 */
  empty(u) { const h = this.g.hands; if (!h?.what?.() || !h.drop) return; const e = this.exit(u, 0), L = [this.g.view, this.g.body].filter(Boolean), k = L.map((o) => [o.x, o.y, o.z, o.yaw]); for (const o of L) [o.x, o.y, o.z, o.yaw] = e; try { h.drop(); } finally { L.forEach((o, i) => ([o.x, o.y, o.z, o.yaw] = k[i])); } }
  hello() { const t = this.g.input?.touch; this.g.hud?.toast?.(t ? '往上推就走，往下推倒车' : 'W 往前走，S 倒车，C 按喇叭', 3600); }
  /** 有车慢慢开过来，我站在它前面：往旁边让，不翻 */
  aside(b, dt) {
    for (const u of this.units) { if (!u.on || Math.abs(u.v) < 0.12 || Math.abs(b.y - u.X.y) > 1.2) continue; const X = u.X, s = Math.sin(X.yaw), c = Math.cos(X.yaw), dx = b.x - X.x, dz = b.z - X.z, k = Math.sign(u.v), lx = dx * c - dz * s, lz = (dx * s + dz * c) * k, E = k > 0 ? u.d.box[5] : -u.d.box[2], hw = u.d.box[3] + 0.5; if (Math.abs(lx) > hw || lz < -(u.d.box[5] - u.d.box[2]) + E - 0.3 || lz > E + 0.75 + Math.abs(u.v) * 0.45) continue;
      const v = 1.5 + Math.min(2, Math.abs(u.v) * 0.4); for (const q of [Math.sign(lx) || 1, -(Math.sign(lx) || 1)]) { const nx = b.x + c * q * v * dt, nz = b.z - s * q * v * dt; if (this.g.col.deepest(nx + c * q * 0.06, b.y + 0.62, nz - s * q * 0.06, 0.34)) continue; b.x = nx; b.z = nz; break; } }
  }
  /** 司机走了、掉线了：坐得最靠前的那位自动接过方向盘 */
  next() { const T = this.T, s = T?.sit, u = s?.kind === 'car' ? this.by.get(s.cc) : null; if (!u || !s.seatN || this.shift || T.want) return; if (this.own(u.no) !== 255) return; if (cvNow() - u.since < 700 || cvNow() - (this.shT || -1e9) < 1500) return; for (let i = 1; i < s.seatN; i++) if (this.own(u.no + i) !== 255) return; this.shT = cvNow(); this.shift = { to: u.seats[0], from: s }; this.net.objOp(u.no, OP.CLAIM); }
  view(m) { for (const u of this.units) this.now(u); const u = this.in(); if (u && !this.mine()) { const b = this.g.body; b.vx = b.vz = b.vy = 0; } void m; }
  // ---------- 画 ----------
  /** 包下来了：把车身、轮子、方向盘认下来。原点不在件上也行，都照停在原位时的样子算 */
  bind() {
    const W = this.g.world, L = W?.movers || []; if (!L.length || L.length === this.nM) return; this.nM = L.length; for (const u of this.units) { const n = cvName(u.d.node); let m = null; for (const q of L) if (cvName(q.o.name) === n && (!m || q.pkg !== W.pk?.groups?.first)) m = q; if (!m || m.o === u.o) continue; let o = m.o; if (o.isMesh && o.parent) { const w = new THREE.Group(); w.name = o.name; w.userData = o.userData; w.position.copy(o.position); w.quaternion.copy(o.quaternion); w.scale.copy(o.scale); o.parent.add(w); w.add(o); o.position.set(0, 0, 0); o.quaternion.identity(); o.scale.set(1, 1, 1); m.o = o = w; } /* 小电车的车身自己就是一块网格，合并时会被换下来、跟轮子分家：先套一层壳 */ u.o = o; m.far = Math.max(m.far, 100); if (!u.on) { u.on = true; this.cleared += cvClear(this.g.col, [u.d]); u.flat = false; Object.assign(u.X, { y: u.base.y, tp: 0, tr: 0 }); } /* 模型里真有这辆车了才动碰撞；没有就当没这回事 */ o.updateWorldMatrix(true, true); const own = new Map(); for (const k of [...u.d.wheel, u.d.steer]) own.set(cvName(k), null); o.traverse((q) => { const k = cvName(q.name || ''); if (q !== o && own.has(k) && !own.get(k)) own.set(k, q); });
      o.traverse((q) => { if (q.isMesh && !Array.isArray(q.material) && (/玻璃/.test(q.material.name) || q.material.userData?.look === 'glass')) { q.material = CV_PANE; q.renderOrder = 2; } });
      try { if (W.material) { const K = new Set([...own.values()].filter(Boolean)), count = (x) => { let c = 0; x.traverse((q) => { if (q.isMesh) c++; }); return c; }, mat = (b) => W.material(b, false); mergeStatic(o, { keep: (q) => K.has(q) || q.material === CV_PANE, material: mat, lite: W.T?.light === 'lite' }, null); for (const q of K) if (!q.isMesh && count(q) > 1) mergeStatic(q, { keep: () => false, material: mat, lite: W.T?.light === 'lite' }, null); } } catch (e) { console.warn('车没合成，照原样画', e); } if (W.T?.shadow) o.traverse((q) => { if (q.isMesh) { q.castShadow = !q.material.transparent; q.receiveShadow = true; } }); o.updateWorldMatrix(true, true);
      const H = new THREE.Matrix4().compose(cvA.set(u.d.home[0], u.d.home[1], u.d.home[2]), cvQ.setFromAxisAngle(cvY, (u.d.home[3] * Math.PI) / 180), cvS.set(1, 1, 1)), Hi = H.clone().invert(); u.pi = o.parent ? o.parent.matrixWorld.clone().invert() : new THREE.Matrix4(); u.m0 = Hi.clone().multiply(o.matrixWorld); const part = (k) => { const q = own.get(cvName(k)); return q ? { o: q, A: q.parent.matrixWorld.clone().invert().multiply(H), B: Hi.clone().multiply(q.matrixWorld) } : null; };
      u.parts = u.d.wheel.map((k, i) => { const p = part(k); if (p) p.at = new THREE.Vector3(...u.d.wp[i]); return p; }); u.wheel = part(u.d.steer); if (u.wheel) { u.wheel.at = new THREE.Vector3(...u.d.sp); } u.drawn = null; this.boxAt(u); }
  }
  draw(u) {
    if (!u.o || (u.src === '停' && u.flat && u.drawn === `${u.X.x},${u.X.z},${u.X.yaw}`)) return; u.drawn = u.src === '停' && u.flat ? `${u.X.x},${u.X.z},${u.X.yaw}` : null; const X = u.X; this.turn(u, cvQ); cvM.compose(cvA.set(X.x, X.y, X.z), cvQ, cvS.set(1, 1, 1)).multiply(u.m0).premultiply(u.pi); cvM.decompose(u.o.position, u.o.quaternion, u.o.scale);
    const set = (p) => { cvN.compose(p.at, cvR, cvS.set(1, 1, 1)); cvM.copy(p.A).multiply(cvN); cvN.makeTranslation(-p.at.x, -p.at.y, -p.at.z); cvM.multiply(cvN).multiply(p.B); cvM.decompose(p.o.position, p.o.quaternion, p.o.scale); }; u.parts.forEach((p, i) => { if (!p) return; cvR.setFromAxisAngle(cvX, u.spin % (Math.PI * 2)); if (i < 2) cvR.premultiply(cvW.setFromAxisAngle(cvY, u.str)); set(p); }); if (u.wheel) { cvR.setFromAxisAngle(this.axis(u, cvB), u.str * 2.4); set(u.wheel); } u.o.updateMatrixWorld(true);
  }
  axis(u, v) { return v.set(0, 1, 0).applyQuaternion(cvW.set(...u.d.sq)); }
  /** 看得清这辆车吗：在镜头前面，三十米以内 */
  seen(u) { const c = this.g.world?.camera; if (!c) return true; const e = c.matrixWorld.elements, dx = u.X.x - c.position.x, dy = u.X.y + 0.6 - c.position.y, dz = u.X.z - c.position.z, d = Math.hypot(dx, dy, dz); return d < 30 && (d < 4 || -(dx * e[8] + dy * e[9] + dz * e[10]) > 0); }
  /** 司机的两只手放到方向盘上 */
  hands(u) {
    const s = this.own(u.no); if (s === 255 || !u.on) return; const av = s === this.net.slot ? this.g.me : this.net.who.get(s)?.av; if (!av?.ready || !av.b?.upperarm_L || av.g?.visible === false) return; const T = this.T, seat = s === this.net.slot ? T.sit : T.bySlot?.get(s); if (seat !== u.seats[0]) return; const act = av.curN; if (act && act !== 'sit') return; if (s !== this.net.slot && !this.seen(u)) { this.arms.get(`${s}L`)?.undo(); this.arms.get(`${s}R`)?.undo(); return; } this.turn(u, cvQ); const q = cvQ.clone(), a = cvCl(u.str * 2.4, -0.3, 0.3), ax = this.axis(u, cvV()), n = cvV(), t = cvV();
    for (const k of ['L', 'R']) { const id = `${s}${k}`; let arm = this.arms.get(id); if (!arm || arm.av !== av || arm.up !== av.b[`upperarm_${k}`]) this.arms.set(id, (arm = new CvArm(av, k))); if (!arm.ok) continue; n.set((k === 'L' ? 1 : -1) * u.d.rim * 0.92, 0, 0).applyAxisAngle(ax, a + (k === 'L' ? 0.5 : -0.5)); t.set(u.d.sp[0], u.d.sp[1], u.d.sp[2]).add(n); this.put(u, t, t); arm.undo(); arm.to(t, q); }
  }
  frame(dt) {
    const g = this.g, H = g.hud, m = this.mine(), snd = g.sound?.snd; if (!!m !== this.ui) { this.ui = !!m; H?.hud?.classList?.toggle('cv-on', this.ui); const v = H?.q?.('.g-btns .v'); if (v) v.textContent = this.ui ? '喇叭' : '扑'; }
    for (const u of this.units) { this.now(u); this.draw(u); this.hands(u); const on = u.who !== 255 && u.on; if (snd?.car) { if (on || u.loud) snd.car(u.no, on, u.v, m === u ? null : u.X); u.loud = on; } if (u.on) this.park(u, dt); } this.doors(); this.glow(dt);
  }
  /** 停进车位：车身都在格子里、摆正了、停稳了，叮一声，格子亮一下 */
  park(u, dt) {
    if (u.spot && Math.hypot(u.X.x - u.spot[0], u.X.z - u.spot[2]) > 2.4) u.spot = null; if (u.src === '停' && !u.trip) return; if (Math.abs(u.v) > 0.12) { u.still = 0; u.go = true; return; } if (!u.go || (u.still += dt) < 0.35) return; u.go = false; const q = this.spotAt(u); if (!q || q === u.spot) return; u.spot = q; this.parked = { no: u.no, spot: q, t: cvNow() }; this.snd('叮', this.in() === u ? null : u, 1); if (this.in() === u) g_toast(this.g, '停好啦！'); this.lit(q);
  }
  spotAt(u) { const X = u.X, b = u.d.box; for (const q of CV.spots) { const dx = X.x - q[0], dz = X.z - q[2]; if (Math.abs(dx) > q[3] || Math.abs(dz) > q[4] || Math.abs(X.y - q[1]) > 0.6) continue; const a = cvWrap(X.yaw - (q[5] * Math.PI) / 180), k = Math.abs(cvWrap(a * 2)) / 2; if (k > 0.24) continue; const s = Math.sin(X.yaw), c = Math.cos(X.yaw); let ok = true; for (const lx of [b[0], b[3]]) for (const lz of [b[2], b[5]]) { const x = dx + lx * c + lz * s, z = dz - lx * s + lz * c; if (Math.abs(x) > q[3] + 0.22 || Math.abs(z) > q[4] + 0.22) ok = false; } if (ok) return q; } return null; }
  lit(q) { const sc = this.g.world?.scene; if (!sc) return; const m = (this.lamp ||= new THREE.Mesh(new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: 0xffe28a, transparent: true, opacity: 0, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4 }))); if (!m.parent) sc.add(m); m.scale.set(q[3] * 2 - 0.12, 1, q[4] * 2 - 0.12); m.position.set(q[0], q[1] + 0.05, q[2]); m.visible = true; this.lampT = 1.6; }
  glow(dt) { if (!this.lamp?.visible) return; this.lampT -= dt; const k = Math.max(0, this.lampT / 1.6); this.lamp.material.opacity = 0.6 * Math.sin(Math.min(1, k * 1.15) * Math.PI); if (this.lampT <= 0) this.lamp.visible = false; }
  /** 车库门：车朝它开过去就自己开；车还在门口，就先别关 */
  doors() {
    const u = this.in(), D = this.T?.doors; if (!u || !D?.length) return; const X = u.X, c = u.car, t = cvNow(), me = this.mine() === u, dir = me ? Math.sign(c.go || c.v) : 0, s = Math.sin(X.yaw), k = Math.cos(X.yaw), E = dir > 0 ? u.d.box[5] : -u.d.box[2]; if (!this.gates) this.gates = D.filter((q) => q.heavy && !/^GATE/.test(q.L[0].node)); if (me) { c.gate = 99; if (!c.soft.length) c.soft = this.gates.flatMap((q) => q.L.map((f) => f.box)); }
    for (const q of this.gates) { const dx = q.cx - X.x, dz = q.cz - X.z; if (dx * dx + dz * dz > 180) continue; const lz = dx * s + dz * k, lx = dx * k - dz * s; if (Math.hypot(dx, dz) < 4.2 && q.left) q.left = t; if (!dir || lz * dir < E - 0.6 || lz * dir > E + 8 || Math.abs(lx) > 1.7) continue; const shut = q.L.some((f) => f.box.on); if (shut) c.gate = Math.min(c.gate, lz * dir - E); if (q.open || t - (q.carT || -1e9) < 1200) continue; q.carT = t; this.net.objOp(q.id, OP.SET, 1); }
  }
  beep(u) { this.heard.push([u.no, cvNow()]); if (this.heard.length > 20) this.heard.shift(); this.snd('汽车喇叭', this.in() === u ? null : u, 1); }
  snd(n, u, vol = 1) { const s = this.g.sound?.snd; if (!s?.play || (s.has && !s.has(n))) return; s.play(n, u ? { vol, at: { x: u.X.x, y: u.X.y + 0.8, z: u.X.z } } : { vol }); }
  dispose() { if (typeof removeEventListener === 'function') removeEventListener('pagehide', this.bye); this.css?.remove(); const s = this.g.sound?.snd; for (const u of this.units) { this.g.col.removeMoving(u.box); s?.car?.(u.no, false); } this.lamp?.removeFromParent(); }
}
function g_toast(g, t) { g.hud?.toast?.(t, 1800); }
