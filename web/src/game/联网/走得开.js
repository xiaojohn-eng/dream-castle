// 困在高处下不来的（被人用车带上屋顶、塔顶的）：送回大门口。只在自己这台设备上看，不发、不收。
// 先看孩子是不是一直想走却走不开：推着摇杆（或跳）攒够 6 秒，还没走出 3 米。再一格格探路：门都当开着（孩子自己开得了），跳得上、跳得下的都算路。现在站的地方、六秒前站的地方，两处都没路才送；有路就不管。坐着、水里、电梯上、楼梯和爬梯那几块（身体的 thru）不查。地面上也查（农场边上有几处真困人）。
import { S } from '../身体.js';
export const DOWN = { low: -9, high: 3, near: 3, push: 6, cell: 0.25, r: 0.27, jump: 1.35, drop: 2.5, far: 4, many: 2500, all: 9000, over: 1.3, fly: 6, pit: 3, hang: 3 };
/** 高围栏、死夹道：孩子被人牵进去放下，里头走得出 4 米，可就是出不去（真身子推过一分钟）。[x 从, 到, z 从, 到, 高从, 到]。人在这几块里，走多远都接着数，水里和楼梯区也查；探路探完整块都没口子才送，以后图纸开了口子就自己不送了 */
export const PEN = [[-66.3, -47.7, -97.9, -84.2, -1, 3.2], [-27.7, -24.3, -65.7, -60.3, 2.2, 3.5], [-112.1, -41.5, 100.3, 101.75, -1, 3], [25.6, 28, -13.3, -10.9, -0.5, 7], [-28, -25.6, -13.3, -10.9, -0.5, 7]];
const out = (p, x, y, z) => x < p[0] || x > p[1] || z < p[2] || z > p[3] || y < p[4] || y > p[5], pen = (x, y, z) => PEN.find((p) => !out(p, x, y, z));
const WAY = [[1, 0], [-1, 0], [0, 1], [0, -1]], _o = { x: 0, y: 0, z: 0 }, _u = { x: 0, y: 1, z: 0 };
/** 从这儿一格格往外找：到得了 4 米外，或者下得去 2.5 米，就算走得开（true）。跳得上 1.35 米，矮栏杆跳得过。一回只查 60 格就歇，不卡画面 */
function* walk(g, x, y, z, p) {
  const c = g.col, D = DOWN, s = D.cell, seen = new Set([`0,0,${Math.round(y * 2)}`]), Q = [[0, 0, y, 0]];
  for (let n = 0; n < Q.length; n++) {
    if (n > (p ? D.all : D.many)) return true; if (n % 60 === 59) yield; const [i, j, h, sky, low] = Q[n], r = n < 9 && !p ? 0.15 : D.r; /* 挨着东西站的，头几步放宽 */ _o.x = x + i * s; _o.y = h + 0.5; _o.z = z + j * s; const up = sky ? (low ? 0.37 : D.jump) : Math.max(0.36, Math.min(D.jump, c.ray(_o, _u, D.jump + 0.7) - 0.65)); // 头顶矮就跳不高；sky：正腾空，第几格；low：从台边迈出去的，只能平着走、往下落
    for (const [a, b] of WAY) { const I = i + a, J = j + b, X = x + I * s, Z = z + J * s; let on = false; for (const k of [up, 0.37]) { const q = c.down(X, h + k + 0.02, Z, 60), Y = q?.y; if (!q || (q.ny < 0.5 && Y > h - 0.05)) continue; const m = Math.max(Y, h); if (c.deepest(X, m + 0.74, Z, r) || (Y < m - 0.3 && c.deepest(X, Y + 0.74, Z, r))) continue; if (p ? out(p, X, Y, Z) : y - Y > D.drop || Math.hypot(I * s, J * s) > D.far) return true; const w = `${I},${J},${Math.round(Y * 2)}`; if (!seen.has(w)) { seen.add(w); Q.push([I, J, Y, 0]); } on = true; break; }
      if (!on && sky < D.fly) for (const lo of [0, 1]) { const w = `${I},${J},${lo ? '_' : '^'}${Math.round(h * 2)}`; if (seen.has(w) || (lo ? c.deepest(X, h + 0.42, Z, D.r) || c.deepest(X, h + 0.74, Z, D.r) : low || !(up > D.over) || c.deepest(X, h + D.over + 0.3, Z, D.r) || c.deepest(X, h + D.over + 0.74, Z, D.r))) continue; seen.add(w); Q.push([I, J, h, sky + 1, lo]); } } // 落不了脚，可身子腾空过得去：矮栏杆一跳就过；台子边那格站不下，迈出去再落
  }
  return false;
}
/** 会动的东西（门、电梯、车）都当没有 */
const still = (g, f) => { const c = g.col, M = c.moving; c.moving = []; try { return f(); } finally { c.moving = M; } };
/** 先看现在站的，再看六秒前站的：有一处走得开就算走得开 */
function* both(g, p, a) { return (yield* walk(g, ...p)) || (Math.hypot(p[0] - a[0], p[1] - a[1], p[2] - a[2]) > 0.05 && (yield* walk(g, ...a))); }
/** 刷新网页，记着的那处还走得开吗。3 米以下的不查，都算走得开 */
export function roam(g, x, y, z) { if (!(y > DOWN.high) || !g.col?.ray) return true; const w = walk(g, x, y, z); for (;;) { const r = still(g, () => w.next()); if (r.done) return r.value; } }
/** 掉在电梯井里了：站在轿厢那一块，轿厢却在头顶上。井里没有按钮，层门自己开不了，别处不会这样 */
const pit = (g, b) => { const E = g.toys?.lift; return !!E && b.st !== S.HELD && Math.abs(b.x - E.x) < E.hx + 0.1 && Math.abs(b.z - E.z) < E.hz + 0.1 && b.y < E.y - 0.6 && b.y > E.Y[0] - 0.5; };
export class Down {
  constructor() { this.at = null; this.push = 0; this.w = null; this.pit = this.sky = this.y = this.hot = this.tries = 0; this.dir = null; }
  input(inp) { this.go = !!(inp.mx || inp.my || inp.x || inp.z || inp.jump); const [x, z] = inp.mx || inp.my ? [inp.mx, inp.my] : [inp.x || 0, inp.z || 0], l = Math.hypot(x, z); if (l > 0.2) { this.hot = 1; if (!this.dir) this.dir = [x / l, z / l]; else if ((x * this.dir[0] + z * this.dir[1]) / l < 0.5) this.tries = 3; } if (inp.jump || inp.dive) { this.hot = 1; this.tries++; } }
  /** 每帧看一眼。真走不开的，送回大门口，回 true */
  frame(g, dt) {
    const b = g.body, a = this.at, p = pen(b.x, b.y, b.z); this.pit = pit(g, b) ? this.pit + dt : 0; if (this.pit > DOWN.pit) return this.home(b); /* 不用他推，待满 3 秒就送 */ if (this.hung(b, dt)) return this.back(b); if (b.st === S.HELD || (!p && (b.water || b.plat)) || !(b.y > DOWN.low)) { this.at = this.w = null; this.led = b.st === S.HELD && !g.toys?.sit; return false; }
    if (!a || (p ? p !== this.pen : Math.hypot(b.x - a[0], b.y - a[1], b.z - a[2]) > DOWN.near)) { this.at = [b.x, b.y, b.z]; this.pen = p; this.push = this.led ? DOWN.push - 3 : 0; /* 刚被人牵过来的，松手后推三秒就查：他五秒后才能再牵 */ this.led = false; this.w = null; return false; }
    if (this.go) this.push += dt; if (!this.w) { if (this.push > DOWN.push && b.ground) { if (p) this.w = walk(g, b.x, b.y, b.z, p); else if (b.y > 3 && b.thru?.(b)) this.push = 0; else this.w = both(g, [b.x, b.y, b.z], a); } return false; }
    const r = still(g, () => this.w.next()); if (!r.done) return false; this.w = null; this.push = 0; return r.value ? false : this.home(b);
  }
  /** 悬着：脚没踩实，又不往下掉（卡在屋顶矮墙外的沟里、屋檐和墙的缝里）。跳不起来，上面的探路也不查它。他换过方向推，或者跳、扑按过三下（只朝一边推着不算：换个方向也许就出来了），再这样 3 秒才算；手没碰的不动他。平常跳、弹、拿着气球慢慢落，三秒里高矮都差得出半米 */
  hung(b, dt) { const on = b.ground || b.water || b.rail || b.plat || b.st === S.HELD; if (on || !(Math.abs(b.y - this.y) < 0.5)) { this.y = b.y; this.sky = on ? Math.max(0, this.sky - dt * 3) : 0; if (!this.sky) { this.tries = 0; this.dir = null; } } else if (this.tries > 2 && this.hot > 0) { this.hot -= dt; this.sky += dt; } return this.sky > DOWN.hang; }
  /** 送回刚才站稳的地方（身体自己会说「回到安全的地方啦」）；没有别的站稳的地方，就回大门口 */
  back(b) { const s = b.safe.at(-1); this.sky = 0; if (!s || Math.hypot(s.x - b.x, s.y - b.y, s.z - b.z) < 0.6) return this.home(b); this.at = this.w = null; this.push = 0; b.rescue(); return false; }
  home(b) { this.at = this.w = null; this.push = this.pit = 0; b.safe = [b.spawn]; b.savedN = 9; b.rescue(); return true; }
}
