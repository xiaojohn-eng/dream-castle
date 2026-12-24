// 先下地，后挪人。游戏自己要把人挪走时（送回大门口、飘过去、去找家里人、电梯到站、手拉手被带着、下过山车），
// 先看那边脚下的地、屋子到了没有；没到，人和画面留在原处等，等过半秒转一支铅笔。断了网最多等 15 秒，再不行就不挪；网慢可还在下的，墙和地到了就走，最多 30 秒。
// 全从外面接：不改 身体.js、玩法.js、玩具.js、电梯.js、手拉手.js。自己走到没下好的地边上，也转铅笔。
const S = { GROUND: 0, AIR: 1, HELD: 8 }; // 和 身体.js 的一样；不引它，免得多拖一块代码
export const 规 = {
  近: 10, //    那边身边这么远（米）的地都要到，不然一落地就看见蓝帘子
  断: 15, //    一个字节都没来，最多等几秒
  久: 16, //    网慢：等过这么久，墙和地到了就走，家具不等了
  顶: 30, //    网慢：再久也不等了，脚下有地就走
  慢: 0.5, //   等过这么久才转铅笔
  邻: 12, //    本来就在旁边、脚下也有地的，不用等
  梯: 6, //     电梯到了站，门最多关着等几秒；过了，脚下有地就开（墙还蓝也开）
  门: 0.8, //   电梯门开一扇要几秒（和 电梯.js 的 DOOR 一样）
};
const now = () => performance.now() / 1000, 层 = (y) => (y < 4.3 ? 'F1' : y < 9.6 ? 'F2' : 'RF'), 在里 = (x, y, P) => { let r = false; for (let i = 0, j = P.length - 1; i < P.length; j = i++) { const [a, b] = P[i], [c, d] = P[j]; if (b > y !== d > y && x < ((c - a) * (y - b)) / (d - b) + a) r = !r; } return r; }, 远 = (x, y, P) => { if (在里(x, y, P)) return 0; let d = 1e9; for (let i = 0, j = P.length - 1; i < P.length; j = i++) { const [a, b] = P[i], [c, e] = P[j], l = (c - a) ** 2 + (e - b) ** 2 || 1e-9, t = Math.max(0, Math.min(1, ((x - a) * (c - a) + (y - b) * (e - b)) / l)); d = Math.min(d, Math.hypot(x - a - t * (c - a), y - b - t * (e - b))); } return d; }, 隔 = (a, b) => Math.hypot(a.x - b.x, a.y - b.y, a.z - b.z);
const 画 = '<svg viewBox="0 0 100 100"><circle cx="50" cy="50" r="48" fill="#fff" opacity=".94"/><circle class="g-bi-q" cx="50" cy="50" r="27" fill="none" stroke="#7db4ee" stroke-width="5" stroke-linecap="round" stroke-dasharray="118 52"/><g class="g-bi-z"><g transform="translate(50 23) rotate(38)"><path d="M0 0L-6 -12H6Z" fill="#f3d3a2"/><path d="M0 0L-2.4 -4.8H2.4Z" fill="#3b4a5e"/><path d="M-6 -12H6V-36H-6Z" fill="#ffc62e"/><path d="M-2 -12H2V-36H-2Z" fill="#ffdc7a"/><path d="M-6 -36H6V-40H-6Z" fill="#b9c4d0"/><path d="M-6 -40H6V-44Q6 -47 3 -47H-3Q-6 -47 -6 -44Z" fill="#ff9db0"/></g></g></svg>';
const 样 = '.g-bi{position:absolute;left:50%;top:calc(14% + 108px);width:92px;height:92px;margin:-46px 0 0 -46px;z-index:70;pointer-events:none;opacity:0;transition:opacity .25s;filter:drop-shadow(0 3px 8px rgba(20,50,90,.25))}.g-bi.on{opacity:1}.g-bi svg{width:100%;height:100%;overflow:visible}.g-bi-z,.g-bi-q{transform-origin:50px 50px;animation:g-bi 1.8s linear infinite}@keyframes g-bi{to{transform:rotate(360deg)}}@media (max-height:480px){.g-bi{top:calc(14% + 86px);width:76px;height:76px;margin:-38px 0 0 -38px}}';

export class 等一等 {
  constructor(搬, g) { this.搬 = 搬; this.g = g; this.约 = null; this.站 = null; this.趟 = null; this.直 = 0; this.框 = new Map(); this.碰起 = null; this.空起 = null; this.账 = []; this.接救(); this.接飞(); this.接下(); this.接梯(); this.接手(); }

  // ---------- 那边好了没有 ----------
  /** 这一点在哪间屋（站在门口外一步也算） */
  房(p) { const y = 层(p.y + 0.3); let r = null, d = 1.5; for (const q of this.g.world.rooms) if (q.level === y) { const e = 远(p.x, -p.z, q.poly); if (e < d) { d = e; r = q.id; } } return r; }
  /** 落在那儿要哪几片地：屋里就是这间屋占到的那几片（隔壁的有墙挡着，看不见）；屋外、屋顶（四面敞着，亭子也是玻璃的）是身边十米。别的楼层不等 */
  要片(p) { const 搬 = this.搬, r = this.房(p); if (!r || 层(p.y + 0.3) === 'RF') return 搬.片.filter((q) => 搬.同层(q, p) && 搬.挨着(q, p, 规.近)); let b = this.框.get(r); if (!b) { const P = this.g.world.rooms.find((q) => q.id === r).poly, X = P.map((v) => v[0]), Z = P.map((v) => -v[1]); this.框.set(r, (b = [Math.min(...X) + 0.3, Math.max(...X) - 0.3, Math.min(...Z) + 0.3, Math.max(...Z) - 0.3])); } return 搬.片.filter((q) => 搬.同层(q, p) && (搬.挨着(q, p, 1) || ( q.box[0] < b[1] && q.box[1] > b[0] && q.box[2] < b[3] && q.box[3] > b[2]))); }
  /** 3 脚下没地；2 这间的墙没到；1 只差家具，或者远一点的地；0 都到了 */
  缺(p) {
    const 搬 = this.搬; let v = 0; for (const q of this.要片(p)) if (!q.地 && !q.放行) { if (搬.挨着(q, p, 1)) return 3; v = 1; }
    const r = this.房(p); if (!r) return v; const pk = this.g.world.pk, 没 = (id) => pk.byId[id] && !pk.groups[id] && (!搬.眼 || 搬.眼.包.has(id)); return 没(`shell_${r}`) ? 2 : 没(`furn_${r}`) ? 1 : v;
  }
  /** 现在就能去吗：都到了；或者就在旁边、脚下有地（同一间里挪几步，不拦） */
  能去(p) { const v = this.缺(p); return !v || (v < 3 && 隔(this.g.body, p) < 规.邻 && this.缺(this.g.body) >= v); }

  // ---------- 约好：好了就做，不行就退 ----------
  约好(c) { const o = this.约; if (o) { this.散(); if (o.丢) o.丢(); } c.t0 = o?.类 === c.类 ? o.t0 : now(); this.约 = c; this.催(c.p); }
  散() { this.约 = null; this.搬.等着 = null; }
  /** 那边的地、屋子排最前，别的先让开 */
  催(p) { const 搬 = this.搬; 搬.等着 = p; for (const q of this.要片(p)) if (!q.buf && !q.放行) { const e = 搬.有.get(q.url), k = 搬.挨着(q, p, 1) ? 1 : 3; if (e && !(e.级 <= k)) e.级 = k; 搬.下片(q, k); } const r = this.房(p), pk = this.g.world.pk; if (搬.眼) 搬.眼.看(9); else if (r) for (const id of [`shell_${r}`, `furn_${r}`]) if (pk.byId[id] && !pk.groups[id] && !pk.pending[id]) pk.load(id).catch(() => {}); 搬.让路(true); 搬.转(); }
  看约() {
    const c = this.约; if (!c) return; if (c.还要 && !c.还要()) { this.散(); c.丢?.(); return; } const v = this.缺(c.p), T = now(), t = T - c.t0, 来 = this.搬.账.来; if (c.来 !== 来) { c.来 = 来; c.动 = T; } const 断 = T - Math.max(c.动, c.t0) > 规.断, 成 = c.成 ? c.成() : v < (c.够 || 1) || (t > 规.久 && v < 2) || (t > 规.顶 && v < 3); if (!成 && !断 && t <= 规.顶) return; this.散(); this.账.push([c.类, +t.toFixed(2), v]); if (this.账.length > 40) this.账.shift(); (成 ? c.做 : c.退)?.();
  }
  /** 给 开场.js（去找家里人）、先后.js（三十分钟内回来）：好了回 true；等满了还不行，回 false */
  备好(p, 够 = 1) { return new Promise((ok) => { if (this.缺(p) < 够) return ok(true); this.约好({ 类: '备', p, 够, 做: () => ok(true), 退: () => ok(false), 丢: () => ok(false) }); const 看 = () => { if (this.约?.类 !== '备') return; this.看约(); if (this.搬.眼 && !this.搬.好了) this.搬.眼.看(9); setTimeout(看, 100); }; 看(); }); }

  // ---------- 接住会挪人的几处 ----------
  /** 掉下去、卡住了送回去 */
  接救() {
    const b = this.g.body, 老 = b.rescue; b.rescue = () => {
      if (this.约?.类 === '救') return; const a = { x: b.x, y: b.y, z: b.z, yaw: b.yaw }, n = b.events.length; 老.call(b); const p = { x: b.x, y: b.y, z: b.z, yaw: b.yaw }, v = this.缺(p); if (!v || (v < 3 && 隔(a, p) < 规.邻)) return;
      const 说 = b.events.splice(n), 稳 = this.站 || p, 留 = a.y > -3 && Number.isFinite(a.x + a.y + a.z + a.yaw) ? a : 稳; /* 已经掉到地底下的，站回刚才站稳的地方等，不对着一片空等 */ const 放 = (q) => { Object.assign(b, { x: q.x, y: q.y, z: q.z, yaw: q.yaw, px: q.x, py: q.y, pz: q.z, pyaw: q.yaw, vx: 0, vy: 0, vz: 0 }); };
      const 站回 = () => { 放({ ...稳, y: 稳.y + 0.1 }); b.set(S.AIR); this.g.cam?.snap?.(b); }; 放(留); b.set(S.HELD); this.约好({ 类: '救', p, 还要: () => b.st === S.HELD, 做: () => { 放(p); b.set(S.AIR); b.events.push(...说); this.g.cam?.snap?.(b); }, 退: 站回, 丢: () => { if (b.st === S.HELD) 站回(); } }); /* 等着的时候又点了回大门口：先站回来，不能一直悬着 */
    };
  }
  /** 飘过去：回大门口、小游戏集合都走这里 */
  接飞() {
    const P = this.g.play; if (!P?.fly) return; const 老 = P.fly; P.fly = (to, yaw, o = {}) => {
      const p = { x: to[0], y: to[1], z: to[2] }, 走 = (雾) => { this.直++; try { 老.call(P, to, yaw, o); if (雾 && P.f && !P.f.fog) P.f.fog = 0.0001; } finally { this.直--; } }; if (this.能去(p)) { if (this.约) this.散(); 走(false); return; }
      const 局 = o.sec || o.keep; this.约好({ 类: '飞', p, 做: () => 走(true), 退: 局 ? () => 走(true) : null }); /* 等过的，都蒙一层白云再落。小游戏排队形的，等满了也照旧去：那边会先站住 */
    }; this.原飞 = (p, yaw) => { 老.call(P, [p.x, p.y, p.z], yaw, {}); if (P.f) P.f.fog = 0.0001; };
  }
  /** 从座位上下来（过山车到站也是） */
  接下() { const T = this.g.toys; if (!T?.leave) return; const 老 = T.leave; T.leave = (quiet) => { const s = T.sit, f = T.from; if (!s || quiet || this.直 || !f?.at) return 老.call(T, quiet); const p = { x: f.at[0], y: f.at[1], z: f.at[2] }; if (this.能去(p)) return 老.call(T, quiet); if (this.约?.类 === '下') return; this.约好({ 类: '下', p, 还要: () => T.sit === s, 做: () => { 老.call(T, quiet); } }); }; }
  /** 电梯门能开了吗：墙和地到了就开，家具随后到；从到站算起满 6 秒，脚下有地就开 */
  梯好(p, q) { const v = this.缺(p); return !v || (v < 2 && this.要片(p).every((k) => k.地 || k.放行)) || (v < 3 && now() - q.站 > 规.梯); }
  /** 电梯：到了站，外头还没好，门先不开（只是我这台不开，别人照旧） */
  接梯() {
    const l = this.g.toys?.lift; if (!l?.now) return; const 老 = l.now, b = this.g.body; l.now = (t) => {
      老.call(l, t); if (l.at !== l.to) { if (l.busy && l.has(b)) { if (this.趟?.到 !== l.to) { this.趟 = { 到: l.to, 从: l.fr, 开: null, 约: false }; const p = { x: l.x + l.hx + 1.1, y: l.Y[l.to] + 0.05, z: l.z }; if (this.缺(p)) this.催(p); } /* 一动身就先下那一层 */ } return; } const q = this.趟; if (!q) return; if (q.到 !== l.to || !l.has(b, 0.1)) { this.趟 = null; if (!this.约) this.搬.等着 = null; return; }
      q.站 ??= now(); if (q.开 === null && !q.约) { const p = { x: l.x + l.hx + 1.1, y: l.Y[l.to] + 0.05, z: l.z }; if (this.梯好(p, q)) { q.开 = now(); if (!this.约) this.搬.等着 = null; } else if (!this.约) { q.约 = true; this.约好({ 类: '梯', p, 成: () => this.梯好(p, q), 丢: () => { q.约 = false; }, /* 等门时又点了别的，没去成：接着等门 */ 还要: () => this.趟 === q, 做: () => { q.开 = now(); }, 退: () => { this.趟 = null; const h = { x: p.x, y: l.Y[q.从] + 0.05, z: l.z }; if (this.原飞) this.原飞(h, Math.PI / 2); else b.place(h.x, h.y, h.z, Math.PI / 2); } }); } }
      if (q.开 === null) l.open = 0; else { const k = (now() - q.开) / 规.门; if (k >= 1 && !l.busy) this.趟 = null; else l.open = Math.min(l.open, Math.max(0, k)); }
    };
  }
  /** 手拉手、背着：带我的人走进了没下好的地方，我先站住等，好了站到他身边接着牵 */
  接手() {
    const H = this.g.net?.hold; if (!H?.view || !H.links) return; const 老 = H.view, b = this.g.body, g = this.g; H.view = (m, dt) => {
      const L = H.links, me = H.me, c = L.carrier(me), up = c ?? L.to(me), l = up != null ? H.M(up) : null, 行 = l && l.y >= -50 && !H.seat(up) && !H.seat(me); if (!行) { if (this.约?.类 === '拉') this.散(); this.拉 = null; return 老.call(H, m, dt); }
      const v = this.缺(l), q = this.拉; if (!q && v < 2) return 老.call(H, m, dt); if (!q) { const h = c != null ? g.col.down(b.x, b.y + 0.3, b.z, 3) : null; this.拉 = { x: b.x, y: h ? h.y : b.y, z: b.z, yaw: b.yaw }; this.约好({ 类: '拉', p: l, 够: 2, 做: () => { this.拉.好 = true; }, 退: () => { this.拉.散 = true; }, 丢: () => { if (this.拉) this.拉.散 = true; } }); }
      const s = this.拉; if (s.好 || v < 2) { this.拉 = null; if (this.约?.类 === '拉') this.散(); if (隔(s, l) >= 3) { const [x, y, z] = H.land({ x: l.x, y: l.y, z: l.z, st: S.GROUND }, l.yaw, [0.75, 0.5]); Object.assign(b, { x, y, z, px: x, py: y, pz: z, yaw: l.yaw, pyaw: l.yaw }); H.rope = null; H.led = null; H.air = 0; g.cam?.snap?.(b); g.net.cut?.(); } return 老.call(H, m, dt); }
      if (s.散) { this.拉 = null; if (c != null) L.off(H.t); else L.letGo(H.t); H.rope = null; Object.assign(b, { x: s.x, y: s.y, z: s.z, vx: 0, vy: 0, vz: 0 }); return 老.call(H, m, dt); } /* 等满了：松手，我留在这里 */
      L.me = me; L.tick(H.t, (k) => H.alive(k)); if (b.st !== S.HELD) b.set(S.HELD); H.put(m, s.x, s.y, s.z, s.yaw, 0, 0, 0); m.st = S.GROUND; m.q = null; m.act = null; H.st = S.GROUND; H.ref = null; H.mode ||= 'tow'; if (H.mode === 'ride') H.ride0 = { ...s, st: S.GROUND, v: [0, 0, 0] };
    };
  }

  // ---------- 每帧 ----------
  frame(dt) {
    const g = this.g, b = g.body, 地 = this.搬.地; this.看约(); if (b.ground && b.st === S.GROUND && !b.water && !地?.没到(b.x, b.y + 0.1, b.z)) this.站 = { x: b.x, y: b.y, z: b.z, yaw: b.yaw };
    const 坐车 = g.toys?.sit?.kind === 'co', 挡 = !this.约 && !坐车 && !!地 && (!!地.没到(b.x, b.y + 0.1, b.z) || 地.缺.some((q) => q.碰 && this.搬.挨着(q, b, 0.6))); /* 自己走到没下好的地边上，或者脚下的地还没到 */ const T = now(); if (挡) { this.空起 = null; this.碰起 ??= T; } else if (this.碰起 !== null && T - (this.空起 ??= T) > 0.3) this.碰起 = null; /* 按真钟点算：手机正卡着的时候，一帧的 dt 是封顶的，会少算 */
    this.理帘(); this.转笔((this.约 ? T - this.约.t0 : this.碰起 === null ? 0 : T - this.碰起) > 规.慢);
  }
  /** 蓝帘子只画自己这一层的（快上楼时，加上头顶那层；真碰着了的也画）。不然站在屋顶，一楼、二楼没到的地也蓝成一片 */
  理帘() { const b = this.g.body, t = now(); for (const c of this.搬.盖?.帘?.values() || []) { const q = c.q; if (q.碰 || this.搬.同层(q, b) || (b.y > q.y[0] - 2.2 && b.y <= q.y[0])) c.显 = t; c.m.visible = t - (c.显 ?? -9) < 0.6; } }
  转笔(on) { if (on === !!this.亮) return; this.亮 = on; if (!this.笔) { const d = (this.笔 = document.createElement('div')); d.className = 'g-bi'; d.innerHTML = `<style>${样}</style>${画}`; this.g.root.append(d); void d.offsetWidth; } this.笔.classList.toggle('on', on); }
  dispose() { this.散(); this.笔?.remove(); }
}
