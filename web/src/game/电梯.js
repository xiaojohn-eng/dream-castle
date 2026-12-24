// 透明电梯：走进去按 E 就走，在门口按 E 就来。到几楼、门开多少，都按大家共用的钟算，所以人人看到的一样。
// 服务端只记一个数：从几楼到几楼（1 + 从 × 3 + 到），时间是按下去的那一刻。
import { MovingBox } from './碰撞.js';
import { S, STEP } from './身体.js';
import { OP } from './网规.js';
const ID = 1384, DOOR = 0.8, SPEED = 1.6, TOW = 3, NAME = ['一楼', '二楼', '屋顶']; // 号和速度照 道具互动表.json 的 ATR.elevator；门开关各 0.8 秒；到站以后再扶别人 TOW 秒
const ease = (t) => t * t * (3 - 2 * t);
export class Lift {
  constructor(g, net, cab) {
    const [cx, cy] = cab.x_center, [w, d] = cab.x_size; Object.assign(this, { g, net, x: cx, z: -cy, hx: w / 2, hz: d / 2, Y: cab.x_stops.map((q) => q.z), lv: cab.x_stops.map((q) => q.level), tt: 0, open: 1, at: 0, busy: false }); this.y = this.py = this.Y[0];
    const { x, z, hx, hz } = this, box = (n, X, Z, a, b) => { const m = new MovingBox(`电梯${n}`, X, 0, 1, Z, a, b, 0); m.noCam = true; return g.col.addMoving(m); };
    this.floor = box('底', x + 0.04, z, hx + 0.06, hz); this.walls = [box('后', x - hx - 0.03, z, 0.03, hz), box('左', x, z - hz - 0.03, hx, 0.03), box('右', x, z + hz + 0.03, hx, 0.03)]; this.front = box('门', x + hx, z, 0.03, hz);
    this.land = this.Y.map((y, i) => { const m = box(`层门${i}`, x + hx + 0.07, z, 0.03, 0.5); m.y0 = y - 0.05; m.y1 = y + 2.3; return m; }); this.now(0); this.place(0);
  }
  /** 这一刻：轿厢多高、门开几成、停在哪层 */
  now(t) {
    const o = this.net.objs.get(ID), v = o?.val ? o.val - 1 : 0, f = Math.floor(v / 3) % 3, to = v % 3, Y = this.Y, run = f === to ? 0 : Math.max(2, Math.abs(Y[to] - Y[f]) / SPEED), e = run ? ((t - o.t) | 0) / 1000 : 99;
    this.to = to; this.fr = f; this.tow = run > 0 && e >= DOOR && e < DOOR + run + TOW; this.busy = e < run + DOOR * 2 && run > 0; this.y = Y[to]; this.open = 1; this.at = to; if (!this.busy) return;
    if (e < DOOR) { this.y = Y[f]; this.open = 1 - Math.max(0, e) / DOOR; this.at = f; } else if (e < DOOR + run) { this.y = Y[f] + (Y[to] - Y[f]) * ease((e - DOOR) / run); this.open = 0; this.at = -1; } else this.open = (e - DOOR - run) / DOOR;
  }
  place(vy) { const y = this.y; this.floor.y0 = y - 0.15; this.floor.y1 = y; this.floor.vy = vy; for (const m of [...this.walls, this.front]) { m.y0 = y; m.y1 = y + 2.2; } this.front.on = this.open < 0.4; this.land.forEach((m, i) => { m.on = !(i === this.at && this.open >= 0.4); }); }
  /** 每一步物理：自己的钟匀着走，慢慢对齐大家的钟；卡住过一下就直接对齐，人也一起带过去 */
  step() {
    const c = this.net.clock(), b = this.g.body, was = this.y, ride = this.has(b) && b.st !== S.HELD; this.tt = Math.abs(c - this.tt) > 300 ? c : this.tt + STEP * 1000 + (c - this.tt) * 0.1; this.py = was; this.now(this.tt); const dy = this.y - was; this.place(dy / STEP);
    if (ride && Math.abs(dy) > 0.2) { b.y = this.y; b.py = b.y; b.vy = 0; this.py = this.y; this.floor.vy = 0; }
  }
  /** 在轿厢里吗 */
  has(p, pad = 0) { return Math.abs(p.x - this.x) < this.hx + pad && Math.abs(p.z - this.z) < this.hz + pad && p.y > this.y - 0.5 && p.y < this.y + 2; }
  /** 别人站在里头：他的位置晚到一点点，高矮以轿厢为准，不然脚会陷进地板。网慢一两秒，差得出好几米，到站以后还要晚一阵才到：都扶着（tow），不然手拉手的孩子跟着他站到轿厢底下，会掉进井里 */
  carry(M) {
    if (!this.tow || M.st === S.HELD || Math.abs(M.x - this.x) >= this.hx || Math.abs(M.z - this.z) >= this.hz) return; const a = this.Y[this.fr], b = this.Y[this.to];
    if (M.y < Math.min(a, b) - 0.6 || M.y > Math.max(a, b) + 0.6 || (this.at >= 0 && M.st === S.AIR && M.y >= this.draw)) return; /* 不在这一趟的起止两层之间的不管；到站以后他自己在里头跳，照样看得见 */ M.y = this.draw; M.st = S.GROUND; M.vy = 0;
  }
  /** 站在这里能按什么 */
  near(b) {
    if (this.has(b)) { if (this.busy) return { tip: '', t: null }; const n = this.to === 0 ? 1 : this.to === 1 && this.fr !== 2 ? 2 : 0; return { tip: `坐电梯去${NAME[n]}`, go: n }; }
    const dx = b.x - this.x - this.hx; if (dx < -0.1 || dx > 1.7 || Math.abs(b.z - this.z) > 1.1) return null; const i = this.Y.findIndex((y) => Math.abs(b.y - y) < 0.9); if (i < 0 || (this.to === i && !this.busy)) return null; return this.busy ? { tip: this.to === i ? '电梯来了' : '电梯正忙，等一下', t: null } : { tip: '叫电梯', go: i };
  }
  go(i) { if (!this.busy && i !== this.to) this.net.objOp(ID, OP.SET, 1 + this.to * 3 + i); }
  /** 画面：轿厢和门 */
  frame() {
    this.draw = this.py + (this.y - this.py) * (this.g.acc / STEP); const E = this.g.world.anims?.elevator; if (!E) return; if (!E.mine) { E.mine = true; E.update = () => {}; } E.cab.position.y = this.draw;
    const k = `${this.at}|${this.open.toFixed(3)}|${E.landing.length}`; if (k === this.k) return; this.k = k; const o = ease(this.open); this.lv.forEach((l, i) => { if (i !== this.at) E.setOpen(0, l); }); E.setOpen(this.at < 0 ? 0 : o, this.lv[Math.max(0, this.at)]);
  }
}
