// 小游戏「游乐场闯关」：从大门跑到大铅笔门。绕木马、钻大茶杯、跳蹦床、走尺子，路上捡星星。九十秒一局，不判输，人人有奖章。
// 只用摇杆也能玩：蹦床上自己跳，尺子上有人扶；掉下来飘回尺子头上；二十五秒没动静，蝴蝶带去下一站。
// 大家一样的只有三种「物件」：四颗大星（先到算，不说是谁）、散场那一声、每人走到第几站；小星星人人各有一份，只在自己这台上。
// 接法：放在 playMod() 后面、补漏() 前面：this.mods.push(闯关Mod());
import * as THREE from 'three';
import { S } from './身体.js';
import { MovingBox } from './碰撞.js';
import { TILE } from './玩法.js';
import D from './数据/闯关.json';

const clamp = (v, a, b) => Math.min(b, Math.max(a, v)), R = Math.random, rr = (a, b) => a + (b - a) * R(), far = (b, p) => Math.hypot(b.x - p[0], b.z - p[2]);
const BIG = 0, OVER = 5, MAN = 10, ALL = D.站点.length, STUCK = 25, 尺 = D.尺, 杯 = D.杯; // 物件：0–3 大星，5 散场，10–17 每人走到第几站
const T = { line: 0.6, dance: 3.6, medal: 4.2, win: 8.6, end: 11 }; // 散场以后几秒做什么
const FIVE = [0, 2, 4, 7, 9], GOLD = [1.7, 1.2, 0.35], CAN = [[1.6, 0.6, 0.7], [0.6, 1.1, 1.6], [1.6, 1.2, 0.4], [0.7, 1.5, 0.8]];
const 奖 = ['跳得高', '走得稳', '眼睛亮', '转得快', '笑得甜', '胆子大', '帮手好', '跑得欢']; // 人人一枚，各不一样，不分先后
const SHOW = 70, NEAR = 24; // 离多远还画：大星、小星

export function 闯关Mod() { const c = new 闯关(); return { init: (g) => c.init(g), input: (I, inp) => c.input(inp), dispose: () => c.dispose() }; } // 每帧由 玩法.js 叫

// ---------- 样子：画图桌上的大东西。全是自己搭的，三个网格 ----------
function merge(L) {
  const P = [], N = [], C = [], c = new THREE.Color(); for (const [q, k] of L) { const g = q.index ? q.toNonIndexed() : q, p = g.attributes.position.array, n = g.attributes.normal.array; c.set(k); for (let i = 0; i < p.length; i += 3) { P.push(p[i], p[i + 1], p[i + 2]); N.push(n[i], n[i + 1], n[i + 2]); C.push(c.r, c.g, c.b); } if (g !== q) g.dispose(); q.dispose(); }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(N, 3)); g.setAttribute('color', new THREE.Float32BufferAttribute(C, 3)); g.computeBoundingSphere(); return g;
}
const box = (x, y, z, a, b, c) => new THREE.BoxGeometry(a, b, c).translate(x, y, z), tube = (x, y, z, r0, r1, h, n) => new THREE.CylinderGeometry(r1, r0, h, n).translate(x, y, z);
/** 一支立着的大铅笔：橡皮在下，笔尖朝天 */
function pencil(L, x, z, h, col) { L.push([tube(x, 0.14, z, 0.19, 0.19, 0.28, 12), '#f08a9b'], [tube(x, 0.36, z, 0.185, 0.185, 0.16, 12), '#b9c3cf'], [tube(x, 0.44 + (h - 1) / 2, z, 0.17, 0.17, h - 1, 6), col], [tube(x, h - 0.33, z, 0.17, 0.055, 0.46, 6), '#f3d6a8'], [tube(x, h - 0.02, z, 0.055, 0.005, 0.16, 6), '#4a4f5c']); }
/** 两支铅笔中间一条彩带，下面挂小三角旗 */
function gate(L, m, cols) { const [a, b] = m.z, n = 12, C = ['#ef6f6c', '#f7b84b', '#7cc576', '#5aa9e6', '#b38be0'], at = (t) => [a + (b - a) * t, m.h - 0.45 - Math.sin(t * Math.PI) * 0.22]; pencil(L, m.x, a, m.h, cols[0]); pencil(L, m.x, b, m.h, cols[1]); for (let i = 0; i < n; i++) { const [z0, y0] = at(i / n), [z1, y1] = at((i + 1) / n), l = Math.hypot(z1 - z0, y1 - y0), g = new THREE.BoxGeometry(0.03, 0.13, l + 0.02).rotateX(-Math.atan2(y1 - y0, z1 - z0)).translate(m.x, (y0 + y1) / 2, (z0 + z1) / 2); L.push([g, C[i % 5]]); if (i % 2) L.push([new THREE.CylinderGeometry(0.16, 0.001, 0.3, 3).scale(0.2, 1, 1).translate(m.x, (y0 + y1) / 2 - 0.2, (z0 + z1) / 2), C[(i + 2) % 5]]); } }
function desk() {
  const L = [], [r0, r1] = 尺.歇, mid = (r0 + r1) / 2; D.门.forEach((m, i) => gate(L, m, i ? ['#7cc576', '#ef6f6c'] : ['#5aa9e6', '#f7b84b']));
  L.push([box(mid, 尺.top / 2 + 0.01, 尺.z, r0 - r1, 尺.top + 0.02, 1.3), '#f29bb0'], [box(mid, 尺.top / 2 + 0.015, 尺.z, 0.42, 尺.top + 0.03, 1.32), '#5a86c9']); // 中间一块大橡皮，歇歇脚
  for (const [x, c] of [[尺.x0 + 0.27, '#8fd0c4'], [尺.x1 - 0.27, '#f7c873']]) L.push([box(x, 0.08, 尺.z, 0.54, 0.16, 1.1), c]); for (const x of [尺.x0 - 0.3, r0 + 0.35, r1 - 0.35, 尺.x1 + 0.3]) L.push([box(x, 0.12, 尺.z, 0.3, 0.24, 0.5), '#c98f5b']); return merge(L);
}
function ruler() { const L = []; for (const [a, b] of [[尺.x0, 尺.歇[0]], [尺.歇[1], 尺.x1]]) { const l = a - b; L.push([box((a + b) / 2, 尺.top - 0.04, 0, l, 0.08, 尺.w), '#ffd75e'], [box((a + b) / 2, 尺.top + 0.003, 0, l, 0.006, 0.05), '#fff3c4']); for (let i = 1; i * 0.2 < l - 0.05; i++) { const big = i % 5 === 0; L.push([box(a - i * 0.2, 尺.top + 0.004, 尺.w / 2 - (big ? 0.11 : 0.06), 0.03, 0.008, big ? 0.22 : 0.12), '#5b4a2f']); } } return merge(L); }
/** 横倒的大茶杯，杯底掏空，人从里面钻过去 */
function cups() {
  const L = [], lathe = (p) => new THREE.LatheGeometry(p.map(([r, y]) => new THREE.Vector2(r, y)), 30); 杯.x.forEach((cx, i) => { const l = 杯.len, a = 杯.r0, b = 杯.r1, t = 0.07, k = i ? -1 : 1, put = (g, c) => { g.translate(0, -l / 2, 0).rotateZ((-k * Math.PI) / 2).translate(cx, 杯.y, 杯.z); L.push([g, c]); }, at = (y) => a + ((b - a) * y) / l;
    put(lathe([[a + t, 0], [b + t, l]]), i ? '#f6a98f' : '#8ed3c7'); put(lathe([[b + t, l], [b + t / 2, l + 0.05], [b, l], [b - 0.02, l - 0.12]]), i ? '#f08a6c' : '#4fb8a8'); put(lathe([[b - 0.02, l - 0.12], [a, 0], [a + t, 0]]), '#fff6e4'); for (const y of [0.38, 1.25]) put(lathe([[at(y) + t + 0.012, y - 0.09], [at(y + 0.09) + t + 0.012, y + 0.09]]), i ? '#fff0d8' : '#ffd36b');
    L.push([new THREE.TorusGeometry(0.36, 0.085, 8, 14, Math.PI).translate(0, b - 0.02, 0).rotateX(0.75).translate(cx, 杯.y, 杯.z), i ? '#f6a98f' : '#8ed3c7']); }); return merge(L);
}
const walls = () => { const L = [], add = (x, y0, y1, z, hx, hz) => { const b = new MovingBox('闯关', x, y0, y1, z, hx, hz, 0); b.noCam = true; L.push(b); return b; }, [r0, r1] = 尺.歇, rule = []; for (const m of D.门) for (const z of m.z) add(m.x, -0.2, m.h, z, 0.17, 0.17); for (const x of 杯.x) { for (const s of [-1, 1]) add(x, -0.2, 1.9, 杯.z + s * (杯.挡 + 0.12), 杯.len / 2, 0.12); add(x, 杯.y + 杯.r0 - 0.02, 杯.y + 杯.r1, 杯.z, 杯.len / 2, 0.9); } add((r0 + r1) / 2, -0.2, 尺.top, 尺.z, (r0 - r1) / 2, 0.65); for (const x of [尺.x0 + 0.27, 尺.x1 - 0.27]) add(x, -0.2, 0.16, 尺.z, 0.27, 0.55); for (const [a, b] of [[尺.x0, r0], [r1, 尺.x1]]) rule.push(add((a + b) / 2, -0.2, 尺.top, 尺.z, (a - b) / 2, 尺.w / 2)); return { L, rule }; };

class 闯关 {
  constructor() { this.kind = D.kind; this.name = D.name; this.at = D.start; this.r = 1.3; this.min = 1; this.max = 8; this.on = false; }
  init(g) { this.g = g; if (!g.play) { console.warn('闯关没接上：玩法.js 要先接'); return; } g.play.add(this); }
  get snd() { return this.g.sound?.snd; }
  // ---------- 开局 ----------
  begin(r) {
    this.R = r; this.on = true; this.F = null; this.askT = null; this.got = new Set(); this.n = 0; this.stage = 0; this.falls = 0; this.moved = r.time; this.done = new Set(); this.tell = 0; this.seen = [0, 1, 2, 3].map((i) => r.at(BIG + i) != null); this.wideK = 1; this.wasMe = r.me; this.fade = 1; this.hop = 0; this.up = false; this.touch = new Set();
    if (r.me && r.time > 2) this.back(r); this.show(true); if (r.time < 3) this.g.hud.toast(r.me ? '跟着星星跑，跑到大铅笔门' : '他们去游乐场闯关啦', 3200);
  }
  /** 断过网、重开过网页：从上回说过的那一站接着走 */
  back(r) { const o = r.get(MAN + this.g.net.slot); if (!o?.val) return; this.stage = clamp(o.val - 1, 0, ALL); this.n = clamp(Math.round(+o.pos?.[0] || 0), 0, D.星.length); }
  spot(r) { return r.time < 0 ? null : [...D.回[r.time > 45 ? 2 : 0], -Math.PI / 2]; } // 半路来的：晚了就从蹦床那儿开始
  late(r) { return this.F == null && r.time < 80; }
  bar(r) { if (this.F != null) return '闯关成功！'; const k = this.seen.filter(Boolean).length; if (!r.me) return `大星 ${k}/${ALL - 1}`; return this.stage >= ALL ? '到啦！等大家一起来' : `去${D.站点[this.stage].名}　星星 ${this.n}`; }
  show(on) {
    const g = this.g, sc = g.world?.scene; if (on && !this.G && sc) { this.mt = new THREE.MeshLambertMaterial({ vertexColors: true }); this.mc = new THREE.MeshLambertMaterial({ vertexColors: true, transparent: true }); this.G = new THREE.Group(); this.G.name = '闯关'; this.desk = new THREE.Mesh(desk(), this.mt); this.rule = new THREE.Mesh(ruler(), this.mt); this.rule.position.z = 尺.z; this.cups = new THREE.Mesh(cups(), this.mc); for (const m of [this.desk, this.rule, this.cups]) { m.name = '闯关'; this.G.add(m); } sc.add(this.G); }
    if (on && !this.W) { this.W = walls(); for (const b of this.W.L) g.col?.addMoving?.(b); } if (on) return;
    if (this.W) { for (const b of this.W.L) g.col?.removeMoving?.(b); this.W = null; } if (this.G) { this.G.removeFromParent(); for (const m of [this.desk, this.rule, this.cups]) m.geometry.dispose(); this.mt.dispose(); this.mc.dispose(); this.G = null; } this.medal?.remove(); this.medal = null; clearTimeout(this.mT);
  }
  // ---------- 摇杆：蹦床上自己跳，尺子上有人扶 ----------
  input(inp) {
    const r = this.R, b = this.g.body; if (!this.on || !r?.me || this.F != null || this.g.play.f || this.g.toys?.sit || b.st !== S.GROUND || !b.ground) return; if (this.stage === 2 && this.hop < 3 && Math.abs(b.x - D.站点[2].at[0]) < 1.1 && Math.abs(b.z - D.站点[2].at[2]) < 1.1) { inp.jump = true; return; }
    if (this.stage === 3 && b.y > 尺.top - 0.12 && b.x < 尺.x0 + 0.2 && b.x > 尺.x1 - 0.2) { const go = Math.abs(inp.x), off = 尺.z - b.z; if (go > 0.15) inp.z = inp.z * 0.4 + clamp(off * 1.6, -0.45, 0.45) * go; const l = Math.hypot(inp.x, inp.z); if (l > 1) { inp.x /= l; inp.z /= l; } }
  }
  // ---------- 每帧 ----------
  step(r, dt) {
    if (r.me && !this.wasMe) { this.moved = r.time; if (r.time > 45 && this.stage < 2) this.stage = 2; } this.wasMe = r.me; // 半路加入
    for (let i = 0; i < ALL - 1; i++) if (!this.seen[i] && r.at(BIG + i) != null) this.big(r, i);
    if (this.F == null) { this.over(r); if (r.me) this.run(r); } if (this.F != null) this.finale(r, r.time - this.F); void dt;
  }
  run(r) {
    const g = this.g, b = g.body, m = g.view || b, P = g.play; if (P.f || g.toys?.sit) { if (g.toys?.sit) this.moved = Math.max(this.moved, r.time - STUCK + 8); this.say(r); return; } // 坐着玩具：先不算，下来再走
    for (let i = 0; i < D.星.length; i++) { const q = D.星[i]; if (this.got.has(i) || Math.abs(m.x - q[0]) > 0.8 || Math.abs(m.z - q[2]) > 0.8 || Math.abs(m.y + 0.55 - q[1]) > 0.95) continue; this.got.add(i); this.n++; this.pick(q, this.n); }
    for (let i = 0; i < ALL - 1; i++) { const q = D.站点[i].大; if (this.touch.has(i) || Math.hypot(m.x - q[0], m.z - q[1]) > 1.05 || Math.abs(m.y + 0.55 - q[2]) > 0.9) continue; this.touch.add(i); if (this.seen[i]) this.pop(q[0], q[2], q[1], 6); r.first(BIG + i); } // 四颗大星全家一起攒：先到的点亮，后到的也有亮光
    for (let j = ALL - 1; j >= this.stage; j--) { const s = D.站点[j]; if (far(m, s.at) < s.r && Math.abs(m.y - s.at[1]) < 3 && (!s.跳 || this.hops(m, s))) { this.pass(r, j); break; } } // 漏了一站也不要紧，到哪儿算哪儿
    if (this.stage === 3 && this.falls < 3 && b.st === S.GROUND && b.ground && m.y < 0.13 && m.x < 尺.x0 - 0.3 && m.x > 尺.x1 + 0.3 && Math.abs(m.z - 尺.z) < 1.4) { this.falls++; this.moved = Math.max(this.moved, r.time - STUCK + 12); g.hud.toast(this.falls > 1 ? '尺子变宽啦，再走走看' : '没关系，再走一次', 2200); this.snd?.play?.('叮'); r.fly(D.回[3], -Math.PI / 2, { h: 1.4 }); }
    if (r.time - this.moved > STUCK && this.stage < ALL && b.st !== S.HELD) { const j = this.stage, s = D.站点[j]; this.moved = r.time; g.hud.toast('蝴蝶带你去下一站', 2400); r.fly(j === 2 ? D.回[3] : [s.at[0], s.at[1], s.at[2]], -Math.PI / 2, { done: () => { if (this.on && this.F == null) this.pass(r, j); } }); } this.say(r);
  }
  /** 蹦床上跳三下才算；每一下数一声 */
  hops(m, s) { const up = m.y > s.跳; if (up && !this.up && ++this.hop < 3) { this.g.play.pop(String(this.hop)); this.snd?.note?.('木琴', 67 + this.hop * 4, { vel: 0.7, dur: 0.8 }); this.moved = this.R.time; } this.up = up; return this.hop >= 3; }
  /** 过了一站 */
  pass(r, j) { this.stage = j + 1; this.moved = r.time; this.tell = 0; const s = D.站点[j]; this.g.play.pop(s.好); [0, 4, 7].forEach((k, i) => this.snd?.note?.('竖琴', 67 + j * 2 + k, { vel: 0.7, delay: i * 0.09, dur: 1.4 })); const b = this.g.view || this.g.body; this.pop(b.x, b.y + 1.2, b.z, 14); }
  /** 我走到第几站、几颗星：说给大家听；没对上隔一秒再说 */
  say(r) { const t = performance.now(), i = MAN + this.g.net.slot, o = r.get(i); if (t - this.tell < 1000 || (o?.val === this.stage + 1 && (this.stage < ALL ? Math.abs((o.pos?.[0] || 0) - this.n) < 4 : o.pos?.[0] === this.n))) return; this.tell = t; r.set(i, this.stage + 1, [this.n, 0, 0, 0]); }
  /** 都到了，或者九十秒：喊一声散场，大家照那一声的时刻 */
  over(r) { const a = r.at(OVER); if (a != null && a > 6) { this.F = a; return; } /* 六秒内谁也跑不到：是有人乱写的，不认 */ const N = this.g.net, W = r.who.filter((s) => s === N.slot || !N.who.get(s)?.off), all = W.length > 0 && W.every((s) => (s === N.slot ? this.stage >= ALL : r.get(MAN + s)?.val === ALL + 1)); if (!all && r.time < D.sec) { this.askT = null; return; } this.askT ??= r.time; if (r.me) r.first(OVER); if (r.time - this.askT > 4) this.F = r.time; }
  // ---------- 亮光和声音 ----------
  near(x, z, d = 40) { const c = this.g.world.camera.position; return Math.hypot(c.x - x, c.z - z) < d; }
  pop(x, y, z, n) { if (!this.near(x, z)) return; const B = this.g.play.bits; for (let i = 0; i < n; i++) { const a = R() * 6.28, o = rr(0.5, 1.8); B.toss(TILE.star, x, y, z, Math.cos(a) * o, rr(0.8, 2.6), Math.sin(a) * o, rr(0.05, 0.12), i % 3 ? GOLD : CAN[i % 4], rr(0.7, 1.3), { g: 3 }); } }
  pick(q, n) { this.snd?.note?.('八音盒', 72 + FIVE[(n - 1) % 5] + 12 * Math.floor(((n - 1) % 10) / 5), { vel: 0.75, dur: 0.9 }); this.pop(q[0], q[1], q[2], 5); }
  big(r, i) { this.seen[i] = true; const q = D.站点[i].大; if (r.time - r.at(BIG + i) > 3) return; this.snd?.play?.('叮', { at: { x: q[0], y: q[2], z: q[1] }, vol: 0.8 }); this.pop(q[0], q[2], q[1], 18); this.g.hud.toast(`大星亮啦，全家一起有 ${this.seen.filter(Boolean).length} 颗`, 2000); }
  // ---------- 散场：排好、跳舞、人人一枚奖章 ----------
  once(k, f) { if (this.done.has(k)) return; this.done.add(k); f(); }
  finale(r, t) {
    const g = this.g, b = g.body, P = g.play; if (t > T.end) { r.lock = false; r.finish(); return; } if (!r.me || (g.toys?.sit && !r.lock) || t > T.end - 1) { if (r.lock) r.lock = false; return; } // 只看的、正坐着车的：不硬拉
    if (t > T.line && t < T.dance) { r.lock = true; this.once('排', () => { if (this.stage < ALL) g.hud.toast('气球来接你啦', 2400); const W = r.who, p = D.排[Math.max(0, W.indexOf(g.net.slot)) % 8]; r.fly(p, Math.PI / 2, { sec: Math.max(1.2, T.dance - t - 0.6), h: far(g.view || b, p) > 12 ? 7 : 1.6, done: () => g.cam?.snap?.(b, -Math.PI / 2) }); }); }
    if (t > T.dance && !P.f && b.st === S.GROUND) { const E = g.toys?.emote; if (t < T.win) { if (!E) g.toys?.play?.('dance1', T.win - t); } else if (E?.act !== 'win') g.toys?.play?.('win', T.end - t); } if (t > T.dance) this.once('彩纸', () => { this.snd?.play?.('赢啦', { vol: 0.8 }); P.party({ x: D.排[1][0], y: 0.2, z: D.排[1][2] + 0.4 }); }); if (t > T.medal) this.once('奖', () => this.give(r));
  }
  give(r) {
    const W = r.who, i = Math.max(0, W.indexOf(this.g.net.slot)), t = r.shuffle(奖, 3)[i % 8], e = (this.medal = document.createElement('div')); e.className = 'p-medal'; const wide = innerWidth > innerHeight * 1.2; /* 横着拿：放左边，不挡小人 */ e.style.cssText = `position:absolute;left:${wide ? 24 : 50}%;top:max(15%,76px);transform:translateX(-50%);z-index:6;pointer-events:none;text-align:center;padding:12px 22px 14px;border-radius:22px;background:rgba(255,250,240,.95);box-shadow:0 6px 22px rgba(80,50,20,.25);color:#6b4a2e;font-weight:700;white-space:nowrap`;
    e.innerHTML = '<svg viewBox="0 0 80 84" width="76" height="80" aria-hidden="true"><path d="M26 4h12l6 26H32zM54 4H42l-6 26h12z" fill="#5aa9e6"/><circle cx="40" cy="52" r="27" fill="#f7b84b"/><circle cx="40" cy="52" r="21" fill="#ffe08a"/><path d="M40 37l4.6 9.6 10.4 1.3-7.7 7.2 2 10.4-9.3-5.1-9.3 5.1 2-10.4-7.7-7.2 10.4-1.3z" fill="#ef8f4b"/></svg><div class="a" style="font-size:24px;line-height:1.3"></div><div class="b" style="font-size:16px;font-weight:600;opacity:.8"></div>'; e.querySelector('.a').textContent = `${t}奖章`; e.querySelector('.b').textContent = `捡到 ${this.n} 颗星星`; this.g.hud.hud.append(e); this.snd?.play?.('叮', { delay: 0.05 }); this.mT = setTimeout(() => { e.remove(); if (this.medal === e) this.medal = null; }, 6200);
  }
  // ---------- 画 ----------
  frame(r, dt) {
    const g = this.g, B = g.play.bits, c = g.world.camera, cp = c.position, e = c.matrixWorldInverse.elements, t = performance.now() / 1000, m = g.view || g.body; if (this.G) this.G.visible = cp.x < -10 && cp.x > -140 && cp.z > -40 && cp.z < 80;
    const see = (x, z, d0) => { const dx = x - cp.x, dz = z - cp.z, d = Math.hypot(dx, dz); return d < d0 && (d < 5 || -(e[2] * dx + e[10] * dz) > 0) ? d || 0.01 : 0; };
    const wide = r.me && this.falls > 1 ? 尺.wide / 尺.w : 1; if (this.wideK !== wide) { this.wideK += clamp(wide - this.wideK, -dt * 1.5, dt * 1.5); if (this.rule) this.rule.scale.z = this.wideK; for (const b of this.W?.rule || []) b.set(b.cx, b.y0, b.y1, b.cz, b.hx, (尺.w / 2) * this.wideK, 0); }
    const inn = (p) => p.x < 杯.x[0] + 杯.len / 2 && p.x > 杯.x[1] - 杯.len / 2 && Math.abs(p.z - 杯.z) < 1.3 && p.y < 2.2, want = inn(m) || inn(cp) ? 0.4 : 1; if (this.mc && this.fade !== want) { this.fade += clamp(want - this.fade, -dt * 3, dt * 3); this.mc.opacity = this.fade; this.mc.depthWrite = this.fade > 0.9; } // 钻进去的时候杯子变透，看得见自己
    if (this.F != null) { const f = g.play.f; if (r.me && f && this.stage < ALL) for (let i = 0; i < 3; i++) B.put(TILE.puff, m.x + (i - 1) * 0.3, m.y + 2.1 + (i === 1 ? 0.25 : 0), m.z, 0.3, CAN[i], 0.95); return; }
    for (let i = 0; i < D.星.length; i++) { if (this.got.has(i)) continue; const q = D.星[i], d = see(q[0], q[2], NEAR); if (!d) continue; const a = r.me ? 1 : 0.35; B.put(TILE.star, q[0], q[1] + Math.sin(t * 2 + i) * 0.06, q[2], 0.2, GOLD, a * clamp((NEAR - d) / 6, 0, 1), 0, Math.sin(t * 1.3 + i * 0.7) * 0.3); }
    for (let i = 0; i < ALL - 1; i++) { const q = D.站点[i].大, d = see(q[0], q[1], SHOW); if (!d) continue; const lit = this.seen[i], y = q[2] + Math.sin(t * 1.6 + i) * 0.08; B.put(TILE.star, q[0], y, q[1], 0.46, lit ? [0.75, 0.8, 0.95] : [1.8, 1.25, 0.3], lit ? 0.4 : 1, 0, Math.sin(t + i) * 0.25); if (!lit) B.put(TILE.glow, q[0], y, q[1], 0.95, GOLD, 0.3, 1); }
    if (!r.me || this.stage >= ALL) return; const s = D.站点[this.stage], d = see(s.at[0], s.at[2], SHOW); if (d) for (let i = 0; i < 8; i++) { const a = (i / 8) * 6.283 + t * 0.5; B.put(TILE.star, s.at[0] + Math.sin(a) * 1.05, s.at[1] + 0.14, s.at[2] + Math.cos(a) * 1.05, 0.11, CAN[i % 4], 0.9); } // 下一站：地上一圈小星
    const p = this.stage === 0 && m.x > -53 ? [-52, 0, 23.6] : this.stage === 0 && m.x > -60 ? [-61.5, 0, 24.1] : this.stage === 1 && m.x > -65 ? [-65.2, 0, 20.4] : this.stage === 3 && m.x > 尺.x0 + 0.6 ? [尺.x0, 0, 尺.z] : s.at, dx = p[0] - m.x, dz = p[2] - m.z, l = Math.hypot(dx, dz) || 1, k = Math.min(l, 1.9); // 蝴蝶在前面带路：先到拐弯的地方
    this.bx = (this.bx ?? m.x) + (m.x + (dx / l) * k - (this.bx ?? m.x)) * (1 - Math.exp(-dt * 4)); this.bz = (this.bz ?? m.z) + (m.z + (dz / l) * k - (this.bz ?? m.z)) * (1 - Math.exp(-dt * 4)); if (Math.hypot(this.bx - m.x, this.bz - m.z) > 6) { this.bx = m.x; this.bz = m.z; } B.put(TILE.fly, this.bx, m.y + 1.25 + Math.sin(t * 3) * 0.12, this.bz, 0.2, [0.6, 1.1, 1.7], 0.95, 0, Math.sin(t * 2) * 0.3, 0.35 + Math.abs(Math.sin(t * 10)) * 0.65);
  }
  end() { this.on = false; this.R = null; this.F = null; this.bx = this.bz = null; this.show(false); }
  dispose() { if (this.on || this.G || this.W) this.end(); }
}
