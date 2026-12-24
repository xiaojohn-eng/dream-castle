// 小人的身体：固定 60 次一秒往前算。跑、跳、扑、滚、撞墙翻、游水、掉出世界回安全点。
// 只用碰撞.js，不碰画面，Node 里也能跑。脚底位置 x,y,z；朝向 yaw（0 = 脸朝 +Z）。
import { FEEL, jumpV } from './手感.js';

export const S = { GROUND: 0, AIR: 1, DIVE: 2, SLIDE: 3, ROLL: 4, TUMBLE: 5, GETUP: 6, SWIM: 7, HELD: 8 }; // HELD：坐着、骑着，位置由道具管
export const STEP = 1 / 60;
const RING = Array.from({ length: 6 }, (_, i) => [Math.cos((i * Math.PI) / 3), Math.sin((i * Math.PI) / 3)]);
const inPoly = (x, y, p) => { let c = false; for (let i = 0, j = p.length - 1; i < p.length; j = i++) { const a = p[i], b = p[j]; if (a[1] > y !== b[1] > y && x < ((b[0] - a[0]) * (y - a[1])) / (b[1] - a[1]) + a[0]) c = !c; } return c; };
const ang = (a) => Math.atan2(Math.sin(a), Math.cos(a));

export class Body {
  constructor(world, spawn, F = FEEL) {
    this.w = world; this.F = F; this.spawn = { ...spawn };
    this.waters = []; this.others = []; // others: [{x,y,z,vx,vz,r}]
    this.thru = null; this.keep = []; this.narrow = []; // narrow：门、洞口在哪 [x,y,z]，见 tight()
    // thru(p)：这儿可以互相穿过；keep：不许进的地方 [{ p: [[x,z]…], y0, y1 }]
    this.events = []; this.bounds = null; this.speedMul = 1; this.jumpMul = 1; this.canAct = true;
    this.respawns = 0; this.place(spawn.x, spawn.y, spawn.z, spawn.yaw || 0);
  }
  place(x, y, z, yaw = this.yaw || 0) {
    Object.assign(this, { x, y, z, yaw, vx: 0, vy: 0, vz: 0, st: S.AIR, t: 0, ground: false, coy: 0, buf: 0, cool: 0, wall: 0, slip: 0, nx: 0, ny: 1, nz: 0, water: null, plat: null, stepOff: 0, airT: 0, bonkT: 0, rail: null });
    this.px = x; this.py = y; this.pz = z; this.pyaw = yaw; this.safe = [{ x, y, z, yaw }]; this.safeT = 0; this.landV = 0;
  }
  ev(k, v) { if (this.events.length < 32) this.events.push([k, v]); }
  set(st) { this.st = st; this.t = 0; }
  get speed() { return Math.hypot(this.vx, this.vz); }

  /** 一步。i = {x,z: 想走的方向（世界，长度 ≤1）, jump, dive: 刚按下, jumpHeld, roll: 按住} */
  /** 坏数先收住：速度、位置、按键不是数，或者大得离谱，小步会切成天文数，画面就卡死（接错也接不住） */
  tidy(i) {
    const off = (v, m) => typeof v !== 'number' || !(v > -m && v < m); if (off(i.x, 2) || off(i.z, 2)) i.x = i.z = 0; if (off(this.vx, 80) || off(this.vy, 80) || off(this.vz, 80)) this.vx = this.vy = this.vz = 0;
    if (off(this.yaw, 1e4)) this.yaw = this.pyaw = 0; if (off(this.x, 400) || off(this.y, 300) || off(this.z, 400)) { if (this.st === S.HELD) { const s = this.spawn; this.x = s.x; this.y = s.y; this.z = s.z; } else this.rescue(); }
  }
  step(i, dt = STEP) {
    this.tidy(i); this.idle = Math.abs(i.x) + Math.abs(i.z) < 0.1;
    const F = this.F; this.px = this.x; this.py = this.y; this.pz = this.z; this.pyaw = this.yaw; this.t += dt; this.cool -= dt; this.stepOff *= Math.exp(-14 * dt); this.bonkT -= dt;
    if (this.st === S.HELD) return; if (this.rail) { this.rail(this, i, dt); return; } // 在转梯上：位置由 转梯.js 管
    this.buf = i.jump ? F.buffer : this.buf - dt; this.coy = this.ground ? F.coyote : this.coy - dt;
    const len = Math.min(1, Math.hypot(i.x, i.z)), ix = len ? i.x / Math.hypot(i.x, i.z) : 0, iz = len ? i.z / Math.hypot(i.x, i.z) : 0;
    const act = this.canAct;
    switch (this.st) {
      case S.GROUND: case S.AIR: {
        const max = this.water ? F.wadeSpeed : len > 0.98 ? F.runSpeed * this.speedMul : len < 0.45 ? F.walkSpeed * (len / 0.45) : F.walkSpeed + (F.runSpeed * this.speedMul - F.walkSpeed) * ((len - 0.45) / 0.53);
        if (this.ground) {
          const rev = len && this.vx * ix + this.vz * iz < 0 ? F.turnBoost : 1; this.toward(ix * max, iz * max, (len ? F.accel * rev : F.brake) * dt);
        } else if (len) { const sp = Math.max(this.speed, Math.min(F.airMax, max)); this.toward(ix * sp, iz * sp, F.airAccel * dt); }
        if (len) this.face(Math.atan2(ix, iz), F.turnRate * (this.ground ? 1 : 0.6) * dt);
        if (this.buf > 0 && this.coy > 0) this.jump(jumpV(F) * Math.sqrt(this.jumpMul));
        else if (act && i.dive && this.cool <= 0) this.dive(ix, iz, len);
        else if (act && i.roll && this.ground && this.cool <= 0) { this.set(S.ROLL); const s = Math.max(this.speed, F.rollSpeed * 0.85), y = len ? Math.atan2(ix, iz) : this.yaw; this.yaw = y; this.vx = Math.sin(y) * s; this.vz = Math.cos(y) * s; this.ev('roll'); }
        break;
      }
      case S.ROLL: {
        const y = len ? Math.atan2(ix, iz) : this.yaw; this.face(y, F.turnRate * F.rollTurn * dt); const v = F.rollSpeed * this.speedMul + (this.ground ? this.slope() * 5 : 0);
        this.toward(Math.sin(this.yaw) * v, Math.cos(this.yaw) * v, F.rollAccel * dt);
        if (this.buf > 0 && this.coy > 0) { this.jump(F.rollHop * Math.sqrt(this.jumpMul), true); }
        else if (i.dive && this.cool <= 0) this.dive(ix, iz, len);
        else if ((!i.roll && this.t > F.rollMin) || this.t > F.rollMax) { this.set(this.ground ? S.GROUND : S.AIR); this.cool = 0.12; }
        break;
      }
      case S.DIVE: this.toward(this.vx + ix * 2, this.vz + iz * 2, F.airAccel * 0.25 * dt); break;
      case S.SLIDE: this.toward(0, 0, 15 * dt); if (this.t > F.diveSlide) this.set(S.GETUP); else if (this.buf > 0 && this.ground && this.t > 0.08) this.jump(jumpV(F) * 0.92); break;
      case S.TUMBLE: if (this.ground) this.toward(0, 0, 13 * dt); if (this.t > F.tumbleTime && (this.ground || this.t > 1.6)) this.set(S.GETUP); break;
      case S.GETUP: this.toward(ix * F.runSpeed * 0.5 * len, iz * F.runSpeed * 0.5 * len, 26 * dt); if (len) this.face(Math.atan2(ix, iz), 6 * dt); if (this.t > (this.wasBonk ? F.getupTime : F.diveGetup)) { this.wasBonk = false; this.set(S.GROUND); this.cool = F.diveCooldown; } else if (this.buf > 0 && this.ground && this.t > 0.1) { this.wasBonk = false; this.jump(jumpV(F)); } break;
      case S.SWIM: { const m = F.waterSpeed * (i.roll ? 1.35 : 1); this.toward(ix * m * len, iz * m * len, 14 * dt); if (len) this.face(Math.atan2(ix, iz), 7 * dt); if (this.buf > 0) { this.jump(8.4); this.y += 0.05; this.ev('splash', 1); } break; }
    }
    if (this.st === S.HELD) return;
    // 重力、浮力
    if (this.st === S.SWIM) { const want = this.water.y - 0.60 + Math.sin(this.t * 2.2) * 0.03; this.vy += ((want - this.y) * 30 - this.vy * 7) * dt; }
    else if (!this.ground || this.vy > 0) { const up = this.vy > 0; this.vy -= (up ? (i.jumpHeld || this.st !== S.AIR || !this.cut ? F.gravityUp : F.cutGravity) : F.gravityDown) * dt; if (this.vy < -F.maxFall) this.vy = -F.maxFall; this.airT += dt; }
    this.move(dt);
    this.bump(dt);
    if (this.keep.length) this.fence(dt);
    this.liquid();
    this.guard(dt);
  }
  toward(tx, tz, d) { const dx = tx - this.vx, dz = tz - this.vz, l = Math.hypot(dx, dz); if (l <= d) { this.vx = tx; this.vz = tz; } else { this.vx += (dx / l) * d; this.vz += (dz / l) * d; } }
  face(y, k) { this.yaw = ang(this.yaw + ang(y - this.yaw) * Math.min(1, k)); }
  slope() { return Math.max(-0.6, Math.min(0.8, (this.nx * Math.sin(this.yaw) + this.nz * Math.cos(this.yaw)) / Math.max(0.3, this.ny))); }
  jump(v, keep) { this.vy = v; if (this.plat) { this.vx += this.plat.vx || 0; this.vz += this.plat.vz || 0; this.vy += Math.max(0, this.plat.vy || 0); } this.ground = false; this.coy = 0; this.buf = 0; this.airT = 0; this.cut = !keep; if (!keep) this.set(S.AIR); this.ev('jump', v); }
  dive(ix, iz, len) { const F = this.F, y = len ? Math.atan2(ix, iz) : this.yaw; this.yaw = y; const s = Math.max(F.diveSpeed, this.speed * 0.9); this.vx = Math.sin(y) * s; this.vz = Math.cos(y) * s; this.vy = this.ground ? F.diveGroundUp : Math.max(this.vy * 0.3, 0) + F.diveUp * 0.75; this.ground = false; this.coy = 0; this.airT = 0; this.set(S.DIVE); this.ev('dive'); }
  /** 翻一下：nx,nz 是被推开的方向 */
  bonk(nx, nz, power = 1) { if (this.st === S.HELD || this.rail || this.bonkT > 0) return; const F = this.F; this.vx = nx * F.bonkBack * power; this.vz = nz * F.bonkBack * power; this.vy = F.bonkUp * Math.min(1.5, power); this.ground = false; this.coy = 0; this.wasBonk = true; this.bonkT = 1.0; this.set(S.TUMBLE); this.ev('bonk', power); }

  move(dt) {
    const F = this.F, r = F.radius, cy = F.height - r - 0.02, n = Math.max(1, Math.ceil((Math.max(this.speed, Math.abs(this.vy)) * dt) / 0.09)), h = dt / n;
    let hitWall = 0, wx = 0, wz = 0;
    if (this.plat) { this.x += (this.plat.vx || 0) * dt; this.z += (this.plat.vz || 0) * dt; }
    for (let s = 0; s < n; s++) {
      this.x += this.vx * h; this.z += this.vz * h; this.y += this.vy * h;
      for (let k = 0; k < 5; k++) { // 球推出来
        const c = this.w.deepest(this.x, this.y + cy, this.z, r); if (!c) break;
        let dx = this.x - c.x, dy = this.y + cy - c.y, dz = this.z - c.z, d = Math.hypot(dx, dy, dz);
        if (c.inside) { dx = -dx; dz = -dz; dy = 0; d = Math.hypot(dx, dz); c.inside = false; if (d < 1e-6) { this.x += 0.02; continue; } this.x += (dx / d) * (d + r); this.z += (dz / d) * (d + r); continue; }
        if (d < 1e-6) { this.y += 0.02; continue; }
        const hd = Math.hypot(dx, dz), low = this.ground && c.y > this.y + F.stepUp * 0.9;
        if ((this.ground || this.st === S.SWIM) && hd > 0.02 && (low || dy < 0.0) && dy > -r * 0.92) { // 地上：横着推开，不往上爬
          const need = Math.sqrt(Math.max(0, r * r - dy * dy)); const q = (need - hd + 0.0008) / hd; if (q > 0) { this.x += dx * q; this.z += dz * q; } else break;
          const nx = dx / hd, nz = dz / hd, into = -(this.vx * nx + this.vz * nz); if (into > 0) { if (into > hitWall) { hitWall = into; wx = nx; wz = nz; } this.vx += nx * into; this.vz += nz * into; }
        } else { // 空中：照实推
          const q = (r - d + 0.0005) / d; this.x += dx * q; this.y += dy * q; this.z += dz * q; const nx = dx / d, ny = dy / d, nz = dz / d;
          const into = -(this.vx * nx + this.vy * ny + this.vz * nz);
          if (into > 0) { if (ny < 0.6) { const hv = hd > 1e-4 ? -(this.vx * dx + this.vz * dz) / hd : 0; if (hv > hitWall && ny < 0.45) { hitWall = hv; wx = dx / Math.max(hd, 1e-4); wz = dz / Math.max(hd, 1e-4); } this.vx += nx * into; this.vz += nz * into; if (ny < -0.5) this.vy = Math.min(this.vy, 0); else if (ny > 0.05 && this.vy < 0) this.vy += ny * into * 0.6; } else { this.vx += nx * into * 0.5; this.vz += nz * into * 0.5; if (this.vy < 0) this.vy = Math.max(this.vy, -2); } }
        }
      }
      this.probe(h);
    }
    this.hitWall = hitWall;
    if (hitWall > 0) {
      const F2 = this.st === S.ROLL ? F.bonkRoll : this.st === S.DIVE || this.st === S.SLIDE ? F.bonkDive : F.bonkRun;
      if (hitWall > F2) this.bonk(wx, wz, Math.min(1.4, hitWall / 7)); else if (hitWall > 3.5 && this.wall <= 0) { this.wall = 0.35; this.ev('wall', hitWall); }
    }
    this.wall -= dt;
  }
  probe(h) {
    if (this.vy > 0.8) { this.ground = false; this.plat = null; return; }
    const F = this.F, top = this.y + F.height - F.radius, snap = this.ground ? F.stepUp + 0.06 : Math.max(0.02, -this.vy * h * 0.5), len = F.height - F.radius + snap;
    let best = -1e9, bn = null, edge = null, m = null;
    const see = (dx, dz, main) => { const q = this.w.down(this.x + dx, top, this.z + dz, len); if (!q || q.y > this.y + F.stepUp + 0.02) return; if (q.ny < 0.62) { if (main) edge = [q.nx, q.ny, q.nz, q.y]; return; } const hc = main ? q.y : Math.min(q.y, q.y + (q.nx * dx + q.nz * dz) / q.ny); if (hc > best + (main ? 0 : 0.004)) { best = hc; bn = [q.nx, q.ny, q.nz]; m = q.m; } };
    see(0, 0, true); for (const [a, b] of RING) see(a * 0.2, b * 0.2, false);
    if (this.st === S.SWIM && best < this.water.y - 0.5) return;
    if (bn && best >= this.y - snap) {
      const v = -this.vy, was = this.ground, d = best - this.y;
      if (was && !m?.vy) this.stepOff -= d; this.y = best; [this.nx, this.ny, this.nz] = bn; this.vy = 0; this.ground = true; this.plat = m && (m.vx || m.vz || m.vy) ? m : null;
      if (!was) this.land(v);
    } else if (edge && edge[3] >= this.y - 0.05) { // 太陡：往下滑
      this.y = Math.max(this.y, edge[3]); const g = 14 * h; this.vx += edge[0] * g * 2; this.vz += edge[2] * g * 2; this.vy = Math.max(this.vy, -5); this.ground = false; this.plat = null;
    } else { this.ground = false; this.plat = null; }
  }
  land(v) {
    this.landV = v; this.airT = 0; if (v > 2) this.ev('land', v);
    if (this.st === S.DIVE) { this.set(S.SLIDE); return; }
    if (this.st === S.AIR || this.st === S.GROUND) { if (v > this.F.hardFall && !this.water) this.bonk(-Math.sin(this.yaw) * 0.2, -Math.cos(this.yaw) * 0.2, 0.8); else this.set(S.GROUND); }
    if (this.bounce) { const b = this.bounce(this); if (b) { this.vy = b; this.ground = false; this.set(S.AIR); this.cut = false; this.ev('boing', b); } }
  }
  /** 人撞人：各推开一半；扑过去、滚过去撞上，告诉对方（事件 hit），自己也弹一下 */
  bump(dt) {
    const F = this.F, R = F.radius * 2 - 0.06, free = this.others.length && this.thru?.(this);
    this.clk = (this.clk || 0) + dt; for (const o of this.others) {
      if (o.jam && this.clk - o.jamT > 0.25) { o.jam = 0; o.tight = null; } if (o.ghost || free) continue; const dx = this.x - o.x, dz = this.z - o.z, dy = this.y - o.y; if (Math.abs(dx) > R + 0.05 || Math.abs(dz) > R + 0.05 || Math.abs(dy) > F.height) continue;
      const d = Math.hypot(dx, dz) || 1e-3; if (o.id >= 0 && o.id < 8 && Math.abs(dy) <= F.height * 0.8) { if (d < R + 0.05) { o.jam = (o.jam || 0) + dt; o.jamT = this.clk; } if (o.jam > 0.4 && o.tight == null) o.tight = this.tight(o, d); if (o.jam > (o.tight || this.idle ? 0.5 : 3)) continue; } /* 挤住了：门口、窄过道、洞里半秒就互相穿过去；空地上都在使劲能顶 3 秒；站着不动的半秒后不再被推着走。分开了再算 */ if (d > R || this.thru?.(o)) continue; const nx = dx / d, nz = dz / d;
      if (dy > F.height * 0.55 && this.vy < 0) { this.vy = F.headBounce; this.ground = false; this.set(S.AIR); this.cut = false; this.vx += nx * 1.2; this.vz += nz * 1.2; this.ev('boing', 6); this.ev('hit', { id: o.id, nx: 0, nz: 0, p: 0.2 }); continue; }
      if (Math.abs(dy) > F.height * 0.8) continue;
      const push = Math.min(R - d, F.pushSoft * dt * 0.5); this.x += nx * push; this.z += nz * push;
      const rel = -((this.vx - (o.vx || 0)) * nx + (this.vz - (o.vz || 0)) * nz), mine = -(this.vx * nx + this.vz * nz);
      if (rel > F.bumpSpeed && this.bonkT <= 0) { if (mine > F.bumpSpeed * 0.6 && (this.st === S.DIVE || this.st === S.ROLL || this.st === S.SLIDE)) this.ev('hit', { id: o.id, nx: -nx, nz: -nz, p: Math.min(1.4, mine / 7) }); if (this.st === S.DIVE || this.st === S.ROLL) this.bonk(nx, nz, 0.6); }
      else if (mine > 0) { this.vx += nx * mine * 0.5; this.vz += nz * mine * 0.5; if (mine > 3 && this.wall <= 0) { this.wall = 0.3; this.ev('hit', { id: o.id, nx: -nx, nz: -nz, p: 0.25 }); this.ev('wall', mine); } }
    }
  }
  /** 是不是窄处：旁边 1.7 米里有门、有洞口；或者横着量，两边空的加起来不到 2.6 米（绕不开） */
  tight(o, d) {
    for (const p of this.narrow) if (Math.abs(p[0] - this.x) < 1.7 && Math.abs(p[2] - this.z) < 1.7 && Math.abs(p[1] - this.y) < 1.6) return true; if (!this.w.ray) return false; const nx = (this.x - o.x) / d, nz = (this.z - o.z) / d, y = Math.max(this.y, o.y) + 0.45; for (const k of [0.5, 0, 1, -0.7, 1.7]) { const p = { x: o.x + (this.x - o.x) * k, y, z: o.z + (this.z - o.z) * k }; if (this.w.ray(p, { x: -nz, y: 0, z: nx }, 2) + this.w.ray(p, { x: nz, y: 0, z: -nx }, 2) < 2.6) return true; } return false;
  }
  /** 不许进的地方：碰到边就轻轻弹回来，像碰到软垫，不翻、不响撞墙声 */
  fence(dt) {
    const r = this.F.radius * 0.6; let stuck = false; for (const k of this.keep) {
      if (this.y > k.y1 + (this.ground ? 0 : 1.6) /* 跳起来也越不过去 */ || this.y + this.F.height < k.y0) continue; const P = k.p, isIn = inPoly(this.x, this.z, P); let m = 1e9, qx = 0, qz = 0;
      for (let i = 0, j = P.length - 1; i < P.length; j = i++) { const a = P[j], b = P[i], ex = b[0] - a[0], ez = b[1] - a[1], t = Math.max(0, Math.min(1, ((this.x - a[0]) * ex + (this.z - a[1]) * ez) / (ex * ex + ez * ez || 1))), x = a[0] + ex * t, z = a[1] + ez * t, d = Math.hypot(this.x - x, this.z - z); if (k.open && k.open.includes(j)) continue; if (d < m) { m = d; qx = x; qz = z; } }
      if (!isIn && m > r) continue; const s = isIn ? -1 : 1; let nx = (this.x - qx) * s, nz = (this.z - qz) * s; const l = Math.hypot(nx, nz); if (l < 1e-4) { const n = this.speed || 1; nx = -this.vx / n || 0; nz = -this.vz / n || 1; } else { nx /= l; nz /= l; }
      if (isIn) stuck = true; const deep = isIn ? m + r : r - m, go = Math.min(deep, 0.12); this.x += nx * go; this.z += nz * go; // 一步最多挪 12 厘米：看着是滑出来，不是跳出来
      const into = -(this.vx * nx + this.vz * nz), out = Math.min(3, 1.4 + Math.max(0, into) * 0.35); if (into > -out) { this.vx += nx * (into + out); this.vz += nz * (into + out); } if (into > 0.6) { if (this.ground) { this.vy = 1.7; this.ground = false; this.coy = 0; } if (this.st === S.DIVE || this.st === S.ROLL) this.set(S.AIR); this.ev('soft', into); }
    }
    this.keepT = stuck ? (this.keepT || 0) + dt : 0; if (this.keepT > 1.2) { this.keepT = 0; this.rescue(); } // 最近的边要是实墙就推不出去：送回刚才站的地方
  }
  liquid() {
    let w = null; for (const q of this.waters) if (this.y < q.y + 0.02 && this.y > q.y - 2.6 && inPoly(this.x, this.z, q.poly)) { w = q; break; }
    const deep = w && this.y < w.y - 0.52 && this.st !== S.HELD;
    if (w && !this.water && this.vy < -2) this.ev('splash', -this.vy); this.water = w;
    if (deep && this.st !== S.SWIM && this.vy <= 0.5) { this.set(S.SWIM); this.ground = false; this.vy *= 0.35; this.wasBonk = false; }
    else if (this.st === S.SWIM && (!w || (this.ground && this.y > w.y - 0.5))) this.set(this.ground ? S.GROUND : S.AIR);
  }
  guard(dt) {
    const b = this.bounds; if (b) { const x = Math.max(b[0], Math.min(b[2], this.x)), z = Math.max(b[1], Math.min(b[3], this.z)); if (x !== this.x) this.vx = 0; if (z !== this.z) this.vz = 0; this.x = x; this.z = z; }
    this.safeT += dt; if (this.ground && !this.keepT && this.ny > 0.9 && !this.plat && !this.water && this.st === S.GROUND && this.safeT > 0.5 && this.fine(this)) { this.safeT = 0; this.savedN = 0; this.safe.push({ x: this.x, y: this.y, z: this.z, yaw: this.yaw }); if (this.safe.length > 12) this.safe.shift(); }
    if (!(this.y > -4) || !Number.isFinite(this.x + this.y + this.z)) this.rescue();
  }
  /** 这儿能不能当安全点：太低（掉到地底下了）、贴着地图边的不算 */
  fine(p) { const b = this.bounds; return p.y > -3 && Number.isFinite(p.x + p.y + p.z) && !(b && (p.x < b[0] + 1.5 || p.z < b[1] + 1.5 || p.x > b[2] - 1.5 || p.z > b[3] - 1.5)); }
  /** 回最近的安全点；连着救就往更早的点退；救了三回还站不住，或者没有能用的点，就回起点 */
  rescue() {
    this.respawns++; this.savedN = (this.savedN || 0) + 1; let L = this.safe.filter((p) => this.fine(p)), s = L.length > 1 ? L.splice(-2)[0] : L[0]; if (!s || this.savedN > 3) { s = this.spawn; L = []; this.savedN = 0; }
    Object.assign(this, { x: s.x, y: s.y + 0.4, z: s.z, yaw: s.yaw || 0, vx: 0, vy: 0, vz: 0, ground: false, water: null, plat: null, rail: null }); this.safe = L.length ? L : [this.spawn]; this.safeT = -1; /* 刚救回来这一秒半不记安全点 */ this.set(S.AIR); this.ev('rescue');
  }
}
export { inPoly, ang };
