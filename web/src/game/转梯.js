// 转梯：秘密基地那根只有 1.57 米粗，身子 0.72 米宽，自己拐着走会卡。走到梯口往里走，就顺着台阶一级级上去；推着就走，松手就停，往回拉就往回走。
// 台阶的数（圆心、每级在几度、多高）由 工具/算碰撞.mjs 从模型里量，放在 world-col.json 的 spirals。只用碰撞和身体，Node 里也能跑。
import { S } from './身体.js';
const PACE = 2.3; // 沿着台阶每秒走几米
const push = (i) => (Math.hypot(i.mx || 0, i.my || 0) > 0.05 ? [i.mx || 0, i.my || 0] : Math.hypot(i.x, i.z) > 0.2 ? [0, 1] : [0, 0]); // 摇杆往哪推；自动走路没有摇杆，就算往前
const wrap = (a) => Math.atan2(Math.sin(a), Math.cos(a));

/** 楼梯区：窄楼梯上两个小人可以互相穿过，不顶住；塔里镜头也要收近。圆的记圆心、多粗、从多高到多高；弯的记一串点 */
export class StairZones {
  constructor(meta, paths = []) {
    this.C = (meta.spirals || []).map((s) => ({ x: s.c[0], z: s.c[1], R: s.R + 0.75, y0: s.y0 - 0.3, y1: s.y1 + 0.3, tower: !!s.stone }));
    for (const x of [26.9, -26.9]) this.C.push({ x, z: -12, R: 2.75, y0: 0.05, y1: 5.2, tower: true, cam: [0.4, 4.7] }); // 东塔、西塔的石梯
    this.C.push({ x: 11.86, z: -14.2, R: 1.7, y0: 0.1, y1: 4, tower: false }); // 厨房滑轨梯：沿着轨推来推去，圈画大一点
    this.P = paths.map((s) => s.p || s);
  }
  on(p) {
    for (const c of this.C) if (p.y > c.y0 && p.y < c.y1 && (p.x - c.x) ** 2 + (p.z - c.z) ** 2 < c.R * c.R) return true;
    if (p.z > -17 && p.z < -7 && p.x > -5 && p.x < 5) for (const L of this.P) for (const q of L) if (Math.abs(q[1] - p.y) < 0.7 && (q[0] - p.x) ** 2 + (q[2] - p.z) ** 2 < 1.1) return true; // 中庭旋转楼梯
    return false;
  }
  /** 在不在石头塔里爬 */
  tower(p) { for (const c of this.C) if (c.tower && p.y > (c.cam?.[0] ?? c.y0) && p.y < (c.cam?.[1] ?? c.y1) && (p.x - c.x) ** 2 + (p.z - c.z) ** 2 < (c.R - 0.2) ** 2) return true; return false; }
}

export class Spiral {
  constructor(d, col) {
    this.c = d.c; this.r = d.r; this.R = d.R; const P = d.pts.map(([a, y]) => [d.c[0] + Math.cos(a) * d.r, y, d.c[1] + Math.sin(a) * d.r]); this.A = d.pts.map((p) => p[0]);
    // 两头各接一小段平路，走到转梯外面站得下人的地方
    const out = (a, y) => { for (let k = 0; k <= 14; k++) for (const s of k ? [1, -1] : [1]) for (const r of [d.R + 0.42, d.R + 0.6, d.R + 0.8]) { const t = a + s * k * 0.12, x = d.c[0] + Math.cos(t) * r, z = d.c[1] + Math.sin(t) * r, h = col.down(x, y + 0.5, z, 0.9); if (h && Math.abs(h.y - y) < 0.12 && !col.deepest(x, h.y + 0.76, z, 0.36)) return [x, h.y, z]; } return null; };
    this.lo = out(d.pts[0][0], d.y0); this.hi = out(d.pts.at(-1)[0], d.y1); this.ok = !!(this.lo && this.hi); if (!this.ok) return;
    this.P = [this.lo, ...P, this.hi]; this.L = [0]; for (let i = 1; i < this.P.length; i++) this.L.push(this.L[i - 1] + Math.hypot(...[0, 1, 2].map((k) => this.P[i][k] - this.P[i - 1][k]))); this.len = this.L.at(-1);
  }
  at(s) { const { P, L } = this; let i = 1; while (i < L.length - 1 && L[i] < s) i++; const k = Math.max(0, Math.min(1, (s - L[i - 1]) / (L[i] - L[i - 1] || 1))); return [0, 1, 2].map((j) => P[i - 1][j] + (P[i][j] - P[i - 1][j]) * k); }
  /** 该不该上梯：在梯口，又往里走；上头那个洞，踩空之前就接住 */
  catch(b, i) {
    if (!this.ok || b.rail || (b.st !== S.GROUND && b.st !== S.AIR && b.st !== S.ROLL)) return false; const dx = this.c[0] - b.x, dz = this.c[1] - b.z, d = Math.hypot(dx, dz); if (d > this.R + 1.1) return false;
    const inp = Math.hypot(i.x, i.z); if (this.lock) { if (inp < 0.15 || d > this.R + 1) this.lock = false; else { const n = (i.x * dx + i.z * dz) / (d * d || 1); if (n > 0 && d < this.R + 0.9) { i.x -= dx * n; i.z -= dz * n; } return false; } } // 刚下梯，手还没松：不让又走回梯里
    const into = inp > 0.2 && (i.x * dx + i.z * dz) / (inp * (d || 1)) > 0.25, top = Math.abs(b.y - this.hi[1]) < 0.5, low = Math.abs(b.y - this.lo[1]) < 0.4; if (!top && !low) return false;
    if (top ? d < this.R - 0.02 || (into && d < this.R + 0.4) : into && (Math.hypot(b.x - this.lo[0], b.z - this.lo[2]) < 0.75 || d < this.R + 0.42)) { this.go(b, top ? this.len : 0, top ? -1 : 1, i); return true; } return false;
  }
  go(b, s, dir, i) { const f = [b.x, b.y, b.z]; this.s = s; this.dir = dir; this.stick = push(i); this.from = f; this.ease = 0; b.rail = (q, inp, dt) => this.step(q, inp, dt); b.set(S.GROUND); b.ground = true; b.vy = 0; b.plat = null; b.stepOff = 0; }
  step(b, i, dt) {
    const [mx, my] = push(i), l = Math.hypot(mx, my); if (l > 0.3) { if ((mx * this.stick[0] + my * this.stick[1]) / (l * (Math.hypot(...this.stick) || 1)) < -0.3) this.dir = -this.dir; this.stick = [mx, my]; } // 往回拉摇杆：掉头
    const v = l > 0.15 ? PACE * Math.min(1, l) * (i.roll ? 1.35 : 1) : 0; this.s += this.dir * v * dt; const done = this.s <= 0 || this.s >= this.len; this.s = Math.max(0, Math.min(this.len, this.s)); const p = this.at(this.s), q = this.at(this.s + this.dir * 0.25), r = this.at(this.s - this.dir * 0.05);
    this.ease = Math.min(1, this.ease + dt / 0.22); const k = this.ease, f = this.from; b.x = f[0] + (p[0] - f[0]) * k; b.y = f[1] + (p[1] - f[1]) * k; b.z = f[2] + (p[2] - f[2]) * k; // 刚搭上时，0.2 秒里挪到台阶正中
    if (v) { const dx = q[0] - r[0], dz = q[2] - r[2], h = Math.hypot(dx, dz) || 1; b.vx = (dx / h) * v * 0.8; b.vz = (dz / h) * v * 0.8; b.yaw += wrap(Math.atan2(dx, dz) - b.yaw) * Math.min(1, 14 * dt); } else b.vx = b.vz = 0;
    b.vy = 0; b.ground = true; if (done && k === 1 && v && this.s === (this.dir > 0 ? this.len : 0)) { b.rail = null; this.lock = true; }
  }
}

/** 门楼塔的石梯：绕四圈多，中间 10.35 米那层能出去。推着摇杆就顺着走，不用自己拐；到头停住，不冲过头；在平台上松手就放开，往外推就走出去。 */
export class Stairs extends Spiral {
  constructor(d, col) {
    super({ ...d, pts: d.pts.slice(0, 2) }, { down: () => null }); this.P = d.pts.map(([a, y]) => [d.c[0] + Math.cos(a) * d.r, y, d.c[1] + Math.sin(a) * d.r]); this.L = [0]; for (let i = 1; i < this.P.length; i++) this.L.push(this.L[i - 1] + Math.hypot(...[0, 1, 2].map((k) => this.P[i][k] - this.P[i - 1][k])));
    this.len = this.L.at(-1); this.lo = this.P[0]; this.hi = this.P.at(-1); this.outs = [this.lo[1], ...(d.land || []), this.hi[1]]; this.col = col; this.ok = !!col; this.stone = true;
  }
  door(y) { return this.outs.some((q) => Math.abs(q - y) < 0.3); }
  tan(s) { const p = this.at(Math.max(0, s - 0.15)), q = this.at(Math.min(this.len, s + 0.15)), x = q[0] - p[0], z = q[2] - p[2], l = Math.hypot(x, z) || 1; return [x / l, z / l]; }
  near(b) { let m = 9, s = 0, dy = 9, dh = 9; this.P.forEach((p, i) => { const h = Math.hypot(p[0] - b.x, p[2] - b.z), y = Math.abs(p[1] - b.y), e = Math.hypot(h, y * 1.5); if (e < m) { m = e; s = this.L[i]; dy = y; dh = h; } }); return { s, dy, dh }; }
  /** 手推的方向：往外几分、顺着梯子往上几分 */
  aim(b, i, s) { const n = Math.hypot(i.x, i.z) || 1, dx = b.x - this.c[0], dz = b.z - this.c[1], d = Math.hypot(dx, dz) || 1, t = this.tan(s); return [(i.x * dx + i.z * dz) / (n * d), (i.x * t[0] + i.z * t[1]) / n]; }
  catch(b, i) {
    if (b.rail) return false; const d = Math.hypot(b.x - this.c[0], b.z - this.c[1]); if (d > this.R + 0.9 || b.y < this.lo[1] - 0.3 || b.y > this.hi[1] + 0.2) { this.lock = false; return false; }
    if (Math.hypot(i.x, i.z) < 0.2) { this.lock = false; return false; } if (this.lock || !b.ground || (b.st !== S.GROUND && b.st !== S.ROLL)) return false;
    if (Math.abs(b.y - this.lo[1]) < 0.2 && this.mouth(b, i)) { this.idle = false; this.go(b, 0, 1, i); this.slow = Math.max(0.22, Math.hypot(b.x - this.lo[0], b.z - this.lo[2]) / 3.5); return true; } this.slow = 0.22;
    const n = this.near(b); if (n.dy > 0.35 || n.dh > 0.5) return false; const [out, up] = this.aim(b, i, n.s); if ((out > 0.55 && this.door(b.y)) || Math.abs(up) < 0.3 || (up < 0 && n.s < 0.35)) return false; this.idle = false; this.go(b, n.s, up > 0 ? 1 : -1, i); return true;
  }
  /** 最底下的梯口：只有一人多宽。站在口前面、朝第一级推，中间没东西挡着，就接上去 */
  mouth(b, i) { const x = this.lo[0] - b.x, z = this.lo[2] - b.z, d = Math.hypot(x, z), n = Math.hypot(i.x, i.z); if (d > 1.35 || d < 0.05 || (i.x * x + i.z * z) / (n * d) < 0.6) return false; for (let k = 1; k <= 5; k++) if (this.col.deepest(b.x + (x * k) / 5, b.y + 0.86, b.z + (z * k) / 5, 0.24)) return false; return true; }
  free(b, lock = false) { b.rail = null; b.vx = b.vz = 0; this.lock = lock; }
  step(b, i, dt) {
    const [mx, my] = push(i), l = Math.hypot(mx, my), was = this.stick; if (l < 0.15) { this.idle = true; if (this.door(b.y) && this.ease === 1) { this.free(b); return; } }
    else { const same = (mx * was[0] + my * was[1]) / (l * (Math.hypot(...was) || 1)); if (this.idle || same < 0.64) { const [out, up] = this.aim(b, i, this.s); if (out > 0.55 && this.door(b.y)) { this.free(b); return; } if (Math.abs(up) > 0.3) this.dir = up > 0 ? 1 : -1; else if (same < -0.3) this.dir = -this.dir; this.stick = [mx, my]; this.idle = false; } }
    const v = l > 0.15 ? PACE * 1.15 * Math.min(1, l) * (i.roll ? 1.35 : 1) : 0; this.s = Math.max(0, Math.min(this.len, this.s + this.dir * v * dt)); const end = this.dir > 0 ? this.s >= this.len : this.s <= 0, p = this.at(this.s), t = this.tan(this.s);
    this.ease = Math.min(1, this.ease + dt / (this.slow || 0.22)); const k = this.ease, f = this.from; b.x = f[0] + (p[0] - f[0]) * k; b.y = f[1] + (p[1] - f[1]) * k; b.z = f[2] + (p[2] - f[2]) * k; b.vy = 0; b.ground = true; const go = v && !end ? v * this.dir * 0.9 : 0; b.vx = t[0] * go; b.vz = t[1] * go; if (go) b.yaw += wrap(Math.atan2(b.vx, b.vz) - b.yaw) * Math.min(1, 14 * dt);
    if (b.rail) b.rail.hold = end; if (end && this.dir < 0 && k === 1) this.free(b, true); // 下到底：放开，手没松也不会又往上
  }
}
