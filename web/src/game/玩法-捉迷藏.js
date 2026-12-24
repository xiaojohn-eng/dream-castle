// 变家具捉迷藏：走到家具旁边按「变成它」，就变得和它一模一样；找的人走过去按「抱」，抱对了噗一声变回小人，抱错了那件真家具蹦一下说「哎呀」。
// 接法（底座加一行，放在 pillowMod() 后面、climbHideMod() 前面）：this.mods.push(hideSeekMod());
//
// 一模一样：不另做模型。能变的家具在模型包里按名字单独留下（名单在 数据/捉迷藏.json，由 qa/游戏/捉迷藏/做数据.py 从包里取，不记坐标），变的人就剪那一份的面、用那一份的料。
// 平时这些家具照样并在一起画，不多画几次；谁被抱错了要蹦，才临时把那一份收起来，换一件会动的。
// 不用裁判：谁当找的人、谁变成了什么、谁被抱到，全是物件状态，服务端盖时刻，晚来的、断网回来的一看就对上。变着的人在哪、朝哪，就用他平时报的位置，不另发。
// r.set 用到的格子：0–2 每局开始（值=谁在找，一人一位）；3–5 每局都找到了；6 开舞会；8+号 变成第几件（250=和别人合一张）；16+号 被谁抱到；24+号 咕咕；32+号 星星；40+号 憋不住笑；48+号 抱错了第几件（200+号=坐到了谁身上）；56–60 会动的家具；61–65 它们被谁抱到。
import * as THREE from 'three';
import { S } from './身体.js';
import { Carry } from './抱扔.js';
import { TILE } from './玩法.js';
import { WHO, GAP } from './透.js';
import DATA from './数据/捉迷藏.json';

const P = DATA.play, PC = DATA.pieces, KD = DATA.kinds, RN = P.rounds, OWN = 3020, RIDE = 250, SIT = 200, LAUGH = 100, BENCH = PC.findIndex((q) => KD[q.k].two);
const C_ALL = 3, C_BALL = 6, C_BE = 8, C_GOT = 16, C_COO = 24, C_STAR = 32, C_HA = 40, C_OOPS = 48, C_BOT = 56, C_BGOT = 61, BOTS = 5;
const clamp = (v, a, b) => Math.min(b, Math.max(a, v)), ease = (t) => t * t * (3 - 2 * t), R = Math.random, rr = (a, b) => a + (b - a) * R(), now = () => performance.now(), clean = (n) => THREE.PropertyBinding.sanitizeNodeName(n), stem = (n) => (n || '').replace(/~\d+(_\d+)?$/, '');
const names = (l) => (l.length < 2 ? l[0] || '' : `${l.slice(0, -1).join('、')}和${l.at(-1)}`), ROOMS = Object.values(DATA.rooms);
const apart = (x, z, p) => { let c = false, d = 1e9; for (let i = 0, j = p.length - 1; i < p.length; j = i++) { const [a, b] = p[i], [e, f] = p[j]; if (b > z !== f > z && x < ((e - a) * (z - b)) / (f - b) + a) c = !c; const u = a - e, v = b - f, L = u * u + v * v, t = L ? clamp(((x - e) * u + (z - f) * v) / L, 0, 1) : 0; d = Math.min(d, Math.hypot(x - e - t * u, z - f - t * v)); } return c ? 0 : d; };
/** 在不在玩的那几间屋子里：门厅、圆厅、客厅、餐厅和紧挨着的 */
const TIE = { near: 2.2, high: 1.2, far: 6, low: -3, rest: 5000, pace: 1.5 }; // 合成双人椅：几米内、高低差、拉开几米松、地底、松开后歇几毫秒、一秒最多跟几米
export const inside = (x, y, z, m = 0.45) => y > -0.7 && y < 3.9 && ROOMS.some((p) => apart(x, z, p) <= m);

/** 十几把一样的椅子在包里是一件（还没拆的多份，或者底座已经合成一整块）：每把在哪照表，按离谁近拆回一把一把 */
const carve = (m, l) => {
  const v = new THREE.Vector3(), out = [], who = (x, z) => { let b = l[0], d = 1e9; for (const i of l) { const e = Math.hypot(x - PC[i].p[0], z - PC[i].p[1]); if (e < d) { d = e; b = i; } } return b; }, G = m.geometry; if (m.isInstancedMesh) { G.boundingBox || G.computeBoundingBox(); for (let k = 0; k < m.count; k++) { const M = new THREE.Matrix4(); m.getMatrixAt(k, M); M.premultiply(m.matrixWorld); G.boundingBox.getCenter(v).applyMatrix4(M); out.push([who(v.x, v.z), G, M]); } return out; }
  const a = G.attributes.position, ix = G.index, n = ix ? ix.count : a.count, W = new Float32Array(a.count * 2), own = new Map(); for (let k = 0; k < a.count; k++) { v.fromBufferAttribute(a, k).applyMatrix4(m.matrixWorld); W[k * 2] = v.x; W[k * 2 + 1] = v.z; }
  for (let k = 0; k < n; k += 3) { const t = [0, 1, 2].map((j) => (ix ? ix.getX(k + j) : k + j)), i = who((W[t[0] * 2] + W[t[1] * 2] + W[t[2] * 2]) / 3, (W[t[0] * 2 + 1] + W[t[1] * 2 + 1] + W[t[2] * 2 + 1]) / 3); let o = own.get(i); if (!o) own.set(i, (o = { id: new Map(), I: [] })); for (const q of t) { let u = o.id.get(q); if (u === undefined) o.id.set(q, (u = o.id.size)); o.I.push(u); } }
  for (const [i, o] of own) { const g = new THREE.BufferGeometry(); for (const [k, s] of Object.entries(G.attributes)) { const c = s.itemSize, A = new Float32Array(o.id.size * c); for (const [q, u] of o.id) for (let j = 0; j < c; j++) A[u * c + j] = s.getComponent(q, j); g.setAttribute(k, new THREE.BufferAttribute(A, c)); } g.setIndex(o.I); out.push([i, g, m.matrixWorld.clone()]); } return out;
};

export function hideSeekMod() { return new HideSeek(); }
export class HideSeek {
  constructor() { Object.assign(this, { kind: P.kind, name: P.name, at: P.at, r: 1.3, min: 1, max: 8, on: false, R: null, ph: '', k: -1, src: new Map(), cuts: new Map(), show: new Map(), hops: new Map(), solid: [], sent: {}, self: null, t: 0, bots: [], tags: [], had: new Map(), stars: 0 }); }
  init(g) {
    this.g = g; g.furni = this; this.net = g.net; this.C = g.carry; if (!g.play || !this.C) { console.warn('捉迷藏：要放在 playMod、carryMod 后面'); return; } g.play.add(this);
    const W = g.world, K = W.keepNames; this.nm = new Map(); this.many = new Map(); PC.forEach((q, i) => { for (const n of [...(q.m || []), ...(q.d || [])]) { if (q.p) { const L = this.many.get(clean(n)) || []; if (!L.includes(i)) L.push(i); this.many.set(clean(n), L); } else this.nm.set(clean(n), i); K?.add(n); K?.add(clean(n)); } });
    W.hooks?.push((id, p, grp) => this.unpack(id, grp)); for (const [id, grp] of Object.entries(W.pk?.groups || {})) this.unpack(id, grp);
    const H = g.hud.hud, mk = (tag, c, h = '') => { const e = document.createElement(tag); e.className = c; if (h) e.innerHTML = h; e.hidden = true; H.append(e); return e; };
    this.btn = mk('button', 'p-throw'); this.mini = mk('div', 'p-mini', '<button class="p-soft p-turn">转一转</button><button class="p-soft p-back">变回来</button>'); this.peek = mk('div', 'p-peek', '<b></b><span></span>'); this.btn.type = 'button';
    const tap = (e, f, up) => { e.addEventListener('pointerdown', (v) => { v.preventDefault?.(); v.stopPropagation?.(); if (v.pointerType && v.pointerType !== 'mouse') g.input.setTouch?.(true); e.classList.add('down'); f(); }); for (const k of ['pointerup', 'pointercancel', 'pointerleave']) e.addEventListener(k, () => { e.classList.remove('down'); up?.(); }); e.addEventListener('contextmenu', (v) => v.preventDefault?.()); };
    tap(this.btn, () => this.act()); tap(this.mini.querySelector('.p-turn'), () => { this.turning = true; }, () => { this.turning = false; }); tap(this.mini.querySelector('.p-back'), () => this.undo()); tap(this.peek, () => this.snd('叮', { rate: 0.8 + R() * 0.5, vol: 0.5 }));
    this.net.watch.push((k, o) => { if (k === '物件' && o && this.on) this.heard(o.id - OWN, o); }); this.wrap();
  }
  snd(n, o) { return this.g.sound?.snd?.play?.(n, o); }
  // ---------- 真家具：从模型包里认出来，平时并着画 ----------
  unpack(id, grp) {
    try {
      const by = new Map(), hits = [], lots = [], walk = (o) => { const l = this.many.get(clean(stem(o.name)))?.filter((q) => id === `furn_${PC[q].r}`); if (l?.length) { lots.push([l, o]); return; } const i = this.nm.get(clean(stem(o.name))) ?? this.nm.get(stem(o.name)); if (i !== undefined && id === `furn_${PC[i].r}`) { hits.push([i, o]); return; } for (const c of o.children) walk(c); }; walk(grp); if (!hits.length && !lots.length) return; grp.updateMatrixWorld(true); const inv = grp.matrixWorld.clone().invert();
      for (const [l, o] of lots) { for (const i of l) { by.set(i, { i, q: { block: '捉迷藏' }, L: [] }); hits.push([i, o]); } o.traverse((m) => { if (!m.isMesh || m.isSkinnedMesh || Array.isArray(m.material) || !m.geometry?.attributes?.position) return; let lm; for (let k = m; k && k !== grp && lm === undefined; k = k.parent) lm = k.userData?.x_lm; for (const [i, G, M] of carve(m, l)) by.get(i).L.push({ G, M: M.premultiply(inv), m: m.material, lm: G.attributes.uv1 ? lm : undefined }); }); }
      for (const [i, o] of hits) { if (PC[i].p) continue; let p = by.get(i); if (!p) by.set(i, (p = { i, q: { block: '捉迷藏' }, L: [] })); o.traverse((m) => { if (!m.isMesh || m.isInstancedMesh || m.isSkinnedMesh || Array.isArray(m.material) || !m.geometry?.attributes?.position) return; let lm; for (let k = m; k && k !== grp && lm === undefined; k = k.parent) lm = k.userData?.x_lm; p.L.push({ G: m.geometry, M: m.matrixWorld.clone().premultiply(inv), m: m.material, lm: m.geometry.attributes.uv1 ? lm : undefined }); }); }
      const Q = [...by.values()].filter((p) => p.L.length); Carry.prototype.merge.call({ g: this.g }, id, grp, Q); const gone = new Set(); for (const [i, o] of hits) if (by.get(i).L.length) { o.traverse((k) => gone.add(k)); o.removeFromParent(); } const W = this.g.world; if (W.movers) W.movers = W.movers.filter((m) => !gone.has(m.o)); for (const p of Q) this.src.set(p.i, p);
    } catch (e) { console.warn('捉迷藏：这一包没认出家具', id, e); }
  }
  /** 第几件真家具那一份；归抱扔管的（孩子矮凳、小熊）去它那儿拿 */
  part(i) { const q = PC[i]; return !q ? null : q.c ? this.C.src.get(q.c)?.p || null : this.src.get(i) || null; }
  /** 它现在摆在哪。被人搬走了的、还没下来的，没有 */
  real(i) { const q = PC[i], p = this.part(i); if (!p?.box || !p.c) return null; if (q.c && this.g.hands?.units.get(q.c)?.st !== '家') return null; const b = p.box; return { i, x: p.c.x, y: b.min.y, z: p.c.z, h: b.max.y - b.min.y, r: Math.min(0.7, Math.max(b.max.x - b.min.x, b.max.z - b.min.z) / 2) }; }
  /** 剪下来的一份：面是自己的，料就用真的那件正在用的 */
  cut(i) {
    const p = this.part(i), was = this.cuts.get(i); if (!p) return null; if (was?.p === p) return was; const b = p.box, L = p.parts.map((q) => { const g = q.b.mesh.geometry, n = new THREE.BufferGeometry(); for (const [k, a] of Object.entries(g.attributes)) n.setAttribute(k, new THREE.BufferAttribute(a.array.slice(q.v0 * a.itemSize, (q.v0 + q.nv) * a.itemSize), a.itemSize, a.normalized)); n.setIndex(new THREE.BufferAttribute(q.b.I0.slice(q.i0, q.i0 + q.ni).map((v) => v - q.v0), 1)); n.translate(-p.c.x, -b.min.y, -p.c.z); n.computeBoundingSphere(); return { n, m: q.b.mesh }; });
    const c = { p, L, h: b.max.y - b.min.y, rx: (b.max.x - b.min.x) / 2, rz: (b.max.z - b.min.z) / 2 }; c.r = Math.min(0.7, Math.max(c.rx, c.rz)); this.cuts.set(i, c); return c;
  }
  /** 没下来的先叫它下；同一样的别的一件先顶着 */
  pick(i) { let c = this.cut(i); if (c || !PC[i]) return c; this.fetch(PC[i].r); for (let j = 0; j < PC.length && !c; j++) if (PC[j].k === PC[i].k) c = this.cut(j); return c; }
  fetch(room) { const W = this.g.world, id = `furn_${room}`; if (room && W.pk?.byId?.[id] && !W.pk.groups[id] && !W.pk.pending[id] && !this.bad?.has(id)) W.pk.load(id)?.catch?.(() => (this.bad ||= new Set()).add(id)); }
  // ---------- 把一件家具摆出来 ----------
  put(key, i) { let e = this.show.get(key); const c = this.pick(i); if (!c) { this.lose(key); return null; } if (e && e.c === c) return e; if (e) this.lose(key); e = { c, i, o: new THREE.Group(), sq: 1, v: 0, sh: 0, up: 0, uv: 0, x: null, z: 0, ph: R() * 6 }; e.o.name = '变成的家具'; for (const q of c.L) { const m = new THREE.Mesh(q.n, q.m.material); m.userData.of = q.m; m.receiveShadow = q.m.receiveShadow; m.renderOrder = q.m.renderOrder; e.o.add(m); } const s = this.g.me?.shadow; if (s?.isMesh) { e.s = new THREE.Mesh(s.geometry, s.material); e.s.renderOrder = 1; e.s.scale.set(c.rx * 1.25, 1, c.rz * 1.25); e.o.add(e.s); e.s.position.y = 0.012; } this.g.world.scene.add(e.o); this.show.set(key, e); return e; }
  lose(key) { const e = this.show.get(key); if (!e) return; e.o.removeFromParent(); this.show.delete(key); }
  /** 摆在哪、朝哪；走一点就左摇右摆，挨一下就压扁弹起来 */
  pose(e, x, y, z, yaw, dt, o = {}) {
    if (e.x === null) { e.x = x; e.z = z; } const sp = clamp(Math.hypot(x - e.x, z - e.z) / Math.max(dt, 1e-3) / 0.5, 0, 1); e.x = x; e.z = z; e.w = (e.w || 0) + ((sp > 0.15 ? sp : 0) - (e.w || 0)) * (1 - Math.exp(-10 * dt)); e.v += (1 - e.sq) * 260 * dt; e.v *= Math.exp(-9 * dt); e.sq = clamp(e.sq + e.v * dt, 0.55, 1.35); e.sh = Math.max(0, e.sh - dt); if (e.uv || e.up) { e.uv -= 14 * dt; e.up += e.uv * dt; if (e.up <= 0) { e.up = 0; if (e.uv < -1) e.v -= 2.2; e.uv = 0; } }
    const t = this.t * 15 + e.ph, w = e.w, jig = e.sh > 0 ? Math.sin(e.sh * 46) * 0.07 * Math.min(1, e.sh * 3) : 0, k = clamp(e.sq * (o.sq ?? 1), 0.5, 1.4), f = 1 / Math.sqrt(k); e.o.position.set(x, y + e.up + (o.up || 0) + Math.abs(Math.sin(t)) * 0.035 * w, z); e.o.rotation.set(0, yaw + jig, Math.sin(t) * 0.055 * w + jig * 0.8 + (o.lean || 0)); e.o.scale.set(f, k, f); for (const m of e.o.children) { const q = m.userData.of; if (q && m.material !== q.material) m.material = q.material; } if (e.s) e.s.visible = e.up + (o.up || 0) < 0.12;
  }
  /** 真家具蹦一下：这一份先从大块里收起来，换一件会动的，蹦完再放回去 */
  hop(i, high = 1) { const p = this.part(i), a = this.real(i); if (!p || !a) return; let h = this.hops.get(i); if (!h) { const e = this.put(`h${i}`, i); if (!e || e.i !== i || e.c.p !== p) { this.lose(`h${i}`); return; } this.C.part(p, false); h = { e, p, a, t: 0 }; this.hops.set(i, h); } h.t = 0; h.e.uv = 2.5 * high; h.e.sh = 0.55; h.e.up = Math.max(h.e.up, 0.01); }
  unhop(i, h) { this.hops.delete(i); this.lose(`h${i}`); if (this.part(i) === h.p && this.real(i)) this.C.part(h.p, true); }
  // ---------- 谁是谁 ----------
  get me() { return this.net.slot; }
  get cast() { const o = this.k >= 0 ? this.R?.get(this.k) : null; if (!o) return null; const all = Math.round((o.pos?.[0] ?? 0) * 200) || o.val, n = [0, 1, 2, 3, 4, 5, 6, 7].filter((s) => all & (1 << s)).length; return { seek: o.val, all, n, solo: n < 2, t: o.t }; }
  /** 这一局里写的才算 */
  fresh(i) { const o = this.R?.get(i), c = this.R?.get(this.k); return o && c && ((o.t - c.t) | 0) >= -20 ? o : null; }
  live(s) { if (s === this.me) return this.R?.me !== false; const o = this.net.who.get(s); return !!o && !o.off && this.R?.seat(s) !== 3; }
  /** 还在这局里：掉了线、还给他留着位子的也算 */
  here(s) { return s === this.me ? this.R?.me !== false : this.net.who.has(s) && this.R?.seat(s) !== 3; }
  got(s) { return this.fresh(C_GOT + s) || (this.guess?.get(s) > now() ? { val: this.me + 1 } : null); }
  role(s) { const c = this.cast; if (!c) return null; if (s === this.me && !this.R?.me) return null; if (s !== this.me && this.R?.seat?.(s) === 3) return null; /* 他按了「不玩了」：马上变回小人（掉线的不算） */ if (!(c.all & (1 << s))) return this.R?.who.includes(s) ? '找' : null; return c.seek & (1 << s) || this.got(s) ? '找' : '藏'; }
  hiders() { const c = this.cast, L = []; if (c) for (let s = 0; s < 8; s++) if (c.all & (1 << s) && !(c.seek & (1 << s))) L.push(s); return L; }
  /** 还没被抱到的 */
  left() { return this.hiders().filter((s) => this.here(s) && !this.got(s)); }
  leftBots() { const L = []; for (let j = 0; j < BOTS; j++) if (this.fresh(C_BOT + j) && !this.fresh(C_BGOT + j) && !(this.guess?.get(`b${j}`) > now())) L.push(j); return L; }
  M(s) { return s === this.me ? this.g.view || this.g.body : this.net.who.get(s)?.m; }
  nick(s) { return this.net.nick?.(s) || '他'; }
  /** 他现在是第几件家具；-1 是和别人合着一张；没变就是 null */
  be(s) { if (this.ph === '舞') return this.tb < P.party - 3.2 && this.R?.who.includes(s) ? this.last(s) : null; if (this.ph !== '藏' && this.ph !== '找') return null; if (s === this.me) return this.self ? (this.self.ride != null ? -1 : this.self.i) : null; if (this.role(s) !== '藏') return null; const o = this.fresh(C_BE + s); return !o ? null : o.val === RIDE ? -1 : o.val - 1; }
  /** 舞会上变什么：最后变过的那件，没变过就抽一件 */
  last(s) { const v = this.R.get(C_BE + s)?.val; return v && v !== RIDE && PC[v - 1] ? v - 1 : Math.floor(this.R.rng(300 + s)() * PC.length); }
  boss(r, wait) { const L = r.who.filter((s) => s === this.me || !this.net.who.get(s)?.off), i = L.indexOf(this.me); return i >= 0 && wait > i * 0.5; }
  say(i, v, data) { if (now() - (this.sent[i] ?? -1e9) < 900) return; this.sent[i] = now(); this.R.set(i, v, data); }
  /** 谁来找：没当过的先来；二到四人一个，五人以上两个 */
  deal(k) { const r = this.R, L = r.who.filter((s) => this.live(s)), old = (s) => { let n = 0; for (let i = 0; i < k; i++) if ((r.get(i)?.val || 0) & (1 << s)) n++; return n; }, o = r.shuffle([0, 1, 2, 3, 4, 5, 6, 7], 20), S2 = [...L].sort((a, b) => old(a) - old(b) || o.indexOf(a) - o.indexOf(b)).slice(0, L.length > 4 ? 2 : 1); if (!L.length) return; this.say(k, S2.reduce((a, s) => a | (1 << s), 0), [L.reduce((a, s) => a | (1 << s), 0) / 200, 0, 0, 0]); }
  // ---------- 按一下 ----------
  /** 现在大按钮是什么。空的就是没有 */
  word() { const b = this.g.body; if (!this.on || !this.R?.me || this.g.toys?.sit || this.g.play.f) return ''; const a = this.role(this.me); if (a === '找') return this.ph === '找' ? '抱！' : ''; if (a !== '藏' || (this.ph !== '藏' && this.ph !== '找')) return ''; if (this.self) return '咕咕'; if (b.st !== S.GROUND && b.st !== S.AIR) return ''; return this.mates().length ? '一起变' : this.aim ? '变成它' : ''; }
  /** 和我牵着手、背着的家里人，也要是躲的 */
  mates() { const me = this.g.view || this.g.body, by = (s) => { const q = this.M(s); return !!q && Math.hypot(q.x - me.x, q.z - me.z) <= TIE.near && Math.abs(q.y - me.y) <= TIE.high; } /* 太远的合不上：对面也会不认 */; const H = this.net.hold, L = H?.links; if (!L || !this.net.on) return []; const m = new Set(L.chain?.(this.me) || []); const x = L.rider?.(this.me); if (x != null) m.add(x); m.delete(this.me); return [...m].filter((s) => this.role(s) === '藏' && this.here(s) && this.be(s) == null && by(s)); }
  act() {
    const w = this.word(), t = now(); if (!w || t - (this.actT ?? -1e9) < 380) return !!w; this.actT = t; if (w === '抱！') this.hug(); else if (w === '咕咕') this.coo(); else this.become(w === '一起变' ? this.mates() : []); return true;
  }
  become(L) {
    const g = this.g, b = g.body, m = g.view || b, i = L.length ? BENCH : this.aim?.i; if (i == null || i < 0) return; if (g.hands?.what?.()) g.hands.drop(); const H = this.net.hold; if (H?.links) { H.links.letGo?.(H.t ?? now()); H.links.off?.(H.t ?? now()); } if (g.toys) g.toys.emote = null;
    this.self = { i, yaw: 0, x: b.x, z: b.z, at: now() }; b.vx = b.vz = 0; this.tellMe(); for (const s of L) this.R.set(C_BE + s, RIDE, [this.me / 200, 0, 0, 0]); this.poof(m.x, m.y, m.z, 0.8); this.snd('啵'); this.snd('噗', { delay: 0.05 }); if (!this.told) { this.told = true; g.hud.toast(g.input?.touch ? '推一推就能挪，按「转一转」摆好样子。嘘……' : '推一推就能挪，按住 Shift 转一转，按 E 变回来。嘘……', 5200); } else g.hud.toast('藏好啦！嘘……', 1600);
  }
  tellMe() { const s = this.self, b = this.g.body; if (!s || s.ride != null) return; s.x = b.x; s.z = b.z; s.sy = s.yaw; s.told = now(); this.R.set(C_BE + this.me, s.i + 1, [b.x, b.y, b.z, Math.atan2(Math.sin(s.yaw), Math.cos(s.yaw))]); }
  /** 变回小人。身子一直在原地，卡不进墙；合着一张的，站到旁边空地上 */
  undo(quiet) { const s = this.self; if (!s) return; if (!quiet && now() - s.at < 450) return; if (s.ride != null) this.noT = now() + TIE.rest; this.self = null; this.turning = false; this.actT = now(); if (!quiet) this.R?.set(C_BE + this.me, 0); this.stand(s); const m = this.g.view || this.g.body; this.poof(m.x, m.y, m.z, 0.6); this.snd('啵', { rate: 1.2 }); }
  stand(s) { const g = this.g, b = g.body; if (s.ride == null) return; const a = s.from && !g.col.down?.(b.x, b.y + 0.6, b.z, 1.6) ? s.from : [b.x, b.y, b.z]; /* 脚下没有地：回到合上之前站的地方 */ const p = g.toys?.spot?.(...a) || a; b.place(p[0], p[1] + 0.02, p[2], b.yaw); }
  coo() { const t = now(); if (t - (this.cooT ?? -1e9) < 1600) return; this.cooT = t; const m = this.g.view || this.g.body, n = (this.cooN = (this.cooN || 0) + 1); this.R.set(C_COO + this.me, (n % 200) + 1); this.cooAt(m.x, m.y, m.z, 'me'); if (n <= P.two) { this.star(1); this.tag('咕咕　★', m, 1.3); } else this.tag('咕咕', m, 1.3); }
  cooAt(x, y, z, key) { const at = { x, y: y + 0.4, z }; this.snd('兔子', { at, rate: 1.25 }); this.snd('啵', { at, rate: 0.7, delay: 0.16 }); this.snd('啵', { at, rate: 0.62, delay: 0.36 }); const e = this.show.get(key), B = this.g.play.bits; if (e) { e.v += 2.4; e.sh = 0.3; } for (let i = 0; i < 4; i++) B.toss(i % 2 ? TILE.note : TILE.notes, x + rr(-0.2, 0.2), y + (e?.c.h ?? 0.8), z + rr(-0.2, 0.2), rr(-0.5, 0.5), rr(0.9, 1.6), rr(-0.5, 0.5), rr(0.1, 0.15), [1.3, 1.1, 0.5], 1.5, { g: -0.2, drag: 1.4, spin: rr(-1, 1), wait: i * 0.1 }); }
  star(n) { this.stars += n; this.sent[C_STAR + this.me] = 0; this.say(C_STAR + this.me, clamp(this.stars, 0, 200) + 1); }
  /** 找的人抱一下：身边最近的一件，真的假的都看着一样，抱了才知道 */
  hug() {
    const g = this.g, b = g.view || g.body, q = this.near(true); this.hugT = now(); if (!q) { this.snd('窸窣'); return; } g.body.yaw = Math.atan2(q.x - b.x, q.z - b.z); this.snd('抱起');
    if (q.s != null) { const L = [q.s, ...this.hiders().filter((s) => s !== q.s && this.be(s) === -1 && this.ridesOn(s) === q.s)]; for (const s of L) { this.found(s, this.me); (this.guess ||= new Map()).set(s, now() + 1500); this.R.set(C_GOT + s, this.me + 1); } this.star(L.length); return; }
    if (q.b != null) { this.foundBot(q.b); (this.guess ||= new Map()).set(`b${q.b}`, now() + 1500); this.R.set(C_BGOT + q.b, this.me + 1); this.star(1); return; } if (q.w != null) { this.tag('里面没有人', q, 1.4); this.snd('门_吱呀', { at: q }); return; }
    (this.nope ||= new Map()).set(q.i, now() + 5000); /* 刚抱错的，5 秒里先让给旁边的：站着连按也能换一把抱 */ this.oops(q.i); this.R.set(C_OOPS + this.me, q.i + 1);
  }
  ridesOn(s) { const o = this.fresh(C_BE + s); return o?.val === RIDE ? Math.round((o.pos?.[0] ?? 0) * 200) : null; }
  oops(i) { const a = this.real(i); if (!a) return; this.hop(i); const at = { x: a.x, y: a.y + a.h, z: a.z }; this.snd('弹簧', { at, vol: 0.7 }); this.snd('小孩_哎哟', { at, delay: 0.12, rate: 1.25 }); this.tag('哎呀', { x: a.x, y: a.y + a.h - 0.55, z: a.z }, 1.3); }
  /** 离我最近、伸手就到的一件。look=true 是找的人（人、柜子、会动的都算），不然只看能变的真家具 */
  near(look) {
    const b = this.g.view || this.g.body, fx = Math.sin(b.yaw), fz = Math.cos(b.yaw); let best = null, bs = 1e9; const hit = (q, r, h, bias = 0) => { const dx = q.x - b.x, dz = q.z - b.z, d = Math.hypot(dx, dz), s = d - r; if (s > P.reach || Math.abs(q.y - b.y) > 1.1 + (h || 0)) return; const w = s - 0.35 * ((dx * fx + dz * fz) / (d || 1)) + bias; if (w < bs) { bs = w; best = q; } };
    for (let i = 0; i < PC.length; i++) { const a = this.real(i); if (a && Math.abs(a.x - b.x) < 3 && Math.abs(a.z - b.z) < 3 && !(KD[PC[i].k].two && !look)) hit(a, a.r, 0, look && this.nope?.get(i) > now() ? 0.9 : 0); } if (!look) return best;
    for (const s of this.left()) { if (s === this.me) continue; const m = this.M(s), i = this.be(s); if (!m || i === -1 || m.y < -50) continue; const c = i == null ? null : this.show.get(`s${s}`)?.c, sit = this.g.toys?.bySlot?.get(s)?.hide; hit({ s, x: m.x, y: m.y, z: m.z, h: c?.h ?? 1 }, c?.r ?? 0.36, sit ? 1 : 0, -0.15); }
    for (const j of this.leftBots()) { const e = this.show.get(`b${j}`); if (e?.x != null) hit({ b: j, x: e.x, y: e.o.position.y, z: e.z, h: e.c.h }, e.c.r, 0, -0.15); }
    for (const w of this.g.hide?.list?.() || []) if (w.no && w.who < 0 && w.real) hit({ w: w.no, x: w.x, y: w.y, z: w.z, h: 1 }, 0.4, 0, 0.2); return best;
  }
  // ---------- 一起玩的事 ----------
  heard(i, o) {
    if (i < C_BE || i > C_BGOT + BOTS) return; const old = this.had.get(i); this.had.set(i, o.t); if (old === o.t || !o.val || !this.fresh(i)) return; const s = i & 7;
    if (i < C_GOT) { if (s === this.me && o.val === RIDE && !this.self && this.role(s) === '藏') this.ride(Math.round((o.pos?.[0] ?? 0) * 200)); } else if (i < C_COO) { if (!(this.guess?.get(s) > now())) this.found(s, o.val - 1); } else if (i < C_STAR) { if (s !== this.me) { const m = this.M(s); if (m) this.cooAt(m.x, m.y, m.z, `s${s}`); } } else if (i >= C_HA && i < C_OOPS) { if (s !== this.me) this.giggle(this.M(s), `s${s}`); }
    else if (i >= C_OOPS && i < C_BOT) { if (s !== this.me) { if (o.val >= SIT) this.sat(o.val - SIT); else this.oops(o.val - 1); } } else if (i >= C_BGOT) { const j = i - C_BGOT; if (!(this.guess?.get(`b${j}`) > now())) this.foundBot(j); }
  }
  /** 小的牵着大的：两个人合成一张双人椅，我就跟着他 */
  /** 能不能和他合成一张：他真的变成了双人椅，人就在我身边。1 能，0 不能，-1 还没看见他。谁都能往我这格写字，所以要自己核 */
  tie(lead) { const o = this.net.who.get(lead), q = o?.m, b = this.g.body; if (!o || lead === this.me || now() < (this.noT ?? 0) || this.be(lead) !== BENCH) return 0; if (!o.drawn || q.y < -50) return -1; return Math.hypot(q.x - b.x, q.z - b.z) <= TIE.near && Math.abs(q.y - b.y) <= TIE.high && q.y > TIE.low ? 1 : 0; }
  bind(lead) { const b = this.g.body; this.self = { ride: lead, i: BENCH, yaw: 0, at: now(), from: [b.x, b.y, b.z] }; }
  /** 带着我的那位不对劲：马上变回小人站好，歇 5 秒再说 */
  loose() { if (!this.self) return; this.self.at = -1e9; this.undo(); }
  ride(lead) { if (this.tie(lead) !== 1) { this.say(C_BE + this.me, 0); return; } const g = this.g; if (g.hands?.what?.()) g.hands.drop(); if (g.toys?.sit) g.toys.leave(); this.bind(lead); const m = g.view || g.body; this.poof(m.x, m.y, m.z, 0.7); this.snd('啵'); g.hud.toast(`你和${this.nick(lead)}变成一张双人椅啦！`, 3200); }
  /** 抱对了：噗一声变回小人，两个人都笑 */
  found(s, by) {
    const g = this.g, m = this.M(s), B = g.play.bits; if (s === this.me) { const q = this.self; this.self = null; this.turning = false; if (g.toys?.sit) g.toys.leave(); if (q) this.stand(q); const b = g.body; if (b.st === S.GROUND) { b.vy = 5; b.ground = false; b.set(S.AIR); } this.laughT = now() + 350; g.hud.toast(`被${this.nick(by)}抱到啦！来，一起去找`, 3600); } else if (by === this.me) { this.laughT = now() + 350; g.hud.toast(`找到${this.nick(s)}啦！`, 2600); } else if (this.R?.me) g.hud.toast(`${this.nick(by)}找到了${this.nick(s)}`, 2200);
    if (!m || m.y < -50) return; const at = { x: m.x, y: m.y + 0.6, z: m.z }; this.poof(m.x, m.y, m.z, 1); this.snd('噗', { at }); this.snd('啵', { at, delay: 0.06 }); this.snd('小孩_笑', { at, delay: 0.25 }); this.snd('小孩_哇', { at, delay: 0.1, vol: 0.7 }); this.lose(`s${s}`); for (let i = 0; i < 9; i++) { const a = R() * 6.28; B.toss(TILE.star, m.x, m.y + 0.7, m.z, Math.cos(a) * rr(0.6, 1.8), rr(1.8, 3.4), Math.sin(a) * rr(0.6, 1.8), rr(0.08, 0.14), [1.5, 1.05, 0.35], 1.3, { g: 4 }); }
  }
  foundBot(j) { const e = this.show.get(`b${j}`), B = this.g.play.bits; if (e?.x != null) { const p = e.o.position, at = { x: p.x, y: p.y + 0.4, z: p.z }; this.poof(p.x, p.y, p.z, 1); this.snd('噗', { at }); this.snd('小孩_笑', { at, delay: 0.1, rate: 1.2 }); for (let i = 0; i < 12; i++) { const a = R() * 6.28; B.toss(i % 3 ? TILE.star : TILE.petal, p.x, p.y + 0.5, p.z, Math.cos(a) * rr(0.5, 1.7), rr(1.8, 3.6), Math.sin(a) * rr(0.5, 1.7), rr(0.08, 0.14), i % 3 ? [1.5, 1.05, 0.35] : [1.4, 0.7, 0.9], 1.4, { g: 3.6 }); } this.tag('找到我啦！', { x: p.x, y: p.y, z: p.z }, 1.6); } this.lose(`b${j}`); this.laughT = now() + 300; this.sayLeft = now() + 1500; }
  giggle(m, key) { if (!m) return; const e = this.show.get(key), at = { x: m.x, y: m.y + 0.5, z: m.z }; this.snd('小孩_笑', { at, vol: 0.9, rate: 1.1 }); if (e) { e.sh = 1; e.v += 1.5; } for (let i = 0; i < 3; i++) this.g.play.bits.toss(TILE.note, m.x, m.y + (e?.c.h ?? 1), m.z, rr(-0.4, 0.4), rr(0.7, 1.2), rr(-0.4, 0.4), 0.1, [1.3, 0.8, 1], 1.2, { g: -0.2, wait: i * 0.12 }); }
  /** 被人一屁股坐上来：压扁，弹开，忍不住嘿嘿 */
  sat(s) { const key = s === this.me ? 'me' : s >= 20 ? `b${s - 20}` : `s${s}`, e = this.show.get(key), m = s >= 20 ? e?.o.position : this.M(s); if (e) { e.sq = 0.6; e.v = 3; } if (m) { const at = { x: m.x, y: m.y + 0.5, z: m.z }; this.snd('弹簧', { at }); this.snd('小孩_笑', { at, delay: 0.2, vol: 0.8 }); } }
  poof(x, y, z, k = 1) { const B = this.g.play.bits; for (let i = 0; i < 9 * k; i++) { const a = R() * 6.28, d = rr(0.2, 0.5); B.toss(TILE.puff, x + Math.cos(a) * d, y + rr(0.15, 0.9), z + Math.sin(a) * d, Math.cos(a) * rr(0.4, 1.1), rr(0.2, 0.9), Math.sin(a) * rr(0.4, 1.1), rr(0.22, 0.38), [1.05, 1.02, 0.98], rr(0.5, 0.85), { g: -0.3, drag: 3, spin: rr(-1, 1), a: 0.85 }); } }
  /** 头顶冒一句字：哎呀、咕咕 */
  tag(t, p, sec) { const e = document.createElement('div'); e.className = 'g-say'; e.textContent = t; this.g.hud.hud.append(e); this.tags.push({ e, x: p.x, y: p.y + 1.15, z: p.z, until: now() + sec * 1000 }); if (this.tags.length > 6) this.tags.shift().e.remove(); }
  // ---------- 底子叫 ----------
  late(r) { return r.get(C_BALL) == null; }
  spot(r) { return r.time < 0 ? null : [...this.place(this.me, 8, 1.9), Math.PI]; }
  /** 圈边上第几个位置，脚下要平 */
  place(i, n, d) { const a = (i / Math.max(1, n)) * Math.PI * 2 + 0.4, x = P.at[0] + Math.sin(a) * d, z = P.at[2] + Math.cos(a) * d, h = this.g.col.down(x, P.at[1] + 1.2, z, 2.4); return [x, h ? h.y : P.at[1], z]; }
  begin(r) { Object.assign(this, { R: r, on: true, k: -1, ph: '', self: null, sent: {}, stars: 0, cooN: 0, startT: null, bots: [], guess: new Map(), told: false, aim: null, out: 0, lone: 0, ball: false }); this.had.clear(); for (let i = C_BE; i < C_BGOT + BOTS; i++) { const o = r.get(i); if (o) this.had.set(i, o.t); } const v = r.get(C_STAR + this.me)?.val; if (v) this.stars = v - 1; this.rooms = [...new Set(PC.map((q) => q.r).filter(Boolean))]; const m = this.g.hud.hud.querySelector?.('.m-btn[aria-expanded="true"]'); m?.click?.(); }
  end() {
    if (this.self) { const s = this.self; this.self = null; this.stand(s); } this.on = false; this.R = null; this.k = -1; this.ph = ''; this.turning = false; for (const [i, h] of [...this.hops]) this.unhop(i, h); for (const k of [...this.show.keys()]) this.lose(k); this.solid = []; this.guess?.clear(); this.restore(); this.paintBtn(); this.g.hud.hud.classList.remove('p-game', 'p-hide'); this.peek.hidden = true; this.tune(false); if (this.g.play.f?.keep) this.g.play.free();
  }
  tune(v) { if (v === !!this.mus) return; this.mus = v; const s = this.g.sound; if (!s?.hold) return; if (v) { s.hold(true); s.snd?.music?.('小游戏', 1.5); } else s.auto?.(); }
  step(a, b) { if (typeof a === 'number') this.shove(); else this.run(a, b); }
  run(r, dt) {
    const t = r.time, g = this.g; this.tune(!!r.me); if (this.rooms?.length && (this.roomT = (this.roomT || 0) - dt) < 0) { this.roomT = 0.6; const q = this.rooms[0], W = g.world; if (!W.pk || W.pk.groups[`furn_${q}`] || this.bad?.has(`furn_${q}`)) this.rooms.shift(); else this.fetch(q); } // 几间屋子的家具先叫下来，一次一间
    let k = -1; for (let i = 0; i < RN; i++) if (r.at(i) != null) k = i; this.k = k; const ball = r.at(C_BALL);
    if (ball != null) { this.tb = t - ball; if (this.ph !== '舞') this.enter('舞'); this.dance(r, dt); if (this.tb > P.party) r.finish(); return; } if (k < 0) { this.ph = ''; if (this.boss(r, t)) this.deal(0); return; }
    const c = this.cast, start = r.at(k), hide = c.solo ? P.solo : P.hide, all = this.fresh(C_ALL + k) ? r.at(C_ALL + k) : null, end = Math.min(all ?? 1e9, start + hide + P.seek), tk = (this.tk = t - start); this.ts = tk - hide; this.hideLen = hide; this.endT = end; this.allGot = all != null;
    if (this.startT !== c.t) { const back = this.startT == null && tk > 4; this.startT = c.t; this.fresh0(c, back); } const ph = tk < hide ? '藏' : t < end ? '找' : '现'; if (ph !== this.ph) this.enter(ph);
    if (ph === '现') { if (t > end + P.show) { if (k + 1 < RN) { if (this.boss(r, t - end - P.show)) this.deal(k + 1); } else if (this.boss(r, t - end - P.show)) this.say(C_BALL, 1); } return; }
    this.keepSelf(r, dt); if (c.solo) this.drive(r, dt); this.watchOver(r, dt, c); if (ph === '找') { this.tickle(r); const n = this.left().length, m = this.leftBots().length, was = this.hiders().some((s) => this.got(s)) || [0, 1, 2, 3, 4].some((j) => this.fresh(C_BGOT + j)); if (was && !n && !m && this.boss(r, 1)) this.say(C_ALL + k, 1); }
  }
  /** 新的一局：都回到圈里。半路断线回来的，原来是什么还是什么 */
  fresh0(c, back) {
    const g = this.g, r = this.R, me = this.me; this.self = null; this.turning = false; this.out = 0; this.good = null; this.cooN = 0; this.haN = -1; this.bots = []; this.guess.clear(); this.lone = 0; if (!r.me) return; this.backT = back ? now() : null; if (back) { this.wake(); return; } const L = []; for (let s = 0; s < 8; s++) if (c.all & (1 << s)) L.push(s); const seek = !!(c.seek & (1 << me)), i = Math.max(0, L.indexOf(me)), p = seek ? this.place(i, L.length, c.n > 4 ? 0.55 : 0.05) : this.place(i, L.length, 1.5), b = g.view || g.body, d = Math.hypot(b.x - p[0], b.z - p[2]), yaw = seek ? 0 : Math.PI; if (g.hands?.what?.()) g.hands.drop();
    r.fly(p, yaw, { ...(d < 7 && Math.abs(b.y - p[1]) < 1.5 ? { sec: 1, h: 0.9 } : {}), done: () => this.look(yaw) }); g.hud.toast(c.solo ? '家里有几件家具会动！数到六，去把它们抱出来' : seek ? '这一局你来找！先捂好眼睛' : '快去找一件家具，走到旁边按「变成它」', 4200);
  }
  /** 掉了线又回来、网页刷新过：我原来是什么家具，接着是什么 */
  wake() { const o = this.fresh(C_BE + this.me); if (this.self || !o?.val || this.role(this.me) !== '藏' || this.g.toys?.sit) return; if (this.backT == null || now() - this.backT > 8000) { this.say(C_BE + this.me, 0); return; } /* 刚回来那几秒才照着接；平时我没变，那格却有字，是别人写的：擦掉 */ if (o.val === RIDE) { const lead = Math.round((o.pos?.[0] ?? 0) * 200), k = this.tie(lead); if (k === 1) this.bind(lead); else if (!k) this.say(C_BE + this.me, 0); } else if (PC[o.val - 1]) { this.self = { i: o.val - 1, yaw: o.pos?.[3] ?? 0, x: 0, z: 0, at: now(), told: now() }; const b = this.g.body, p = o.pos; if (p && Math.hypot(p[0] - b.x, p[2] - b.z) > 1.5 && inside(p[0], p[1], p[2])) { b.place(p[0], p[1] + 0.02, p[2], p[3]); this.g.cam?.snap?.(b); } } }
  keepSelf(r) {
    const s = this.self, b = this.g.body; if (!s) { if (!this.g.play.f && (this.wkT ?? 0) < now()) { this.wkT = now() + 700; if (now() - (this.actT ?? -1e9) > 1500) this.wake(); } return; } if (this.role(this.me) !== '藏' || !r.me) { this.self = null; this.stand(s); return; }
    if (s.ride != null) { const o = this.net.who.get(s.ride); if (o && this.be(s.ride) === BENCH) s.bad = 0; else if (!o || now() - (s.bad ||= now()) > 700) this.loose(); return; } const o = this.fresh(C_BE + this.me), dry = now() - (s.told || 0); if ((!o || o.val !== s.i + 1) && dry > 1000) this.tellMe(); else if (dry > 2000 && b.speed < 0.05 && (Math.hypot(b.x - s.x, b.z - s.z) > 0.3 || Math.abs(s.yaw - s.sy) > 0.2)) this.tellMe(); // 停稳了补报一句位置：半路进来的人、断了线的时候都用得上
  }
  /** 看着点：跑出屋子的带回来；找的人或躲的人全走了，重新分 */
  watchOver(r, dt, c) {
    const g = this.g, b = g.body; if (this.role(this.me) === '藏' && !g.play.f) { if (inside(b.x, b.y, b.z)) { this.out = 0; if (b.st === S.GROUND || g.toys?.sit) this.good = [b.x, b.y, b.z]; } else if ((this.out += dt) > 0.6 && !this.outT) { this.outT = true; g.hud.toast('就在这几间屋子里躲哦', 2600); } if (!this.out) this.outT = false; if (this.out > 3) { this.out = 0; this.actT = now(); const q = this.self; this.self = null; if (q?.ride != null) this.noT = now() + TIE.rest; if (q) this.R.set(C_BE + this.me, 0); r.fly(this.good || this.place(this.me, 8, 1.5), b.yaw); } }
    const seek = r.who.some((s) => this.role(s) === '找' && (this.live(s) || this.offFor(s) < 10)), hid = c.solo || this.hiders().some((s) => this.here(s)); if (seek && hid) this.lone = 0; else if ((this.lone += dt) > 3 && this.boss(r, this.lone - 3)) { this.sent[this.k] = Math.max(this.sent[this.k] ?? -1e9, now() - 5000); this.deal(this.k); }
  }
  offFor(s) { const o = this.net.who.get(s); if (!o) return 99; if (!o.off) { o.offAt = 0; return 0; } o.offAt ||= now(); return (now() - o.offAt) / 1000; }
  /** 60 秒以后，离找的人最近的那个憋不住，嘻嘻笑一声 */
  tickle(r) { const n = Math.floor((this.ts - P.giggle) / P.every); if (n < 0 || n === this.haN || !this.self || this.role(this.me) !== '藏') return; const K2 = r.who.filter((s) => this.role(s) === '找' && this.live(s)).map((s) => this.M(s)).filter(Boolean), d = (s) => { const m = this.M(s); return m ? Math.min(99, ...K2.map((k) => Math.hypot(k.x - m.x, k.z - m.z))) : 99; }, L = this.left().filter((s) => this.live(s)).sort((a, b) => d(a) - d(b) || a - b); this.haN = n; if (L[0] !== this.me) return; this.R.set(C_HA + this.me, (n % 200) + 1); this.giggle(this.M(this.me), 'me'); this.g.hud.toast('嘻嘻！憋不住笑出声了', 2000); }
  enter(ph) {
    const g = this.g, r = this.R, me = r.me, was = this.ph; this.ph = ph; if (ph === '找') { if (me) { g.play.pop(this.role(this.me) === '找' ? '来找啦！' : '来找你啦！'); this.snd('开始'); if (this.role(this.me) === '找' && !this.toldS) { this.toldS = true; g.hud.toast(g.input?.touch ? '哪件是假的？走过去按「抱！」' : '哪件是假的？走过去按空格抱一抱', 4200); } } }
    else if (ph === '现') { const L = this.left(), s = this.self, mine = was === '找' && this.role(this.me) === '藏' && me; this.self = null; if (s) { this.stand(s); const m = g.view || g.body; this.poof(m.x, m.y, m.z, 1); } for (const q of L) { const m = q !== this.me && this.M(q); if (m) this.poof(m.x, m.y, m.z, 1); } if (mine) this.star(2); if (me) { g.play.pop(this.allGot ? '都找到啦！' : '叮铃铃！'); this.snd(this.allGot ? '赢啦' : '叮铃'); const w = this.leftBots().length; if (L.length) g.hud.toast(`${names(L.map((q) => this.nick(q)))}藏到了最后，真会藏！`, 4200); else if (!this.allGot && w) g.hud.toast(`还有 ${w} 件没抱到，它们偷偷溜回去啦`, 3600); this.laughT = now() + 500; } }
    else if (ph === '舞') { this.self = null; this.ball = false; if (me) { const L = r.who, i = Math.max(0, L.indexOf(this.me)); g.play.pop('家具舞会！'); this.snd('赢啦'); r.fly(this.place(i, L.length, L.length > 1 ? 1.45 : 0.01), Math.PI, { keep: true, done: () => this.look(0) }); } }
  }
  /** 舞会：大家都是家具，围成一圈蹦；旁边再来几件客人。最后一起变回小人 */
  dance(r) {
    const g = this.g, tb = this.tb, me = r.me; if (tb > P.party - 3.2 && !this.ball) { this.ball = true; for (const s of r.who) { const m = this.M(s); if (m) this.poof(m.x, m.y, m.z, 1); } if (me) { if (g.play.f) { g.play.f.there = true; g.play.free(); } this.laughT = 0; g.play.party(g.view || g.body); g.toys?.play?.('dance1', 3); const n = r.who.reduce((a, s) => a + Math.max(0, (r.get(C_STAR + s)?.val || 1) - 1), 0); g.play.pop('真好玩！'); this.snd('小孩_笑', { delay: 0.3 }); if (n) g.hud.toast(`一家人一共攒了 ${n} 颗星！`, 3600); } }
  }
  // ---------- 一个人玩：几件会动的家具 ----------
  /** 摆在真家具旁边，隔几秒偷偷挪一下；有人走近就装不动。由在玩的人里号最小的那台说了算 */
  drive(r, dt) {
    if (!this.boss(r, 1)) return; const n = Math.min(BOTS, 3 + this.k); for (let j = 0; j < n; j++) {
      const o = this.fresh(C_BOT + j), b = (this.bots[j] ||= { t: rr(3, 6), h: rr(14, 26) }); if (!o) { if (this.tk > 0.6 + j * 0.35) { const p = this.nook(j); if (p) this.say(C_BOT + j, p.i + 1, [p.x, p.y, p.z, p.yaw]); } continue; } if (this.ph !== '找' || this.fresh(C_BGOT + j)) continue; const p = o.pos; if (!p) continue; let d = 99; for (const s of r.who) { const m = this.M(s); if (m) d = Math.min(d, Math.hypot(m.x - p[0], m.z - p[2])); } b.t -= dt; b.h -= dt; const i = (o.val % LAUGH) - 1;
      if (b.h < 0) { b.h = rr(12, 20) - Math.min(6, this.ts * 0.05); this.sent[C_BOT + j] = 0; this.say(C_BOT + j, i + 1 + LAUGH, p); b.t = Math.max(b.t, 1.5); } else if (b.t < 0 && d > 1.7) { b.t = rr(4, 7.5); const c = this.pick(i); for (let q = 0; q < 8; q++) { const a = R() * 6.28, l = rr(0.35, 0.7), x = p[0] + Math.cos(a) * l, z = p[2] + Math.sin(a) * l; if (this.free(x, p[1], z, c?.r ?? 0.4, 20 + j)) { /* 自己不算挡自己 */ this.sent[C_BOT + j] = 0; this.say(C_BOT + j, i + 1, [x, p[1], z, clamp(p[3] + rr(-0.5, 0.5), -3.1, 3.1)]); break; } } }
    }
  }
  free(x, y, z, r, own) { const c = this.g.col, h = c.down(x, y + 0.9, z, 1.3); return !!h && Math.abs(h.y - y) < 0.06 && !c.deepest(x, y + 0.2 + r, z, r) && !c.deepest(x, y + 0.75, z, Math.min(0.4, r)) && inside(x, y, z, 0) && !this.solid.some((q) => q.s !== own && Math.hypot(q.x - x, q.z - z) < q.r + r); }
  /** 找一个放得下的角落：挑一间屋、挑一件真家具，站在它旁边 */
  nook(j) { const L = PC.map((_, i) => this.real(i)).filter((a) => a && !KD[PC[a.i].k].two); if (!L.length) return null; for (let n = 0; n < 40; n++) { const near = L[Math.floor(R() * L.length)], me = L[Math.floor(R() * L.length)], rm = PC[near.i].r; if (n < 25 && this.bots.some((b, i) => i !== j && b.rm === rm && rm)) continue; const a = R() * 6.28, l = near.r + me.r + rr(0.15, 0.6), x = near.x + Math.cos(a) * l, z = near.z + Math.sin(a) * l, h = this.g.col.down(x, near.y + 0.8, z, 1.4); if (!h || !this.free(x, h.y, z, me.r)) continue; this.bots[j].rm = rm; return { i: me.i, x, y: h.y, z, yaw: Math.round(rr(-2, 2)) * (Math.PI / 4) }; } return null; }
  // ---------- 身子 ----------
  /** 变成的家具也是硬的：走不进去，跳上去会被弹开 */
  shove() {
    if (!this.on || !this.solid.length || this.g.play.f) return; const b = this.g.body; if (b.st === S.HELD) return; for (const q of this.solid) { const dx = b.x - q.x, dz = b.z - q.z, d = Math.hypot(dx, dz), w = q.r * 0.82 + 0.3; if (d >= w || b.y > q.y + q.h + 0.1 || b.y < q.y - 1) continue; if (b.y > q.y + q.h - 0.3 && b.y > q.y + 0.12) { if (b.vy <= 0.5) { b.vy = 6.2; b.ground = false; b.set(S.AIR); if (now() - (this.satT ?? -1e9) > 500) { this.satT = now(); this.sat(q.s); if (q.s < 20) this.R.set(C_OOPS + this.me, SIT + q.s); } } continue; } if (b.ground || b.y < q.y + q.h * 0.6) { const k = Math.min(0.07, w - d), nx = d > 1e-3 ? dx / d : 1, nz = d > 1e-3 ? dz / d : 0; b.x += nx * k; b.z += nz * k; const v = b.vx * nx + b.vz * nz; if (v < 0) { b.vx -= v * nx; b.vz -= v * nz; } } }
    const s = this.self; if (s && s.ride == null) { const c = this.cuts.get(s.i), r = c ? Math.min(0.62, Math.min(c.rx, c.rz) + 0.12) : 0; if (r > 0.38) { const q = this.g.col.deepest(b.x, b.y + 0.25 + r, b.z, r); if (q) { const dx = b.x - q.x, dz = b.z - q.z, d = Math.hypot(dx, dz); if (d > 0.05) { const k = Math.min(this.goT > now() - 150 ? 0.004 : 0.02, r - q.d); /* 手正在推：让得轻一点。不然夹在茶几和真椅子中间，一步都挪不动 */ b.x += (dx / d) * k; b.z += (dz / d) * k; } } } } // 大椅子离墙远一点，不插进墙里
  }
  input(I, inp) {
    if (!this.on || !this.R?.me || this.g.toys?.sit) return; const a = this.role(this.me), stop = () => { inp.x = inp.z = 0; inp.jump = inp.dive = inp.roll = inp.jumpHeld = false; }; if (a === '找' && this.ph === '藏') { stop(); return; }
    if (this.self) { this.spin = !!inp.roll; if (inp.jump || inp.dive) this.act(); if (Math.hypot(inp.x, inp.z) > 0.05) this.goT = now(); const k = 0.14; inp.x *= k; inp.z *= k; inp.jump = inp.dive = inp.roll = inp.jumpHeld = false; return; } this.spin = false; if (this.word() && (inp.jump || inp.dive)) { this.act(); inp.jump = inp.dive = false; inp.jumpHeld = false; } void I;
  }
  view(m, dt) {
    const b = this.g.body, s = this.self; if (!this.on) return; if (s && !this.g.play.f) { if (s.ride != null) { const q = this.net.who.get(s.ride)?.m, d = q ? Math.hypot(q.x - b.x, q.y - b.y, q.z - b.z) : 99; if (!(d < TIE.far) || q.y < TIE.low) { this.loose(); Object.assign(m, { x: b.x, y: b.y, z: b.z, yaw: b.yaw, vx: 0, vy: 0, vz: 0, st: b.st, act: null }); } else { const k = d > 1e-3 ? Math.min(1, ((now() - s.at < 300 ? 8 : TIE.pace) * Math.min(dt || 0.016, 0.1)) / d) : 1; /* 椅子挪得慢；他跑得飞快，我也只慢慢跟，拉开 6 米就自己松开 */ if (b.st !== S.HELD) b.set(S.HELD); b.vx = b.vy = b.vz = 0; b.ground = false; b.x = b.px = b.x + (q.x - b.x) * k; b.y = b.py = b.y + (q.y - b.y) * k; b.z = b.pz = b.z + (q.z - b.z) * k; b.yaw = b.pyaw = q.yaw; Object.assign(m, { x: b.x, y: b.y, z: b.z, yaw: q.yaw, vx: 0, vy: 0, vz: 0, st: S.HELD, act: null }); } } else { b.yaw = b.pyaw = m.yaw = s.yaw; m.act = null; } return; }
    if (this.hugT && now() - this.hugT < 520 && m.st === S.GROUND) m.act = 'grab'; if (this.ph === '藏' && this.role(this.me) === '找' && m.st === S.GROUND) m.act = 'idle';
  }
  event(k) { if (k === 'rescue' && this.self) this.undo(true); }
  // ---------- 不露馅、按键归我 ----------
  wrap() {
    const me = this, g = this.g, T = g.toys, C = this.C, hud = g.hud, H = this.net.hold, b = g.body, a = () => (me.on && me.R?.me && !T?.sit && (me.ph === '藏' || me.ph === '找') ? me.role(me.me) : null), mute = () => { const q = a(); return q === '找' || (q === '藏' && !!me.self); };
    const press = C.press; C.press = function () { const q = a(); if (q && me.self) { me.self.yaw += Math.PI / 4; return true; } if (q === '找' || (q && me.word())) { me.act(); return true; } return press.call(this); }; const look = C.look; if (look) C.look = function () { if (mute()) { this.near = null; return; } look.call(this); }; const pal = C.pal; if (pal) C.pal = function () { if (mute()) return null; return me.unseen(() => pal.call(this)); };
    if (C.hitMe) { const hit = C.hitMe; C.hitMe = function (...q) { if (me.self) { me.sat(me.me); return; } return hit.apply(this, q); }; } if (T?.use) { const use = T.use; T.use = function () { const q = a(); if (q && me.self) { me.undo(); return; } if (q === '找' || (q && me.word())) { me.act(); return; } return use.apply(this, arguments); }; }
    if (hud.tip) { const tip = hud.tip, bare = Object.getPrototypeOf(hud).tip || tip; hud.tip = function (t) { return mute() || (a() && me.word()) ? bare.call(this, '') : tip.call(this, t); }; }
    if (H) for (const n of ['find', 'asker', 'back']) if (H[n]) { const f = H[n]; H[n] = function (...q) { return mute() ? null : me.unseen(() => f.apply(this, q)); }; } if (this.net.five?.find) { const F = this.net.five, f = F.find; F.find = function (...q) { return mute() ? null : me.unseen(() => f.apply(this, q)); }; }
    if (H?.input) { const f = H.input; H.input = function (I, inp) { if ((inp.jump || inp.dive) && me.word() === '一起变') { me.act(); inp.jump = inp.dive = false; } return f.call(this, I, inp); }; } /* 牵着手按空格：先一起变，不然手拉手会先松手 */
    if (b?.bonk) { const f = b.bonk; b.bonk = function (...q) { if (me.self) { me.sat(me.me); return; } return f.apply(this, q); }; } const s = this.net.say; if (s) this.net.say = function (i) { if (me.self) { me.coo(); return; } return s.call(this, i); };
    const Z = g.sound; if (Z?.other) { const f = Z.other; Z.other = function (q, ...w) { if (me.on && me.be(q) != null) return; return f.call(this, q, ...w); }; } if (Z?.otherEvent) { const f = Z.otherEvent; Z.otherEvent = function (q, ...w) { if (me.on && me.be(q) != null) return; return f.call(this, q, ...w); }; }
  }
  /** 变着的人，别的玩法一律当没看见：不提示牵手、击掌、递东西 */
  unseen(f) { if (!this.on) return f(); const L = []; for (const [s, o] of this.net.who) if (o.seen && this.be(s) != null) { o.seen = false; L.push([o, o.off]); o.off = true; } try { return f(); } finally { for (const [o, w] of L) { o.seen = true; o.off = w; } } }
  restore() { const m = this.g.me; if (this.gone) { this.gone = false; if (m?.g) m.g.visible = true; } }
  // ---------- 屏幕上 ----------
  bar(r) { const a = r.me ? this.role(this.me) : null, k = Math.max(1, this.k + 1), st = this.stars && r.me ? `　★${this.stars}` : ''; if (this.ph === '舞') return '家具开舞会啦！'; if (this.k < 0 || !this.cast) return this.name; if (this.ph === '现') return this.allGot ? '都找到啦！抱一抱' : '藏得真好！'; if (this.ph === '藏') return a === '找' ? `第 ${k} 局　你来找` : a ? (this.self ? `第 ${k} 局　藏好啦，别动${st}` : `第 ${k} 局　快变成一件家具！`) : `第 ${k} 局　大家正在躲`; const n = this.left().length + this.leftBots().length, soon = this.endT - r.time < 12 ? '　快响铃啦' : ''; return a === '藏' ? (this.self ? `嘘……找的人来了${st}${soon}` : `快变成一件家具！${st}`) : n ? `还有 ${n} 个没找到${st}${soon}` : `都找到啦！${st}`; }
  paintBtn() {
    const h = this.g.hud.hud, w = this.on ? this.word() : '', on = this.on && !!this.R?.me && (this.ph === '藏' || this.ph === '找' || this.ph === '舞'), blind = on && this.ph === '藏' && this.role(this.me) === '找' && !this.g.play.f; h.classList.toggle('p-game', on); h.classList.toggle('p-hide', on); h.classList.toggle('p-fight', !!w || (on && (this.ph === '舞' || blind)));
    if (this.wd !== w) { this.wd = w; this.btn.hidden = !w; this.btn.textContent = w; this.btn.classList.toggle('long', w.length > 2); } this.btn.classList.toggle('hot', w === '抱！' ? !!this.aim : !!w); const mini = w === '咕咕'; if (this.mini.hidden === mini) this.mini.hidden = !mini; if (this.net.hold?.el && this.hd !== !!w) { this.hd = !!w; this.net.hold.el.style.visibility = w ? 'hidden' : ''; }
    if (this.peek.hidden === blind) this.peek.hidden = !blind; if (blind) { const n = String(Math.max(1, Math.ceil(this.hideLen - this.tk))); if (this.pn !== n) { this.pn = n; this.peek.querySelector('b').textContent = n; this.peek.querySelector('span').textContent = this.cast?.solo ? '捂好眼睛，家具正在偷偷跑' : '捂好眼睛，等大家藏好'; if (+n <= 3) this.snd('倒数'); } }
  }
  frame(a, b) { if (typeof a === 'number') this.draw(a); void b; } // 底子和底座都叫 frame，只认底座那一回
  draw(dt) {
    const g = this.g; if (!this.btn) return; this.t += dt; if (this.tags.length) this.float(); if (!this.on) return; this.paintBtn(); const r = this.R, me = this.me, cam = g.world.camera.position, v = g.view || g.body; if (this.laughT && now() > this.laughT) { this.laughT = 0; if (!g.toys?.sit && !this.self && r.me) g.toys?.play?.('laugh', 2.4); }
    if ((this.aimT = (this.aimT || 0) - dt) < 0) { this.aimT = 0.1; const q = r.me && !this.self && !g.play.f ? this.role(me) : null; this.aim = q === '找' && this.ph === '找' ? this.near(true) : q === '藏' ? this.near(false) : null; } if (this.aim && !this.self) { const q = this.aim, y = q.y + (q.h ?? 1) + 0.22 + Math.sin(this.t * 4) * 0.04; g.play.bits.put(TILE.star, q.x, y, q.z, 0.12, [1.5, 1.05, 0.35], 0.95, 0, Math.sin(this.t * 2) * 0.3); }
    if (this.self && (this.turning || this.spin)) this.self.yaw += 2.3 * dt; const L = [], seen = new Set(), D = this.ph === '舞', tb = this.tb || 0, beat = (e, n) => { const q = tb * 2 + n * 0.5, w = Math.abs(Math.sin(q * Math.PI)); return { up: w * w * (n % 2 ? 0.34 : 0.24), sq: 0.86 + w * 0.2, lean: Math.sin(q * Math.PI + n) * 0.1 }; };
    for (const s of r.slots) {
      const i = this.be(s), mine = s === me, o = mine ? null : this.net.who.get(s), key = mine ? 'me' : `s${s}`; if (i == null) { if (this.show.has(key)) { const e = this.show.get(key); if (!mine && this.ph !== '现' && e.x != null) this.poof(e.x, e.o.position.y, e.z, 0.7); this.lose(key); } continue; } let m = mine ? v : o?.m; if (!mine) { if (o.av?.g) o.av.g.visible = false; if (o.av?.shadow) o.av.shadow.visible = false; o.body.ghost = true; const w = this.fresh(C_BE + s)?.pos; if (!D && w && i >= 0 && (!o.drawn || m.y < -50)) m = { x: w[0], y: w[1], z: w[2], yaw: w[3] }; } if (i < 0 || !m || m.y < -50) { if (this.show.has(key)) this.lose(key); continue; } const far = Math.hypot(m.x - cam.x, m.z - cam.z) > 46; if (far) { this.lose(key); continue; }
      const nw = !this.show.has(key), e = this.put(key, i); if (!e) continue; seen.add(key); if (nw) { e.sq = 0.6; e.v = 3; if (!mine && !D) this.poof(m.x, m.y, m.z, 0.8); } const n = s; if (D) { const q = beat(e, n); this.pose(e, m.x, m.y, m.z, Math.PI + tb * 1.3 * (n % 2 ? 1 : -1), dt, q); } else { this.pose(e, m.x, m.y, m.z, mine ? this.self.yaw : m.yaw, dt); if (!mine) L.push({ s, x: m.x, y: m.y, z: m.z, r: e.c.r, h: e.c.h }); }
    }
    if (this.be(me) != null) { this.gone = true; if (g.me?.g) g.me.g.visible = false; if (g.me?.shadow) g.me.shadow.visible = false; GAP.value = Math.max(GAP.value, (this.show.get('me')?.c.r ?? 0.5) + 0.06); /* 墙照样让开，自己这件家具不打洞 */ this.swing(dt); } else this.restore();
    for (let j = 0; j < BOTS; j++) { const key = `b${j}`, o = (this.ph === '藏' || this.ph === '找') && this.leftBots().includes(j) ? this.fresh(C_BOT + j) : null; if (!o?.pos) { this.lose(key); continue; } const e = this.put(key, (o.val % LAUGH) - 1), p = o.pos; if (!e) continue; if (e.key !== o.t) { const first = e.key === undefined; e.key = o.t; e.from = first ? [...p] : [e.x ?? p[0], p[1], e.z ?? p[2], e.yaw ?? p[3]]; e.go = first ? 1 : 0; if (o.val > LAUGH && !first) this.giggle({ x: p[0], y: p[1], z: p[2] }, key); } e.go = Math.min(1, e.go + dt / 0.55); const k = ease(e.go), f = e.from; e.yaw = f[3] + (p[3] - f[3]) * k; const mv = Math.hypot(p[0] - f[0], p[2] - f[2]) > 0.02 && e.go < 1; this.pose(e, f[0] + (p[0] - f[0]) * k, p[1], f[2] + (p[2] - f[2]) * k, e.yaw, dt, { up: mv ? Math.abs(Math.sin(e.go * Math.PI * 2)) * 0.09 : 0 }); L.push({ s: 20 + j, x: e.x, y: p[1], z: e.z, r: e.c.r, h: e.c.h }); }
    if (D && tb < P.party - 3.2) this.guests(r, dt, tb, beat); else if (this.show.has('d0') || this.had2) { this.had2 = false; for (let j = 0; j < 12; j++) { const e = this.show.get(`d${j}`); if (e) { this.poof(e.x, e.o.position.y, e.z, 0.7); this.lose(`d${j}`); } } }
    for (const [i, h] of [...this.hops]) { h.t += dt; if (h.t > (D ? 0.9 : 0.75) || this.part(i) !== h.p) { this.unhop(i, h); continue; } this.pose(h.e, h.a.x, h.a.y, h.a.z, 0, dt); } this.solid = L; this.cover(dt);
  }
  /** 舞会的客人：每样来一两件，站在两边一起蹦；屋里的真家具也跟着跳 */
  guests(r, dt, tb, beat) { this.had2 = true; const S2 = (this.gs?.id === r.id ? this.gs : (this.gs = { id: r.id, L: r.shuffle(PC.map((_, i) => i), 77).filter((i, n, A) => A.findIndex((q) => PC[q].k === PC[i].k) === n || n % 3 === 0).slice(0, 12) })).L, c = this.g.col; S2.forEach((i, j) => { if (tb < 0.5 + j * 0.12) return; const x = P.at[0] + (j % 2 ? 1 : -1) * (j < 6 ? 2.75 : 3.75), z = P.at[2] + ((j % 6 >> 1) - 1) * 1.55, key = `d${j}`, nw = !this.show.has(key), e = this.put(key, i); if (!e) return; if (nw) { const h = c.down(x, P.at[1] + 1.2, z, 2.4); e.fy = h && h.y < 0.6 ? h.y : P.at[1]; e.sq = 0.6; e.v = 3; this.poof(x, e.fy, z, 0.6); } this.pose(e, x, e.fy, z, tb * 0.9 * (j % 2 ? 1 : -1), dt, beat(e, j)); }); if ((this.hopT = (this.hopT || 0) - dt) < 0) { this.hopT = 0.5; const v = this.g.view || this.g.body; for (let i = 0, n = 0; i < PC.length && n < 6; i++) { const a = this.real(i); if (a && Math.hypot(a.x - v.x, a.z - v.z) < 12) { this.hop(i, 0.8); n++; } } } }
  /** 镜头站哪边看得最开（弧度，镜头在人的哪个方向）；差不多开就少转 */
  open(x, y, z, like) { let B = like, best = -9; for (let k = 0; k < 16; k++) { const a = ((k + 1) >> 1) * (k % 2 ? 1 : -1) * 0.393, w = this.sight(x, y, z, like + a, 3) - Math.abs(a) * 0.22; if (w > best + 0.02) { best = w; B = like + a; } } return B; }
  /** 镜头往这边能退几米：碰到墙为止，退出这几间屋子（玻璃门外面）也算到头 */
  sight(x, y, z, a, l) { const p = this.g.cam?.pitch ?? 0.35, k = Math.cos(p), X = Math.sin(a) * k, Z = Math.cos(a) * k, w = this.g.col.ray?.((this.fc ||= new THREE.Vector3()).set(x, y + 0.95, z), (this.fd ||= new THREE.Vector3()).set(X, Math.sin(p), Z), l) ?? l; for (let t = 0.4; t < w; t += 0.4) if (!inside(x + X * t, y, z + Z * t)) return t; return w; }
  look(yaw) { const g = this.g, b = g.body; g.cam?.snap?.(b, this.open(b.x, b.y, b.z, yaw + Math.PI) - Math.PI); }
  /** 变成家具靠着墙，镜头退到墙里、玻璃门外面了：自己慢慢转到空的那边。手指在转、人在挪就不抢 */
  swing(dt) { const c = this.g.cam, b = this.g.body; if (!c || !(c.idle > 0.4) || b.speed > 0.4) { this.to = null; return; } if (this.to == null && (this.swT = (this.swT || 0) - dt) < 0) { this.swT = 0.6; const l = c.dist || 2.5, w = this.sight(b.x, b.y, b.z, c.yaw, l); if (w < l - 0.35) { const t = this.open(b.x, b.y, b.z, c.yaw); if (Math.abs(t - c.yaw) > 0.2) this.to = t; } } if (this.to != null) { const d = Math.atan2(Math.sin(this.to - c.yaw), Math.cos(this.to - c.yaw)); c.yaw += d * (1 - Math.exp(-5 * dt)); if (Math.abs(d) < 0.03) this.to = null; } }
  /** 数数的时候捂着眼睛：低头，两只手伸到脸前。手短，借手拉手的胳膊，够不着会拉长一点 */
  cover(dt) { if (this.ph !== '藏') return; const H = this.g.hold, f = (av, s) => { if (!av?.turn || !av.b?.spine || !av.g?.visible) return; av.turn('head', 0.2, 0, 0, 60, dt); const q = av.b.sock_face; if (!q || !H?.arm) return; q.updateWorldMatrix(true, false); for (const [k, a] of [['L', 1], ['R', -1]]) { const m = H.arm(s, k); if (!m?.ok) continue; m.undo(); m.to((this.fc ||= new THREE.Vector3()).set(a * 0.085, 0.015, 0.055).applyQuaternion(av.g.quaternion).add((this.fd ||= new THREE.Vector3()).setFromMatrixPosition(q.matrixWorld)), 1); } }; for (const s of this.R.who) if (this.role(s) === '找') f(s === this.me ? (this.g.play.f ? null : this.g.me) : this.net.who.get(s)?.av, s); }
  float() { const cam = this.g.world.camera, W = this.g.root.clientWidth, H = this.g.root.clientHeight, v = (this.fv ||= new THREE.Vector3()); this.tags = this.tags.filter((q) => { if (now() > q.until) { q.e.remove(); return false; } q.y += 0.002; v.set(q.x, q.y, q.z).project(cam); const ok = v.z < 1 && Math.abs(v.x) < 1.1; q.e.style.display = ok ? '' : 'none'; if (ok) { q.e.style.left = `${((v.x + 1) / 2) * W}px`; q.e.style.top = `${((1 - v.y) / 2) * H}px`; } return true; }); }
  dispose() { this.on = false; for (const [i, h] of [...this.hops]) this.unhop(i, h); for (const k of [...this.show.keys()]) this.lose(k); for (const c of this.cuts.values()) for (const q of c.L) q.n.dispose(); this.cuts.clear(); for (const q of this.tags) q.e.remove(); for (const e of [this.btn, this.mini, this.peek]) e?.remove(); if (this.g?.furni === this) delete this.g.furni; }
}
