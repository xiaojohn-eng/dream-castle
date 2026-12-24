// 小游戏的底子。地上一个会发光的圈：一个人站进去 → 全家跳出「妈妈想玩『把花园叫醒』」和大按钮「去！」→ 人到齐或 10 秒 → 三二一开始。
// 不用裁判：谁来玩、几点开始、碰到了什么，全看「物件」（服务器先到算谁的，时刻大家一样）和大家共用的钟，所以每台机器自己算，结果一样；半路进来、断网回来，一看就对上。
// 接法（底座加两行，放在最后）：this.mods.push(playMod());  this.mods.push(wakeMod());
//
// 给别的小游戏用（二十行小样在 qa/游戏/小游戏-叫醒花园-说明.md）：init(g) 里 g.play.add({ kind, name, at, r?, min?, max?, begin(r), step?(r, dt), frame?(r, dt), bar?(r), late?(r), end?(r) })
//   kind 1–9 大家约好的号；at 圈心；begin 人数定了才叫，半路进来的人叫的时候已经过了一阵（看 r.time）；bar 回屏幕上那行字；late 回 false 就不让半路加入；spot(r) 回 [x, y, z, 朝向]，半路来的先飘到那儿。
//   r.time 开始了几秒；r.n 开局几个人（大家一样，不会再变）；r.who 现在玩的几号；r.me 我在不在玩；r.rng(盐) r.shuffle(表, 盐) 大家抽到一样的；r.people() 每个人在哪；
//   r.first(i) 第 i 样东西我碰到了（先到算谁的，断网会自己补发）；r.at(i) 它是开始后第几秒被碰到的，没有就是 null；r.set(i, 值, [x,y,z,w]) r.get(i) 后写的算；i 从 0 到 75；
//   r.fly([x,y,z], 朝向, {sec, keep, done}) 飘过去；r.free() 放下来；r.lock = true 先不许走动；r.finish() 这局好了。g.play.bits 画小片片：put 画一帧，toss 撒出去自己落。
import * as THREE from 'three';
import './玩法.css';
import { OP, evt } from './网规.js';
import { S } from './身体.js';

const ID = { CALL: 3000, GO: 3001, NUM: 3002, END: 3003, SEAT: 3008, OWN: 3020 }, PARTY = 17; // 物件号：只能加，别改。17 号事件：撒彩纸
const WAIT = 10000, COUNT = 3000, STAND = 2, KEY = 'castle-玩'; // 最多等几毫秒、三二一多长、在圈里站多久才算（跑过去不算）
const COME = 1, HOST = 2, WATCH = 3; // 一人一格：来玩、是他叫的、只看
const V = () => new THREE.Vector3(), clamp = (v, a, b) => Math.min(b, Math.max(a, v)), ease = (t) => t * t * (3 - 2 * t), R = Math.random, rr = (a, b) => a + (b - a) * R(), GOLD = [1.5, 1.05, 0.35];
const names = (l) => (l.length < 2 ? l[0] || '' : `${l.slice(0, -1).join('、')}和${l.at(-1)}`);

// ---------- 小片片：呼、音符、花瓣、光、星星、蝴蝶、彩纸。自己画一张图，不管多少片，一次画完；没有就不画 ----------
export const TILE = { glow: 0, puff: 1, hu: 2, note: 3, notes: 4, petal: 5, star: 6, fly: 7, paper: 8, strip: 9, leaf: 10, ring: 11, feather: 12 };
function atlas() {
  const T = 128, c = document.createElement('canvas'); c.width = c.height = T * 4; const g = c.getContext('2d'), cell = (i, f) => { g.save(); g.beginPath(); g.rect((i % 4) * T, (i >> 2) * T, T, T); g.clip(); g.translate((i % 4) * T + T / 2, (i >> 2) * T + T / 2); g.fillStyle = '#fff'; g.strokeStyle = '#fff'; f(); g.restore(); }, ball = (x, y, r, a = 1, b = 0) => { const q = g.createRadialGradient(x, y, r * b, x, y, r); q.addColorStop(0, `rgba(255,255,255,${a})`); q.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = q; g.beginPath(); g.arc(x, y, r, 0, 7); g.fill(); };
  cell(0, () => ball(0, 0, 60)); cell(1, () => { for (const [x, y, r] of [[-18, 12, 38], [20, 14, 36], [0, -12, 42], [-30, 20, 26], [32, 20, 26], [0, 14, 42]]) ball(x, y, r, 0.62, 0.25); });
  const word = (s, k) => { g.font = `900 ${k}px "PingFang SC","Microsoft YaHei",sans-serif`; g.textAlign = 'center'; g.textBaseline = 'middle'; g.lineJoin = 'round'; g.lineWidth = 14; g.strokeStyle = '#3d5a86'; g.strokeText(s, 0, 4); g.fillStyle = '#fff'; g.fillText(s, 0, 4); }; cell(2, () => word('呼', 74));
  const note = (x, y, k) => { g.save(); g.translate(x, y); g.scale(k, k); g.beginPath(); g.ellipse(-12, 26, 17, 12, -0.35, 0, 7); g.fill(); g.fillRect(0, -36, 7, 62); g.beginPath(); g.moveTo(3, -36); g.quadraticCurveTo(12, -14, 30, -8); g.quadraticCurveTo(22, -20, 7, -22); g.fill(); g.restore(); }; cell(3, () => note(0, 0, 1.25)); cell(4, () => { for (const x of [-22, 24]) { g.beginPath(); g.ellipse(x - 12, 30, 15, 11, -0.35, 0, 7); g.fill(); g.fillRect(x, -30, 6, 60); } g.beginPath(); g.moveTo(-22, -34); g.lineTo(30, -44); g.lineTo(30, -26); g.lineTo(-22, -16); g.fill(); });
  cell(5, () => { g.beginPath(); g.moveTo(0, 50); g.bezierCurveTo(-52, 10, -34, -50, 0, -38); g.bezierCurveTo(34, -50, 52, 10, 0, 50); g.fill(); }); cell(6, () => { ball(0, 0, 60, 0.35); g.fillStyle = '#fff'; g.beginPath(); for (let i = 0; i < 10; i++) { const a = (i * Math.PI) / 5 - Math.PI / 2, r = i % 2 ? 22 : 50; g.lineTo(Math.cos(a) * r, Math.sin(a) * r); } g.closePath(); g.lineJoin = 'round'; g.lineWidth = 8; g.fill(); g.stroke(); });
  cell(7, () => { for (const s of [-1, 1]) { g.beginPath(); g.ellipse(s * 28, -16, 27, 24, s * 0.5, 0, 7); g.ellipse(s * 22, 24, 19, 18, -s * 0.4, 0, 7); g.fill(); } g.fillStyle = '#5a4638'; g.beginPath(); g.ellipse(0, 4, 5, 32, 0, 0, 7); g.fill(); }); cell(8, () => g.fillRect(-34, -24, 68, 48)); cell(9, () => { g.lineWidth = 17; g.lineCap = 'round'; g.beginPath(); g.moveTo(-10, -46); g.bezierCurveTo(34, -26, -34, 6, 12, 46); g.stroke(); });
  cell(10, () => { g.beginPath(); g.moveTo(0, 48); g.quadraticCurveTo(-40, 0, 0, -48); g.quadraticCurveTo(40, 0, 0, 48); g.fill(); }); cell(11, () => { g.lineWidth = 9; g.beginPath(); g.arc(0, 0, 48, 0, 7); g.stroke(); });
  cell(12, () => { g.beginPath(); g.moveTo(-8, 52); g.bezierCurveTo(-44, 14, -30, -34, 12, -54); g.bezierCurveTo(34, -20, 26, 22, -8, 52); g.fill(); g.globalCompositeOperation = 'destination-out'; g.lineWidth = 3; g.beginPath(); g.moveTo(-6, 44); g.quadraticCurveTo(-6, -4, 10, -44); for (const [x, y, u, v] of [[-7, 20, -28, 8], [-5, 0, -26, -14], [-6, 24, 16, 10], [-3, 2, 22, -10]]) { g.moveTo(x, y); g.lineTo(u, v); } g.stroke(); g.globalCompositeOperation = 'source-over'; });
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 2; return t;
}
const MAX = 420;
export class Bits {
  constructor(g) {
    this.g = g; this.L = []; this.P = []; this.a = new Float32Array(MAX * 12); this.b = new THREE.InstancedInterleavedBuffer(this.a, 12, 1); this.b.setUsage(THREE.DynamicDrawUsage); const q = new THREE.InstancedBufferGeometry(); q.setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0], 3)); q.setIndex([0, 1, 2, 0, 2, 3]); ['iA', 'iB', 'iC'].forEach((n, i) => q.setAttribute(n, new THREE.InterleavedBufferAttribute(this.b, 4, i * 4))); q.instanceCount = 0;
    this.m = new THREE.ShaderMaterial({ uniforms: { uMap: { value: atlas() } }, transparent: true, premultipliedAlpha: true, depthWrite: false, fog: false, vertexShader: 'attribute vec4 iA, iB, iC; varying vec2 vUv; varying vec4 vC; varying float vA; void main() { vec4 mv = viewMatrix * vec4(iA.xyz, 1.0); float c = cos(iC.y), s = sin(iC.y); mv.xy += mat2(c, s, -s, c) * (position.xy * vec2(iC.w, 1.0)) * iA.w; gl_Position = projectionMatrix * mv; vUv = (vec2(mod(iC.x, 4.0), 3.0 - floor(iC.x * 0.25 + 0.01)) + position.xy * 0.48 + 0.5) * 0.25; vC = iB; vC.a *= smoothstep(0.35, 1.1, -mv.z); vA = iC.z; }', fragmentShader: 'uniform sampler2D uMap; varying vec2 vUv; varying vec4 vC; varying float vA; void main() { vec4 s = texture2D(uMap, vUv); float a = s.a * vC.a; if (a < 0.01) discard; gl_FragColor = vec4(s.rgb * vC.rgb, 1.0);\n#include <tonemapping_fragment>\n#include <colorspace_fragment>\n gl_FragColor = vec4(gl_FragColor.rgb * a, a * (1.0 - vA)); }' });
    this.o = new THREE.Mesh(q, this.m); this.o.name = '小游戏的小片片'; this.o.frustumCulled = false; this.o.renderOrder = 6; this.o.visible = false; g.world.scene.add(this.o);
  }
  /** 这一帧画一片：哪一格图、在哪、多大、颜色（可以比 1 亮）、多实、几成是光（1 只加亮，0 盖住）、转多少、多扁 */
  put(tile, x, y, z, size, c = [1, 1, 1], a = 1, add = 0, rot = 0, flat = 1) { if (this.L.length < MAX && a > 0.01) this.L.push([x, y, z, size, c[0], c[1], c[2], a, tile, rot, add, flat, 0]); }
  /** 撒一片出去，自己飞、自己落、自己没 */
  toss(tile, x, y, z, vx, vy, vz, size, c, life = 1.2, o = {}) { if (this.P.length >= 240) this.P.shift(); this.P.push({ tile, x, y, z, vx, vy, vz, size, c, life, t: -(o.wait || 0), g: o.g ?? 3, drag: o.drag ?? 1.2, spin: o.spin ?? rr(-4, 4), add: o.add || 0, a: o.a ?? 1, sway: o.sway || 0, flip: o.flip || 0, s: R() * 6.28 }); }
  frame(dt) {
    for (let i = this.P.length - 1; i >= 0; i--) { const p = this.P[i]; if ((p.t += dt) < 0) continue; if (p.t > p.life) { this.P.splice(i, 1); continue; } const k = Math.exp(-p.drag * dt); p.vx *= k; p.vz *= k; p.vy = p.vy * k - p.g * dt; p.x += (p.vx + Math.sin(p.t * 3 + p.s) * p.sway) * dt; p.y += p.vy * dt; p.z += (p.vz + Math.cos(p.t * 2.6 + p.s) * p.sway) * dt; const f = p.t / p.life; this.put(p.tile, p.x, p.y, p.z, p.size * Math.min(1, p.t * 8), p.c, p.a * (1 - ease(clamp((f - 0.65) / 0.35, 0, 1))), p.add, p.s + p.spin * p.t, p.flip ? Math.abs(Math.cos(p.t * p.flip + p.s)) * 0.9 + 0.1 : 1); }
    const L = this.L; this.o.visible = L.length > 0; if (!L.length) return; const c = this.g.world.camera, e = c.matrixWorldInverse.elements; for (const q of L) q[12] = e[2] * q[0] + e[6] * q[1] + e[10] * q[2]; L.sort((x, y) => x[12] - y[12]); for (let i = 0; i < L.length; i++) for (let j = 0; j < 12; j++) this.a[i * 12 + j] = L[i][j]; this.b.clearUpdateRanges(); this.b.addUpdateRange(0, L.length * 12); this.b.needsUpdate = true; this.o.geometry.instanceCount = L.length; L.length = 0;
  }
  dispose() { this.o.removeFromParent(); this.o.geometry.dispose(); this.m.uniforms.uMap.value.dispose(); this.m.dispose(); }
}

// ---------- 地上的圈 ----------
class Ring {
  constructor(g, at, r) { this.at = at; this.r = r; this.k = 0; this.fill = 0; const h = g.col?.down?.(at[0], at[1] + 1.2, at[2], 3), y = (h ? h.y : at[1]) + 0.035; this.y = y; this.u = { uT: { value: 0 }, uFill: { value: 0 }, uK: { value: 0 }, uR: { value: r } };
    this.o = new THREE.Mesh(new THREE.PlaneGeometry(r * 3, r * 3).rotateX(-Math.PI / 2), new THREE.ShaderMaterial({ uniforms: this.u, transparent: true, premultipliedAlpha: true, depthWrite: false, fog: false, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -8, vertexShader: 'varying vec2 vP; void main() { vP = position.xz; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }', fragmentShader: 'uniform float uT, uFill, uK, uR; varying vec2 vP; void main() { float r = length(vP) / uR, an = atan(vP.x, vP.y) / 6.28318 + 0.5, pu = 0.5 + 0.5 * sin(uT * 2.2); float line = smoothstep(0.10, 0.03, abs(r - 1.0)), dots = smoothstep(0.055, 0.03, abs(r - 0.80)) * step(0.45, fract(an * 16.0 + uT * 0.12)), inn = (1.0 - smoothstep(0.0, 1.0, r)) * 0.20 + smoothstep(0.3, 1.0, r) * step(r, 1.0) * 0.22, halo = smoothstep(1.45, 1.0, r) * step(1.0, r) * (0.18 + 0.16 * pu), fil = step(an, uFill) * smoothstep(1.0, 0.97, r) * 0.55; vec3 gold = vec3(1.7, 0.92, 0.16), pale = vec3(1.9, 1.5, 0.75); float a = clamp(line * 0.95 + dots * 0.8 + inn + halo + fil, 0.0, 1.0) * uK; if (a < 0.01) discard; vec3 c = mix(gold, pale, clamp(line * 0.4 + dots + fil * 0.7, 0.0, 1.0)); gl_FragColor = vec4(c, 1.0);\n#include <tonemapping_fragment>\n#include <colorspace_fragment>\n gl_FragColor = vec4(gl_FragColor.rgb * a, a * 0.8); }' })); this.o.position.set(at[0], y, at[2]); this.o.name = '小游戏的圈'; this.o.renderOrder = 2; g.world.scene.add(this.o); }
  dispose() { this.o.removeFromParent(); this.o.geometry.dispose(); this.o.material.dispose(); }
}

// ---------- 一局 ----------
class Round {
  constructor(p, k, c) { this.p = p; this.g = p.g; this.net = p.net; this.k = k; this.id = c.t; this.kt = c; this.t0 = null; this.n = null; this.begun = false; this.lock = false; this.wish = new Map(); this.s = {}; this.count = 9; this.empty = 0; }
  mine(o) { return !!o?.val && ((o.t - this.id) | 0) >= 0; }
  ms() { return this.p.ago(this.t0); } get time() { return this.t0 == null ? -99 : this.ms() / 1000; }
  seat(s) { const o = this.net.objs.get(ID.SEAT + s); return this.mine(o) ? o.val : 0; }
  get slots() { return [this.net.slot, ...this.net.who.keys()].sort((a, b) => a - b); }
  get who() { return this.slots.filter((s) => { const v = this.seat(s); return v === COME || v === HOST; }); }
  get me() { const v = this.p.ans?.id === this.id ? this.p.ans.v : 0; return v === COME || v === HOST; }
  people() { const L = []; for (const s of this.slots) { const o = s === this.net.slot ? null : this.net.who.get(s), m = o ? (o.drawn && !o.off ? o.m : null) : this.g.view || this.g.body; if (m) L.push({ slot: s, me: !o, x: m.x, y: m.y, z: m.z }); } return L; }
  rng(salt = 0) { let a = (Math.imul((this.id ^ 0x5bd1e995) | 0, 0x9e3779b1) + Math.imul(salt + 1, 0x85ebca6b)) | 0; return () => { a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
  shuffle(list, salt = 0) { const L = [...list], f = this.rng(salt); for (let i = L.length - 1; i > 0; i--) { const j = Math.floor(f() * (i + 1)); [L[i], L[j]] = [L[j], L[i]]; } return L; }
  at(i) { const o = this.net.objs.get(ID.OWN + i); return this.mine(o) ? Math.max(0, ((o.t - this.t0) | 0) / 1000) : null; }
  first(i, sec = 6) { if (this.at(i) == null) { this.wish.set(i, sec); this.p.start(ID.OWN + i, sec); } }
  get(i) { const o = this.net.objs.get(ID.OWN + i); return this.mine(o) ? o : null; }
  set(i, v, data) { this.net.objOp(ID.OWN + i, OP.SET, v, data); }
  fly(to, yaw, o) { this.p.fly(to, yaw, o); } free() { this.p.free(); }
  finish() { this.p.start(ID.END, 4); }
}

const LOCK = 60000; // 一样东西最多占一分钟：别人把数写大了也不等
export function playMod() { return new Play(); }
class Play {
  constructor() { this.kinds = new Map(); this.r = null; this.ans = null; this.want = null; this.sent = new Map(); this.f = null; this.t = 0; this.busy = false; }
  init(g) {
    this.g = g; g.play = this; this.net = g.net; this.bits = new Bits(g); try { this.ans = JSON.parse(localStorage.getItem(KEY) || 'null'); } catch { /* 没有就算了 */ } const e = this.net.evt; this.net.evt = (s, k, a, u) => { if (k === PARTY) this.party(this.net.who.get(s)?.m); else e.call(this.net, s, k, a, u); };
    const H = g.hud.hud, mk = (c, h) => { const x = document.createElement('div'); x.className = c; x.innerHTML = h; x.hidden = true; H.append(x); return x; };
    this.card = mk('p-card', '<b></b><button class="p-go">去！</button><button class="p-soft p-look">我看看</button>'); this.bar = mk('p-bar', '<span></span><button class="p-go2">去！</button><button class="p-soft p-clap">鼓掌</button><button class="p-soft p-paper">彩纸</button><button class="p-soft p-quit">不玩了</button>'); this.num = mk('p-num', ''); this.fog = mk('p-fog', ''); const on = (r, c, f) => { r.querySelector(c).onclick = f; };
    on(this.card, '.p-go', () => this.come()); on(this.card, '.p-look', () => this.say(WATCH)); on(this.bar, '.p-go2', () => this.come()); on(this.bar, '.p-clap', () => g.toys?.play?.('clap', 3)); on(this.bar, '.p-paper', () => this.throwPaper()); on(this.bar, '.p-quit', () => { if (this.f) this.free(); if (this.r) this.r.lock = false; this.say(WATCH); });
    this.keys = (e2) => { if (e2.code === 'Enter' && !this.card.hidden && !/INPUT|TEXTAREA/.test(e2.target?.tagName || '')) this.come(); }; addEventListener('keydown', this.keys);
  }
  add(k) { k.r ??= 1.3; k.min ??= 1; k.max ??= 8; this.kinds.set(k.kind, k); k.ring = new Ring(this.g, k.at, k.r + 0.25); return k; }
  snd(n, o) { return this.g.sound?.snd?.play(n, o); }
  ago(t) { return (this.net.clock() - t) | 0; }
  /** 开动一样东西，没看见它动就隔 0.9 秒再说一遍（断网那几秒说的会丢） */
  start(id, val) { const t = performance.now(), o = this.net.objs.get(id); if (t - (this.sent.get(id) ?? -1e9) < 900) return; if (o?.val && this.ago(o.t) < Math.min(o.val * 1000, LOCK)) return; this.sent.set(id, t); this.net.objOp(id, OP.START, val); }
  call() { const c = this.net.objs.get(ID.CALL), k = c?.val ? this.kinds.get(c.val - 20) : null; if (!k) return null; const e = this.net.objs.get(ID.END); return e?.val && ((e.t - c.t) | 0) >= 0 ? null : c; }
  // ---------- 我的回答 ----------
  say(v) { const r = this.r; if (!r) return; this.ans = { id: r.id, v }; try { localStorage.setItem(KEY, JSON.stringify(this.ans)); } catch { /* */ } this.sent.set('格', performance.now()); this.net.objOp(ID.SEAT + this.net.slot, OP.SET, v); }
  come() { const r = this.r, b = this.g.body; if (!r || r.me) return; this.say(COME); this.snd('选中'); this.card.hidden = true; this.g.canvas.focus?.(); const sp = r.k.spot?.(r); if (sp) { this.fly(sp.slice(0, 3), sp[3] ?? Math.PI); return; } /* 半路来的：有的玩法要先站到场边 */ if (Math.hypot(b.x - r.k.at[0], b.z - r.k.at[2]) < 3.5 && Math.abs(b.y - r.k.ring.y) < 1 && !this.g.toys?.sit) return; /* 本来就在旁边：不用飘，牵着的手也不松 */ const a = this.net.slot * (Math.PI / 4); this.fly([r.k.at[0] + Math.sin(a) * 0.95, r.k.ring.y, r.k.at[2] + Math.cos(a) * 0.95], Math.PI); }
  throwPaper() { const t = performance.now(); if (t - (this.pt || 0) < 1200) return; this.pt = t; this.net.net?.send(evt(PARTY, 1)); this.party(this.g.view || this.g.body); }
  /** 谁撒了一把彩纸 */
  party(m) { if (!m || m.y < -50) return; this.snd('彩纸炮', { at: { x: m.x, y: m.y + 1, z: m.z }, vol: 0.7 }); const C = [[1.5, 0.35, 0.4], [1.5, 1.1, 0.25], [0.4, 1.1, 0.5], [0.35, 0.75, 1.5], [1.2, 0.5, 1.3]]; for (let i = 0; i < 34; i++) { const a = R() * 6.28, o = rr(0.4, 2.6); this.bits.toss(R() < 0.7 ? TILE.paper : TILE.strip, m.x, m.y + 1.4, m.z, Math.cos(a) * o, rr(2.5, 5.5), Math.sin(a) * o, rr(0.05, 0.1), C[i % 5], rr(2, 3.2), { g: 3.4, drag: 1.7, sway: 0.7, flip: rr(3, 7) }); } }
  // ---------- 飘 ----------
  /** 飘到一个地方。先下车、松手；屋外走一道弧；中间有墙（在屋里）就先蒙一层白云，再从上面轻轻落下来，不穿墙 */
  fly(to, yaw = Math.PI, o = {}) {
    const g = this.g, b = g.body, T = g.toys, H = this.net.hold, t = performance.now(), a = [(g.view || b).x, (g.view || b).y, (g.view || b).z]; if (H?.links) { H.links.letGo?.(H.t ?? t); H.links.off?.(H.t ?? t); } if (T) { if (T.sit) T.leave(); T.want = null; T.emote = null; } try { g.map?.stop?.(); } catch { /* 图纸还没读好，没有虚线可擦：照样飘过去 */ }
    const d = Math.hypot(to[0] - a[0], to[2] - a[2]), h = o.h ?? clamp(d * 0.28, 1, 10), f = (this.f = { a, to, yaw, y0: b.yaw, h, T: o.sec ?? clamp(0.9 + d * 0.045, 1.1, 4), t: 0, keep: !!o.keep, done: o.done, there: false }); this.grab();
    if (!o.sec) { let ok = false; if (d < 75) for (const up of [h, h + 5, h + 11]) { f.h = up; if ((ok = this.clear(f))) break; } if (!ok) f.fog = 0.0001; }
  }
  /** 这道弧上有没有墙：一段一段连着探，薄墙也漏不掉 */
  clear(f) { const c = this.g.col, a = new THREE.Vector3(), b = new THREE.Vector3(), n = 30; const [x, y, z] = this.arc(f, 0.06); a.set(x, y + 0.7, z); if (c.ray?.(a.clone().setY(f.a[1] + 0.7), new THREE.Vector3(0, 1, 0), f.h * 0.9 + 1, true) < Math.min(2.2, f.h * 0.9)) return false; for (let i = 3; i <= n - 2; i++) { const [X, Y, Z] = this.arc(f, i / n); b.set(X, Y + 0.7, Z); if (c.deepest(X, Y + 0.7, Z, 0.3)) return false; const d = b.clone().sub(a), l = d.length(); if (l > 0.01 && c.ray?.(a, d.divideScalar(l), l) < l - 0.02) return false; a.copy(b); } return true; }
  arc(f, p) { const e = ease(p); return [f.a[0] + (f.to[0] - f.a[0]) * e, f.a[1] + (f.to[1] - f.a[1]) * e + f.h * 4 * e * (1 - e), f.a[2] + (f.to[2] - f.a[2]) * e]; }
  grab() { const b = this.g.body; if (b.st !== S.HELD) b.set(S.HELD); b.vx = b.vy = b.vz = 0; b.ground = false; b.rail = b.plat = b.water = null; b.stepOff = 0; }
  /** 放下来，自己站好 */
  free() { const f = this.f, b = this.g.body; if (!f) return; this.f = null; this.fog.classList.remove('on'); const at = f.there ? [f.to[0], f.to[1], f.to[2]] : [b.x, b.y, b.z]; b.place(at[0], at[1] + 0.02, at[2], b.yaw); }
  flying(m, dt) {
    const f = this.f, b = this.g.body, g = this.g; this.grab(); dt = Math.min(dt, 0.1); let p = f.a;
    if (f.fog) { this.fog.hidden = false; f.fog += dt; if (f.fog < 0.4) { this.fog.classList.add('on'); } else { const up = Math.min(5, (g.col.ray?.(new THREE.Vector3(f.to[0], f.to[1] + 1, f.to[2]), new THREE.Vector3(0, 1, 0), 6, true) ?? 6) - 0.5); f.a = p = [f.to[0], f.to[1] + Math.max(1, up), f.to[2]]; f.h = 0; f.T = 1.7; f.t = 0; f.fog = 0; b.yaw = f.yaw; g.cam.snap(b, f.yaw); this.net.cut?.(); this.fog.classList.remove('on'); } }
    else if (!f.there) { f.t += dt; const k = clamp(f.t / f.T, 0, 1); p = this.arc(f, k); b.yaw = f.y0 + Math.atan2(Math.sin(f.yaw - f.y0), Math.cos(f.yaw - f.y0)) * ease(clamp(k * 1.6 - 0.6, 0, 1)); if (k >= 1) { f.there = true; f.done?.(); if (!f.keep) { this.free(); Object.assign(m, { x: f.to[0], y: f.to[1], z: f.to[2], yaw: b.yaw, st: b.st }); return; } } }
    else p = f.to; if (f !== this.f) return; b.x = b.px = p[0]; b.y = b.py = p[1]; b.z = b.pz = p[2]; b.pyaw = b.yaw; Object.assign(m, { x: p[0], y: p[1], z: p[2], yaw: b.yaw, vx: 0, vy: f.there ? 0 : -2, vz: 0, st: S.HELD, act: f.there ? null : 'fall', q: null, scale: 1 });
  }
  input(I, inp) { if (this.f || this.r?.lock) { inp.x = inp.z = 0; inp.jump = inp.dive = inp.roll = inp.jumpHeld = false; } }
  view(m, dt = 0.016) { if (this.f) this.flying(m, dt); }
  event(k) { if (k === 'rescue') this.f = null; }
  // ---------- 每帧：先看大家共用的状态，再决定自己画什么 ----------
  frame(dt) {
    const g = this.g, on = this.net.on; this.t += dt; if (this.was !== undefined && this.was !== on && !on) for (const id of [...this.net.objs.keys()]) if (id >= 3000 && id < 3100) this.net.objs.delete(id); /* 联网断定了、自己玩：钟换了，旧的一局作废 */ this.was = on;
    const c = this.call(); if (this.r && (!c || c.t !== this.r.id)) this.close(); if (c && !this.r && !(this.dead === c.t)) { this.r = new Round(this, this.kinds.get(c.val - 20), c); const w = this.want; if ((w && performance.now() - w.t < 5000 && w.k === c.val - 20) || this.r.k.ring.fill > 0.25) this.say(HOST); /* 两个人一起站进来：都算叫的人 */ this.want = null; }
    if (this.r) this.run(this.r, dt); this.rings(dt); this.paint(); this.bits.frame(dt); if (this.fog && !this.fog.hidden && !this.fog.classList.contains('on') && !this.f?.fog && (this.fogT = (this.fogT || 0) + dt) > 0.5) { this.fog.hidden = true; this.fogT = 0; }
  }
  run(r, dt) {
    const s = this.net.slot, v = this.ans?.id === r.id ? this.ans.v : 0, t = performance.now(), wait = this.ago(r.id), who = r.who; if (r.seat(s) !== v && t - (this.sent.get('格') || 0) > 900) { this.sent.set('格', t); this.net.objOp(ID.SEAT + s, OP.SET, v); } // 换了座位、断过网：把我的回答再说一遍；上一个坐这儿的人留下的，擦掉
    const go = this.net.objs.get(ID.GO), early = r.mine(go) ? (go.t - r.id) | 0 : WAIT; r.t0 = r.id + Math.min(early, WAIT) + COUNT; const T = r.time; if (T < -3) { const all = r.slots.every((q) => r.seat(q) || this.net.who.get(q)?.off); if (all && who.length >= r.k.min) this.start(ID.GO, 8); }
    if (T >= -3 && T < 0) { const n = Math.ceil(-T); if (n !== r.count) { r.count = n; if (r.me || n === 3) this.snd('倒数'); this.pop(String(n)); } }
    if (T >= 0 && r.count) { if (r.count < 9 && r.me) { this.pop('开始！'); this.snd('开始'); } r.count = 0; }
    if (who.length || wait < 1500) r.empty = 0; else if ((r.empty += dt) > 1.5) { if (T > -3) this.start(ID.END, 4); this.dead = r.id; this.close(); return; } // 一个玩的人都没有了：这局就散
    if (T < 0) return; if (r.n == null) { const o = this.net.objs.get(ID.NUM); if (r.mine(o)) r.n = clamp(o.val - 2, 0, 8); /* 这个数谁都能写 */ else { const i = who.indexOf(s); if (i >= 0 && T > i * 0.3) this.start(ID.NUM, Math.min(8, who.length) + 2); return; } }
    if (!r.begun) { if (r.n < r.k.min) { if (r.me) g_toast(this.g, '再来一个人就能玩啦'); r.finish(); this.dead = r.id; this.close(); return; } /* 还没开始：当场散，不等「散场」那声传回来 */ r.begun = true; r.k.begin(r); }
    for (const [i, sec] of r.wish) if (r.at(i) != null) r.wish.delete(i); else this.start(ID.OWN + i, sec); r.k.step?.(r, dt); if (this.r === r) r.k.frame?.(r, dt);
  }
  close() { const r = this.r; this.r = null; if (!r) return; if (r.lock && this.f) this.free(); r.lock = false; if (r.begun) r.k.end?.(r); this.num.hidden = true; for (const k of this.kinds.values()) k.ring.out = false; }
  pop(t) { const e = this.num; e.textContent = t; e.hidden = false; e.classList.remove('go'); void e.offsetWidth; e.classList.add('go'); clearTimeout(this.nT); this.nT = setTimeout(() => { e.hidden = true; }, 950); }
  rings(dt) {
    const g = this.g, b = g.body, cam = g.world.camera.position; for (const k of this.kinds.values()) {
      const q = k.ring, d = Math.hypot(b.x - k.at[0], b.z - k.at[2]), inn = d < k.r && Math.abs(b.y - q.y) < 0.6, mine = this.r?.k === k, idle = !this.r; if (d > k.r + 0.5) q.out = true; const old = this.net.objs.get(ID.CALL), ok = idle && inn && q.out !== false && b.st === S.GROUND && !this.f && !g.toys?.sit && !g.mods?.[0]?.lesson /* 还在学跑学跳的不算 */ && !(old?.val && this.ago(old.t) < Math.min(old.val * 1000, LOCK));
      q.fill = clamp(q.fill + (ok ? dt / STAND : -dt * 3), 0, 1); if (ok && q.fill >= 1 && !(this.want && performance.now() - this.want.t < 1500)) { this.want = { k: k.kind, t: performance.now() }; this.start(ID.CALL, 20 + k.kind); this.snd('叮咚'); }
      const far = Math.hypot(cam.x - k.at[0], cam.z - k.at[2]), want = (idle || (mine && this.r.time < 0)) && far < 70 ? 1 : 0; q.k += (want - q.k) * (1 - Math.exp(-dt * 5)); q.o.visible = q.k > 0.02; q.u.uK.value = q.k; q.u.uT.value = this.t; q.u.uFill.value = mine && this.r.time < 0 ? 1 : q.fill; if (q.k > 0.05 && far < 45) this.bits.put(TILE.star, k.at[0], q.y + 1.75 + Math.sin(this.t * 1.8) * 0.12, k.at[2], 0.26, GOLD, q.k * clamp((d - 0.8) / 1.5, 0, 1), 0, Math.sin(this.t * 1.1) * 0.25);
      if (idle && d < 5 && !q.told && !g.mods?.[0]?.lesson && b.st === S.GROUND && !g.mods?.[0]?.hold) { q.told = true; g_toast(g, `站进圈里，一起${k.name}`, 3200); }
    }
  }
  // ---------- 屏幕上的字和按钮 ----------
  paint() {
    const r = this.r, up = this.g.mods?.[0]?.hold, T = r ? r.time : 0, said = r && this.ans?.id === r.id && this.ans.v, nick = (s) => this.net.nick(s), ask = !!r && !said && T < 0 && !up && (this.ago(r.id) > 900 || r.slots.some((s) => r.seat(s) === HOST)), /* 先等知道是谁叫的，再跳出来 */ play = !!r && !ask && !up && r.who.length > 0;
    if (ask) { const H = r.slots.filter((s) => r.seat(s) === HOST).map(nick); this.put(this.card, 'b', `${names(H) || '家里人'}想玩\n「${r.k.name}」`); if (this.card.hidden && this.asked !== r.id) { this.asked = r.id; this.snd('提示'); this.g.input?.unlock?.(); } } if (this.card.hidden === ask) this.card.hidden = !ask;
    if (play) { const open = r.k.late?.(r) !== false; let t; if (T < 0) { const L = r.slots.filter((s) => s !== this.net.slot && !r.seat(s) && !this.net.who.get(s)?.off).map(nick); t = T < -3 && L.length ? `等一等${names(L)}…` : '准备好啦！'; } else t = (r.begun && r.k.bar?.(r)) || r.k.name; this.put(this.bar, 'span', t); for (const [c, show] of [['.p-go2', !r.me && open], ['.p-clap', !r.me], ['.p-paper', !r.me], ['.p-quit', r.me && T >= 0 && !r.lock]]) { const e = this.bar.querySelector(c); if (e.hidden === show) e.hidden = !show; } } if (this.bar.hidden === play) this.bar.hidden = !play;
  }
  put(e, s, t) { const q = e.querySelector(s); if (q.textContent !== t) q.textContent = t; }
  dispose() { removeEventListener('keydown', this.keys); clearTimeout(this.nT); this.close(); for (const k of this.kinds.values()) { k.ring.dispose(); k.dispose?.(); } this.bits.dispose(); for (const e of [this.card, this.bar, this.num, this.fog]) e.remove(); if (this.g.play === this) delete this.g.play; }
}
function g_toast(g, t, ms = 2600) { g.hud.toast(t, ms); }
void V;
