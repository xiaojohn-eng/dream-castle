// 别人的小人怎么走得顺。用法和 联网.js 的 Track 一样：push 收一个点，step 每帧要一个位置。
// 网慢、丢包时：按实测的抖动多等一会儿再放；没消息就顺着走一小步，慢慢停；消息来了，加快脚步赶上去，不瞬移。
const wrap = (a) => Math.atan2(Math.sin(a), Math.cos(a)), cl = (v, a, b) => Math.max(a, Math.min(b, v));
export const RULE = {
  WAIT: [150, 600], // 走服务器的人：在最快一次到达之后，再等多久（毫秒）
  NEAR: 70, //          直连的人最少等多久
  ON: 0.1, TAU: 0.2, //  没消息：照原速走 0.1 秒，再慢慢停（总共最多走 0.3 秒的路）
  FAST: 16, HOP: 0.28, // 赶路最快 16 米/秒，一帧最多 0.28 米（真的跑得更快时，照真的来）
  FAR: 40, //           差了 40 米以上就不赶了，直接过去
  NEAR_CUT: 4, //       说是「换地方」，可只差 4 米以内，就走过去
};
export class Smooth {
  constructor(old) { this.q = []; this.lat = []; this.need = []; this.play = null; this.near = false; this.wait = 250; this.delay = 250; this.min = 0; this.tp = -1; this.p = null; this.e = [0, 0, 0]; this.v = [0, 0, 0]; this.ey = 0; this.old = []; this.T = 0; this.got = 0; this.seen = null; if (old?.q) for (const s of old.q.slice(-20)) this.q.push(s); if (old?.p && old.play != null) { this.p = { ...old.p }; this.play = old.play; this.delay = old.delay; this.tp = old.p.flag >> 5; } } // 半路接手：从旧的那个位置接着走，不跳
  push(s, now) {
    const l = this.q.at(-1), d = l ? (s.t - l.t) | 0 : 1, T = this.T;
    if (d <= 0) { // 重复的、晚到的。可要是一直只来「旧」的，那是对方的钟往回拨了：从头记
      const o = this.old; if (o.length && ((s.t - o.at(-1)[0]) | 0) <= 0) return; o.push([s.t, T]); if (o.length < 6 || T - this.got < 1200) { if (o.length > 40) o.shift(); return; } this.q = []; this.lat = []; this.need = [];
    }
    this.old.length = 0; this.got = T; const a = this.p && this.q.length ? this.at(this.play) : null, late = (now - s.t) | 0;
    this.lat.push([T, late]); if (this.lat.length > 90) this.lat.shift();
    // 要等多久才接得上：这个点到的时候，上一个点已经多旧了。站着不动时点本来就稀，不算
    if (l && d > 0 && (d < 250 || Math.hypot(l.vx, l.vy, l.vz) > 0.3)) { this.need.push([T, (now - l.t) | 0]); if (this.need.length > 60) this.need.shift(); }
    s.cut = !!l && d > 0 && s.flag >> 5 !== l.flag >> 5 && Math.hypot(s.x - l.x, s.y - l.y, s.z - l.z) > RULE.NEAR_CUT;
    this.q.push(s); if (this.q.length > 60) this.q.shift();
    if (a && !s.cut) { const b = this.at(this.play); this.e[0] += a.x - b.x; this.e[1] += a.y - b.y; this.e[2] += a.z - b.z; this.ey += wrap(a.yaw - b.yaw); }
  }
  /** 时间 t 在哪儿。两点之间照速度画弯；最后一个点之后顺着走一小步，慢慢停 */
  at(t) {
    const q = this.q; let i = q.length - 1; while (i > 0 && ((q[i].t - t) | 0) > 0) i--; const a = q[i], b = q[i + 1], d = ((t - a.t) | 0) / 1000;
    if (!b || d <= 0) {
      const h = Math.max(0, d), x = Math.max(0, h - RULE.ON), f = Math.exp(-x / RULE.TAU), k = Math.min(h, RULE.ON) + RULE.TAU * (1 - f), air = a.st === 1 || a.st === 2;
      return { ...a, x: a.x + a.vx * k, y: air ? a.y + a.vy * k : a.y, z: a.z + a.vz * k, vx: a.vx * f, vy: air ? a.vy * f : 0, vz: a.vz * f, over: b ? 0 : h };
    }
    if (b.cut) return { ...a };
    const T = ((b.t - a.t) | 0) / 1000, s = cl(d / T, 0, 1), s2 = s * s, s3 = s2 * s, H = T < 0.45 ? T : 0, h1 = (s3 - 2 * s2 + s) * H, h2 = -2 * s3 + 3 * s2, h3 = (s3 - s2) * H, f = (p, v, r, w) => (H ? p + (r - p) * h2 + v * h1 + w * h3 : p + (r - p) * s), g = (p, v, r, w) => (H ? v + (w - v) * s : (r - p) / T), n = s < 0.5 ? a : b, air = a.st === 1 || a.st === 2 || b.st === 1 || b.st === 2;
    return { ...n, x: f(a.x, a.vx, b.x, b.vx), y: air ? f(a.y, a.vy, b.y, b.vy) : a.y + (b.y - a.y) * s, z: f(a.z, a.vz, b.z, b.vz), yaw: a.yaw + wrap(b.yaw - a.yaw) * s, vx: g(a.x, a.vx, b.x, b.vx), vy: g(a.y, a.vy, b.y, b.vy), vz: g(a.z, a.vz, b.z, b.vz), over: 0 };
  }
  /** 该等多久：最快的一次 + 抖动（九成的点都接得上） */
  tune(dt) {
    const T = this.T, w = this.near ? 3000 : 12000; if ((this.tt = (this.tt || 0) - dt) <= 0) {
      this.tt = 0.1; while (this.lat.length > 4 && T - this.lat[0][0] > w) this.lat.shift(); while (this.need.length > 8 && T - this.need[0][0] > w) this.need.shift();
      if (this.lat.length) { let m = Infinity; for (const x of this.lat) if (x[1] < m) m = x[1]; this.min = m; const s = this.need.map((x) => x[1]).sort((a, b) => a - b); if (s.length >= 5) this.wait = s[Math.floor((s.length - 1) * 0.9)] - m + 15; }
    }
    const want = this.min + cl(this.wait, this.near ? RULE.NEAR : RULE.WAIT[0], RULE.WAIT[1]); if (Math.abs(want - this.delay) > 1500 || this.play == null) this.delay = want; else this.delay += cl(want - this.delay, -(this.near ? 250 : 50) * dt, 350 * dt);
  }
  step(dt, now) {
    if (!this.q.length) return null; this.T += dt * 1000; this.tune(dt); const goal = now - this.delay, first = this.play == null || !this.p || (this.seen != null && now - this.seen > 1500); this.seen = now; // 很久没画（切走了页面）：回来直接看现在的
    if (first) this.play = goal; else if (Math.abs(goal - this.play) > 1500) { const a = this.at(this.play); this.play = goal; const b = this.at(goal); this.e[0] += a.x - b.x; this.e[1] += a.y - b.y; this.e[2] += a.z - b.z; } else this.play += dt * 1000 * (1 + cl((goal - this.play - dt * 1000) / 300, -0.5, 0.5));
    while (this.q.length > 3 && ((this.q[1].t - this.play) | 0) < -500) this.q.shift();
    const m = this.at(this.play), tp = m.flag >> 5, e = this.e, v = this.v, P = this.p;
    if (first || (tp !== this.tp && Math.hypot(m.x - P.x, m.y - P.y, m.z - P.z) > RULE.NEAR_CUT && this.isCut()) || Math.hypot(...e) > RULE.FAR) { e.fill(0); v.fill(0); this.ey = 0; this.tp = tp; return (this.p = m); } this.tp = tp;
    // 差了多少，像弹簧一样慢慢收回来，不来回晃
    const w = 7, x = Math.exp(-w * dt); for (let i = 0; i < 3; i++) { const k = v[i] + w * e[i]; const n = (e[i] + k * dt) * x; v[i] = (v[i] - w * k * dt) * x; e[i] = n; } this.ey *= Math.exp(-9 * dt);
    let X = m.x + e[0] - P.x, Y = m.y + e[1] - P.y, Z = m.z + e[2] - P.z; const D = Math.hypot(X, Y, Z), top = Math.max(Math.hypot(m.vx, m.vy, m.vz) * dt * 1.25, Math.min(RULE.FAST * dt, RULE.HOP));
    if (D > top) { const k = top / D; X *= k; Y *= k; Z *= k; e[0] = P.x + X - m.x; e[1] = P.y + Y - m.y; e[2] = P.z + Z - m.z; }
    if (dt > 0) { m.vx = X / dt; m.vz = Z / dt; if (m.st === 1 || m.st === 2) m.vy = Y / dt; } // 腿照真的走的快慢动
    m.x = P.x + X; m.y = P.y + Y; m.z = P.z + Z; m.yaw += this.ey; return (this.p = m);
  }
  isCut() { let i = this.q.length - 1; while (i > 0 && ((this.q[i].t - this.play) | 0) > 0) i--; for (let k = i; k >= 0 && k > i - 4; k--) if (this.q[k].cut) return true; return false; }
}
