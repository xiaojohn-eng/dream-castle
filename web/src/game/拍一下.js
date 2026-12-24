// 拍一下就有反应：灯会亮、火会晃、唱片会转、抽屉里会蹦出小玩意。底座加一行：this.mods.push(tapMod());（放在最后）
// 一份代码读表：每样选哪一类、参数多少，全在 数据/拍一下.json（由 qa/游戏/拍一下/做数据.mjs 从互动表做出来）。件名一律从表里读。
// 两台一样：灯、火、抽屉这些「状态」记在服务端（objOp SET），晚来的人也看得到；「拍一下就完」的发 5 号事件（ix 两字节、第几个、连拍第几下）。
// 画法：光、星星、水珠、火苗、小玩意全在一张自己画的图上，一次画完；没有反应时一次也不画。镜子另算一次小图，走近才画。
import * as THREE from 'three';
import { S } from './身体.js';
import { FEEL } from './手感.js';
import { OP, evt as tapPack } from './网规.js';
import { ACTS } from './小人.js';
import { Person, PEOPLE } from './人物.js';
import DATA from './数据/拍一下.json';
import './拍一下.css';

export const TAP = 5; // 事件号
const R = Math.random, rr = (a, b) => a + (b - a) * R(), clamp = (v, a, b) => Math.min(b, Math.max(a, v)), wrapA = (a) => Math.atan2(Math.sin(a), Math.cos(a)), TAU = Math.PI * 2;
const SCALE = [60, 62, 64, 65, 67, 69, 71, 72, 74, 76, 77, 79, 81, 83], SONG = [60, 60, 67, 67, 69, 69, 67, 0, 65, 65, 64, 64, 62, 62, 60]; // 小星星，老歌，没有版权
const ACT_SEC = { wave: 1.3, clap: 1.2, laugh: 1.6, win: 1.8, idle_look: 1.8, carry_idle: 1.7, push: 0.5, pet: 0.9, jump_start: 0.4 };
const HUE = [[255, 214, 90], [255, 150, 170], [130, 200, 255], [170, 230, 140], [214, 170, 255]], ME = [[201, 138, 75], [255, 143, 168], [79, 127, 184], [159, 208, 138], [183, 155, 224], [232, 160, 90], [125, 143, 156], [126, 208, 192]];
const TIER = { low: { n: 420, k: 0.5, rt: 0.36 }, mid: { n: 900, k: 0.85, rt: 0.5 }, high: { n: 1300, k: 1, rt: 0.6 } }; // n 一次最多画几片，k 撒多少，rt 镜子里的图缩多小
const TNAMES = '光 星 音 双音 心 泡 水 烟 焰 瓣 草 圈 唱片 扇叶 风 纸 熊 鸭 结 冠 耳 球 糖 裙 喷壶 蒲扇 单筒镜 旗 箭头 光柱 闪 花 叹 镜 虹 涡 杯'.split(' '), TI = Object.fromEntries(TNAMES.map((n, i) => [n, i]));
export const tapKey = (it, i) => it.ix * 64 + i;

// ====================== 一、谁该亮、拍的是哪个（不碰画面，Node 里能单独试） ======================
export class TapCore {
  /** o: {body, net, toys, look(): 我是几号人, change(it,i,v,old,quiet), hit(it,i,{who,n}), local(it,i,n), now(), rtt()} */
  constructor(items, o) {
    this.items = items; this.o = o; this.byIx = new Map(items.map((q) => [q.ix, q])); this.byObj = new Map(); this.shown = new Map(); this.pred = new Map(); this.last = -1e9; this.combo = { k: -1, n: 0, t: -1e9 }; this.cur = null;
    for (const it of items) if (it.no) it.s.forEach((_, i) => this.byObj.set(it.no + i, [it, i]));
  }
  now() { return this.o.now ? this.o.now() : performance.now(); }
  /** 现在是几：我刚拍的先算数，过一会儿以服务端为准 */
  read(id) {
    const p = this.pred.get(id); if (p) { if (this.now() < p.until) return p.val; this.pred.delete(id); }
    const o = this.o.net.objs.get(id); if (!o || !o.val) return 0; const sec = this.byObj.get(id)?.[0].p.sec; return sec && ((this.o.net.clock() - o.t) | 0) > sec * 1000 ? 0 : o.val;
  }
  val(it, i) { return this.shown.get(it.no + i) || 0; }
  on(it, i) { return it.p.inv ? !this.val(it, i) : !!this.val(it, i); }
  allOn(it) { return it.s.length > 1 && it.s.every((_, i) => !!this.val(it, i)); }
  sync(id, quiet) { const [it, i] = this.byObj.get(id), v = this.read(id), old = this.shown.get(id) || 0; if (v === old) return; this.shown.set(id, v); this.o.change(it, i, v, old, !!quiet); }
  /** 物件变了、进房了 */
  watch(k, o) { if (k === '同步') { this.pred.clear(); for (const id of this.byObj.keys()) this.sync(id, true); } else if (o && this.byObj.has(o.id)) this.sync(o.id, false); }
  tick() { for (const [id, v] of this.shown) if (v || this.pred.has(id)) this.sync(id, false); for (const id of this.pred.keys()) if (!this.shown.has(id)) this.sync(id, false); }
  /** 一处好几样时出哪个：离得近、脸朝着的先；刚才那个多给一点分，免得来回跳 */
  score(d, r, dx, dz, b) { const a = d < 0.12 ? 1 : (dx * Math.sin(b.yaw) + dz * Math.cos(b.yaw)) / d; return (d / r) * 0.7 + (1 - a) * 0.34; }
  pick(b) {
    let best = null; const c = this.cur;
    for (const it of this.items) { if (!it.t || !it.s.length || it.k === '踩') continue; const up = it.p.hi || 3; for (let i = 0; i < it.s.length; i++) { const q = it.s[i], dx = q[0] - b.x, dz = q[2] - b.z; if (Math.abs(dx) > it.r || Math.abs(dz) > it.r) continue; const d = Math.hypot(dx, dz), dy = q[1] - b.y; if (d > it.r || dy < -0.95 || dy > up) continue; const s = this.score(d, it.r, dx, dz, b) - (c && c.it === it && c.i === i ? 0.13 : 0); if (!best || s < best.s) best = { it, i, s, d }; } }
    if (best) best.text = it2(best.it, this.val(best.it, best.i)); return best;
    function it2(it, v) { const on = it.p.inv ? !!v : !!v; return on && it.t2 ? it.t2 : it.t; }
  }
  /** 拍。太快的（0.15 秒内）不算；连着拍同一样，一下比一下高 */
  tap(it, i) {
    const t = this.now(); if (t - this.last < 150) return false; this.last = t; const k = tapKey(it, i), c = this.combo; c.n = c.k === k && t - c.t < 1600 ? Math.min(12, c.n + 1) : 0; c.k = k; c.t = t; const net = this.o.net;
    if (it.sync === 'state' && it.no) {
      const id = it.no + i, cur = this.read(id); let v = cur ? 0 : 1; if (it.k === '旗') { v = 1 + (this.o.look?.() || 0); if (v === cur) v = 1 + (cur % 8); } else if (!cur && it.p.give) v = 1 + Math.floor(R() * it.p.give.length);
      this.pred.set(id, { val: v, until: t + 500 + 2 * (this.o.rtt?.() || 0) }); net.objOp(id, OP.SET, v); this.sync(id, false);
    } else if (it.sync === 'none') this.o.local(it, i, c.n); else { this.send(it, i, c.n); this.o.hit(it, i, { who: -1, n: c.n }); }
    return true;
  }
  send(it, i, n = 0) { const N = this.o.net; if (N.on && N.net) { const u = tapPack(TAP, it.ix & 255, it.ix >> 8, i, n); N.net.send(u); N.net.near?.(u); /* 同一个家里的直接给，快一百多毫秒；认重在 联网/直连.js */ } }
  /** 别人拍的到了。数不对就不理 */
  got(who, u) { const it = this.byIx.get(u[0] | (u[1] << 8)); if (!it || (it.sync === 'state' && it.k !== '踩') || (it.s.length ? u[2] >= it.s.length : u[2])) return false; this.o.hit(it, u[2], { who, n: Math.min(12, u[3] || 0) }); return true; }
}

// ====================== 二、画：一张图、一次画完 ======================
function tapArt() {
  const T = 128, C = 8, L = 5, c = document.createElement('canvas'); c.width = T * C; c.height = T * L; const g = c.getContext('2d'); g.lineJoin = g.lineCap = 'round';
  const cell = (n, f) => { const i = TI[n]; g.save(); g.beginPath(); g.rect((i % C) * T, Math.floor(i / C) * T, T, T); g.clip(); g.translate((i % C) * T + T / 2, Math.floor(i / C) * T + T / 2); g.scale(58, 58); f(); g.restore(); };
  const rad = (x, y, r, st) => { const q = g.createRadialGradient(x, y, 0, x, y, r); for (const [o, k] of st) q.addColorStop(o, k); g.fillStyle = q; g.beginPath(); g.arc(x, y, r, 0, 7); g.fill(); }, w = (a) => `rgba(255,255,255,${a})`;
  const cir = (x, y, r, f) => { g.fillStyle = f; g.beginPath(); g.arc(x, y, r, 0, 7); g.fill(); }, ell = (x, y, a, b, t, f) => { g.fillStyle = f; g.beginPath(); g.ellipse(x, y, a, b, t, 0, 7); g.fill(); }, line = (k, lw, ...p) => { g.strokeStyle = k; g.lineWidth = lw; g.beginPath(); g.moveTo(p[0], p[1]); for (let i = 2; i < p.length; i += 2) g.lineTo(p[i], p[i + 1]); g.stroke(); }, INK = '#4a3230';
  cell('光', () => rad(0, 0, 1, [[0, w(1)], [0.12, w(0.86)], [0.3, w(0.46)], [0.55, w(0.17)], [0.8, w(0.04)], [1, w(0)]]));
  const star = (n, a, b, rot = -Math.PI / 2) => { g.beginPath(); for (let i = 0; i < n * 2; i++) { const r = i % 2 ? b : a, t = rot + (i * Math.PI) / n; g[i ? 'lineTo' : 'moveTo'](Math.cos(t) * r, Math.sin(t) * r); } g.closePath(); };
  cell('星', () => { star(5, 0.8, 0.42); g.strokeStyle = '#d8d0c8'; g.lineWidth = 0.26; g.stroke(); g.strokeStyle = g.fillStyle = '#fff'; g.lineWidth = 0.12; g.stroke(); g.fill(); });
  cell('音', () => { for (const [k, d] of [['#6a5a60', 0.1], ['#fff', 0]]) { ell(-0.2, 0.52, 0.34 + d, 0.25 + d, -0.4, k); line(k, 0.13 + d * 1.6, 0.08, 0.45, 0.08, -0.66, 0.5, -0.36, 0.46, -0.06); } });
  cell('双音', () => { for (const [k, d] of [['#6a5a60', 0.1], ['#fff', 0]]) { ell(-0.5, 0.56, 0.28 + d, 0.2 + d, -0.4, k); ell(0.36, 0.42, 0.28 + d, 0.2 + d, -0.4, k); line(k, 0.12 + d * 1.6, -0.26, 0.5, -0.26, -0.5, 0.6, -0.68, 0.6, 0.36); line(k, 0.2 + d * 1.6, -0.26, -0.42, 0.6, -0.6); } });
  cell('心', () => { g.beginPath(); g.moveTo(0, 0.78); g.bezierCurveTo(-1.3, -0.1, -0.7, -0.98, 0, -0.36); g.bezierCurveTo(0.7, -0.98, 1.3, -0.1, 0, 0.78); g.fillStyle = '#fff'; g.fill(); ell(-0.38, -0.32, 0.16, 0.1, -0.7, 'rgba(255,255,255,1)'); });
  cell('泡', () => { rad(0, 0, 0.94, [[0, w(0.05)], [0.72, 'rgba(210,235,255,.13)'], [0.9, 'rgba(255,225,250,.75)'], [0.97, w(0.9)], [1, w(0)]]); ell(-0.36, -0.42, 0.22, 0.11, -0.75, w(0.95)); ell(0.4, 0.46, 0.13, 0.06, -0.75, w(0.6)); });
  cell('水', () => { g.beginPath(); g.moveTo(0, -0.9); g.bezierCurveTo(0.2, -0.3, 0.56, 0, 0.56, 0.36); g.arc(0, 0.36, 0.56, 0, Math.PI); g.bezierCurveTo(-0.56, 0, -0.2, -0.3, 0, -0.9); const q = g.createLinearGradient(0, -0.9, 0, 0.9); q.addColorStop(0, 'rgba(235,250,255,.75)'); q.addColorStop(1, 'rgba(150,215,255,.95)'); g.fillStyle = q; g.fill(); ell(-0.2, 0.3, 0.1, 0.2, 0.2, w(0.95)); });
  cell('烟', () => { for (let i = 0; i < 9; i++) { const a = (i / 9) * TAU; rad(Math.cos(a) * 0.36, Math.sin(a) * 0.36, 0.6, [[0, w(0.24)], [1, w(0)]]); } rad(0, 0, 0.7, [[0, w(0.3)], [1, w(0)]]); });
  cell('焰', () => { for (const [k, s] of [['rgba(255,255,255,.45)', 1], ['rgba(255,255,255,.75)', 0.74], ['#fff', 0.46]]) { g.save(); g.translate(0, 0.9 * (1 - s)); g.scale(s, s); g.beginPath(); g.moveTo(0.04, -0.94); g.bezierCurveTo(0.12, -0.35, 0.7, -0.1, 0.6, 0.42); g.bezierCurveTo(0.54, 0.82, 0.22, 0.94, 0, 0.94); g.bezierCurveTo(-0.3, 0.94, -0.62, 0.74, -0.6, 0.36); g.bezierCurveTo(-0.58, -0.02, -0.12, -0.3, 0.04, -0.94); g.fillStyle = k; g.fill(); g.restore(); } });
  cell('瓣', () => { g.beginPath(); g.moveTo(0, 0.8); g.bezierCurveTo(-0.8, 0.2, -0.6, -0.7, -0.12, -0.74); g.lineTo(0, -0.56); g.lineTo(0.12, -0.74); g.bezierCurveTo(0.6, -0.7, 0.8, 0.2, 0, 0.8); g.fillStyle = '#fff'; g.fill(); line('rgba(200,150,170,.5)', 0.04, 0, 0.6, 0, -0.3); });
  cell('草', () => { line('#fff', 0.12, -0.7, 0.55, 0.05, -0.05, 0.75, -0.5); line('#e8dcc0', 0.07, -0.45, 0.5, 0.2, 0.1, 0.7, -0.1); });
  cell('圈', () => rad(0, 0, 0.98, [[0, w(0)], [0.74, w(0)], [0.87, w(0.95)], [0.93, w(0.6)], [1, w(0)]]));
  cell('唱片', () => { cir(0, 0, 0.96, '#1b1719'); for (let r = 0.42; r < 0.92; r += 0.075) { g.strokeStyle = 'rgba(255,255,255,.13)'; g.lineWidth = 0.02; g.beginPath(); g.arc(0, 0, r, 0, 7); g.stroke(); } g.fillStyle = 'rgba(255,255,255,.2)'; for (const a of [0.5, 0.5 + Math.PI]) { g.beginPath(); g.moveTo(0, 0); g.arc(0, 0, 0.94, a, a + 0.42); g.fill(); } cir(0, 0, 0.36, '#e8697a'); star(5, 0.2, 0.1); g.fillStyle = '#ffe9a8'; g.save(); g.translate(0.02, 0); g.fill(); g.restore(); cir(0, 0, 0.04, '#fff'); });
  cell('扇叶', () => { for (let i = 0; i < 4; i++) { g.save(); g.rotate((i * Math.PI) / 2); const q = g.createLinearGradient(0, 0, 0.7, -0.4); q.addColorStop(0, w(0.75)); q.addColorStop(1, w(0.2)); g.fillStyle = q; g.beginPath(); g.moveTo(0, 0); g.bezierCurveTo(0.2, -0.8, 0.8, -0.8, 0.9, -0.2); g.bezierCurveTo(0.6, -0.1, 0.3, 0.02, 0, 0); g.fill(); g.restore(); } cir(0, 0, 0.12, '#fff'); });
  cell('风', () => { const f = (y, a, b) => { const q = g.createLinearGradient(-0.9, 0, 0.9, 0); q.addColorStop(0, w(0)); q.addColorStop(0.6, w(a)); q.addColorStop(1, w(0)); g.strokeStyle = q; g.lineWidth = b; g.beginPath(); g.moveTo(-0.9, y); g.bezierCurveTo(-0.3, y - 0.3, 0.2, y + 0.3, 0.9, y - 0.05); g.stroke(); }; f(-0.4, 0.8, 0.09); f(0, 1, 0.12); f(0.42, 0.7, 0.08); });
  cell('纸', () => { g.fillStyle = '#fff'; g.beginPath(); g.roundRect(-0.62, -0.38, 1.24, 0.76, 0.12); g.fill(); });
  const face = (y, s = 1) => { cir(-0.2 * s, y, 0.075 * s, INK); cir(0.2 * s, y, 0.075 * s, INK); cir(-0.17 * s, y - 0.03, 0.025, '#fff'); cir(0.23 * s, y - 0.03, 0.025, '#fff'); ell(-0.4 * s, y + 0.15, 0.11, 0.07, 0, 'rgba(255,130,140,.6)'); ell(0.4 * s, y + 0.15, 0.11, 0.07, 0, 'rgba(255,130,140,.6)'); };
  cell('熊', () => { for (const x of [-0.52, 0.52]) { cir(x, -0.52, 0.28, '#b9814e'); cir(x, -0.52, 0.15, '#f0c79a'); } ell(0, 0.02, 0.78, 0.7, 0, '#c99160'); ell(0, 0.26, 0.32, 0.24, 0, '#f7dfc0'); face(-0.02, 1.3); ell(0, 0.17, 0.09, 0.065, 0, INK); line(INK, 0.045, 0, 0.22, 0, 0.32); g.fillStyle = '#e8697a'; g.beginPath(); g.moveTo(0, 0.76); g.lineTo(-0.34, 0.6); g.lineTo(-0.34, 0.94); g.lineTo(0.34, 0.6); g.lineTo(0.34, 0.94); g.fill(); });
  cell('鸭', () => { ell(0.08, 0.4, 0.74, 0.46, 0, '#ffd34d'); ell(0.34, 0.34, 0.34, 0.22, -0.3, '#f5b92e'); cir(-0.22, -0.28, 0.46, '#ffdc6a'); ell(-0.7, -0.18, 0.24, 0.13, 0.1, '#ff944d'); cir(-0.34, -0.38, 0.075, INK); cir(-0.31, -0.41, 0.025, '#fff'); ell(-0.12, -0.14, 0.1, 0.07, 0, 'rgba(255,130,120,.6)'); });
  cell('结', () => { for (const s of [-1, 1]) { g.fillStyle = '#f48aa4'; g.beginPath(); g.moveTo(0, 0); g.bezierCurveTo(s * 0.3, -0.7, s * 1.02, -0.66, s * 0.9, 0); g.bezierCurveTo(s * 1.02, 0.66, s * 0.3, 0.7, 0, 0); g.fill(); line('#d86484', 0.05, s * 0.2, 0, s * 0.64, -0.16); line('#d86484', 0.05, s * 0.2, 0.04, s * 0.62, 0.2); } cir(0, 0, 0.2, '#e8697a'); });
  cell('冠', () => { g.fillStyle = '#ffcf4d'; g.strokeStyle = '#d99a24'; g.lineWidth = 0.07; g.beginPath(); g.moveTo(-0.76, 0.56); g.lineTo(-0.86, -0.3); g.lineTo(-0.4, 0.06); g.lineTo(0, -0.64); g.lineTo(0.4, 0.06); g.lineTo(0.86, -0.3); g.lineTo(0.76, 0.56); g.closePath(); g.fill(); g.stroke(); for (const [x, y, k] of [[-0.86, -0.36, '#ff8fa8'], [0, -0.7, '#7ed0f0'], [0.86, -0.36, '#ff8fa8'], [-0.38, 0.36, '#7ed0a0'], [0, 0.34, '#ff8fa8'], [0.38, 0.36, '#7ed0a0']]) cir(x, y, 0.11, k); });
  cell('耳', () => { for (const s of [-1, 1]) { ell(s * 0.36, -0.2, 0.22, 0.68, s * 0.2, '#fff'); ell(s * 0.36, -0.16, 0.11, 0.48, s * 0.2, '#ffb9c8'); } g.strokeStyle = '#f48aa4'; g.lineWidth = 0.12; g.beginPath(); g.arc(0, 1.1, 0.78, -2.5, -0.64); g.stroke(); });
  cell('球', () => { cir(0, 0, 0.84, '#fff'); for (let i = 0; i < 3; i++) { g.fillStyle = ['#ff8f7a', '#ffd34d', '#6bbcf0'][i]; g.beginPath(); g.moveTo(0, -0.1); g.arc(0, 0, 0.84, (i * TAU) / 3, (i * TAU) / 3 + 1.05); g.fill(); } cir(0, -0.1, 0.14, '#fff'); ell(-0.36, -0.46, 0.18, 0.1, -0.7, w(0.8)); });
  cell('糖', () => { for (const s of [-1, 1]) { g.fillStyle = '#ffb6cb'; g.beginPath(); g.moveTo(s * 0.4, 0); g.lineTo(s * 0.92, -0.36); g.lineTo(s * 0.8, 0); g.lineTo(s * 0.92, 0.36); g.fill(); } cir(0, 0, 0.5, '#ff7f9f'); g.strokeStyle = '#fff'; g.lineWidth = 0.11; for (let i = 0; i < 3; i++) { g.beginPath(); g.arc(0, 0, 0.36, i * 2.09, i * 2.09 + 1.1); g.stroke(); } });
  cell('裙', () => { g.fillStyle = '#b79be0'; g.beginPath(); g.moveTo(-0.26, -0.74); g.lineTo(-0.3, -0.16); g.lineTo(-0.82, 0.74); g.quadraticCurveTo(0, 0.96, 0.82, 0.74); g.lineTo(0.3, -0.16); g.lineTo(0.26, -0.74); g.quadraticCurveTo(0, -0.5, -0.26, -0.74); g.fill(); line('#ffe9a8', 0.1, -0.3, -0.16, 0.3, -0.16); for (const [x, y] of [[-0.36, 0.4], [0, 0.56], [0.36, 0.4], [0, 0.14]]) cir(x, y, 0.06, '#ffe9a8'); });
  cell('喷壶', () => { g.strokeStyle = '#4f9c8a'; g.lineWidth = 0.12; g.beginPath(); g.arc(0.38, -0.08, 0.42, -1.5, 1.5); g.stroke(); line('#6fbfa8', 0.16, -0.24, 0.34, -0.78, -0.34); ell(-0.8, -0.4, 0.22, 0.1, -0.9, '#4f9c8a'); g.fillStyle = '#7ed0b8'; g.beginPath(); g.roundRect(-0.36, -0.3, 0.8, 0.92, 0.12); g.fill(); line('#fff', 0.07, -0.26, -0.02, 0.34, -0.02); g.strokeStyle = '#4f9c8a'; g.beginPath(); g.arc(0.04, -0.3, 0.32, Math.PI, 0); g.stroke(); });
  cell('蒲扇', () => { line('#a8713c', 0.13, 0, 0.3, 0, 0.94); g.fillStyle = '#e9cf94'; g.beginPath(); g.moveTo(0, 0.44); g.bezierCurveTo(-1.2, 0.3, -0.9, -0.94, 0, -0.9); g.bezierCurveTo(0.9, -0.94, 1.2, 0.3, 0, 0.44); g.fill(); for (let i = -3; i <= 3; i++) line('rgba(170,125,60,.7)', 0.035, 0, 0.4, i * 0.24, -0.74 + Math.abs(i) * 0.12); });
  cell('单筒镜', () => { g.save(); g.rotate(-0.42); g.fillStyle = '#c98a4b'; g.fillRect(-0.86, -0.16, 0.6, 0.32); g.fillStyle = '#e0a860'; g.fillRect(-0.3, -0.22, 0.6, 0.44); g.fillStyle = '#c98a4b'; g.fillRect(0.26, -0.29, 0.6, 0.58); g.fillStyle = '#ffe08a'; for (const x of [-0.32, 0.24, 0.8]) g.fillRect(x, -0.31, 0.09, 0.62); g.restore(); });
  cell('旗', () => { line('#fff', 0.09, -0.7, 0.92, -0.7, -0.9); g.fillStyle = '#fff'; g.beginPath(); g.moveTo(-0.66, -0.82); g.bezierCurveTo(-0.2, -1.0, 0.3, -0.56, 0.86, -0.7); g.lineTo(0.56, -0.32); g.lineTo(0.86, 0.06); g.bezierCurveTo(0.3, 0.2, -0.2, -0.24, -0.66, -0.06); g.fill(); g.save(); g.translate(-0.02, -0.4); g.scale(0.26, 0.26); star(5, 0.9, 0.42); g.fillStyle = '#ffe9a8'; g.fill(); g.restore(); });
  cell('箭头', () => { g.beginPath(); g.moveTo(0, -0.9); g.lineTo(0.78, 0); g.lineTo(0.34, 0); g.lineTo(0.34, 0.82); g.lineTo(-0.34, 0.82); g.lineTo(-0.34, 0); g.lineTo(-0.78, 0); g.closePath(); g.strokeStyle = '#e8d8c8'; g.lineWidth = 0.14; g.stroke(); g.fillStyle = '#fff'; g.fill(); });
  cell('光柱', () => { for (let i = 0; i < 40; i++) { const y = -1 + i / 20, a = clamp((y + 1) * 0.6, 0, 1); const q = g.createLinearGradient(-0.9, 0, 0.9, 0); q.addColorStop(0, w(0)); q.addColorStop(0.5, w(a)); q.addColorStop(1, w(0)); g.fillStyle = q; g.fillRect(-0.9, y, 1.8, 0.052); } });
  cell('闪', () => { rad(0, 0, 0.5, [[0, w(0.8)], [1, w(0)]]); star(4, 0.98, 0.13); g.fillStyle = '#fff'; g.fill(); });
  cell('花', () => { line('#7fb86a', 0.09, 0, 0.2, 0.04, 0.96); ell(0.2, 0.68, 0.2, 0.08, -0.6, '#7fb86a'); for (let i = 0; i < 5; i++) { const a = (i / 5) * TAU - 1.57; cir(Math.cos(a) * 0.36, -0.26 + Math.sin(a) * 0.36, 0.29, '#fff'); } cir(0, -0.26, 0.2, '#ffd34d'); });
  cell('叹', () => { g.fillStyle = '#ffd34d'; g.strokeStyle = '#7a4a1e'; g.lineWidth = 0.1; g.beginPath(); g.roundRect(-0.2, -0.92, 0.4, 1.12, 0.18); g.stroke(); g.fill(); g.beginPath(); g.arc(0, 0.64, 0.22, 0, 7); g.stroke(); g.fill(); });
  cell('镜', () => { for (const x of [-0.46, 0.46]) { cir(x, 0, 0.38, 'rgba(190,230,255,.5)'); g.strokeStyle = '#8a5a3a'; g.lineWidth = 0.1; g.beginPath(); g.arc(x, 0, 0.38, 0, 7); g.stroke(); ell(x - 0.12, -0.14, 0.12, 0.05, -0.7, w(0.9)); } line('#8a5a3a', 0.09, -0.08, -0.04, 0.08, -0.04); });
  cell('虹', () => { ['#ff8f8f', '#ffc07a', '#ffe98a', '#a8e6a0', '#8fd0ff', '#c0a8ff'].forEach((k, i) => { g.strokeStyle = k; g.globalAlpha = 0.85; g.lineWidth = 0.09; g.beginPath(); g.arc(0, 0.6, 0.94 - i * 0.085, Math.PI, 0); g.stroke(); }); });
  cell('涡', () => { cir(0, 0, 0.94, 'rgba(150,215,245,.5)'); for (let k = 0; k < 3; k++) { g.strokeStyle = w(0.85); g.lineWidth = 0.09; g.beginPath(); for (let i = 0; i <= 24; i++) { const a = (k * TAU) / 3 + i * 0.13, r = 0.12 + i * 0.032; g[i ? 'lineTo' : 'moveTo'](Math.cos(a) * r, Math.sin(a) * r); } g.stroke(); } });
  cell('杯', () => { g.strokeStyle = '#f2b6a0'; g.lineWidth = 0.14; g.beginPath(); g.arc(0.5, 0.12, 0.26, -1.4, 1.4); g.stroke(); g.fillStyle = '#fff4e6'; g.beginPath(); g.roundRect(-0.6, -0.34, 1.1, 1.02, 0.26); g.fill(); g.fillStyle = '#f2b6a0'; g.fillRect(-0.6, 0.02, 1.1, 0.14); for (const x of [-0.24, 0.14]) line('rgba(255,255,255,.8)', 0.07, x, -0.5, x + 0.07, -0.68, x, -0.88); });
  const t = new THREE.CanvasTexture(c); t.anisotropy = 2; t.colorSpace = THREE.NoColorSpace; return t;
}
const VS = `attribute vec4 iA,iB,iC,iD;varying vec2 vU;varying vec4 vC;varying float vA;
void main(){vec2 q=position.xy;float s=sin(iC.y),c=cos(iC.y);vec2 p=vec2(q.x*iA.w,q.y*iD.x);p=vec2(p.x*c-p.y*s,p.x*s+p.y*c);float t=floor(iC.x+.5);vU=(vec2(mod(t,8.),4.-floor(t/8.))+.5+q*.485)/vec2(8.,5.);vC=iB;vA=iC.w;
if(iC.z<.5){vec4 m=viewMatrix*vec4(iA.xyz,1.);m.xy+=p;m.xyz*=1.-min(.6,iD.z/max(.3,-m.z));gl_Position=projectionMatrix*m;}
else{float a=sin(iD.y),b=cos(iD.y);vec3 o=iC.z<1.5?vec3(p.x*b+p.y*a,0.,-p.x*a+p.y*b):vec3(p.x*b,p.y,-p.x*a);vec4 m=viewMatrix*vec4(iA.xyz+o,1.);m.xyz*=1.-min(.6,iD.z/max(.3,-m.z));gl_Position=projectionMatrix*m;}}`;
const FS = `uniform sampler2D uT;varying vec2 vU;varying vec4 vC;varying float vA;void main(){vec4 t=texture2D(uT,vU);float a=t.a*vC.a;if(a<.004)discard;gl_FragColor=vec4(t.rgb*vC.rgb*a,a*(1.-vA));}`;

/** 一次画完的小片片：常亮的（每帧报一遍）和飞着的（自己飞） */
export class TapDots {
  constructor(scene, max) {
    this.max = max; this.n = 0; this.live = []; this.b = new Float32Array(max * 16); const buf = (this.buf = new THREE.InstancedInterleavedBuffer(this.b, 16, 1)); buf.setUsage(THREE.DynamicDrawUsage);
    const q = new THREE.InstancedBufferGeometry(); q.setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0], 3)); q.setIndex([0, 1, 2, 0, 2, 3]); ['iA', 'iB', 'iC', 'iD'].forEach((n, i) => q.setAttribute(n, new THREE.InterleavedBufferAttribute(buf, 4, i * 4))); this.geo = q; this.tex = tapArt();
    this.mat = new THREE.ShaderMaterial({ uniforms: { uT: { value: this.tex } }, vertexShader: VS, fragmentShader: FS, transparent: true, premultipliedAlpha: true, depthWrite: false, fog: false, side: THREE.DoubleSide }); const m = (this.mesh = new THREE.Mesh(q, this.mat)); m.name = '拍一下'; m.frustumCulled = false; m.renderOrder = 6; m.visible = false; scene.add(m);
  }
  /** 放一片。c [红,绿,蓝] 0…255；add 1 = 光（只加亮），0 = 实物；mode 0 对着镜头，1 平躺，2 立着朝 yaw */
  put(t, x, y, z, w, h, c, a, add = 0, mode = 0, rot = 0, yaw = 0, pull = 0) { if (this.n >= this.max || a <= 0.004) return; const b = this.b, i = this.n++ * 16; b[i] = x; b[i + 1] = y; b[i + 2] = z; b[i + 3] = w; b[i + 4] = c[0] / 255; b[i + 5] = c[1] / 255; b[i + 6] = c[2] / 255; b[i + 7] = a; b[i + 8] = TI[t]; b[i + 9] = rot; b[i + 10] = mode; b[i + 11] = add; b[i + 12] = h; b[i + 13] = yaw; b[i + 14] = pull; }
  /** 飞一片。wait 等几秒；grow 长大几倍；sway 左右晃 */
  fly(t, x, y, z, o = {}) { if (this.live.length > this.max * 0.8) return null; const p = { t, x, y, z, vx: 0, vy: 0, vz: 0, g: 0, drag: 0, life: 1, s: 0.1, asp: 1, grow: 0, c: WHITE, a: 1, add: 0, rot: 0, vr: 0, mode: 0, yaw: 0, sway: 0, floor: -99, wait: 0, pull: 0.04, in: 0.08, out: 0.35, u: 0, ph: R() * 6, ...o }; this.live.push(p); return p; }
  step(dt) {
    const L = this.live; for (let i = L.length - 1; i >= 0; i--) { const p = L[i]; if (p.wait > 0) { p.wait -= dt; continue; } p.u += dt / p.life; if (p.u >= 1 || p.dead) { L[i] = L[L.length - 1]; L.pop(); continue; }
      const k = Math.exp(-p.drag * dt); p.vx *= k; p.vz *= k; p.vy = p.vy * k - p.g * dt; p.x += p.vx * dt; p.y += p.vy * dt; p.z += p.vz * dt; p.rot += p.vr * dt; if (p.y < p.floor) { p.y = p.floor; p.vx *= 0.3; p.vz *= 0.3; p.vy = 0; p.vr = 0; if (p.wet) { p.dead = true; if (R() < 0.3) this.fly('圈', p.x, p.floor + 0.02, p.z, { mode: 1, life: 0.4, s: 0.03, grow: 4, a: 0.5, c: BLUE }); } }
      const s = p.s * (1 + p.grow * p.u), a = p.a * Math.min(1, p.u / p.in) * Math.min(1, (1 - p.u) / p.out), w = p.sway ? Math.sin(p.u * p.life * 3 + p.ph) * p.sway : 0; this.put(p.t, p.x + w, p.y, p.z + w * 0.6, s, s * p.asp, p.c, a, p.add, p.mode, p.rot, p.yaw, p.pull); }
  }
  flush() { const m = this.mesh; m.visible = this.n > 0; this.geo.instanceCount = this.n; if (this.n) { this.buf.clearUpdateRanges(); this.buf.addUpdateRange(0, this.n * 16); this.buf.needsUpdate = true; } }
  dispose() { this.mesh.removeFromParent(); this.geo.dispose(); this.mat.dispose(); this.tex.dispose(); }
}
const WHITE = [255, 255, 255], BLUE = [190, 228, 255], GOLD = [255, 214, 90];

// ====================== 三、镜子：把自己的小人慢半拍再画一份，只在走近时画 ======================
class TapMirror {
  constructor(g, k, art) {
    this.g = g; this.k = k; this.art = art; this.sc = new THREE.Scene(); this.R = new THREE.Group(); this.R.matrixAutoUpdate = false; this.sc.add(this.R, new THREE.HemisphereLight(0xfff4e4, 0xcdb8a8, 2.3)); const d = new THREE.DirectionalLight(0xfff0dc, 1.5); d.position.set(2, 5, 3); this.sc.add(d);
    this.rt = new THREE.WebGLRenderTarget(8, 8, { type: THREE.HalfFloatType }); this.size = new THREE.Vector2(); this.hist = []; this.m = null; this.hat = 0; this.t = 0; this.fade = 0;
    this.mat = new THREE.ShaderMaterial({ uniforms: { uT: { value: this.rt.texture }, uR: { value: new THREE.Vector2(1, 1) }, uA: { value: 0 } }, transparent: true, depthWrite: false, vertexShader: 'void main(){gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}', fragmentShader: 'uniform sampler2D uT;uniform vec2 uR;uniform float uA;void main(){vec4 c=texture2D(uT,gl_FragCoord.xy/uR);if(c.a<.02)discard;gl_FragColor=vec4(c.rgb/max(c.a,.02)*vec3(.94,.97,1.),c.a*uA);\n#include <tonemapping_fragment>\n#include <colorspace_fragment>\n}' });
    this.q = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), this.mat); this.q.name = '镜子里'; this.q.visible = false; this.q.renderOrder = 4; g.world.scene.add(this.q);
  }
  /** 站在哪面镜子前。m = [中心 x,y,z, 宽, 高, 朝哪(度)] */
  aim(m) { if (m === this.m) return; this.m = m; if (!m) return; const a = (m[5] * Math.PI) / 180, n = [Math.sin(a), 0, Math.cos(a)], d = m[0] * n[0] + m[2] * n[2]; this.q.position.set(m[0] + n[0] * 0.012, m[1], m[2] + n[2] * 0.012); this.q.rotation.y = a; this.q.scale.set(m[3], m[4], 1); this.R.matrix.set(1 - 2 * n[0] * n[0], 0, -2 * n[0] * n[2], 2 * d * n[0], 0, 1, 0, 0, -2 * n[0] * n[2], 0, 1 - 2 * n[2] * n[2], 2 * d * n[2], 0, 0, 0, 1); this.R.matrixWorldNeedsUpdate = true; this.hist.length = 0; }
  frame(dt, delay) {
    const w = this.g.world, V = this.g.view; this.R.matrix.elements[13] = this.lift || 0; this.R.matrixWorldNeedsUpdate = true; this.fade += ((this.m ? 1 : 0) - this.fade) * Math.min(1, dt * 8); if (!this.m && this.fade < 0.03) { this.q.visible = false; return false; }
    const c = this.g.net?.look?.[0] ?? 0; if (!this.p) { this.p = new Person(this.R, { color: c }); this.c = c; this.p.shadow.visible = false; } else if (this.c !== c) this.p.setColor((this.c = c));
    this.t += dt; const H = this.hist; H.push([this.t, { ...V, q: V.q?.clone?.() || null }]); while (H.length > 2 && H[1][0] < this.t - delay) H.shift(); this.p.update(dt, H[0][1]); this.p.shadow.visible = false;
    if (this.hat) { const h = (this.hs ||= new THREE.Sprite(new THREE.SpriteMaterial({ transparent: true, depthWrite: false }))); if (!h.parent) this.R.add(h); if (h.n !== this.hat) { h.n = this.hat; const i = TI[this.hat], t = (h.material.map?.dispose(), this.art.clone()); t.colorSpace = THREE.SRGBColorSpace; t.repeat.set(1 / 8, 1 / 5); t.offset.set((i % 8) / 8, (4 - Math.floor(i / 8)) / 5); t.needsUpdate = true; h.material.map = t; h.material.needsUpdate = true; h.pop = 0; } h.pop = Math.min(1, h.pop + dt * 4); const s = 0.42 * (1 + Math.sin(h.pop * Math.PI) * 0.5); h.scale.set(s, s, 1); const q = H[0][1]; h.position.set(q.x, q.y + (this.p.top || 1.1) + (this.hat === '耳' ? 0.14 : 0.06), q.z); }
    const r = w.renderer, B = r.getDrawingBufferSize(this.size), W = Math.max(8, Math.round(B.x * this.k)), Y = Math.max(8, Math.round(B.y * this.k)); if (this.rt.width !== W || this.rt.height !== Y) this.rt.setSize(W, Y); this.mat.uniforms.uR.value.set(B.x, B.y); this.mat.uniforms.uA.value = this.fade;
    const old = r.getRenderTarget(), al = r.getClearAlpha(), sh = r.shadowMap.autoUpdate; r.getClearColor(COL); r.shadowMap.autoUpdate = false; r.setClearColor(0, 0); r.setRenderTarget(this.rt); r.clear(); r.render(this.sc, w.camera); r.setRenderTarget(old); r.setClearColor(COL, al); r.shadowMap.autoUpdate = sh; this.q.visible = true; return true;
  }
  dispose() { this.q.removeFromParent(); this.q.geometry.dispose(); this.mat.dispose(); this.rt.dispose(); this.hs?.material.map?.dispose(); this.hs?.material.dispose(); this.p?.dispose?.(); }
}
const COL = new THREE.Color(), M4 = new THREE.Matrix4(), N4 = new THREE.Matrix4(), Q4 = new THREE.Quaternion(), V3 = new THREE.Vector3(), AX = { x: new THREE.Vector3(1, 0, 0), y: new THREE.Vector3(0, 1, 0), z: new THREE.Vector3(0, 0, 1) };

// ====================== 四、玩法 ======================
class TapPlay {
  init(g) {
    this.g = g; this.t = 0; this.T = TIER[g.world.tierName] || TIER.mid; this.loops = new Map(); this.once = []; this.todo = []; this.seq = []; this.born = new Map(); this.lim = {}; this.real = new Map(); this.boost = new Map(); this.cool = new Map(); this.blooms = []; this.beams = []; this.call = null; this.act = null; this.crowd = 0;
    this.items = DATA.items; this.dots = new TapDots(g.world.scene, this.T.n); const net = g.net;
    this.core = new TapCore(this.items, { body: g.body, net, look: () => net.look?.[0] || 0, rtt: () => net.net?.rtt || 0, change: (...a) => this.change(...a), hit: (...a) => this.hit(...a), local: (...a) => this.local(...a) });
    this.by = (k) => this.items.filter((q) => q.k === k); this.states = this.items.filter((q) => q.no); this.mush = this.by('踩'); this.fans = this.by('扇'); this.dance = this.by('舞'); this.mirrors = this.by('镜'); this.stand = this.by('站'); this.find = this.by('惊'); this.kits = this.by('随');
    (net.watch ||= []).push((this.onW = (k, o) => this.core.watch(k, o)));
    if (net.evt) { const old = net.evt; net.evt = (s, k, a, u) => (k === TAP ? this.core.got(s, u) : old.call(net, s, k, a, u)); }
    this.hookTip(); this.hookModel(); this.panel(); this.core.watch('同步', null);
  }
  get snd() { return this.g.sound?.snd; }
  // ---------- 按钮：Toys 算完旁边有什么，再看我这边有没有更近、更正对着的 ----------
  hookTip() {
    const T = this.g.toys, H = this.g.hud, me = this; if (!T || !H?.tip) { console.warn('拍一下没接上：找不到「互动」'); return; } const tip = H.tip; this.near = { get t() { me.press(); return ''; } }; // use() 走到这里就是按下了；背人、击掌还是先问
    H.tip = (t) => tip.call(H, this.offer(t, T));
  }
  offer(t, T) {
    const b = this.g.body, c = this.core; if (T.sit || T.near?.go != null || (b.rail && !b.rail.hold) || (b.st !== S.GROUND && b.st !== S.AIR)) { c.cur = null; return t; }
    if (this.scope?.it && !this.scope.sky) { T.near = this.near; return this.scope.it.t2 || '不看了'; }
    const n = T.near; if (n && n !== this.near && Object.getOwnPropertyDescriptor(n, 't')?.get) { c.cur = null; return t; } /* 别的玩法（动物、玩水…）已经认领了，不抢 */ const q = c.pick(b); c.cur = q; if (!q) return t; if (n && n !== this.near) { const s = this.rival(n, b); if (s < q.s) { c.cur = null; return t; } } T.near = this.near; return q.text;
  }
  /** 旁边还有椅子、门：同一把尺子比 */
  rival(n, b) { if (n.seat) { n.seat.pose(V3, Q4); const dx = V3.x - b.x, dz = V3.z - b.z; return this.core.score(Math.hypot(dx, dz), 1.5, dx, dz, b); } if (n.door) return (n.door.dist / n.door.r) * 0.7 + 0.12; return n.push ? 0.3 : 9; }
  press() { if (this.scope?.it && !this.scope.sky) { this.scope.stop(); return; } const q = this.core.cur; if (!q || !this.core.tap(q.it, q.i)) return; this.play(q.it.act, this.at(q.it, q.i)); }
  /** 小人跟着做动作；站着时脸转过去 */
  play(act, p) { const b = this.g.body; if (!ACTS.includes(act)) act = 'push'; this.act = { act, t0: this.t, until: this.t + (ACT_SEC[act] || 1), x: b.x, z: b.z, yaw: p && Math.hypot(p[0] - b.x, p[2] - b.z) > 0.25 && b.speed < 2.5 ? Math.atan2(p[0] - b.x, p[2] - b.z) : null }; }
  at(it, i) { const p = it.p, q = p.at; if (q) return typeof q[0] === 'number' ? q : q[i] || q[0]; const s = it.s[i] || it.s[0]; return s ? [s[0], s[1] + (p.up || 0), s[2]] : null; }
  // ---------- 模型里真能动的件：名字从表里来，包到了再找 ----------
  hookModel() {
    const w = this.g.world, K = w.keepNames, P = THREE.PropertyBinding, want = new Set(); for (const it of this.items) for (const n of it.node || []) if (it.k === '扇' || (it.k === '开' && /门|抽屉|盖/.test(n)) || (it.k === '乐' && /唱片$|唱片[._]\d+$|唱盘/.test(n))) want.add(n);
    for (const n of want) { K?.add(n); K?.add(P.sanitizeNodeName(n)); }
    w.hooks?.push((id, p, grp) => { const 册 = new Map(); grp.traverse((o) => { if (o.name && !册.has(o.name)) 册.set(o.name, o); }); /* 先抄一份名册，不然每个名字都要把整包翻两遍 */ for (const n of want) { if (this.real.has(n)) continue; const o = 册.get(n) || 册.get(P.sanitizeNodeName(n)); if (o) this.real.set(n, this.grab(o)); } });
  }
  grab(o) { o.updateWorldMatrix(true, true); let u = {}; o.traverse((q) => { if (q.userData?.x_open_deg != null || q.userData?.x_open_dist != null) u = q.userData; }); const box = new THREE.Box3().setFromObject(o); return { o, u, box, c: box.getCenter(new THREE.Vector3()), m0: o.matrixWorld.clone(), inv: o.parent ? o.parent.matrixWorld.clone().invert() : new THREE.Matrix4(), org: new THREE.Vector3().setFromMatrixPosition(o.matrixWorld), k: 0 }; }
  /** 绕 c 点的 ax 轴转 a（每次从原位算，不会越转越偏） */
  turn(r, ax, a, c) { Q4.setFromAxisAngle(AX[ax] || AX.y, a); V3.copy(c).applyQuaternion(Q4); M4.makeRotationFromQuaternion(Q4).setPosition(c.x - V3.x, c.y - V3.y, c.z - V3.z); this.set(r, M4); }
  set(r, m) { N4.copy(m).multiply(r.m0).premultiply(r.inv).decompose(r.o.position, r.o.quaternion, r.o.scale); }
  open(r, k, it, i = 0) {
    if (Math.abs(k - r.k) < 0.001) return; r.k = k; const u = r.u, b = r.box; if (u.x_open_dist != null) { if (!r.dir) { const s = it.s[i] || it.s[0], dx = s[0] - r.c.x, dz = s[2] - r.c.z; r.dir = Math.abs(dx) > Math.abs(dz) ? [Math.sign(dx), 0] : [0, Math.sign(dz)]; } M4.makeTranslation(r.dir[0] * u.x_open_dist * k, 0, r.dir[1] * u.x_open_dist * k); this.set(r, M4); return; }
    if (u.x_open_deg == null) return; if (!r.h) { const near = b.distanceToPoint(r.org) < 0.06, e = r.org; r.h = near && (Math.min(Math.abs(e.x - b.min.x), Math.abs(e.x - b.max.x)) < 0.08 || Math.min(Math.abs(e.z - b.min.z), Math.abs(e.z - b.max.z)) < 0.08) ? e.clone() : null; } if (!r.h) return; /* 合页在哪说不准就不动它，免得动错 */ this.turn(r, u.x_open_axis || 'y', (u.x_open_deg * k * Math.PI) / 180, r.h);
  }
  // ---------- 声音 ----------
  say(n, p, o = {}) { const s = this.snd; if (!s?.has?.(n)) return; const L = (this.lim[n] ||= []); while (L.length && this.t - L[0] > 0.3) L.shift(); if (L.length >= 3) return; L.push(this.t); const at = p ? { x: p[0], y: p[1], z: p[2] } : undefined; if (s.isLoop(n)) { const h = s.loop(n, { at, vol: o.vol }); this.once.push([this.t + (o.sec || 1.8), h]); return; } s.play(n, { at, vol: 1, ...o }); }
  note(i, p, vol = 0.8, ins = '八音盒') { const s = this.snd; if (s?.note && p) s.note(ins, SCALE[clamp(i, 0, SCALE.length - 1)], { vel: vol, at: { x: p[0], y: p[1], z: p[2] } }); }
  after(sec, f) { this.todo.push([this.t + sec, f]); }
  // ---------- 撒东西 ----------
  num(n) { n *= this.T.k; return Math.floor(n) + (R() < n % 1 ? 1 : 0); }
  see(p, far = 45) { const c = this.g.world.camera.position; return p && Math.hypot(p[0] - c.x, p[1] - c.y, p[2] - c.z) < far; }
  burst(t, p, n, o = {}) { if (!this.see(p)) return; const up = o.up ?? 2.2, sp = o.sp ?? 1.5; for (let i = this.num(n); i > 0; i--) { const a = R() * TAU, v = rr(0.4, 1) * sp; this.dots.fly(t, p[0], p[1], p[2], { vx: Math.sin(a) * v, vz: Math.cos(a) * v, vy: rr(0.5, 1) * up, g: 4.2, drag: 1.2, life: rr(0.7, 1.3), s: rr(0.05, 0.1), c: o.c || HUE[Math.floor(R() * HUE.length)], rot: rr(-0.6, 0.6), vr: rr(-3, 3), ...o.f }); } }
  ring(p, s = 0.5, c = WHITE, o = {}) { if (this.see(p)) this.dots.fly('圈', p[0], p[1], p[2], { life: 0.5, s: s * 0.25, grow: 3.4, a: 0.8, c, add: 0.4, ...o }); }
  fall(p, n = 26) { if (this.see(p, 60)) for (let i = this.num(n); i > 0; i--) this.dots.fly('纸', p[0] + rr(-0.4, 0.4), p[1] + 0.4, p[2] + rr(-0.4, 0.4), { vx: rr(-2, 2), vz: rr(-2, 2), vy: rr(2.4, 4.6), g: 5, drag: 1.5, life: rr(1.6, 2.6), s: 0.055, c: HUE[i % 5], rot: R() * 6, vr: rr(-7, 7), sway: 0.05 }); }
  floor(it, i) { const F = (it.fy ||= []); if (F[i] !== undefined) return F[i]; const p = this.at(it, i); let y = null; for (const [a, b] of [[0, 0], [0.7, 0], [-0.7, 0], [0, 0.7], [0, -0.7]]) { const q = this.g.col?.down(p[0] + a, p[1] + 0.05, p[2] + b, 3.6); if (q && (y === null || q.y < y)) y = q.y; } return (F[i] = y); }
  /** 几号的人在哪 */
  man(who) { return who < 0 ? this.g.view || this.g.body : this.g.net.who?.get(who)?.m || null; }

  // ---------- 状态变了：灯亮了、抽屉开了（自己拍、别人拍、到时间自己停，都走这里） ----------
  change(it, i, v, old, quiet) {
    const p = this.at(it, i), k = tapKey(it, i), lit = it.p.inv ? !v : !!v, sound = it.snd || [], s = this.snd; this.born.set(k, quiet ? -9 : this.t); const lp = sound.filter((n) => s?.isLoop?.(n));
    if (lit) { if (!this.loops.has(k)) this.loops.set(k, { it, i, p, n: lp, h: null }); } else { this.loops.get(k)?.h?.forEach((h) => h.stop(0.5)); this.loops.delete(k); } if (quiet) return;
    const n = this.core.combo.k === k ? this.core.combo.n : 0, rate = 1 + n * 0.05, hot = !!v; if (hot) sound.filter((q) => !lp.includes(q)).forEach((q, j) => this.say(q, p, { delay: j * 0.18, rate }));
    switch (it.k) {
      case '灯': if (hot) { this.burst('闪', p, 9, { c: it.p.col || DATA.warm }); this.ring(p, it.p.g * 0.6, DATA.warm); this.note(it.p.scale ? i : n * 2 + 2, p, 0.6); if (it.p.win) this.fall(p, 40); } else { this.say('咔哒', p, { rate: 0.85 }); this.burst('烟', p, 2, { up: 0.6, sp: 0.2, c: [230, 225, 220], f: { g: 0, a: 0.4, grow: 1.6 } }); } break;
      case '踩': if (hot) { this.burst('闪', p, 8, { c: it.p.col }); this.ring(p, 0.8, it.p.col); } break;
      case '火': if (it.p.inv ? hot : !hot) { this.say('呼', p, { vol: 0.7 }); this.burst('烟', p, it.p.inv ? 4 : 8, { up: 0.9, sp: 0.15, c: [205, 200, 200], f: { g: -0.4, a: 0.5, grow: 2.2, s: it.p.inv ? 0.05 : 0.14, sway: 0.05, life: 1.6 } }); } else { this.say('亮灯', p, { vol: 0.6 }); this.burst('闪', p, it.p.inv ? 3 : 12, { c: [255, 180, 90] }); } break;
      case '乐': case '舞': this.burst('音', p, hot ? 9 : 2); if (hot) this.ring(p, 0.8); else this.say('咔哒', p); if (it.k === '舞' && hot) this.fall([it.p.floor[0], it.p.floor[1] + 1.4, it.p.floor[2]], 36); break;
      case '开': if (hot) { this.burst('星', p, 9); this.ring(p, 0.8, GOLD); } else this.say(sound[0], p, { rate: 1.15, vol: 0.8 }); break;
      case '淋': if (hot) this.burst('水', p, 10, { c: WHITE }); break;
      case '洗': if (hot) this.burst('泡', p, 8, { c: WHITE, f: { g: -0.2 } }); else { this.say('叮', p); this.burst('星', p, 8); } break;
      case '扇': if (hot) this.burst('风', p, 5, { c: WHITE }); break;
      case '旗': this.say('啪', p); this.fall(p, 22); this.ring(p, 1, ME[(v - 1) & 7]); break;
      default:
    }
    if (hot && it.p.all && this.core.allOn(it)) this.after(0.45, () => this.party(it));
  }
  /** 全亮了、全吹灭了：庆祝一下 */
  party(it) {
    if (this.t - (it.won ?? -99) < 8) return; it.won = this.t; const near = it.s.map((_, i) => this.at(it, i)); if (near.some((p) => this.see(p, 60))) this.say('赢啦', near[0]); near.forEach((p) => this.fall(p, 12));
    if (it.p.all === '唱') SONG.forEach((m, j) => m && this.after(0.4 + j * 0.36, () => { const a = SCALE.indexOf(m), p = [0, 1.2, 46]; this.note(a, p, 1); it.sing = [a % it.s.length, this.t]; if (this.see(p, 80)) for (let q = this.num(22); q > 0; q--) { const b = R() * TAU; this.dots.fly('水', Math.sin(b) * 2, 1, 46 + Math.cos(b) * 2, { vy: 7 + a * 0.7, vx: Math.sin(b) * rr(0.4, 1.4), vz: Math.cos(b) * rr(0.4, 1.4), g: 10, life: 1.7, s: rr(0.06, 0.13), c: HUE[a % 5] }); } }));
    if (it.k === '踩') this.after(9, () => { if (this.core.allOn(it) && this.last === it) it.s.forEach((_, j) => this.after(j * 0.2, () => this.g.net.objOp(it.no + j, OP.SET, 0))); }); // 最后踩亮的那个人负责关掉，好再玩一次
  }

  // ---------- 拍一下就完的（自己的、别人的） ----------
  hit(it, i, { who, n }) {
    const p = this.at(it, i), m = this.man(who), o = it.p; if (it.k === '随') return this.gadget(it, who, m); if (!p) return; const far = o.wide || o.call; if (!far && !this.see(p, 70)) return; const rate = 1 + n * 0.06; if (it.k !== '盘' && it.k !== '冲') (it.snd || []).forEach((q, j) => this.say(q, o.wide ? null : p, { delay: j * 0.3, rate, vol: o.wide && !this.see(p, 50) ? 0.35 : 1 }));
    if (it.k === '响' || it.k === '晷' || it.k === '高') { this.burst(o.fly || '星', p, (o.n || 8) + n * 1.5, o.fly === '草' ? { c: [235, 205, 120], f: { asp: 1, s: 0.11, c: [235, rr(190, 214), 120] } } : {}); if (o.plus) this.burst(o.plus, p, 4 + n * 0.5, { c: [255, 120, 150] }); this.ring(p, 0.9); if (n) this.note(n + 1, p, 0.5); }
    switch (it.k) {
      case '响':
        if (o.flash || o.lamp) this.start(it, i, o.sec || 1.1); for (let q = 1; q < (o.rings || 0); q++) this.after(q * 0.9, () => { this.ring(p, 1.4 + q, GOLD); this.burst('音', p, 6); if (o.wide) this.say(it.snd.at(-1), this.see(p, 50) ? p : null, { vol: this.see(p, 50) ? 1 : 0.35 }); }); if (o.call) this.shout(it, who, p); break;
      case '盘': { const run = this.seq.find((q) => q.it === it); if (o.wide && !run) this.say(it.snd[0], this.see(p, 60) ? p : null, { vol: this.see(p, 60) ? 1 : 0.35 }); else if (!run) this.say(it.snd[0], p); this.burst(o.fly || '音', p, 6 + n); if (run) this.note(n + 1, p, 0.5); else this.start(it, i, o.pts.length * o.step + 1.6); break; }
      case '晷': this.start(it, i, o.sec, true); break;
      case '高': if (who < 0) { const h = this.g.me?.top || 1.1; this.g.hud.toast(`${PEOPLE[this.g.net.look?.[0] || 0]?.[1] || '你'}有 ${h.toFixed(2)} 米高！`, 2600); } if (m) { const h = m.y + (who < 0 ? this.g.me?.top || 1.1 : this.g.net.who.get(who)?.av?.top || 1.1); this.dots.fly('箭头', m.x, h + 0.25, m.z, { life: 2.2, s: 0.14, rot: Math.PI, c: GOLD, pull: 0.3 }); this.ring([m.x, h, m.z], 0.8, GOLD, { mode: 1 }); } break;
      case '转': this.boost.set(i, Math.min(1.8, (this.boost.get(i) || 0) + 0.7 + Math.min(0.5, n * 0.1))); this.burst('风', p, 7, { c: WHITE, f: { s: 0.22, g: 0 } }); break;
      case '喷': this.spit(it, p, m, n); break;
      case '泡': for (let q = 0; q < 10; q++) this.dots.fly('水', p[0] + rr(-0.03, 0.03), p[1] + 0.2, p[2] + rr(-0.03, 0.03), { vy: -1, g: 6, life: 0.35, s: 0.03, wait: q * 0.1, floor: p[1] - 0.1, wet: 1 }); for (let q = this.num(o.n + n * 2); q > 0; q--) this.dots.fly('泡', p[0] + rr(-0.15, 0.15), p[1], p[2] + rr(-0.15, 0.15), { vx: rr(-0.35, 0.35), vz: rr(-0.35, 0.35), vy: rr(0.35, 0.8), drag: 0.25, life: rr(2.2, 4.2), s: rr(0.04, 0.13), sway: 0.1, wait: 0.2 + R() * 1.4, out: 0.06, pop: 1 }); break;
      case '浇': this.pour(p, m, o.sec, it); break;
      case '冲': { this.start(it, i, 2.4, true); const [a, b, c] = it.snd; this.say(a, p, { rate }); this.after(1.5, () => { this.say(b, p); this.dots.fly('泡', p[0], p[1] + 0.1, p[2], { vy: 0.7, life: 1.6, s: 0.14, grow: 0.6, sway: 0.06, out: 0.05 }); }); this.after(2.1, () => { this.say(c, p); this.burst('星', p, 8); }); for (let q = this.num(o.n); q > 0; q--) this.dots.fly('水', p[0], p[1], p[2], { vx: rr(-0.6, 0.6), vz: rr(-0.6, 0.6), vy: rr(1.2, 2.4), g: 7, life: 0.7, s: 0.04, wait: R() * 0.9 }); break; }
      case '踩': this.note(i, p, 0.8, '木琴'); this.burst('闪', p, 6, { c: o.col }); break;
      case '站': this.fall(p, 34); this.ring([p[0], it.s[0][1] + 0.05, p[2]], 2.2, GOLD, { mode: 1, life: 0.8 }); this.burst('心', p, 6, { c: [255, 130, 160] }); break;
      default:
    }
  }
  start(it, i, sec, again) { const old = this.seq.find((q) => q.it === it && q.i === i); if (old) { if (again || !it.p.pts) { old.t0 = this.t; old.n = -1; } return; } this.seq.push({ it, i, t0: this.t, sec, n: -1 }); }
  /** 喊大家来：每个人都听见，脚边冒箭头，那边升起光柱 */
  shout(it, who, p) { const c = this.cool.get(it.ix) ?? -99; if (this.t - c < it.p.cool) return; this.cool.set(it.ix, this.t); const nm = who < 0 ? '' : this.g.net.nick?.(who) || ''; this.g.hud.toast(who < 0 ? `喊了一声：${it.p.call}` : `${nm}：${it.p.call}`, 3200); this.beams.push({ p: [p[0], p[1] - 1, p[2]], until: this.t + 12, h: 14 }); if (who >= 0) this.call = { p, until: this.t + 12 }; }
  spit(it, p, m, n) {
    const o = it.p, b = this.g.body, tx = m ? m.x : p[0], tz = m ? m.z : p[2]; let dx = tx - p[0], dz = tz - p[2]; const l = Math.hypot(dx, dz) || 1; dx /= l; dz /= l; for (let q = this.num(60); q > 0; q--) { const v = rr(2.3, 3.1) + n * 0.12; this.dots.fly('水', p[0] + dx * 0.2, p[1], p[2] + dz * 0.2, { vx: dx * v + rr(-0.2, 0.2), vz: dz * v + rr(-0.2, 0.2), vy: rr(3, 3.8), g: 9, life: 1.2, s: rr(0.035, 0.08), wait: 0.15 + R() * o.sec * 0.7, floor: p[1] - 0.35, wet: 1 }); }
    this.after(0.55, () => { const ex = b.x - p[0], ez = b.z - p[2], d = Math.hypot(ex, ez), a = d ? (ex * dx + ez * dz) / d : 0; if (d < 3 && a > 0.7 && Math.abs(b.y - p[1]) < 1.5 && b.st === S.GROUND) { b.vx += dx * o.push * 1.8; b.vz += dz * o.push * 1.8; this.say('笑', [b.x, b.y + 1, b.z], { vol: 0.8 }); } });
  }
  pour(p, m, sec, it) { const q = m ? [m.x + (p[0] - m.x) * 0.5, Math.max(m.y + 1.0, p[1] + 0.5), m.z + (p[2] - m.z) * 0.5] : [p[0], p[1] + 1, p[2]]; this.dots.fly('喷壶', q[0], q[1], q[2], { life: sec, s: 0.24, rot: 0.5, vr: 0.12, in: 0.15, out: 0.15, pull: 0.25 }); for (let i = this.num(46); i > 0; i--) this.dots.fly('水', q[0] + (p[0] - q[0]) * 0.4, q[1] - 0.05, q[2] + (p[2] - q[2]) * 0.4, { vx: (p[0] - q[0]) * 0.8 + rr(-0.25, 0.25), vz: (p[2] - q[2]) * 0.8 + rr(-0.25, 0.25), vy: rr(-0.3, 0.3), g: 6, life: 0.9, s: 0.035, wait: 0.2 + R() * (sec - 0.6), floor: p[1] + 0.02, wet: 1 }); if (it) for (let i = 0; i < 6; i++) this.after(0.8 + i * 0.16, () => { const a = (i / 6) * TAU + 0.4, d = rr(0.25, 0.6); this.bloom(p[0] + Math.sin(a) * d, p[1], p[2] + Math.cos(a) * d, 12); this.note(i + 2, p, 0.4); }); }
  bloom(x, y, z, sec) { const L = this.blooms; if (L.length > 110 * this.T.k) L.shift(); L.push({ x, y, z, t0: this.t, until: this.t + sec, c: HUE[Math.floor(R() * 5)], s: rr(0.11, 0.17), ph: R() * 6 }); }
  /** 随身小东西：外公的蒲扇、爷爷的望远镜、奶奶的喷壶。谁用的，就从谁身上出来 */
  gadget(it, who, m) {
    if (!m) return; const o = it.p, p = [m.x, m.y + 1, m.z], fx = Math.sin(m.yaw), fz = Math.cos(m.yaw), b = this.g.body; if (o.who !== 6 && !this.see(p, 60)) return; it.snd.forEach((q, j) => this.say(q, p, { delay: j * 0.35 }));
    if (o.who === 4) { this.dots.fly('蒲扇', p[0] + fx * 0.4, p[1] + 0.1, p[2] + fz * 0.4, { life: 1.3, s: 0.26, rot: -0.5, vr: 1.4, pull: 0.2 }); for (let q = this.num(o.n); q > 0; q--) this.dots.fly('瓣', p[0] + fx * 0.5 + rr(-0.3, 0.3), p[1] + rr(-0.4, 0.4), p[2] + fz * 0.5 + rr(-0.3, 0.3), { vx: fx * rr(2, 5) + rr(-0.8, 0.8), vz: fz * rr(2, 5) + rr(-0.8, 0.8), vy: rr(0.2, 1.6), g: 0.7, drag: 0.9, life: rr(1.6, 3), s: rr(0.05, 0.09), c: [255, rr(150, 200), rr(180, 215)], vr: rr(-4, 4), sway: 0.08, wait: R() * 0.8 }); if (who >= 0) { const dx = b.x - m.x, dz = b.z - m.z, d = Math.hypot(dx, dz); if (d < o.near && (dx * fx + dz * fz) / (d || 1) > 0.5 && b.st === S.GROUND) { b.vx += fx * o.push; b.vz += fz * o.push; } } const pw = this.items.find((q) => q.k === '转'); pw?.s.forEach((s, j) => { if (Math.hypot(s[0] - m.x, s[2] - m.z) < 6) this.boost.set(j, 1.6); }); }
    else if (o.who === 6) { this.dots.fly('单筒镜', p[0] + fx * 0.35, p[1] + 0.2, p[2] + fz * 0.35, { life: 1.6, s: 0.22, pull: 0.2 }); this.crown = { until: this.t + o.sec, who }; if (who < 0) this.scope.open(it, [m.x, m.y + 1.5, m.z], m.yaw); }
    else { this.pour([p[0] + fx * 0.8, m.y + 0.02, p[2] + fz * 0.8], m, 1.6, null); this.trail = { who, until: this.t + o.sec, x: m.x, z: m.z }; this.dots.fly('虹', p[0] + fx * 1.2, m.y + 0.9, p[2] + fz * 1.2, { life: 5, s: 0.9, a: 0.6, in: 0.15, wait: 0.5 }); }
  }
  /** 只给自己看的：镜子、望远镜 */
  local(it, i, n) {
    const p = this.at(it, i); it.snd.forEach((q, j) => this.say(q, p, { delay: j * 0.3, rate: 1 + n * 0.05 })); this.burst('闪', p, 8, { c: [255, 240, 200] });
    if (it.k === '镜' && it.p.hats) { this.hat = ((this.hat ?? -1) + 1) % it.p.hats.length; if (this.mir) this.mir.hat = it.p.hats[this.hat]; } else if (it.k === '镜' && this.mir) this.mir.hat = 0;
    if (it.k === '望') { let to = null, d = 1e9, s = -1; for (const [w, o] of this.g.net.who || []) if (!o.off && o.m) { const q = Math.hypot(o.m.x - p[0], o.m.z - p[2]); if (q > 6 && q < d) { d = q; s = w; to = [o.m.x, o.m.y + 0.7, o.m.z]; } } if (to) this.g.hud.toast(`看见${this.g.net.nick(s)}啦！`, 2600); else { this.look = ((this.look ?? -1) + 1) % it.p.see.length; to = it.p.see[this.look]; } this.scope.open(it, p, Math.atan2(to[0] - p[0], to[2] - p[2]), Math.atan2(to[1] - p[1], Math.hypot(to[0] - p[0], to[2] - p[2]))); }
    if (it.k === '星') this.scope.stars(it);
  }
  panel() {
    const h = this.g.hud.hud; this.scope = new TapScope(this.g, h); this.kit = null; if (!h || !this.kits.length) return; const b = (this.btn = document.createElement('button')); b.className = 'g-tapkit'; const go = (e) => { e?.preventDefault?.(); this.useKit(); }; b.addEventListener('pointerdown', go); h.append(b);
    addEventListener('keydown', (this.onK = (e) => { if (e.code === 'KeyR' && !e.repeat && !/INPUT|TEXTAREA/.test(e.target?.tagName || '')) this.useKit(); }));
  }
  useKit() { const it = this.kit, b = this.g.body; if (!it || this.g.toys?.sit || (b.st !== S.GROUND && b.st !== S.AIR) || this.t < (this.kitT || 0)) return; this.kitT = this.t + it.p.cool; this.core.send(it, 0, 0); this.hit(it, 0, { who: -1, n: 0 }); this.play(it.act); }

  // ---------- 每一步：风推人、踩蘑菇、转过脸 ----------
  input(I, inp) { if (this.scope?.it && (Math.hypot(inp.x, inp.z) > 0.3 || inp.jump)) this.scope.stop(); }
  step(dt) {
    const b = this.g.body, A = this.act; if (A && A.yaw != null && this.t - A.t0 < 0.35 && b.st === S.GROUND && b.speed < 2.6) b.yaw = wrapA(b.yaw + wrapA(A.yaw - b.yaw) * Math.min(1, 14 * dt)); this.mt = (this.mt || 0) - dt;
    if (b.st === S.HELD || b.rail) return;
    for (const it of this.mush) for (let i = 0; i < it.s.length; i++) { const q = it.s[i]; if (Math.abs(q[0] - b.x) > it.r || Math.abs(q[2] - b.z) > it.r || !b.ground || this.mt > 0 || Math.abs(b.y - q[1]) > 0.95 || Math.hypot(q[0] - b.x, q[2] - b.z) > it.r) continue; this.mt = 0.3; b.vy = Math.sqrt(2 * FEEL.gravityUp * it.p.high); b.ground = false; b.coy = 0; b.buf = 0; b.plat = null; b.cut = false; b.set(S.AIR); b.ev('boing', b.vy); this.last = it; const p = this.at(it, i); if (this.core.val(it, i)) { this.core.send(it, i, 0); this.hit(it, i, { who: -1, n: 0 }); } else { this.core.last = -1e9; this.core.tap(it, i); this.note(i, p, 0.8, '木琴'); } }
    for (const it of this.fans) if (this.core.on(it, 0)) { const h = it.p.head, a = this.fanYaw ?? 0, dx = b.x - h[0], dz = b.z - h[2], d = Math.hypot(dx, dz); if (d < it.p.range && Math.abs(b.y + 1 - h[1]) < 1.6 && (dx * Math.sin(a) + dz * Math.cos(a)) / (d || 1) > 0.8 && (this.gust = (this.gust || 0) - dt) < 0 && b.st === S.GROUND) { this.gust = 0.45; b.vx += Math.sin(a) * it.p.push; b.vz += Math.cos(a) * it.p.push; } }
  }
  view(m) {
    const A = this.act, b = this.g.body; if (A) { if (this.t > A.until || b.st !== S.GROUND || Math.hypot(b.x - A.x, b.z - A.z) > 0.4) this.act = null; else if (!m.act) { m.act = A.act; m.actT = this.t - A.t0; } }
    const still = b.st === S.GROUND && b.speed < 0.2; this.stillT = still && !m.act ? (this.stillT || 0) + 1 / 60 : 0; if (!m.act || this.groove) { let g = false; if (still) for (const it of this.dance) if (this.core.on(it, 0)) { const f = it.p.floor; if (Math.hypot(b.x - f[0], b.z - f[2]) < it.p.radius && Math.abs(b.y - f[1]) < 1.5) g = this.stillT > 0.6 || this.groove; } this.groove = g; if (g && !m.act) { m.act = 'dance1'; m.actT = this.t; } } // 放舞曲时站着不动，就自己扭起来；一走就停
  }
  // ---------- 每帧画 ----------
  frame(dt) {
    dt = Math.min(dt, 0.1); this.t += dt; const g = this.g, D = this.dots, t = this.t, cam = g.world.camera.position, b = g.body; D.n = 0; this.core.tick();
    for (let i = this.todo.length - 1; i >= 0; i--) if (t >= this.todo[i][0]) { const f = this.todo[i][1]; this.todo.splice(i, 1); f(); } for (let i = this.once.length - 1; i >= 0; i--) if (t >= this.once[i][0]) { this.once[i][1]?.stop?.(0.3); this.once.splice(i, 1); }
    if ((this.lt = (this.lt || 0) - dt) < 0) { this.lt = 0.5; const s = this.snd; if (s?.loop) for (const L of this.loops.values()) if (!L.h) { L.n = L.n.length ? L.n : L.it.snd.filter((n) => s.isLoop(n)); L.h = L.n.map((n) => s.loop(n, { at: { x: L.p[0], y: L.p[1], z: L.p[2] }, vol: L.it.k === '舞' ? 0.9 : 0.8 })); } } // 声音晚一点才准备好也接得上
    for (const it of this.states) { const far = it.p.far || 38; for (let i = 0; i < it.s.length; i++) { const lit = this.core.on(it, i); if (it.k === '开') this.opened(it, i, lit, dt); if (!lit) continue; const p = this.at(it, i), d = Math.hypot(p[0] - cam.x, p[1] - cam.y, p[2] - cam.z); if (d < far) this.glow(it, i, p, d, dt); } }
    for (const it of this.fans) this.wind(it, dt);
    for (let i = this.seq.length - 1; i >= 0; i--) { const q = this.seq[i]; if (t - q.t0 > q.sec) this.seq.splice(i, 1); else this.run(q); }
    this.pin(dt); this.extra(dt, b, cam); this.mirror(dt); this.scope?.frame(dt, t); this.kitButton();
    for (const p of D.live) if (p.pop && !p.dead && p.wait <= 0 && Math.abs(p.x - b.x) < 0.42 && Math.abs(p.z - b.z) < 0.42 && p.y > b.y && p.y < b.y + 1.3) { p.dead = true; this.say('啵', [p.x, p.y, p.z], { vol: 0.5, rate: rr(0.9, 1.4) }); D.fly('圈', p.x, p.y, p.z, { life: 0.25, s: p.s, grow: 0.7, c: BLUE }); } // 泡泡一碰就破
    D.step(dt); D.flush();
  }
  /** 开着的时候一直有的样子 */
  glow(it, i, p, d, dt) {
    const D = this.dots, o = it.p, t = this.t, k = tapKey(it, i), age = t - (this.born.get(k) ?? -9), pop = age < 0.45 ? 1 + Math.sin((age / 0.45) * Math.PI) * 0.45 : 1, in1 = Math.min(1, age / 0.2), c = o.col || DATA.warm, lod = d < 22, breath = 1 + Math.sin(t * 1.7 + i * 1.3) * 0.03;
    const pool = (r, a, col = c, x = p[0], z = p[2]) => { const y = this.floor(it, i); if (y != null) D.put('光', x, y + 0.025, z, r * pop, r * pop, col, a * in1, 0.8, 1, 0, 0, 0.03); };
    switch (it.k) {
      case '灯': case '踩': { let g = o.g * pop * breath, a = 0.62; if (it.sing && it.sing[0] === i) { const u = t - it.sing[1]; if (u < 0.6) g *= 1 + (0.6 - u) * 0.9; } D.put('光', p[0], p[1], p[2], g, g, c, a * in1, 0.85, 0, 0, 0, 0.3); D.put('光', p[0], p[1], p[2], g * 0.24, g * 0.24, [255, 240, 200], 0.8 * in1, 0.7, 0, 0, 0, 0.32); pool(o.pool || 2.2, 0.3); if (o.beam) D.put('光柱', p[0], p[1] + 3.6, p[2], 1.5, 4.2, c, 0.3 * in1, 0.9, 0); if (lod && R() < dt * 0.9) D.fly('闪', p[0] + rr(-0.4, 0.4) * o.g, p[1] + rr(-0.3, 0.3), p[2] + rr(-0.4, 0.4) * o.g, { life: 1.1, s: 0.05, vy: 0.12, c, add: 0.6 }); break; }
      case '火': { const n = o.inv ? 1 : lod ? 6 : 3; for (let j = 0; j < n; j++) { const q = n > 1 ? j / (n - 1) - 0.5 : 0, s = j * 2.1 + i * 1.7, f = 0.72 + 0.16 * Math.sin(t * 7.1 + s) + 0.12 * Math.sin(t * 11.3 + s * 2), h = o.h * f * (1 - Math.abs(q) * 0.7) * Math.min(1.2, pop), w = (o.inv ? o.w : (o.w / n) * 0.95) * (1.08 - f * 0.12), x = p[0] + q * o.w * 0.86 + Math.sin(t * 4 + s) * w * 0.14; D.put('焰', x, p[1] + h, p[2], w, h, [255, 150, 48], 0.85 * in1, 0.6, 0, Math.sin(t * 5.2 + s) * 0.08, 0, 0.03); D.put('焰', x, p[1] + h * 0.6, p[2], w * 0.58, h * 0.58, [255, 226, 130], 0.9 * in1, 0.55, 0, 0, 0, 0.05); }
        const G = o.g || o.w * 1.9; D.put('光', p[0], p[1] + o.h * 0.7, p[2], G, G * 0.85, [255, 170, 80], (0.34 + Math.sin(t * 5.3 + i) * 0.03) * in1, 0.9, 0, 0, 0, 0.12); if (!o.inv) { pool(o.pool * (1 + Math.sin(t * 4.1) * 0.025), 0.36, [255, 160, 80], p[0], p[2] + 0.75 * (o.dir || 1)); if (lod && R() < dt * 5) D.fly('光', p[0] + rr(-0.4, 0.4) * o.w, p[1] + 0.2, p[2], { vy: rr(0.4, 0.9), life: rr(0.5, 1), s: 0.014, c: [255, 190, 90], add: 1, sway: 0.05 }); } break; }
      case '乐': { const r = it.node?.map((n) => this.real.get(n)).find(Boolean); if (r) { this.turn(r, 'y', -t * 3.4, r.c); p = [r.c.x, r.c.y + 0.05, r.c.z]; } else { // 有真唱片就转真的，没有就画一张
        const a = ((o.face || 0) * Math.PI) / 180; D.put('光', p[0], p[1], p[2], 0.62, 0.62, c, 0.5 * in1, 0.9, 0, 0, 0, 0.05); D.put('唱片', p[0], p[1] + Math.sin(t * 2.4) * 0.02, p[2], o.size * pop, o.size * pop, WHITE, in1, 0, 2, -t * 3.4, a, 0.1); } if (R() < dt * 2.6) D.fly(R() < 0.5 ? '音' : '双音', p[0] + rr(-0.15, 0.15), p[1] + 0.1, p[2] + rr(-0.1, 0.1), { vy: rr(0.4, 0.65), vx: rr(-0.2, 0.2), vz: rr(-0.05, 0.25) * ((o.face || 0) === 180 ? -1 : 1), life: rr(1.8, 2.8), s: rr(0.07, 0.11), sway: 0.12, c: HUE[Math.floor(R() * 5)], pull: 0.1 }); break; }
      case '舞': { const h = (q) => HUE[((q % 5) + 5) % 5], u = t / 3.2, a = Math.floor(u), f = u - a, mix = h(a).map((v, j) => v + (h(a + 1)[j] - v) * f), q = o.rect, fl = o.floor; D.put('纸', q[0], q[1], q[2], q[3] * 1.6, q[4] * 2.5, mix, 0.5 * in1, 0.5, 2, 0, (q[5] * Math.PI) / 180, 0.03); for (let j = 0; j < 4; j++) { const w = t * 0.5 + j * 1.6; D.put('光', q[0] + Math.sin(w) * q[3] * 0.7, q[1] + Math.sin(w * 1.7) * q[4] * 0.5, q[2] + 0.03, 0.4, 0.4, h(a + j), 0.6 * in1, 0.6, 2, 0, 0, 0.05); } for (let j = 0; j < 6; j++) { const w = t * 0.45 + (j * TAU) / 6, r = 1.5 + Math.sin(t * 0.6 + j) * 0.5; D.put('光', fl[0] + Math.sin(w) * r, fl[1] + 0.03, fl[2] + Math.cos(w) * r, 0.75, 0.75, h(j), 0.55 * in1, 0.7, 1, 0, 0, 0.03); } if (R() < dt * 4) D.fly(R() < 0.6 ? '音' : '星', fl[0] + rr(-2, 2), fl[1] + rr(0.2, 0.8), fl[2] + rr(-1.4, 1.4), { vy: 0.6, life: 2, s: 0.09, sway: 0.15, c: h(Math.floor(R() * 5)) }); break; }
      case '淋': { const y = this.floor(it, i) ?? p[1] - 2; for (let n = this.num(dt * 110); n > 0; n--) { const a = R() * TAU, r = Math.sqrt(R()) * 0.13; D.fly('水', p[0] + Math.sin(a) * r, p[1] - 0.05, p[2] + Math.cos(a) * r, { vx: Math.sin(a) * r * 2, vz: Math.cos(a) * r * 2, vy: -2.6, g: 6, life: 0.9, s: rr(0.018, 0.03), asp: 2.2, floor: y + 0.02, wet: 1, in: 0.03, out: 0.05 }); } if (R() < dt * 2) D.fly('烟', p[0] + rr(-0.3, 0.3), y + rr(0.2, 1), p[2] + rr(-0.3, 0.3), { vy: 0.25, life: 2, s: 0.22, grow: 1, a: 0.28 }); if (R() < dt * 1.2) D.fly('泡', p[0] + rr(-0.3, 0.3), y + 0.4, p[2] + rr(-0.3, 0.3), { vy: 0.35, life: 2.4, s: 0.06, sway: 0.1, out: 0.05, pop: 1 }); break; }
      case '洗': { const a = (o.face * Math.PI) / 180, x = p[0] + Math.sin(a) * o.off, z = p[2] + Math.cos(a) * o.off, r = o.size * (1 + Math.sin(t * 9) * 0.02); D.put('涡', x, p[1], z, r, r, WHITE, 0.95 * in1, 0, 2, Math.sin(t * 0.9) > 0 ? t * 6 : -t * 6, a, 0.04); if (R() < dt * 5) D.fly('泡', x + rr(-0.15, 0.15), p[1] + 0.1, z + 0.05, { vy: rr(0.3, 0.6), vz: 0.2, life: 2, s: rr(0.03, 0.08), sway: 0.08, out: 0.05, pop: 1 }); break; }
      case '开': { const v = this.core.val(it, i), n = o.give[(v - 1) % o.give.length], u = Math.min(1, age / 0.7), y = u < 1 ? 1 - Math.pow(1 - u, 2) * Math.cos(u * 11) : 1, s = 0.21 * Math.min(1, age * 5); D.put('光', p[0], p[1], p[2], 0.75, 0.75, DATA.warm, 0.5 * in1, 0.9, 0, 0, 0, 0.35); D.put(n, p[0], p[1] + 0.1 + y * (o.jump ? 0.55 : 0.36) + Math.sin(t * 2.2) * 0.03, p[2], s, s, WHITE, 1, 0, 0, Math.sin(t * 2.6) * 0.14, 0, 0.5); if (R() < dt * 2.2) D.fly('闪', p[0] + rr(-0.35, 0.35), p[1] + rr(0.1, 0.9), p[2] + rr(-0.2, 0.2), { life: 0.9, s: 0.06, c: GOLD, add: 0.5, pull: 0.5 }); break; }
      case '旗': { const v = this.core.val(it, i), s = o.size * pop; D.put('旗', p[0] + s * 0.4, p[1], p[2], s, s, ME[(v - 1) & 7].map((q) => Math.min(255, q * 1.25)), in1, 0, 0, Math.sin(t * 2.1) * 0.06, 0, 0.05); break; }
      default:
    }
  }
  opened(it, i, lit, dt) { for (const n of it.node || []) { const r = this.real.get(n); if (!r) continue; const mine = it.s.length < 2 || it.node.indexOf(n) % it.s.length === i; if (mine) this.open(r, r.k + ((lit ? 1 : 0) - r.k) * Math.min(1, dt * 7), it, i); } }
  wind(it, dt) {
    const o = it.p, on = this.core.on(it, 0), h = o.head, D = this.dots; this.fk = (this.fk || 0) + ((on ? 1 : 0) - (this.fk || 0)) * Math.min(1, dt * (on ? 2 : 0.9)); if (this.fk < 0.01) return; this.fa = (this.fa || 0) + dt * 17 * this.fk; this.fs = (this.fs || 0) + (on ? dt : 0); const a = ((o.face + Math.sin(this.fs * 0.8) * o.swing) * Math.PI) / 180; this.fanYaw = a; const r = it.node?.map((n) => this.real.get(n)).find(Boolean); if (r) this.turn(r, 'y', a - (o.face * Math.PI) / 180, r.c); if (!this.see(h, 24)) return; const x = h[0] + Math.sin(a) * 0.07, z = h[2] + Math.cos(a) * 0.07; D.put('扇叶', x, h[1], z, o.size, o.size, WHITE, 0.65 * this.fk, 0.1, 2, this.fa, a, 0.03);
    if (on && R() < dt * 9 * this.T.k) { const v = rr(1.8, 2.8), q = rr(-0.25, 0.25); D.fly('风', x + Math.cos(a) * q, h[1] + rr(-0.3, 0.25), z - Math.sin(a) * q, { vx: Math.sin(a) * v, vz: Math.cos(a) * v, life: 1.3, s: 0.3, asp: 0.5, a: 0.7, mode: 2, yaw: a - Math.PI / 2, grow: 0.5 }); }
  }
  /** 一段一段演的：十二只小动物轮着亮、车灯眨两下、日影转一圈 */
  run(q) {
    const { it, i } = q, o = it.p, D = this.dots, t = this.t - q.t0, p = this.at(it, i), c = o.col || DATA.warm;
    if (it.k === '盘') { const n = Math.floor(t / o.step), N = o.pts.length; while (q.n < Math.min(n, N - 1)) { q.n++; const a = o.pts[q.n]; this.note(q.n, this.see(a, 60) ? a : null, 0.8); if (this.see(a, 60)) D.fly('闪', a[0], a[1] + (o.flat ? 0.1 : 0), a[2], { life: 0.8, s: o.g * 0.5, vy: o.flat ? 0.8 : 0, c: GOLD, pull: 0.15 }); } if (this.see(o.pts[0], o.far || 40)) for (let j = 0; j < N; j++) { const u = t - j * o.step, end = t - N * o.step; let a = u > 0 ? Math.max(0.28, 1 - u * 0.9) : 0; if (end > 0) a = Math.max(0, 1 - end / 1.6); if (a) { const s = o.g * (0.8 + a * 0.4), e = o.pts[j]; D.put('光', e[0], e[1], e[2], o.flat ? 1.9 : s, s, c, a, o.flat ? 0.4 : 0.8, o.flat ? 1 : 0, 0, 0, o.flat ? 0.03 : 0.12); if (!o.flat) D.put('星', e[0], e[1], e[2], s * 0.3, s * 0.3, HUE[j % 5], a, 0.2, 0, 0, 0, 0.16); } } }
    else if (it.k === '响') { if (o.flash) { const a = Math.max(0, Math.sin((t / 1.05) * TAU - 0.5)); for (const s of [-0.55, 0.55]) D.put('光', p[0] + s, p[1], p[2], o.g * 0.8, o.g * 0.8, [255, 244, 200], a * 0.85, 0.8, 0, 0, 0, 1.4); } else if (o.lamp) { const u = Math.min(1, t / 0.7), L = o.lamp, k = L[1] ? L[0].map((v, j) => v + (L[1][j] - v) * u) : L[0], a = Math.min(1, t * 5) * Math.min(1, (q.sec - t) * 2.5) * 0.8; D.put('光', p[0], p[1], p[2], o.g, o.g, k, a, 0.8, 0, 0, 0, 0.35); if (o.twin) { D.put('光', o.twin[0], o.twin[1], o.twin[2], 1.5, 1.5, k, a, 0.8, 0, 0, 0, 0.2); if (R() < 0.12) D.fly('闪', o.twin[0] + rr(-0.8, 0.8), o.twin[1] + rr(-0.8, 0.8), o.twin[2], { life: 0.8, s: 0.08, c: k }); } } }
    else if (it.k === '晷') { const u = t / q.sec, e = 1 - Math.pow(1 - u, 2), a = e * TAU, l = o.len * 0.5, y = ((it.top ||= [])[i] ??= (this.g.col?.down(p[0], p[1] + 1.2, p[2], 2.4)?.y ?? p[1] - 0.1) + 0.03), f = Math.min(1, t * 3, (q.sec - t) * 2); D.put('光柱', p[0] + Math.sin(a) * l, y, p[2] + Math.cos(a) * l, 0.09, l, [40, 34, 60], 0.75 * f, 0, 1, 0, a, 0.12); const s = a + Math.PI; D.put('光', p[0] + Math.sin(s) * 1.5, p[1] + 0.9, p[2] + Math.cos(s) * 1.5, 0.55, 0.55, [255, 205, 100], 0.9 * f, 0.6, 0); D.put('星', p[0] + Math.sin(s) * 1.5, p[1] + 0.9, p[2] + Math.cos(s) * 1.5, 0.16, 0.16, [255, 236, 150], f, 0.2, 0, t, 0, 0.1); const n = Math.floor(e * 12); if (n > q.n) { q.n = n; this.note(n, p, 0.5); } }
    else if (it.k === '冲') { const a = Math.min(1, t * 4, (q.sec - t) * 2), s = 0.17 * (1 - t / q.sec * 0.5); D.put('涡', p[0], p[1] - 0.02, p[2], s, s, WHITE, a, 0, 1, t * 11, 0, 0.05); }
  }
  /** 大风车：拍一下转得快，慢慢停回平常的样子 */
  pin(dt) { if (!this.boost.size) return; const it = this.items.find((q) => q.k === '转'), G = this.g.world.anims?.spins; this.extraA ||= {}; for (const [i, v] of this.boost) { const n = it.node[i], q = v - dt / it.p.sec; if (q <= 0) { this.boost.delete(i); continue; } this.boost.set(i, q); const e = Math.min(1, q), p = this.at(it, i); if (R() < dt * 5 * e && this.see(p, 40)) this.dots.fly('风', p[0] + rr(-0.8, 0.8), p[1] + rr(0, 1.6), p[2] + rr(-0.5, 0.5), { vx: rr(0.6, 1.6), life: 0.9, s: 0.28, asp: 0.5, a: 0.8 }); if (G) for (const g of G.groups.values()) if (g.items.some((x) => x.name === n || x.name === THREE.PropertyBinding.sanitizeNodeName(n))) { this.extraA[n] = (this.extraA[n] || 0) + dt * e * (it.p.rpm / (g.rpm || 8)); g.t0k = n; } } if (G) for (const g of G.groups.values()) { const x = g.t0k && this.extraA[g.t0k]; if (x && this.see([g.center.x, g.center.y, g.center.z], 130)) { const t = this.g.net.clock() / 1000; g.t = t + x; G.pose(g); } } }
  extra(dt, b, cam) {
    const D = this.dots, t = this.t, net = this.g.net;
    for (const it of this.stand) { const s = it.s[0], o = it.p, L = o.lamp; if ((this.ct = (this.ct || 0) - dt) < 0) { this.ct = 0.25; const inn = (m) => m && Math.abs(m.x - s[0]) < o.area[0] && Math.abs(m.z - s[2]) < o.area[1] && Math.abs(m.y - s[1]) < 1.6; let n = inn(b) ? 1 : 0; for (const q of net.who?.values?.() || []) if (!q.off && inn(q.m)) n++; if (n > this.crowd && this.see(L, 30)) { for (let j = 0; j < n; j++) this.after(j * 0.09, () => this.note(j * 2, L, 0.5)); if (n > 1) this.burst('闪', L, 8 * n, { c: DATA.warm }); } this.crowd = n; } const w = Math.min(1, 0.25 + this.crowd * 0.25); this.ck = (this.ck || 0) + ((this.crowd ? w : 0) - (this.ck || 0)) * Math.min(1, dt * 3); if (this.ck > 0.02 && this.see(L, 34)) { const g = o.g * (0.5 + this.ck * 0.6); D.put('光', L[0], L[1], L[2], g, g, DATA.warm, this.ck * 0.7, 0.85, 0, 0, 0, 0.2); D.put('光', s[0], s[1] + 0.03, s[2], o.pool, o.pool, DATA.warm, this.ck * 0.4, 0.8, 1, 0, 0, 0.03); } }
    for (const it of this.find) { const q = it.s[0], p = this.at(it, 0), d = Math.hypot(q[0] - b.x, q[2] - b.z), inn = d < it.r && Math.abs(q[1] - b.y) < 1.5; if (inn && !this.fin && t - (this.ft || -99) > 12) { this.ft = t; it.snd.forEach((n, j) => this.say(n, p, { delay: j * 0.6 })); D.fly('叹', b.x, b.y + (this.g.me?.top || 1.1) + 0.42, b.z, { life: 1.6, s: 0.2, vy: 0.12, in: 0.05, out: 0.2, pull: 0.3 }); this.burst('闪', p, 12, { c: GOLD }); } this.fin = inn; }
    for (let i = this.beams.length - 1; i >= 0; i--) { const q = this.beams[i], a = Math.min(1, q.until - t); if (a <= 0) this.beams.splice(i, 1); else { D.put('光柱', q.p[0], q.p[1] + q.h, q.p[2], 1.3, q.h, GOLD, 0.6 * a, 0.7); D.put('箭头', q.p[0], q.p[1] + 3.4 + Math.sin(t * 3) * 0.25, q.p[2], 0.5, 0.5, GOLD, a, 0, 0, Math.PI); } }
    if (this.call) { const q = this.call, dx = q.p[0] - b.x, dz = q.p[2] - b.z, d = Math.hypot(dx, dz), a = Math.min(1, q.until - t); if (a <= 0 || d < 7) this.call = null; else { const s = 1.05 + Math.sin(t * 4) * 0.12; D.put('箭头', b.x + (dx / d) * s, b.y + 0.06, b.z + (dz / d) * s, 0.3, 0.3, GOLD, a, 0, 1, 0, Math.atan2(dx, dz), 0.08); } }
    if (this.crown) { if (t > this.crown.until) this.crown = null; else { const f = Math.min(1, this.crown.until - t); for (const q of net.who?.values?.() || []) if (!q.off && q.m) { D.put('光柱', q.m.x, q.m.y + 8, q.m.z, 0.5, 7, [150, 215, 255], 0.55 * f, 0.7); } if (this.crown.who >= 0) D.put('光柱', b.x, b.y + 8, b.z, 0.5, 7, [150, 215, 255], 0.4 * f, 0.7); } }
    if (this.trail) { const q = this.trail, m = this.man(q.who); if (t > q.until || !m) this.trail = null; else if (Math.hypot(m.x - q.x, m.z - q.z) > 0.42 && (m.st === S.GROUND || m.st === 0)) { const l = this.g.col?.down(m.x, m.y + 0.4, m.z, 1.5); q.x = m.x; q.z = m.z; if (l) this.bloom(m.x - Math.sin(m.yaw) * 0.35 + rr(-0.22, 0.22), l.y, m.z - Math.cos(m.yaw) * 0.35 + rr(-0.22, 0.22), Math.max(8, q.until - t)); } }
    const B = this.blooms; for (let i = B.length - 1; i >= 0; i--) { const q = B[i], u = t - q.t0, l = q.until - t; if (l <= 0) { B.splice(i, 1); continue; } if (Math.abs(q.x - cam.x) > 32 || Math.abs(q.z - cam.z) > 32) continue; const s = q.s * Math.min(1, l * 2) * (u < 0.5 ? 1 - Math.pow(1 - u * 2, 2) * Math.cos(u * 14) : 1); D.put('花', q.x, q.y + s * 0.9, q.z, s, s, q.c, 1, 0, 0, Math.sin(t * 1.6 + q.ph) * 0.07); }
  }
  mirror(dt) {
    const b = this.g.body; let m = null, bd = 3.4, dl = 0.5, lf = 0; /* lf：镜子挂得比孩子高，就把镜子里的人抬上来，好照见脸 */ for (const it of this.mirrors) for (const q of it.p.m) { const a = (q[5] * Math.PI) / 180, dx = b.x - q[0], dz = b.z - q[2], f = dx * Math.sin(a) + dz * Math.cos(a), s = Math.abs(dx * Math.cos(a) - dz * Math.sin(a)); if (f < 0.1 || f > 3.4 || s > q[3] / 2 + 1.1 || q[1] - b.y > 3 || q[1] < b.y) continue; const c = this.g.world.camera.position, cf = (c.x - q[0]) * Math.sin(a) + (c.z - q[2]) * Math.cos(a); if (cf < 0.05) continue; const d = f + s; if (d < bd) { bd = d; m = q; dl = it.p.delay; lf = it.p.lift ? Math.max(0, q[1] + q[4] * 0.12 - b.y - (this.g.me?.top || 1.1)) : 0; } }
    if (!m && !this.mir) return; this.mir ||= new TapMirror(this.g, this.T.rt, this.dots.tex); if (m) { this.mir.dl = dl; this.mir.lift = lf; } this.mir.aim(m); this.mir.frame(dt, this.mir.dl ?? 0.5);
  }
  kitButton() { const b = this.btn; if (!b) return; const c = this.g.net.look?.[0], it = this.kits.find((q) => q.p.who === c) || null; if (it !== this.kit) { this.kit = it; b.classList.toggle('on', !!it); if (it) b.textContent = it.t + (this.g.hud.hud.classList.contains('touch') ? '' : '（R）'); } const w = this.t < (this.kitT || 0); if (w !== this.kw) { this.kw = w; b.classList.toggle('wait', w); } }
  dispose() { for (const L of this.loops.values()) L.h?.forEach((h) => h.stop(0)); for (const q of this.once) q[1]?.stop?.(0); if (this.onK) removeEventListener('keydown', this.onK); this.btn?.remove(); this.scope?.dispose(); this.mir?.dispose(); this.dots?.dispose(); const W = this.g?.net?.watch, i = W?.indexOf(this.onW); if (i >= 0) W.splice(i, 1); }
}

// ====================== 五、望远镜：看远处（真镜头拉近）、看星星（自己画的三个星座） ======================
class TapScope {
  constructor(g, h) { this.g = g; this.it = null; this.sky = false; this.n = -1; if (!h) return; const e = (this.el = document.createElement('div')); e.className = 'g-tapscope'; e.innerHTML = '<svg viewBox="0 0 100 100"></svg>'; h.append(e); }
  open(it, p, yaw, pitch = 0) { this.stop(); const c = this.g.cam; this.it = it; this.p = p; this.y0 = c.yaw; this.p0 = c.pitch; this.yaw = yaw; this.pitch = pitch; this.until = performance.now() + (it.p.sec ? 8000 : 25000); this.f = it.p.fov || 18; this.el?.classList.remove('sky'); this.el?.classList.add('on'); }
  stars(it) { const L = DATA.sky; this.n = (this.n + 1) % L.length; const q = L[this.n]; this.it = it; this.sky = true; this.until = performance.now() + 9000; if (!this.el) return; let s = ''; for (let i = 0; i < 46; i++) s += `<circle cx="${(R() * 100).toFixed(1)}" cy="${(R() * 100).toFixed(1)}" r="${rr(0.2, 0.6).toFixed(2)}" fill="#cfd8ff" style="animation-delay:${(-R() * 3).toFixed(1)}s"/>`; q.l.forEach(([a, b], i) => { s += `<line x1="${q.p[a][0]}" y1="${q.p[a][1]}" x2="${q.p[b][0]}" y2="${q.p[b][1]}" style="animation-delay:${(i * 0.12).toFixed(2)}s"/>`; }); q.p.forEach(([x, y], i) => { s += `<circle cx="${x}" cy="${y}" r="1.7" fill="#fff6d0" style="animation-delay:${-i * 0.4}s"/>`; }); this.el.firstChild.innerHTML = s + `<text x="50" y="92">${q.n}</text>`; this.el.classList.add('on', 'sky'); }
  stop() { if (!this.it) return; this.it = null; this.sky = false; this.el?.classList.remove('on'); }
  frame() { if (!this.it) return; if (performance.now() > this.until || this.g.toys?.sit) return this.stop(); if (this.sky) return; const g = this.g, c = g.world.camera, k = 0.45, y = this.yaw + wrapA(g.cam.yaw - this.y0) * k, p = clamp(this.pitch - (g.cam.pitch - this.p0) * k, -0.9, 1); c.position.set(this.p[0] + Math.sin(y) * 0.75, this.p[1], this.p[2] + Math.cos(y) * 0.75); V3.set(c.position.x + Math.sin(y) * Math.cos(p), c.position.y + Math.sin(p), c.position.z + Math.cos(y) * Math.cos(p)); c.lookAt(V3); c.fov = this.f; c.updateProjectionMatrix(); c.updateMatrixWorld(); g.cam.idle = 0; }
  dispose() { this.stop(); this.el?.remove(); }
}

export const tapMod = () => new TapPlay();
