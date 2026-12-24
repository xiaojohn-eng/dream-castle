// 同房的人：开房、进房、别人的小人、撞来撞去、表情和固定的话。
import * as THREE from 'three';
import { Net, Track } from './联网.js';
import { MAXP, EV, OP, ERR, ERR_ZH, NAME_A, NAME_B, nameOf, move, evt, hit, obj, look, cleanCode } from './网规.js';
import { ACTS } from './小人.js';
import { Person, PEOPLE } from './人物.js';
import { S } from './身体.js';
import { SAYS } from './界面.js';
import { Five, FIVE } from './联网/击掌.js';
import { relay } from './联网/直连.js';
import { Hold, HAND, PIGGY, size } from './手拉手.js';
import { veil, step as pale, QUIET } from './联网/淡.js';
import { recall, last, remember, where, pass } from './联网/记性.js';
import { Down } from './联网/走得开.js';
import { LOCK, OUT, SHUT, ASKED, door } from './联网/锁门.js';
const _v = new THREE.Vector3();
/** 网址里的 ws= 只有本机打开的页面（自测）才认：别人发来的链接改不了连到哪 */
export function wsUrl(q) { const l = globalThis.location, own = !l || /^(localhost|127\.[\d.]+)$/.test(l.hostname); if (q && own) return q; if (own && l?.port === '4406') return 'ws://localhost:4407/ws'; return `${l.protocol === 'https:' ? 'wss' : 'ws'}://${l.host}${l.pathname.replace(/[^/]*$/, '')}ws`; }
const SELF = 'castle-我', AWAY = 180e3; // AWAY：服务器说走了以后，再等三分钟没回来，才说「回家啦」
const WAIT = '先自己玩，连上了会告诉你'; // 左上角：连不上满 8 秒就写这句
const key = (l) => Array.from(l).join();
const call = (i) => PEOPLE[i % PEOPLE.length]?.[1] || '朋友';
// 连不上时说的话：小孩看得懂，只说一句，不弹窗
const OOPS = { [ERR.FULL]: '这间房坐满 8 个人啦，先自己玩一会儿，等下再来', [ERR.NOROOM]: '这间房已经散啦，点「一起玩」再开一间吧', [ERR.VERSION]: '游戏有新的啦，刷新一下再来', [ERR.SLOW]: '试得太快啦，歇一分钟再来', [ERR.BUSY]: '现在玩的人太多啦，等一会儿再来', [ERR.REPLACED]: '你在另一个窗口里玩着呢', [SHUT]: '门锁上啦，请家里人开门', [ASKED]: '门关上啦，先自己玩一会儿吧', 0: '网还没好，先自己玩。网好了会自己接回来' };
const BUMP = { near: 2.5, high: 1.5, rest: 5000, gap: 2500, poke: 4, fast: 6 }; // 被撞：几米内、高低差、同一个人歇几毫秒、不同的人歇几毫秒、一秒几下、最快每秒几米
const LATER = '网还没好，先自己玩。等一会儿再试一次'; // 还没进过房的：不会自己接，别说会
export class Together {
  constructor() { this.who = new Map(); this.objs = new Map(); this.sendT = 0; this.last = null; this.tp = 0; this.on = false; this.bub = new Map(); this.down = new Down(); this.watch = []; this.away = new Map(); this.home = false; /* 开场把它改成 true：正式进来的，记在这台设备上 */ }
  init(g) {
    this.g = g; const p = g.params; let me = {}; try { me = JSON.parse(localStorage.getItem(SELF) || '{}'); } catch { /* 存不了就算了 */ } const r = (n) => Math.floor(Math.random() * n); this.look = [p.color != null ? +p.color : me.c ?? r(PEOPLE.length), me.a ?? r(NAME_A.length), me.b ?? r(NAME_B.length)]; g.me.setColor(this.look[0]);
    this.five = new Five(this, (...a) => { const u = evt(FIVE, ...a); this.net?.send(u); this.net?.near?.(u); }); this.hold = new Hold(this, (...a) => { const u = evt(...a); this.net?.send(u); this.net?.near?.(u); }); this.hook(); addEventListener('online', (this.onl = () => { if (this.again && !this.on) this.open(this.again); else this.net?.wake?.(); })); addEventListener('pagehide', (this.bye = () => this.save())); document.addEventListener('visibilitychange', (this.vis = () => (document.visibilityState === 'hidden' ? this.save() : this.wake())));
    this.panel(); const code = cleanCode(p.room); if (p.room === 'new') this.open(); else if (code) this.open(code); else if (p.solo !== '1' && !p.at) this.show();
  }
  /** 「互动」先问背人、击掌，再问旁边的东西；屏幕下面那行字也一样。「抱」先问牵手 */
  hook() { const T = this.g.toys, H = this.g.hud; if (!T?.use || !H?.tip) { console.warn('击掌没接上：找不到「互动」'); return; } const use = T.use, tip = H.tip, play = T.play; T.use = (...a) => { if (!this.hold.use(!!T.near || !!T.sit) && !this.five.use(!!T.near)) use.apply(T, a); }; T.play = (act, ...a) => { if (act !== 'grab' || !this.hold.grab()) play.call(T, act, ...a); }; H.tip = (t) => tip.call(H, this.hold.tip(this.five.tip(t))); }
  /** 几号是谁：妈妈、妹妹… */
  nick(s) { return s === this.slot ? '你' : call(this.who.get(s)?.c ?? 0); }
  /** 说一句话。还在开门时先记着，进来了再说 */
  tell(t, ms = 6000) { this.note = [t, ms]; }
  /** 只走服务器：读 net.relay，改 net.relay = true。设置里的小齿轮也用这个 */
  get relay() { return relay.get(); } set relay(v) { relay.set(v); this.paint(); }
  keep() { try { localStorage.setItem(SELF, JSON.stringify({ c: this.look[0], a: this.look[1], b: this.look[2] })); } catch { /* */ } this.g.me.setColor(this.look[0]); this.net?.send(look(this.look)); }
  // ---------- 开房的小窗 ----------
  panel() {
    const el = (this.el = document.createElement('div')); el.className = 'g-panel'; el.hidden = true; el.innerHTML = `<h2>一起玩</h2><div class="me"><span class="nm"></span><button class="dice">换一个名字</button></div><div class="cs"></div><button class="big mk">开一间房</button><div class="or">或者，输入朋友的房间号</div><input maxlength="6" autocomplete="off" autocapitalize="characters" spellcheck="false" placeholder="······" aria-label="房间号"><button class="big go">进房间</button><p class="er" style="color:#8a5a12"></p><button class="solo">先自己玩</button><button class="solo rl" style="margin-top:10px;min-height:44px;min-width:150px"></button>`; this.g.hud.hud.append(el);
    const q = (s) => el.querySelector(s), inp = q('input'); PEOPLE.forEach(([, c], i) => { const b = document.createElement('button'); b.textContent = c; b.onclick = () => { this.look[0] = i; this.paint(); this.keep(); }; q('.cs').append(b); });
    q('.dice').onclick = () => { this.look[1] = Math.floor(Math.random() * NAME_A.length); this.look[2] = Math.floor(Math.random() * NAME_B.length); this.paint(); this.keep(); }; q('.mk').onclick = () => this.open(); q('.go').onclick = () => { const c = cleanCode(inp.value); if (c) { this.offT = 0; this.open(c); } else this.er('房间号是 6 个字母或数字'); }; q('.rl').onclick = () => { this.relay = !this.relay; }; inp.oninput = () => { inp.value = inp.value.toUpperCase().replace(/[^0-9A-Z]/g, ''); }; inp.onkeydown = (e) => { if (e.key === 'Enter') q('.go').click(); }; q('.solo').onclick = () => this.hide();
    const top = this.g.hud.q('.g-top'); top.innerHTML = '<button class="rm">一起玩</button><button class="cp" hidden>复制邀请链接</button><span class="nt" style="max-width:calc(100vw - 250px);word-break:keep-all;overflow-wrap:anywhere"></span>'; top.querySelector('.rm').onclick = () => (this.el.hidden ? this.show() : this.hide()); top.querySelector('.cp').onclick = () => this.copy(); this.top = top; this.paint();
  }
  paint() { this.el.querySelector('.nm').textContent = nameOf(this.look[1], this.look[2]); [...this.el.querySelectorAll('.cs button')].forEach((b, i) => b.classList.toggle('on', i === this.look[0])); const r = this.el.querySelector('.rl'); r.textContent = `只走服务器：${this.relay ? '开' : '关'}`; r.setAttribute('aria-pressed', String(this.relay)); r.title = this.relay ? '位置都经过服务器' : '同一个家里的几台直接传，更快'; }
  er(t) { this.el.querySelector('.er').textContent = t || ''; } show() { this.g.input.unlock(); this.el.hidden = false; } hide() { this.el.hidden = true; this.g.canvas.focus(); }
  link() { const u = new URL(location.href); u.hash = ''; u.searchParams.delete('room'); return `${u.href}#room=${this.net.code}`; }
  async copy() { try { await navigator.clipboard.writeText(this.link()); this.g.hud.toast('链接复制好了，发给朋友就能进来'); } catch { this.g.hud.toast(`房间号：${this.net.code}`, 5000); } }
  // ---------- 连 ----------
  open(code) {
    if (this.again !== code) { this.again = null; this.agS = this.offT = 0; } this.on = false; this.cutT = 0; this.er(''); this.net?.close(); this.clear(); const p = this.g.params, s = (this.mem = this.recall(code)); this.hadP = !!s?.p; /* 这间房我以前真的进过 */ const t = s?.tok ?? pass(code, !this.home), tok = t ? Uint8Array.from(t) : null; // 有凭证就坐回原来的位子，旧的自己不会留在那儿；隔天来的，凭证另有一份
    this.net = new Net({ url: wsUrl(p.ws), lag: +(p.lag || 0), jit: +(p.jit || 0), store: () => this.save(), on: { welcome: (w) => this.welcome(w), join: (q) => this.safe('进来', () => this.join(q)), leave: (s, k) => this.safe('走了', () => this.leave(s, k)), move: (s, m) => this.safe('位置', () => { const o = this.who.get(s); if (o) { o.track.push(m, this.net.now()); o.seen = true; o.pick = !!(m.flag & 2); o.hear = performance.now(); } }), evt: (s, k, a, u) => this.safe('事件 ' + k, () => this.evt(s, k, a, u)), obj: (o) => this.gotObj(o), state: (t) => this.state(t), error: (c) => this.oops(c) } }); this.gate = null; door(this.net, (d) => this.gated(d)); this.net.join(code, this.look, tok);
  }
  state(t) {
    if (t === '已连上') this.offT = 0; else this.offT ||= performance.now(); const cut = this.on && t !== '已连上'; if (cut && !this.cutT) { this.cutT = performance.now(); this.tell('网断了一下，正在接回来…', 4000); } if (!cut) this.cutT = 0;
    this.st = t === '已连上' ? t : cut ? '正在接回来…' : t === '连接中' ? '正在进房…' : '还没连上，再试一下…'; this.nt();
  }
  /** 进不去、接不回：说一句，自己接着玩。小窗开着就写在小窗里，没开就不打扰 */
  oops(c) {
    const was = this.on, code = this.net?.code, open = !this.el.hidden; let m = (c && (OOPS[c] || ERR_ZH[c])) || (was || this.agS ? OOPS[0] : LATER); if (c === ERR.NOROOM && open && !was) m = '没找到这间房，看看号码对不对'; const quiet = !c && code && code === this.again; if (c) { this.again = null; this.agS = 0; } /* 房没了、坐满了：别再悄悄试 */ this.on = false; this.gate = null; this.cutT = 0; this.nt(); if (this.door) { this.er(ERR_ZH[c] || m); this.show(); } else if (open) this.er(m); else if (!quiet) this.tell(m); // 开场还没完：er 加 show 会换成开场自己那一页，有字有钮；悄悄再试的，不用每回都说
    if (c === ERR.NOROOM || c === ASKED) this.mark(''); if (!c && code) { if (was) this.agS = performance.now(); this.agT = performance.now() + 8000; this.again = code; this.el.querySelector('input').value = code; } this.clear(); this.g.settings?.door?.();
  }
  /** 开场还没完，人还没进城堡 */
  get door() { const p = this.g.mods?.[0]?.page; return !!p && p !== 'gone'; }
  // ---------- 锁门、请人出去（小齿轮里点） ----------
  /** 服务端说：谁管门、锁没锁。没说过的（旧服务端）gate 一直是空的 */
  gated(d) { const was = this.gate; this.gate = d; if (was && was.lock !== d.lock) this.g.hud.toast(d.lock ? '门锁上啦' : '门打开啦', 2600); this.g.settings?.door?.(); }
  get mine() { return this.on && !!this.gate && this.gate.host === this.slot; }
  lock(v) { if (this.mine) this.net.send(Uint8Array.of(LOCK, v ? 1 : 0)); }
  askOut(s) { if (this.mine && this.who.has(s)) this.net.send(Uint8Array.of(OUT, s)); }
  guests() { return [...this.who].map(([s, o]) => { const l = o.look.split(','); return { slot: s, who: call(o.c), name: nameOf(+l[1], +l[2]) }; }); }
  recall(code) { return recall(code, !this.home); }
  lastRoom() { return last(!this.home); }
  /** 记下来：哪间房、选的谁、站在哪。还在天上飘的、被别的窗口接走的，不改原来记的 */
  save() { const n = this.net; if (!n?.token || n.fatal || n.closed) return; const o = this.mem; this.mem = { code: n.code, tok: [...n.token], look: [...this.look], p: this.g.mods?.[0]?.hold ? (o?.code === n.code ? o.p : null) : where(this.g) }; remember(this.mem, !this.home); }
  /** 手机切回来了：别人先别变淡，线死了就马上重接 */
  wake() { const t = performance.now(); for (const o of this.who.values()) o.hear = t; if (this.again && !this.on) this.open(this.again); else this.net?.wake?.(); }
  mark(c) { const u = new URL(location.href); u.searchParams.delete('room'); u.hash = c ? `room=${c}` : ''; history.replaceState(history.state, '', u); }
  welcome(w) { const was = this.on, ret = w.back || was || !!this.agS || this.mem?.code === w.code && this.hadP; this.again = null; this.agS = 0; this.on = true; this.cutT = 0; this.hold?.clear(); this.hide(); this.mark(w.code); for (const s of [...this.who.keys()]) if (!w.players.some((q) => q.slot === s)) this.drop(s); for (const q of w.players) if (q.slot !== w.slot) this.safe('进来', () => this.join(q, true)); this.objs.clear(); for (const o of w.objs) this.gotObj(o, true); this.all('同步', null); this.tp = (this.tp + 1) & 7; this.last = null; this.note = null; this.g.hud.toast(ret ? '接回来啦！' : `房间号 ${w.code}`, 2600); if (!ret && this.who.size) this.ding(); this.nt(); }
  ding() { this.g.sound?.snd?.play('叮咚'); }
  /** 谁来啦：全屋叮咚一声。几个人一起来，只响一声，名字写在一起 */
  comes(i) { const t = performance.now(); if (!this.inT || t - this.inT > 1500) { this.inT = t; this.inL = []; this.ding(); } if (!this.inL.includes(call(i))) this.inL.push(call(i)); this.g.hud.toast(`${this.inL.join('、')}来啦！`, 3200); }
  nt() { const r = this.top.querySelector('.rm'), n = this.who.size + 1; r.textContent = this.on ? `房间 ${this.net.code} · ${n} 人` : '一起玩'; this.top.querySelector('.cp').hidden = !this.on; this.hint(); }
  /** 左上角那行小字。网址写了 solo=1、选了自己玩、不再试了：都不写 */
  hint() { const n = this.net, t = performance.now(), solo = this.g.params.solo === '1' && !this.home /* 开场也会把 solo 写成 1，那个不算 */, off = !n || this.st === '已连上' || ((n.fatal || n.closed) && !this.trying(t)), w = solo || off ? '' : this.offT && t - this.offT > 8000 ? WAIT : this.st || ''; if (w !== this.word) this.top.querySelector('.nt').textContent = this.word = w; }
  /** 掉线太久，还在隔一会儿悄悄试 */
  trying(t) { return !!this.again && !this.on && !!this.agS && t - this.agS < 30 * 60e3; }
  join(q, quiet) { const k = key(q.look), me = k === key(this.look); if (!q.on && me && !this.who.has(q.slot)) return; /* 我自己上回留下的 */ const gone = this.away.get(k); let back = gone?.slot === q.slot; this.away.delete(k); /* 换了座次的，照样响「来啦」：样子一样也可能是别人 */ if (q.on) for (const [s, x] of [...this.who]) if (s !== q.slot && x.off && x.look === k) this.drop(s); let o = this.who.get(q.slot); const nm = nameOf(q.look[1], q.look[2]); if (!o) { o = { slot: q.slot, track: new Track(), av: new Person(this.g.world.scene, { color: q.look[0], name: nm }), dc: q.look[0], hear: performance.now(), a: 0, body: { id: q.slot, x: 0, y: -99, z: 0, vx: 0, vz: 0, ghost: true }, m: { x: 0, y: -99, z: 0, yaw: 0, vx: 0, vy: 0, vz: 0, st: 0, t: 0 }, st: -1 }; o.av.g.visible = false; this.who.set(q.slot, o); this.g.body.others.push(o.body); if (!quiet && !back) this.comes(q.look[0]); } else if (o.look !== k) this.dress(o, q.look); o.c = q.look[0]; o.look = k; if (o.off && q.on) o.hear = performance.now(); o.off = !q.on; this.retell(); this.nt(); }
  /** 换样子：没变不重做；换得太快，一秒只做一回，做最后那个（重做一回要好几毫秒） */
  dress(o, l) { const t = performance.now(); if (t - (o.dressT ?? -1e9) < 1000) { o.next = l; return; } o.dressT = t; o.next = null; if (o.dc !== l[0]) { o.dc = l[0]; o.av.setColor(l[0]); } const nm = nameOf(l[1], l[2]); if (o.av.name !== nm) o.av.setName(nm); }
  /** 有人进来：把我牵着谁再说一遍。别人一秒进几十回，我也一秒只说一回 */
  retell() { const t = performance.now(); if (t - (this.reT ?? -1e9) < 1000) { this.re = true; return; } this.reT = t; this.re = false; this.hold?.join(); }
  leave(s, gone) { const o = this.who.get(s); if (!o) return; const twin = [...this.who].some(([t, x]) => t !== s && !x.off && x.look === o.look); if (twin) this.drop(s); /* 同一个人换了位子已经回来了 */ else if (gone) { this.away.set(o.look, { slot: s, n: call(o.c), t: performance.now() }); this.drop(s); } else { o.off = true; this.hold?.drop(s); } }
  drop(s) { const o = this.who.get(s); if (!o) return; veil(o.av, 1); o.av.dispose(); this.who.delete(s); this.five?.drop(s); this.hold?.drop(s); this.g.sound?.leave(s); const i = this.g.body.others.indexOf(o.body); if (i >= 0) this.g.body.others.splice(i, 1); this.bub.get(s)?.el.remove(); this.bub.delete(s); this.nt(); }
  clear() { for (const s of [...this.who.keys()]) this.drop(s); this.five?.clear(); this.hold?.clear(); }
  // ---------- 物件（位子、门、手里的东西）：服务端说了算 ----------
  gotObj(o, quiet) { this.objs.set(o.id, o); if (!quiet) this.all('物件', o); }
  /** 收包兜底：一条坏消息只作废它自己；一个玩法听了抛错，别的玩法照样听得到 */
  safe(k, f) { try { f(); } catch (e) { this.g?.guard?.note?.('收包', k, e); } }
  all(k, o) { for (const f of this.watch) this.safe(k, () => f(k, o)); }
  get slot() { return this.on ? this.net.slot : 0; }
  objOp(id, op, val = 0, data) { if (this.on) { this.net.send(obj(id, op, val, data)); return; } const o = this.objs.get(id) || { id, owner: 255, val: 0, near: 0, t: 0, pos: null }; o.t = this.clock(); if (op === OP.CLAIM) { o.owner = 0; o.val = val; } else if (op === OP.FREE) { o.owner = 255; o.val = val; if (data) o.pos = data; } else if (op === OP.SET) { o.val = val; if (data) o.pos = data; } else if (op === OP.START) o.val = val; else o.near = val ? 1 : 0; this.gotObj(o); }
  /** 大家共用的钟（毫秒）。没联网就用自己的 */
  clock() { return this.on ? this.net.now() : performance.now(); }
  // ---------- 表情、话、撞 ----------
  evt(s, k, a, u) { const o = this.who.get(s); if (k === EV.HIT) { this.bump(o, a[1] / 120, a[2] / 120, u[3] / 100); return; } if (!o) return; if (k === FIVE) this.five?.got(s, u); else if (k === HAND || k === PIGGY) this.hold?.got(s, k, u); else if (k === EV.SAY) this.bubble(s, SAYS[u[0]]); else if (k === EV.KICK) { const n = ['land', 'jump', 'boing', 'wall', 'bonk', 'dive'][u[0]] || 'land'; o.av.kick(n, u[1] / 10); if (o.seen) this.g.sound?.otherEvent(s, n, u[1] / 10, o.m); } }
  /** 他说他撞了我。谁都能这么说，所以自己核：人真的在跟前才算；同一个人撞翻我一回，5 秒里再撞只算轻推；轻推一秒最多 4 下，推不出每秒 6 米 */
  bump(o, x, z, p) {
    if (!o?.drawn || o.off || !(p > 0)) return; const b = this.g.body, t = performance.now(), by = (m) => !!m && Math.hypot(m.x - b.x, m.z - b.z) <= BUMP.near && Math.abs(m.y - b.y) <= BUMP.high; if (!by(o.m) && !by(o.track.q?.at(-1))) return; /* 网慢时画面上的他晚一点，刚收到的那处也算 */
    if (p >= 0.4 && t - (o.fellT ?? -1e9) > BUMP.rest && t - (this.fellT ?? -1e9) > BUMP.gap) { o.fellT = this.fellT = t; b.bonk(x, z, Math.min(1.4, p)); return; }
    this.pokes = (this.pokes || []).filter((q) => t - q < 1000); if (this.pokes.length >= BUMP.poke) return; this.pokes.push(t); p = Math.min(p, 0.39); const v = Math.max(BUMP.fast, Math.hypot(b.vx, b.vz)); b.vx += x * p * 6; b.vz += z * p * 6; const w = Math.hypot(b.vx, b.vz); if (w > v) { b.vx *= v / w; b.vz *= v / w; }
  }
  say(i) { this.bubble(-1, SAYS[i]); this.net?.send(evt(EV.SAY, i)); }
  bubble(s, t) { if (!t) return; let b = this.bub.get(s); if (!b) { b = { el: document.createElement('div') }; b.el.className = 'g-say'; this.g.hud.hud.append(b.el); this.bub.set(s, b); } b.el.textContent = t; b.until = performance.now() + 3500; }
  // ---------- 每帧 ----------
  event(k, v) { if (!this.on) return; if (k === 'hit') this.net.send(hit(v.id, v.nx, v.nz, v.p)); const i = ['land', 'jump', 'boing', 'wall', 'bonk', 'dive'].indexOf(k); if (i >= 0 && this.who.size) this.net.send(evt(EV.KICK, i, Math.min(255, Math.max(0, (typeof v === 'number' ? v : 1) * 10)))); if (k === 'rescue') this.cut(); }
  input(I, inp) { this.down.input(inp); this.hold?.input(I, inp); }
  view(m, dt) { this.hold?.view(m, dt); this.five?.view(m); }
  cut() { this.tp = (this.tp + 1) & 7; this.last = null; }
  frame(dt) {
    if (this.note) { this.g.hud.toast(...this.note); this.note = null; }
    if (this.net && this.on) { const b = this.g.body, st = this.hold?.st ?? b.st, now = performance.now(), act = Math.max(0, ACTS.indexOf(this.g.view.act)), l = this.last, mv = b.speed > 0.05 || Math.abs(b.vy) > 0.05, ch = !l || l.st !== st || l.act !== act || Math.abs(l.yaw - b.yaw) > 0.05 || (l.mv && !mv); if (Math.hypot(b.x - (this.lx ?? b.x), b.z - (this.lz ?? b.z)) > 3) this.cut(); this.lx = b.x; this.lz = b.z; const gap = !mv && !ch ? 500 : ch && l && l.st !== st ? 16 : 48; if (now - this.sendT >= gap) { this.sendT = now; this.last = { st, act, yaw: b.yaw, mv }; this.net.sendMove(move({ t: this.net.now(), x: b.x, y: b.y, z: b.z, yaw: b.yaw, vx: b.vx, vy: b.vy, vz: b.vz, st, act, flag: (this.tp << 5) | (this.door ? 2 : 0) /* 还停在开场那几页，没进城堡 */ | (b.ground ? 1 : 0) })); } if ((this.tkT = (this.tkT || 0) + dt) > 1) { this.tkT = 0; this.save(); } }
    this.later(); if (this.re) this.retell(); if (this.down.frame(this.g, dt)) this.tell('带你回门口啦', 3200);
    const cam = this.g.world.camera, me = this.g.view; let near = 0;
    for (const o of this.who.values()) {
      if (o.next) this.dress(o, o.next); const m = o.track.step(dt, this.net ? this.net.now() : 0); o.drawn = !!m; if (!m) { o.body.ghost = true; continue; } const M = o.m; if (m.st !== o.st) { o.st = m.st; M.t = 0; } else M.t += dt; Object.assign(M, { x: m.x, y: m.y, z: m.z, yaw: m.yaw, vx: m.vx, vy: m.vy, vz: m.vz, st: m.st }); const act = m.act ? ACTS[m.act] : null; if (act !== M.act) { M.act = act; M.actT = 0; } else M.actT += dt; if (o.off) { M.act = null; M.vx = M.vz = 0; } /* 掉线的不躺下，站着慢慢变淡 */ this.g.toys?.poseRider(o.slot, M); const lift = this.g.toys?.lift; lift?.carry(M); this.quiet(o, M, dt);
    }
    this.hold?.place(dt); this.hold?.lead(); // 牵着的、背着的：照前面那个人摆
    for (const o of this.who.values()) {
      const M = o.m, lift = this.g.toys?.lift; if (!o.drawn) continue;
      const d = Math.hypot(M.x - cam.position.x, M.y - cam.position.y, M.z - cam.position.z), vis = d < 140 && o.a > 0.01; veil(o.av, o.a); o.av.g.visible = vis; o.av.shadow.visible = vis && o.a > 0.5; Object.assign(o.body, { x: M.x, y: M.y, z: M.z, vx: M.vx, vz: M.vz, ghost: o.off || o.a < 0.9 || M.st === S.HELD || !!this.hold?.mate(o.slot) || !!(lift?.has(M, 0.35) && lift.has(this.g.body, 0.35)) }); // 电梯里小，挤在一起的人互相穿得过
      if (!vis) continue; near++; const 攒 = (o.攒 || 0) + dt; if (d < 30 || (o.拍 = !(o.拍 ?? o.slot & 1))) { o.av.update(攒, M); o.攒 = 0; } else o.攒 = 攒; /* 30 米外的伙伴两帧动一次，时间攒着一起走 */ this.g.sound?.other(o.slot, M, dt); if (o.av.tag) o.av.tag.visible = d < 45; if (d < 30) { const q = this.g.col.down(M.x, M.y + 0.5, M.z, 6); o.av.ground(q ? q.y : M.y, q && M.st !== S.HELD ? Math.max(0, 1 - (M.y - q.y) / 4) : 0); } else o.av.shadow.visible = false; if (o.a < 0.5) o.av.shadow.visible = false;
    }
    this.hold?.frame(dt); this.five?.frame(dt);
    const now = performance.now(), W = this.g.root.clientWidth, H = this.g.root.clientHeight; for (const [s, b] of this.bub) { if (now > b.until) { b.el.remove(); this.bub.delete(s); continue; } const o = this.who.get(s), q = s < 0 ? me : o?.m; if (!q) continue; _v.set(q.x, q.y + size(s < 0 ? this.g.me : o.av).top + 0.52, q.z).project(cam); const ok = _v.z < 1 && Math.abs(_v.x) < 1.1; b.el.style.display = ok ? '' : 'none'; if (ok) { b.el.style.left = `${((_v.x + 1) / 2) * W}px`; b.el.style.top = `${((1 - _v.y) / 2) * H}px`; } }
    if (this.g.debug) this.g.netInfo = this.on ? `同房 ${this.who.size + 1}（画 ${near}） 来回 ${this.net.rtt.toFixed(0)} 晚放 ${[...this.who.values()].map((o) => o.track.delay.toFixed(0)).join('/') || '-'} 毫秒\n收 ${(this.net.bytesIn / 1024).toFixed(0)} 发 ${(this.net.bytesOut / 1024).toFixed(0)} KB` : '';
  }
  /** 走了三分钟没回来，才说「回家啦」；自己掉线太久，隔一会儿悄悄再试，最多试 30 分钟 */
  later() { const t = performance.now(); for (const [k, a] of this.away) if (t - a.t > AWAY) { this.away.delete(k); if (this.on) this.g.hud.toast(`${a.n}回家啦`); } if (this.trying(t) && t > this.agT && (!this.net || this.net.fatal || this.net.closed)) this.open(this.again); this.hint(); }
  /** 没消息了：3 秒开始变淡，5 秒不见；回来再慢慢出现。人停在半空的，先轻轻落到地上。自己断网时不算别人不见 */
  quiet(o, M, dt) {
    if (this.cutT) o.hear += dt * 1000; const ms = performance.now() - o.hear; o.a = pale(o.a, ms, dt); o.lost = ms > QUIET; if (ms < 700 || M.q || this.hold?.links.ride.has(o.slot)) { o.sink = null; return; }
    if (M.st === S.SWIM) return; const g = this.g.col.down(M.x, M.y + 0.3, M.z, 60), up = M.st === S.AIR || M.st === S.DIVE || M.st === S.HELD; if (!o.sink && !up && (!g || M.y - g.y < 0.25)) return; const k = (o.sink ||= { y: 0, v: 0 }); k.v = Math.min(12, k.v + 24 * dt); k.y += k.v * dt; const y = M.y - k.y; if (g && y <= g.y) { M.y = g.y; M.st = S.GROUND; } else { M.y = y; M.st = S.AIR; } M.vx = M.vz = 0; M.vy = 0; if (M.act === 'sit' || M.act === 'ride') M.act = null;
  }
  dispose() { removeEventListener('online', this.onl); removeEventListener('pagehide', this.bye); document.removeEventListener('visibilitychange', this.vis); this.save(); this.net?.close(); this.clear(); this.five?.dispose(); this.hold?.dispose(); }
}
void MAXP; void OP;
