// 牵手、背人的账和走位。不碰画面、不碰键盘，Node 里也能跑（核它的脚本在 上线/游戏服务/牵手核.mjs）。
// 事件 8 号牵手：[对方座次, 1 牵 | 0 我松手 | 3 我前面没人, 编号, 后面的人, 前面的人]；9 号背人：[对方座次, 1 想背 | 2 背上了 | 0 下来, 编号, 上面的人, 下面的人]。
// 「谁跟着谁」由后面的人自己说了算：他每 2 秒再说一遍，晚进来的人也看得见，丢了一条也补得回来。
import { S } from '../身体.js';
export const HAND = 8, PIGGY = 9;
export const RULE = { NEAR: 1.2, DY: 0.7, SAY: 2000, LOST: 6500, HOPE: 3000, DEAF: 2000, QUIET: 5000, ARM: 2.2, HIGH: 1.2, FAR: 8, LOW: -3, ASK: 8000, BACK: 1.25 };
/** 别人报的这个地方信不信得过：在围墙里、脚下有地。带着我走的人、开着我坐的车的人，都用它核 */
export const okAt = (g, x, y, z, up = 0.6, deep = 6) => { const b = g.body?.bounds; if (!Number.isFinite(x + y + z) || (b && (x < b[0] - 0.5 || z < b[1] - 0.5 || x > b[2] + 0.5 || z > b[3] + 0.5))) return false; return !g.col?.down || !!g.col.down(x, y + up, z, up + deep); };

export class Links {
  constructor(send) { this.send = send; this.front = new Map(); this.ride = new Map(); this.ask = new Map(); this.seen = new Map(); this.deaf = new Map(); this.n = Math.floor(Math.random() * 255); this.sayT = 0; this.me = -1; this.can = () => true; this.near = () => true; }
  /** 我刚松开过他：5 秒内他再伸手也不理 */
  shy(s, t) { return t - (this.deaf.get(s) ?? -1e9) < RULE.QUIET; }
  /** 别人说「你跟着 b」：说话的人得真站在我身边，b 是他自己或他那一串里的，我也没刚松开过他们。隔老远喊一声牵不走人 */
  may(from, b, t) { return !this.shy(from, t) && !this.shy(b, t) && this.near(this.me, from, RULE.ARM) && (b === from || (this.chain(from).includes(b) && this.near(this.me, b, 5))); }
  out(k, ...a) { this.n = (this.n % 255) + 1; this.send(k, a[0] ?? 255, a[1], this.n, a[2] ?? 255, a[3] ?? 255); }
  /** 直连和服务器各送一份：同一条、比最新的还旧的，都不理 */
  old(from, n, t) { const q = this.seen.get(from), d = q ? (n - q.n + 255) % 255 : 1; if (q && t - q.t < 5000 && (d === 0 || d > 127)) return true; this.seen.set(from, { n, t }); return false; }
  to(a) { return this.front.get(a)?.to ?? null; }
  /** 一串人，从带路的开始排 */
  chain(a) { let h = a; for (let i = 0; i < 8 && this.to(h) != null; i++) h = this.to(h); const L = [h]; for (let i = 0; i < L.length && L.length < 9; i++) for (const s of [...this.front.keys()].sort((x, y) => x - y)) if (this.to(s) === L[i] && !L.includes(s)) L.push(s); return L; }
  busy(a) { return this.front.has(a) || [...this.front.values()].some((q) => q.to === a); }
  carrier(a) { return this.ride.get(a)?.to ?? null; } // 谁背着 a
  rider(a) { for (const [k, q] of this.ride) if (q.to === a) return k; return null; } // a 背着谁
  put(f, l, t, sure) { this.front.set(f, { to: l, at: t, sure }); }
  /** 我伸手去牵 q。先伸手的带路；他已经在一串里，我就排到最后；我在一串里，他（和他后面的）排到最后 */
  press(q, t) {
    const me = this.me; if (q === me || this.ride.has(q) || this.ride.has(me)) return false; const A = this.chain(me), B = this.chain(q); if (A.includes(q)) return false; this.deaf.clear();
    const f = A.length === 1 && B.length > 1 ? me : B[0], l = f === me ? B.at(-1) : A.at(-1); this.put(f, l, t, f === me); this.out(HAND, f === me ? l : f, 1, f, l); return true;
  }
  /** x 松开两只手。他后面的人，接到他前面那个人手上 */
  quit(x, t) { const f = this.to(x); this.front.delete(x); for (const [k, q] of [...this.front]) if (q.to === x) { if (f != null && f !== k) this.put(k, f, t, q.sure); else this.front.delete(k); if (k === this.me) this.tell(t); } }
  letGo(t) { if (!this.busy(this.me)) return false; for (const [k, q] of this.front) if (q.to === this.me) this.deaf.set(k, t); const f = this.to(this.me); if (f != null) this.deaf.set(f, t); /* 前面牵着我的那位也记下 */ this.quit(this.me, t); this.out(HAND, 255, 0, this.me, 255); return true; }
  /** 说一遍我现在跟着谁、趴在谁背上 */
  tell(t) { this.sayT = t; const l = this.to(this.me), c = this.carrier(this.me); if (l != null) this.out(HAND, l, 1, this.me, l); else this.out(HAND, 255, 3, this.me, 255); if (c != null) this.out(PIGGY, c, 2, this.me, c); }
  /** 能不能让 f 跟着 l。会绕成一圈时（两个人同一刻互相伸手）：座次小的带路 */
  fit(f, l) { if (f === l || f > 7 || l > 7) return false; let p = l, k = null; for (let i = 0; i < 8 && p != null; i++) { if (p === f) break; k = p; p = this.to(p); } if (p !== f) return true; if (l > f) return false; this.front.delete(k); return true; }
  got(from, k, u, t) {
    const [, c, n = 0, a = 255, b = 255] = u; if (from === this.me || this.old(from, n, t)) return;
    if (k === HAND) {
      if (c === 0) this.quit(from, t); else if (c === 3) { if (a === from) this.front.delete(from); }
      else if (c === 1) {
        if (b === this.me && a === from && t - (this.deaf.get(from) ?? -1e9) < RULE.DEAF) return; // 我刚松手，他还不知道
        if (from === a && !this.near(a, b, RULE.FAR)) { this.front.delete(a); return; } // 人在老远，说跟着谁都不算
        if (from === a) { const o = this.front.get(a); if (o?.to === b) { o.at = t; o.sure = true; } else { this.front.delete(a); if (this.fit(a, b)) this.put(a, b, t, true); } }
        else if (a === this.me) { const ok = this.may(from, b, t); if (ok && this.can() && this.to(a) == null && !this.ride.has(a) && !this.ride.has(b) && this.fit(a, b)) this.put(a, b, t, true); if (ok || t - this.sayT > 250) this.tell(t); }
        else if (this.to(a) == null && !this.ride.has(a) && this.near(a, from, 5) && this.near(a, b, 5) && this.fit(a, b)) this.put(a, b, t, false);
      }
    } else if (k === PIGGY) {
      if (c === 1) { this.ask.set(from, { to: b, at: t }); if (b === this.me) this.deaf.delete(-1 - from); }
      else if (c === 2) { if (b === this.me && a === from && t - (this.deaf.get(-1 - a) ?? -1e9) < RULE.QUIET) return; if (b === this.me && this.carrier(a) !== b && !this.near(a, b, RULE.ARM)) return; /* 隔老远说趴在我背上，不算 */ if (a === this.me ? this.waits(a, b, t) : from === a || from === b) this.mount(a, b, t, from === a); }
      else if (c === 0) this.down(a, t);
    }
  }
  waits(a, b, t) { const q = this.ask.get(a); return !!q && q.to === b && t - q.at < RULE.ASK; }
  wish(l, t) { this.ask.set(this.me, { to: l, at: t }); this.out(PIGGY, l, 1, this.me, l); }
  agree(a, t) { this.deaf.delete(-1 - a); this.mount(a, this.me, t, false); this.out(PIGGY, a, 2, a, this.me); }
  mount(a, b, t, sure) { if (a === b || this.ride.has(b) || (this.rider(a) != null)) return; const r = this.rider(b); if (r != null && r !== a) return; const o = this.ride.get(a); this.ask.delete(a); if (o?.to === b) { o.at = t; o.sure ||= sure; return; } this.quit(a, t); this.ride.set(a, { to: b, at: t, sure: sure || a === this.me }); if (a === this.me) this.tell(t); }
  down(a, t) { void t; this.ride.delete(a); this.ask.delete(a); }
  /** 我下来，或者我把背上的放下 */
  off(t) { const r = this.rider(this.me), a = this.ride.has(this.me) ? this.me : r; if (a == null) return false; if (a !== this.me) this.deaf.set(-1 - a, t); const b = this.carrier(a); this.down(a, t); this.out(PIGGY, a === this.me ? b : a, 0, a, b); return true; }
  /** 每隔一会儿：自己再说一遍；太久没消息的，当他松手了 */
  tick(t, alive) {
    const me = this.me; for (const [k, q] of [...this.front]) { if (!alive(k) || !alive(q.to)) { this.drop(alive(k) ? q.to : k, t); continue; } if (k !== me && t - q.at > (q.sure ? RULE.LOST : RULE.HOPE)) this.front.delete(k); }
    for (const [k, q] of [...this.ride]) if (!alive(k) || !alive(q.to) || (k !== me && t - q.at > (q.sure ? RULE.LOST : RULE.HOPE))) this.ride.delete(k);
    for (const [k, q] of this.ask) if (t - q.at > RULE.ASK) this.ask.delete(k);
    const l = this.to(me); if (l != null) { const tw = [...this.front].filter(([k, q]) => q.to === l && k < me && q.sure).map(([k]) => k)[0]; if (tw != null && !this.chain(me).slice(this.chain(me).indexOf(me) + 1).includes(tw)) { let e = tw; for (let i = 0; i < 8; i++) { const nx = [...this.front].find(([k, q]) => q.to === e && k !== me); if (!nx) break; e = nx[0]; } this.put(me, e, t, true); this.tell(t); } } // 两个人同时牵上同一只手：号大的往后排
    if (t - this.sayT > RULE.SAY && (l != null || this.ride.has(me))) this.tell(t);
  }
  /** 有人掉线、回家了 */
  drop(s, t) { this.quit(s, t); this.ride.delete(s); const r = this.rider(s); if (r != null) this.ride.delete(r); this.ask.delete(s); this.seen.delete(s); }
  clear() { this.front.clear(); this.ride.clear(); this.ask.clear(); this.seen.clear(); this.deaf.clear(); }
}

const wrap = (a) => Math.atan2(Math.sin(a), Math.cos(a)), cl = (v, a, b) => Math.max(a, Math.min(b, v)), TRY = [1, 0.62, 0.3];
/** 后面的人站哪：平常在前面那人的右后方，手牵得着；地方窄（门、柱子、楼梯）就收到他刚走过的那条线上，所以不会穿墙。前面的人怎么上楼、下水、被水柱顶起来，都照着来 */
export class Follow {
  constructor(col, p) { this.col = col; this.p = { x: p.x, y: p.y, z: p.z, yaw: p.yaw || 0, vx: 0, vy: 0, vz: 0, st: S.GROUND }; this.path = []; this.h = null; this.w = 0; this.side = 1; this.stuck = 0; this.stay = 0; this.far = 0; this.new = true; }
  /** 直着走过去，中间有没有墙 */
  see(p, q) { const dx = q.x - p.x, dy = q.y - p.y, dz = q.z - p.z, l = Math.hypot(dx, dy, dz); return l < 0.01 || this.col.ray({ x: p.x, y: p.y + 0.6, z: p.z }, { x: dx / l, y: dy / l, z: dz / l }, l) >= l - 0.005; }
  /** 身子放在这里，碰不碰墙 */
  free(x, y, z, r = 0.27) { return !this.col.deepest(x, y + 0.62, z, r) && !this.col.deepest(x, y + 0.86, z, r); }
  floor(x, y, z, up = 0.6, len = 1.3) { const q = this.col.down(x, y + up, z, len); return q && q.ny > 0.6 ? q.y : null; }
  /** 站得住吗：不碰墙，脚下有地，和前面那人差不多高 */
  ok(x, y, z) { const f = this.floor(x, y, z); return f != null && Math.abs(f - y) < 0.47 && this.free(x, f, z) ? f : null; }
  /** L：前面那人 {x,y,z,yaw,vx,vy,vz,st}；o：{wide 平排时隔多宽, gap 两个人中心隔多远, flip 能不能换到左边} */
  step(dt, L, o) {
    const P = this.p, l = this.l, v = Math.hypot(L.vx, L.vz), jump = l && Math.hypot(L.x - l.x, L.y - l.y, L.z - l.z) > 3; if (!l || jump) { this.path = []; this.h = L.yaw; this.l = { x: L.x, y: L.y, z: L.z }; if (jump) this.new = true; }
    this.h += wrap(L.yaw - this.h) * (1 - Math.exp(-7 * dt)); const air = L.st === S.AIR || L.st === S.DIVE, swim = L.st === S.SWIM, A = this.path, e = A.at(-1); if (!e || Math.hypot(L.x - e.x, L.y - e.y, L.z - e.z) > 0.07) { A.push({ x: L.x, y: L.y, z: L.z, up: air, swim }); if (A.length > 40) A.shift(); } this.l = { x: L.x, y: L.y, z: L.z };
    let g = this.goal(L, o, air, swim, v, dt); if (!jump && !this.see(P, g)) { g = null; for (let i = A.length - 1; i >= 0 && !g; i--) if (this.see(P, A[i])) g = { x: A[i].x, y: A[i].y, z: A[i].z, st: A[i].up ? S.AIR : A[i].swim ? S.SWIM : S.GROUND }; if (!g) { g = { x: L.x, y: L.y, z: L.z, st: air ? S.AIR : swim ? S.SWIM : S.GROUND }; P.x = g.x; P.y = g.y; P.z = g.z; } } // 直着过去会穿墙：先走到他走过的线上
    const w0 = this.was; if (!w0 || Math.hypot(P.x - w0.x, P.y - w0.y, P.z - w0.z) > 0.25 || Math.hypot(L.x - P.x, L.y - P.y, L.z - P.z) < Math.max(0.8, 1.25 * o.wide)) { this.was = { x: P.x, y: P.y, z: P.z }; this.stay = 0; } else { if ((this.stay += dt) > 0.35) { this.stay = 0; this.path = []; P.x = L.x; P.y = L.y; P.z = L.z; g = this.goal(L, o, air, swim, v, dt); if (!this.see(P, g)) g = { x: L.x, y: L.y, z: L.z, st: L.st }; } } // 前面的人下车、换地方时，在我这儿是滑过栏杆去的，照着那条线走不过去：卡住了就直接站到他身边
    let dx = g.x - P.x, dy = g.y - P.y, dz = g.z - P.z; const d = Math.hypot(dx, dy, dz), top = (Math.hypot(L.vx, L.vy, L.vz) + (jump ? 1e4 : this.new ? 3.2 : 4.5)) * dt; this.far = d; if (d > top) { const k = top / d; dx *= k; dy *= k; dz *= k; } else this.new = false;
    const k = 1 - Math.exp(-22 * dt), sp = Math.hypot(dx, dz) / Math.max(dt, 1e-4); if (dt > 0) { P.vx += (dx / dt - P.vx) * k; P.vz += (dz / dt - P.vz) * k; P.vy = g.st === S.AIR ? L.vy : 0; } P.x += dx; P.y += dy; P.z += dz; P.st = g.st; const c = this.col.deepest(P.x, P.y + 0.62, P.z, 0.2); if (c && !c.inside) { const hx = P.x - c.x, hz = P.z - c.z, h = Math.hypot(hx, hz); if (h > 0.01 && Math.abs(P.y + 0.62 - c.y) < 0.18) { const q = Math.min(0.06, 0.2 - c.d) / h; P.x += hx * q; P.z += hz * q; } } if (c) c.inside = false; if (c && this.col.deepest(P.x, P.y + 0.62, P.z, 0.17)) for (let i = A.length - 1; i >= 0; i--) { const a = A[i]; if (Math.abs(a.y - P.y) > 0.5 || !this.see(P, a)) continue; const q = Math.min(1, 14 * dt); P.x += (a.x - P.x) * q; P.z += (a.z - P.z) * q; break; } // 还蹭着：往他走过的线上靠
    const face = d > 0.3 && sp > 1 && this.new ? Math.atan2(dx, dz) : this.h; P.yaw = wrap(P.yaw + wrap(face - P.yaw) * (1 - Math.exp(-11 * dt))); return P;
  }
  spotAt(L, w, back, s) { const f = this.h, sx = -Math.cos(f) * s, sz = Math.sin(f) * s; return [L.x + sx * w - Math.sin(f) * back, L.z + sz * w - Math.cos(f) * back]; }
  goal(L, o, air, swim, v, dt) {
    const far = this.path.at(-7), rise = far ? Math.abs(L.y - far.y) : 0, up = !air && !swim && rise > 0.1 && rise > 0.25 * Math.hypot(L.x - far.x, L.z - far.z); // 在楼梯上跟紧一点，不然矮的再低两级，手就够不着了
    const W = o.wide, gap = up ? Math.min(o.gap, 0.32) : o.gap, back = (w) => Math.sqrt(Math.max(0.0225, gap * gap - w * w)), high = air && (() => { const f = this.floor(L.x, L.y, L.z, 0.3, 0.95); return f == null; })();
    if (high) { for (const s of [this.side, -this.side]) for (const k of TRY) { const [x, z] = this.spotAt(L, W * k, back(W * k), s); if (this.free(x, L.y, z)) return { x, y: L.y, z, st: S.AIR }; } }
    if (swim) for (const k of TRY) { const [x, z] = this.spotAt(L, W * k, back(W * k), this.side), f = this.floor(x, L.y, z, 1.25, 1.6), on = f != null && f > L.y + 0.05; if (this.free(x, on ? f : L.y, z)) return { x, y: on ? f : L.y, z, st: on ? S.GROUND : S.SWIM }; }
    // 平排能排多宽：自己这儿、前面那人这儿、他马上要到的地方，都放得下才行
    let best = 0, y = null; const look = v * 0.11, ax = L.x + (v > 0.5 ? (L.vx / v) * look : 0), az = L.z + (v > 0.5 ? (L.vz / v) * look : 0); if (!air && !swim) for (const k of TRY) { const w = W * k, s = this.side, [x, z] = this.spotAt(L, w, back(w), s), f = this.ok(x, L.y, z); if (f == null) continue; const cx = -Math.cos(this.h) * s * w, cz = Math.sin(this.h) * s * w; if (v > 0.5 && this.ok(ax + cx, L.y, az + cz) == null) continue; best = w; y = f; break; }
    if (best) { this.stuck = 0; this.w = best; const [x, z] = this.spotAt(L, best, back(best), this.side); return { x, y, z, st: S.GROUND }; }
    this.stuck += dt; if (o.flip && this.stuck > 0.35) { const [x, z] = this.spotAt(L, W, back(W), -this.side); if (this.ok(x, L.y, z) != null) { this.side = -this.side; this.stuck = 0; } } this.w = 0;
    // 窄：走他刚走过的线，隔一个人的距离
    const A = this.path; let left = gap, q = { x: L.x, y: L.y, z: L.z, up: air, swim }; for (let i = A.length - 1; i >= 0 && left > 0; i--) { const a = A[i], d = Math.hypot(a.x - q.x, a.y - q.y, a.z - q.z); if (d >= left) { const k = left / d; q = { x: q.x + (a.x - q.x) * k, y: q.y + (a.y - q.y) * k, z: q.z + (a.z - q.z) * k, up: a.up, swim: a.swim }; left = 0; } else { left -= d; q = a; } }
    if (left > 0.12) { const d = left, x = q.x - Math.sin(this.h) * d, z = q.z - Math.cos(this.h) * d, f = this.ok(x, q.y, z); if (f != null) return { x, y: f, z, st: S.GROUND }; } // 他还没走出这么远：站到他身后
    if (!q.up || air) { const f = q.up || q.swim ? null : this.floor(q.x, q.y, q.z, 0.4, 0.9); if (left < gap * 0.5) return { x: q.x, y: f ?? q.y, z: q.z, st: q.up ? S.AIR : q.swim ? S.SWIM : S.GROUND }; }
    for (const a of [2.6, -2.6, 3.14, 1.6, -1.6, 0.8, -0.8, 0]) { const x = L.x + Math.sin(this.h + a) * gap, z = L.z + Math.cos(this.h + a) * gap, f = this.ok(x, L.y, z); if (f != null) return { x, y: f, z, st: S.GROUND }; }
    return { x: L.x, y: L.y, z: L.z, st: L.st === S.SWIM ? S.SWIM : air ? S.AIR : S.GROUND };
  }
}
