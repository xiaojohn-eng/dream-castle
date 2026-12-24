// 会响的东西：玻璃楼梯、红桥、地板钢琴、雨林玻璃地板、星图（踩的）；三角钢琴、竖琴、大提琴、架子鼓、墙上的乐器、鼓凳（弹的）。
// 底座加一行：this.mods.push(ringMod());   放在 handsMod() 后面（没有手上也能用，只是手里看不见乐器）。
// 踩的：不发消息，每台设备看每个人走到哪，自己算。弹的：发 12 号事件，几个音装一条，带着是什么时候按的；别人那边统一晚一点放，间隔照原样。
// 位置、件名、座位全在 数据/会响.json，由 qa/游戏/会响/做数据.mjs 从互动表做出来，这里一个都不写死。
// 画法：光片全在一张单子里，一次画完；没人弹时一次也不画。
import * as THREE from 'three';
import { S } from './身体.js';
import { evt as xhPack } from './网规.js';
import { hasMotion } from './人物.js';
import DATA from './数据/会响.json';

export const XH_NOTE = 12; // 事件号
export const XH_INST = ['', '钢琴', '竖琴', '大提琴', '鼓', '小号', '铃鼓', '尤克里里', '鼓凳', '划弦']; // 网上传第几个，只能往后加
const PENTA = [0, 2, 4, 7, 9], xhDeg = (root, d) => root + 12 * Math.floor(d / 5) + PENTA[((d % 5) + 5) % 5], TAU = Math.PI * 2, xhNow = () => performance.now(), clamp = (v, a, b) => Math.min(b, Math.max(a, v)), R = Math.random;
const ROOT = { 钢琴: 36, 竖琴: 48, 大提琴: 36 }, DRUM = ['大鼓', '军鼓', '低桶', '闭镲', '吊镲'], STOOL = [0.79, 0.89, 1, 1.19, 1.33], STOP = 31; // 鼓凳五个音也是五声
const TWO = { 0: 4, 2: 5, 4: 3, 5: 4, 7: 5, 9: 3, 11: 3 }; // 跳一下响两个：配哪个音才顺耳（往上几个半音）

// ====================== 一、谁踩到了哪一格（不碰画面，Node 里能单独试） ======================
export class XhCore {
  /** emit(事, 细)：hit 踩到、pass 路过（只亮）、done 楼梯一口气到顶、song 小星星弹完、star 星星踩完、frog 站久了 */
  constructor(D, emit) {
    this.D = D; this.emit = emit; this.P = new Map(); this.t = 0; const s = D.stair, y0 = Math.min(...s.steps.map((q) => q[2])), y1 = Math.max(...s.steps.map((q) => q[2]));
    this.Z = [{ k: '梯', b: [s.c[0] - s.r[1], y0 - 0.4, s.c[1] - s.r[1], s.c[0] + s.r[1], y1 + 0.5, s.c[1] + s.r[1]], n: s.notes.length },
      ...D.bridges.map((q, i) => { const z = q.pts.map((p) => p[2]), y = q.pts.map((p) => p[1]), x = q.pts[0][0]; return { k: '桥', i, q, z0: z[0], dz: (z.at(-1) - z[0]) / (z.length - 1), b: [x - q.w, Math.min(...y) - 0.4, Math.min(...z) - 0.1, x + q.w, Math.max(...y) + 0.5, Math.max(...z) + 0.1], n: q.pts.length }; }),
      this.box('琴', D.floor, [(D.floor.keys[0][0] + D.floor.keys.at(-1)[0]) / 2, D.floor.y, (D.floor.z[0] + D.floor.z[1]) / 2], [D.floor.keys[0][0] - D.floor.keys.at(-1)[0] + D.floor.w, D.floor.z[1] - D.floor.z[0]]), this.box('雨', D.rain, D.rain.c, D.rain.s), this.box('星', D.star, D.star.c, D.star.s), this.box('键', D.piano, D.piano.area.c, D.piano.area.s, 0.16)];
    // 小星星：一样的音连着两个，踩一下就弹两下
    const L = (this.song = []), S2 = D.floor.song; for (let i = 0; i < S2.length; i++) { if (!S2[i]) continue; const l = L.at(-1); if (l && l.m === S2[i] && S2[i - 1] === S2[i] && l.n < 2) l.n++; else L.push({ m: S2[i], n: 1 }); } for (const q of L) q.key = D.floor.keys.findIndex((k) => !k[1] && k[2] === q.m);
    this.at = 0; this.atT = 0; this.sn = 0; this.snT = 0;
  }
  box(k, q, c, s, dy = 0.3) { return { k, q, b: [c[0] - s[0] / 2, c[1] - dy, c[2] - s[1] / 2, c[0] + s[0] / 2, c[1] + dy + 0.05, c[2] + s[1] / 2] }; }
  /** 站在这里是哪一片的第几格。不在就回 -1 */
  cell(z, x, y, w) {
    const b = z.b; if (x < b[0] || x > b[3] || y < b[1] || y > b[4] || w < b[2] || w > b[5]) return -1; const D = this.D;
    if (z.k === '梯') { const s = D.stair, dx = x - s.c[0], dz = w - s.c[1], r = Math.hypot(dx, dz); if (r < s.r[0] || r > s.r[1]) return -1; const a = (Math.atan2(-dz, dx) * 180) / Math.PI; let best = 0.32, n = -1; for (const [a0, wide, h, c0, k] of s.steps) { const d = Math.abs(y - h); if (d >= best) continue; const q = (((a - a0) % 360) + 360) % 360; if (q < wide) { best = d; n = c0 + Math.min(k - 1, Math.floor((q / wide) * k)); } } return n; }
    if (z.k === '桥') { const i = clamp(Math.round((w - z.z0) / z.dz), 0, z.n - 1); return Math.abs(y - z.q.pts[i][1]) < 0.4 ? i : -1; }
    if (z.k === '琴') { const f = D.floor, south = w > (f.z[0] + f.z[1]) / 2; let n = -1, d = 9; f.keys.forEach((k, i) => { if (k[1] && !south) return; const e = Math.abs(x - k[0]); if (e < (k[1] ? 0.09 : f.w / 2 + 0.001) && (k[1] || n < 0) && (k[1] ? true : e < d)) { n = i; d = e; } }); return n; }
    if (z.k === '雨') { const q = D.rain, n = Math.round(q.s[0] / q.cell); return clamp(Math.floor((x - b[0]) / q.cell), 0, n - 1) + n * clamp(Math.floor((w - b[2]) / q.cell), 0, n - 1); }
    if (z.k === '星') { let n = -1, d = 0.36; D.star.pts.forEach((p, i) => { const e = Math.hypot(x - p[0], w - p[1]); if (e < d) { d = e; n = i; } }); return n; }
    const f = (w - b[2]) / (b[5] - b[2]); return Math.round(6 + f * 22); // 踩在三角钢琴的键上：第几个五声音
  }
  /** 每帧每人叫一次。p：{x,y,z}；on 脚踩着地；quiet 这一下别响（刚进来、刚切回来） */
  walk(id, p, on, dt, quiet = false) {
    let s = this.P.get(id); if (!s) this.P.set(id, (s = { z: null, c: -1, air: 0, hit: -9, stay: 0, x: p.x, y: p.y, zz: p.z, run: null, now: null })); s.seen = this.t; s.now = null; if (!on) { s.air += dt; s.stay = 0; return s; }
    const land = s.air > 0.12, far = Math.hypot(p.x - s.x, p.z - s.zz) > 2.5; s.air = 0; s.x = p.x; s.y = p.y; s.zz = p.z; let z = null, c = -1; if (s.z && (c = this.cell(s.z, p.x, p.y, p.z)) >= 0) z = s.z; else for (const q of this.Z) if (q !== s.z && (c = this.cell(q, p.x, p.y, p.z)) >= 0) { z = q; break; }
    if (!z) { if (s.z && s.z.k !== '星') s.run = null; s.z = null; s.c = -1; s.stay = 0; return s; } s.now = { z, c }; const same = z === s.z && c === s.c;
    if (same && !(land && this.t - s.hit > 0.2)) { const was = s.stay; s.stay += dt; if (z.k === '雨') { const f = this.D.rain.frog; if (Math.floor(s.stay / f) > Math.floor(was / f)) this.emit('frog', { id, p }); } return s; }
    const old = z === s.z && !far ? s.c : -1; s.stay = 0; s.z = z; s.c = c; if (quiet) return s;
    if (old >= 0 && (z.k === '梯' || z.k === '桥')) { const d = c - old, n = Math.abs(d); if (n > 1 && n <= 5) for (let i = 1; i < n; i++) this.emit('pass', { id, z, c: old + Math.sign(d) * i }); }
    s.hit = this.t; const e = { id, z, c, land: land && same ? true : land, n: 1, p }; if (z.k === '琴') e.n = this.guide(c); this.emit('hit', e); if (z.k === '梯') this.climb(s, id, c, old, p); if (z.k === '星') this.stars(c, p, id); return s;
  }
  /** 楼梯一口气跑到顶（中间没往回走、没歇超过 4 秒） */
  climb(s, id, c, old, p) { const n = this.D.stair.cells; if (c <= 3 && (!s.run || c < s.run.c)) s.run = { c, n: 1, t: this.t }; else if (s.run) { if (c > s.run.c && c - s.run.c <= 6 && this.t - s.run.t < 4) { s.run.n++; s.run.c = c; s.run.t = this.t; } else if (c < s.run.c - 1 || this.t - s.run.t >= 4) s.run = null; } if (s.run && c >= n - 4 && s.run.n > n * 0.55) { s.run = null; this.emit('done', { id, p }); } void old; }
  /** 踩的是不是下一个该踩的键：是就往前走。踩别的随便，不管 */
  guide(c) { const L = this.song; if (this.t - this.atT > 15) this.at = 0; for (let j = 0; j < 3; j++) { const i = this.at + j; if (i < L.length && L[i].key === c) { this.atT = this.t; this.at = i + 1; const n = L[i].n; if (this.at >= L.length) { this.at = 0; this.emit('song', {}); } return n; } } if (L[0].key === c && this.at < 3) { this.at = 1; this.atT = this.t; return L[0].n; } return 1; }
  next(j = 0) { if (this.t - this.atT > 15) this.at = 0; return this.song[(this.at + j) % this.song.length].key; }
  stars(c, p, id) { if (this.t - this.snT > 20) this.sn = 0; if (c === this.sn) { this.sn++; this.snT = this.t; } else if (c === 0) { this.sn = 1; this.snT = this.t; } if (this.sn >= this.D.star.pts.length) { this.sn = 0; this.emit('star', { p, id }); } }
  tick(dt) { this.t += dt; for (const [k, s] of this.P) if (this.t - s.seen > 1) this.P.delete(k); }
}

// ====================== 二、网上怎么传（也不碰画面） ======================
/** 发：按下的音先攒 0.1 秒，几个装一条。一条：乐器｜第几位（各 4 位）、几点按的（10 毫秒一格）、一到四个音（5 位是第几个音，3 位是比头一个晚几格，25 毫秒一格） */
export class XhOut {
  constructor(send, clock) { this.send = send; this.clock = clock; this.q = []; this.last = -1e9; }
  add(inst, sub, i) { const t = this.clock(), l = this.q.at(-1); if (l && l.inst === inst && l.sub === sub && l.n.length < 4 && ((t - l.t) | 0) <= 175) { l.n.push((i & 31) | (Math.round(((t - l.t) | 0) / 25) << 5)); return; } this.q.push({ inst, sub, t, n: [i & 31] }); }
  tick() { const l = this.q[0]; if (!l) return; const t = this.clock(); if ((((t - l.t) | 0) >= 100 || this.q.length > 1) && Math.abs((t - this.last) | 0) >= 95) { this.q.shift(); this.last = t; this.send(l.inst | (l.sub << 4), Math.floor(l.t / 10) & 255, ...l.n); } if (this.q.length > 8) this.q.splice(0, this.q.length - 8); }
}
/** 收：每个人一份。晚多少照他最近最慢的那几条定，弹着的时候只会变长不会变短，所以间隔不乱 */
export class XhIn {
  constructor() { this.wait = 160; this.lat = []; this.last = -1e9; this.seen = []; }
  /** u：六个字节以内的内容。回 [{inst, sub, i, at 几点放}]；重复的、坏的回 null */
  read(u, clock) {
    if (!u || u.length < 3) return null; const key = [...u].join(), now = Math.floor(clock / 10); this.seen = this.seen.filter((q) => clock - q[1] < 2000 && clock >= q[1]); if (this.seen.some((q) => q[0] === key)) return null; this.seen.push([key, clock]); // 直连和服务器两条路都会到，只算一次
    let age = (((now & 255) - u[1]) & 255) * 10; if (age > 2400) age = 0; const t0 = now * 10 - age, inst = u[0] & 15, sub = u[0] >> 4; if (!XH_INST[inst]) return null; this.lat.push(age); if (this.lat.length > 12) this.lat.shift();
    const want = clamp(Math.max(...this.lat) + 40, 140, 2200); if (want > this.wait || clock - this.last > 1500) this.wait = want; this.last = clock; const out = []; for (let k = 2; k < u.length; k++) out.push({ inst, sub, i: u[k] & 31, at: t0 + (u[k] >> 5) * 25 + this.wait }); return out;
  }
}

// ====================== 三、光片 ======================
const XV = `attribute vec4 iA, iB, iC, iD; uniform float uT; varying vec2 vU; varying vec4 vC; varying vec2 vK;
void main(){ float a = (uT - iA.w) / iB.w; vU = position.xy; vC = vec4(iD.rgb, 0.0); vK = vec2(iD.w, a); if (a < 0.0 || a >= 1.0) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); return; }
 vec4 mv; float k = iD.w; if (k > 4.5) { float t = a * iB.w; vec3 p = iA.xyz + iB.xyz * t - vec3(0.0, 1.2 * t * t, 0.0); mv = viewMatrix * vec4(p, 1.0); mv.xy += position.xy * iC.x * (1.0 - a * 0.5); }
 else { vec3 c = iA.xyz; if (k > 3.5) c += iB.xyz * a * 5.0; float w = mix(iC.w, 1.0, position.y * 0.5 + 0.5); mv = viewMatrix * vec4(c + iB.xyz * position.x * w + iC.xyz * position.y, 1.0); }
 vC.a = smoothstep(0.0, 0.05, a) * (k > 2.5 && k < 3.5 ? sin(3.1416 * a) : pow(1.0 - a, 1.5)); gl_Position = projectionMatrix * mv; vec4 q = projectionMatrix * vec4(mv.xyz * (1.0 - 0.03 / max(length(mv.xyz), 0.3)), 1.0); gl_Position.z = q.z / q.w * gl_Position.w; }`;
const XF = `varying vec2 vU; varying vec4 vC; varying vec2 vK;
void main(){ float k = vK.x, a = 0.0, h = 0.0, r = length(vU);
 if (k < 0.5) { vec2 e = abs(vU); float m = max(e.x, e.y); a = (0.42 + 0.5 * smoothstep(0.45, 0.93, m)) * (1.0 - smoothstep(0.93, 1.0, m)); h = 0.35 * (1.0 - m); }
 else if (k < 1.5) { float R = sqrt(vK.y) * 0.9; a = exp(-pow((r - R) * 11.0, 2.0)) + 0.55 * exp(-pow((r - R * 0.6) * 12.0, 2.0)) + 0.35 * exp(-r * r * 9.0); a *= 1.0 - smoothstep(0.92, 1.0, r); }
 else if (k < 2.5) { float t = atan(vU.x, vU.y), s = 0.55 + 0.30 * cos(t * 5.0); a = smoothstep(s, s - 0.16, r) + 0.35 * exp(-r * r * 4.0); h = 0.4 * (1.0 - r); }
 else if (k < 3.5) { a = exp(-r * r * 7.0) * 0.75; h = 0.5 * exp(-r * r * 26.0); }
 else if (k < 4.5) { float s = vU.x * 0.5 + 0.5; a = pow(s, 2.0) * exp(-pow(vU.y / (0.1 + 0.5 * s), 2.0) * 2.0) * smoothstep(1.0, 0.94, s); h = 0.7 * s; }
 else { a = exp(-r * r * 9.0) + 0.5 * exp(-abs(vU.x) * 16.0 - abs(vU.y) * 3.0) + 0.5 * exp(-abs(vU.y) * 16.0 - abs(vU.x) * 3.0); a *= 1.0 - smoothstep(0.8, 1.0, r); h = 0.5 * exp(-r * r * 30.0); }
 a = clamp(a * vC.a, 0.0, 1.0); if (a < 0.01) discard; gl_FragColor = vec4(mix(vC.rgb, vec3(1.0), h) * a, a * 0.62); }`;
export const XH_SHAPE = { 片: 0, 圈: 1, 星: 2, 点: 3, 流星: 4, 火花: 5 };
class XhLight {
  constructor(scene, n) {
    this.n = n; this.i = 0; this.end = -1; this.t = 0; this.a = new Float32Array(n * 16); for (let k = 0; k < n; k++) { this.a[k * 16 + 3] = 1e9; this.a[k * 16 + 7] = 1; } this.b = new THREE.InstancedInterleavedBuffer(this.a, 16, 1); this.b.setUsage(THREE.DynamicDrawUsage);
    const g = new THREE.InstancedBufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0], 3)); g.setIndex([0, 1, 2, 0, 2, 3]); ['iA', 'iB', 'iC', 'iD'].forEach((k, i) => g.setAttribute(k, new THREE.InterleavedBufferAttribute(this.b, 4, i * 4))); g.instanceCount = n;
    this.U = { uT: { value: 0 } }; this.m = new THREE.Mesh(g, new THREE.ShaderMaterial({ uniforms: this.U, vertexShader: XV, fragmentShader: XF, transparent: true, premultipliedAlpha: true, depthWrite: false, fog: false, side: THREE.DoubleSide })); this.m.name = '会响的光'; this.m.frustumCulled = false; this.m.renderOrder = 6; this.m.visible = false; scene.add(this.m);
  }
  /** 一片光。中心、两条半边、收口、颜色、样子、亮几秒、等几秒 */
  put(c, u, v, taper, col, shape, life, wait = 0) { const t = this.t + wait; this.a.set([c[0], c[1], c[2], t, u[0], u[1], u[2], life, v[0], v[1], v[2], taper, col[0], col[1], col[2], shape], this.i * 16); if (this.b.updateRanges.length > 12) { this.b.clearUpdateRanges(); this.b.addUpdateRange(0, this.a.length); } else this.b.addUpdateRange(this.i * 16, 16); this.b.needsUpdate = true; this.i = (this.i + 1) % this.n; if (t + life > this.end) this.end = t + life; }
  flat(x, y, z, w, d, col, shape, life, wait) { this.put([x, y, z], [w, 0, 0], [0, 0, d], 1, col, shape, life, wait); }
  spark(x, y, z, col, n = 6, v = 1, wait = 0) { for (let i = 0; i < n; i++) { const a = R() * TAU, s = (0.2 + R() * 0.7) * v; this.put([x, y, z], [Math.cos(a) * s, (0.9 + R() * 1.2) * v, Math.sin(a) * s], [0.07 + R() * 0.07, 0, 0], 1, col, 5, 0.7 + R() * 0.6, wait + i * 0.02); } }
  tick(dt) { this.t += dt; this.U.uT.value = this.t; this.m.visible = this.t < this.end; }
  dispose() { this.m.removeFromParent(); this.m.geometry.dispose(); this.m.material.dispose(); }
}

// ====================== 四、屏幕上的大键 ======================
const XCSS = `.xh-p{position:absolute;left:0;right:0;bottom:calc(10px + env(safe-area-inset-bottom));display:none;flex-direction:column;align-items:center;gap:8px;pointer-events:none;z-index:4}.xh-p.on{display:flex}
.xh-top{display:flex;gap:12px}.g-hud .xh-top button{pointer-events:auto;min-width:76px;height:52px;border:0;border-radius:26px;padding:0 18px;background:rgba(255,252,245,.92);color:#4a3a2a;font:700 18px/1 system-ui,"PingFang SC",sans-serif;box-shadow:0 2px 8px rgba(60,40,20,.2);touch-action:none}.g-hud .xh-top button.on{background:#ffd678}
.xh-k{display:flex;flex-wrap:wrap;justify-content:center;gap:8px;pointer-events:auto;touch-action:none;padding:0 8px;max-width:min(860px,100vw);box-sizing:border-box}.xh-k:empty{display:none}
.xh-k i{display:flex;align-items:flex-end;justify-content:center;box-sizing:border-box;width:min(108px,calc((100vw - 90px)/7));height:min(150px,34vh);padding-bottom:12px;border-radius:12px 12px 26px 26px;font:800 24px/1 system-ui,"PingFang SC",sans-serif;color:#fff;text-shadow:0 1px 3px rgba(40,20,10,.55);box-shadow:inset 0 -9px 0 rgba(60,30,20,.14),0 3px 10px rgba(60,40,20,.22);transition:transform .07s,filter .12s}.xh-k i.dn{transform:translateY(5px) scale(.97);filter:brightness(1.22)}
.xh-k.o i{width:min(126px,calc((100vw - 70px)/var(--n)));height:min(126px,calc((100vw - 70px)/var(--n)));border-radius:50%;align-items:center;padding:0}.xh-k.s{gap:0}.xh-k.s i{width:min(56px,calc((100vw - 20px)/12));background:none!important;border-radius:0;box-shadow:none;position:relative}.xh-k.s i:before{content:"";position:absolute;top:0;bottom:0;left:50%;width:5px;margin-left:-2px;border-radius:3px;background:var(--c);box-shadow:0 0 0 1px rgba(255,255,255,.5)}
.xh-p.w{top:calc(8px + env(safe-area-inset-top));bottom:auto;align-items:flex-end;padding-right:calc(100px + env(safe-area-inset-right));box-sizing:border-box}.g-hud .xh-p.w .xh-top{gap:8px}.g-hud .xh-p.w .xh-top button{min-width:58px;height:44px;padding:0 13px;font-size:16px}@media (max-width:560px) and (orientation:portrait){.xh-p.w{top:calc(118px + env(safe-area-inset-top));align-items:center;padding-right:0}}
.xh-hide .g-joy,.xh-hide .g-btns,.xh-hide .g-tip{display:none!important}@media (max-width:560px) and (orientation:portrait){.xh-k:not(.s):not(.o) i{width:calc((100vw - 60px)/4);height:104px}.xh-k.o i{width:calc((100vw - 60px)/3);height:calc((100vw - 60px)/3)}}`;
const BOW = ['#ff7a7a', '#ff9f4d', '#f2bd2e', '#5cc46b', '#45b8d8', '#6f8df5', '#b57af0'];
class XhPanel {
  constructor(hud, on) { this.on = on; if (!document.getElementById('xh-css')) { const s = document.createElement('style'); s.id = 'xh-css'; s.textContent = XCSS; document.head.append(s); } this.hud = hud; const e = (this.el = document.createElement('div')); e.className = 'xh-p'; e.innerHTML = '<div class="xh-top"></div><div class="xh-k"></div>'; hud.append(e); this.top = e.firstChild; this.k = e.lastChild; this.P = new Map();
    const hit = (ev) => { const q = document.elementFromPoint(ev.clientX, ev.clientY)?.closest?.('.xh-k i'); return q && q.parentNode === this.k ? +q.dataset.i : -1; }, go = (ev, dn) => { const i = hit(ev), was = this.P.get(ev.pointerId) ?? -1; if (i === was) return; if (was >= 0) this.lift(was); this.P.set(ev.pointerId, i); if (i >= 0) { this.mark(i, true); this.on.press(i); } void dn; };
    this.k.addEventListener('pointerdown', (ev) => { ev.preventDefault(); ev.stopPropagation(); try { this.k.setPointerCapture(ev.pointerId); } catch { /* 假手指没有号 */ } go(ev, true); }); this.k.addEventListener('pointermove', (ev) => { if (this.P.has(ev.pointerId)) go(ev); }); const up = (ev) => { const i = this.P.get(ev.pointerId); if (i == null) return; this.P.delete(ev.pointerId); if (i >= 0) this.lift(i); }; this.k.addEventListener('pointerup', up); this.k.addEventListener('pointercancel', up); this.k.addEventListener('lostpointercapture', up); }
  lift(i) { this.mark(i, false); this.on.release(i); } mark(i, v) { this.k.children[i]?.classList.toggle('dn', v); }
  /** keys：每个键写什么；kind：'' 长键、o 圆键、s 弦；tops：[[字, 做什么, 亮着吗]]；hide：把跳、扑那些键收起来 */
  show(keys, kind, tops, hide) { this.off(); this.k.className = `xh-k ${kind}`; this.k.style.setProperty('--n', keys.length); this.k.replaceChildren(...keys.map((t, i) => { const e = document.createElement('i'), c = BOW[Math.round((i * 6) / Math.max(1, keys.length - 1))]; e.dataset.i = i; e.style.background = c; e.style.setProperty('--c', c); e.textContent = t; return e; })); this.top.replaceChildren(...tops.map(([t, f, on]) => { const b = document.createElement('button'); b.textContent = t; b.classList.toggle('on', !!on); b.addEventListener('pointerdown', (e) => { e.preventDefault(); e.stopPropagation(); f(); }); return b; })); this.el.classList.add('on'); this.el.classList.toggle('w', !hide && !keys.length); this.hud.parentNode.classList.toggle('xh-hide', !!hide); }
  off() { for (const i of this.P.values()) if (i >= 0) this.lift(i); this.P.clear(); this.el.classList.remove('on'); this.hud.parentNode.classList.remove('xh-hide'); }
}

// ====================== 五、接到游戏里 ======================
/** 小号、尤克里里要能吹出每个音：自己算一小段声音，不用下载 */
function xhSynth(ctx, kind) {
  const sr = 32000, n = Math.round(sr * (kind === '小号' ? 0.5 : 0.9)), b = ctx.createBuffer(1, n, sr), d = b.getChannelData(0), f = 440 * 2 ** ((67 - 69) / 12); let pk = 0;
  for (let i = 0; i < n; i++) { const t = i / sr; let v = 0; if (kind === '小号') { const e = Math.min(1, t / 0.03) * (t > 0.3 ? Math.max(0, 1 - (t - 0.3) / 0.2) : 1), br = 0.55 + 0.45 * Math.min(1, t / 0.06), w = 1 + 0.004 * Math.sin(TAU * 5.5 * t) * Math.min(1, t * 5); for (let h = 1; h <= 9; h++) v += (Math.sin(TAU * f * h * t * w) * br ** h) / h ** 0.9; v *= e; } else for (let h = 1; h <= 8; h++) v += Math.sin(TAU * f * h * t * (1 + 0.0003 * h * h)) * Math.exp(-t * (3.2 + h * 1.6)) * (Math.abs(Math.sin(h * 0.7)) / h) * Math.min(1, t / 0.002) * (i > n - 900 ? (n - i) / 900 : 1); d[i] = v; pk = Math.max(pk, Math.abs(v)); }
  for (let i = 0; i < n; i++) d[i] *= 0.8 / pk; b.head = 0; return b;
}
export function ringMod() { return new Ring12(); }
export class Ring12 {
  constructor(D = DATA) { this.D = D; this.core = new XhCore(D, (k, e) => this.step12(k, e)); this.v = []; this.due = []; this.inn = new Map(); this.mode = null; this.near = null; this.oct = 0; this.hold = new Map(); this.far = new Map(); this.sink = new Float32Array(D.floor.keys.length); this.down = new Set(); this.boun = D.drums.parts.map(() => 0); this.last = {}; this.quietT = 0; this.syn = {}; this.count = { n: 0, t: 0 }; this.stat = { 响: 0, 省: 0, 收: 0, 发: 0, 晚丢: 0 }; this.tune = 0; this.hue = D.hue.map((h) => [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16) / 255)); }
  init(g) {
    this.g = g; g.ring = this; const w = g.world, D = this.D, low = w.tierName === 'low'; this.L = new XhLight(w.scene, low ? 130 : 240); this.G = new THREE.Group(); this.G.name = '会响的临时件'; w.scene.add(this.G);
    // 能单独动的件：趁屋里的包还没到，先请世界别把它们并掉。手机只留一个认有没有，别的用光代替
    const keep = (n) => { w.keepNames?.add(n); w.keepNames?.add(THREE.PropertyBinding.sanitizeNodeName(n)); }; (low ? [D.floor.node[0]] : D.floor.node).forEach(keep); (low ? [D.drums.parts[0].node] : D.drums.node).filter(Boolean).forEach(keep); this.parts = { floor: [], drum: [] }; w.hooks?.push(() => this.bind()); this.bind();
    this.out = new XhOut((...a) => { const u = xhPack(XH_NOTE, ...a); this.stat.发++; g.net.net?.send?.(u); g.net.net?.near?.(u); }, () => g.net.clock());
    const n = g.net; if (n?.evt) { const old = n.evt; n.evt = (s, k, a, u) => (k === XH_NOTE ? this.got(s, u) : old.call(n, s, k, a, u)); }
    this.pan = new XhPanel(g.hud.hud, { press: (i) => this.press(i), release: (i) => this.release(i) }); this.seats(); this.hook();
    // 数字键：弹的时候归琴，不弹时还是表情
    this.kd = (e) => { const m = /^(?:Digit|Numpad)([1-9])$/.exec(e.code); if (!m || !this.mode || !this.pan.k.children.length || e.target?.closest?.('input,textarea')) return; e.stopPropagation(); e.preventDefault(); if (e.repeat || e.type !== 'keydown') { if (e.type === 'keyup') { this.release(+m[1] - 1); this.pan.mark(+m[1] - 1, false); } return; } if (+m[1] <= this.pan.k.children.length) { this.press(+m[1] - 1); this.pan.mark(+m[1] - 1, true); } }; addEventListener('keydown', this.kd, true); addEventListener('keyup', this.kd, true);
    this.hid = () => { this.releaseAll(); this.quietT = xhNow() + 600; if (document.hidden) { this.due.length = 0; this.out.q.length = 0; for (const h of this.far.values()) h.h?.stop?.(0.05); this.far.clear(); } }; addEventListener('blur', this.hid); document.addEventListener('visibilitychange', this.hid); this.quietT = xhNow() + 300;
  }
  // ---------- 座位、互动键 ----------
  seats() {
    const T = this.g.toys; if (!T?.seat) return; const add = (q, k, i, label, cam, act) => { if (T.seats.has(q.no)) return; const y = (q.yaw * Math.PI) / 180, at = new THREE.Vector3(...q.p), q0 = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), y), dy = hasMotion('sit') ? 0 : 0.24; at.y -= dy * q.k; T.seat({ id: q.no, kind: 'seat', xh: { k, i }, label, reach: 1.25, scale: q.k, center: at, far: 1.7, cam, act: () => act, pose: (p, r) => { p.copy(at); r.copy(q0); }, exit: () => [...q.exit, y] }); };
    const D = this.D; D.piano.seats.forEach((q, i) => add(q, 'piano', i, D.piano.tip, { dist: 3.3, pitch: 0.42 }, hasMotion('play_piano') ? 'play_piano' : 'sit')); D.drums.seats.forEach((q, i) => add(q, 'drums', i, D.drums.tip, { dist: 3.6, pitch: 0.36 }, 'sit')); D.stools.seats.forEach((q, i) => add(q, 'stool', i, D.stools.tip, { dist: 4, pitch: 0.34 }, 'sit'));
  }
  hook() {
    const T = this.g.toys, H = this.g.hud; if (!T?.use) return; const use = T.use, play = T.play, tip = H.tip; this.un = () => { T.use = use; T.play = play; H.tip = tip; };
    T.use = (...a) => { if (!this.use12()) use.apply(T, a); }; T.play = (act, ...a) => { if (act === 'grab' && this.held()) { this.drop(); return; } play.call(T, act, ...a); }; H.tip = (t) => tip.call(H, this.tipOf(t));
  }
  held() { const u = this.g.hands?.what?.(); return u && this.kinds && u.kind >= this.D.wall.look && u.kind < this.D.wall.look + 3 ? u : null; }
  mine() { const T = this.g.toys, q = this.near; return q && !this.mode && !T?.sit && (!T?.near || q.d < 0.55) ? q : null; }
  tipOf(t) { const k = this.mode?.k; if (k === 'stool') return '拍鼓（按跳就起来）'; if (k === 'harp') return '哗啦啦'; if (k === 'cello') return '放下'; if (k === 'wall') return this.g.toys?.near ? t : '奏一下'; const q = this.mine(); return q ? q.tip : t; }
  use12() { const k = this.mode?.k; if (k === 'stool') { this.press(0); return true; } if (k === 'harp') { this.gliss(true); return true; } if (k === 'cello') { this.close(); return true; } if (k === 'wall' && !this.g.toys?.near) { this.march(); return true; } const q = this.mine(); if (!q) return false; this.open(q.k); return true; }
  look12() { const H = this.g.hands; if (this.kinds || !H?.look) return; this.kinds = true; const k = this.D.wall.look, mk = { [k]: ['小号', horn], [k + 1]: ['铃鼓', tamb], [k + 2]: ['尤克里里', uke], [k + 3]: ['鼓棒', sticks], [k + 4]: ['琴弓', bow] }; for (const n in mk) if (!H.looks?.has(+n)) H.look(+n, { name: mk[n][0], on: 'hand', make: mk[n][1], r: 0.12, h: 0.08, snd: { take: '抱起' } }); }
  grab(n) { const H = this.g.hands; if (!this.kinds || H.what()) return false; return !!H.take(this.D.wall.look + n); }
  drop() { const H = this.g.hands, u = H?.what?.(), k = this.D.wall.look; if (u && u.kind >= k && u.kind < k + 5) H.drop(); }
  // ---------- 打开、收起 ----------
  open(k, i = 0) {
    if (this.mode) this.close(); const D = this.D, off = ['下来', () => this.leave()]; this.mode = { k, i }; this.oct = 0; this.g.input?.unlock?.(); const keys = ['1', '2', '3', '5', '6', '1̇', '2̇'];
    if (k === 'piano') this.pan.show(keys, '', this.tops(), true); else if (k === 'drums') { this.grab(3); this.pan.show(['咚', '嗒', '嘭', '嚓', '叮'], 'o', [off], true); } else if (k === 'stool') this.pan.show(['咚', '嗒'], 'o', [off], true); else if (k === 'harp') this.pan.show(Array.from({ length: 12 }, () => ''), 's', [['哗啦啦', () => this.gliss(true)], ['走开', () => this.close()]], true); else if (k === 'cello') { this.grab(4); this.pan.show(keys.slice(0, 5), '', [['放下', () => this.close()]], true); }
    else if (k === 'wall') { if (this.g.hands && !this.held() && !this.grab(i)) { this.mode = null; this.g.hud.toast('手里有东西，先放下'); return; } this.tune = 0; this.wallPan(i); this.g.hud.toast('按「互动」一下吹一个音，按住就一直奏，边走边奏！', 3200); }
    this.warm(k === 'piano' ? '钢琴' : k === 'harp' ? '竖琴' : k === 'cello' ? '大提琴' : '鼓'); void D;
  }
  tops() { return [['低', () => { this.oct = Math.max(-1, this.oct - 1); this.pan.show(['1', '2', '3', '5', '6', '1̇', '2̇'], '', this.tops(), true); }, this.oct < 0], ['高', () => { this.oct = Math.min(1, this.oct + 1); this.pan.show(['1', '2', '3', '5', '6', '1̇', '2̇'], '', this.tops(), true); }, this.oct > 0], ['下来', () => this.leave()]]; }
  wallPan(i) { this.mode = { k: 'wall', i }; this.pan.show([], '', [...['小号', '铃鼓', '尤克里里'].map((n, j) => [n, () => { if (j === this.mode?.i) return; this.drop(); if (this.g.hands) this.grab(j); this.wallPan(j); this.march(); }, j === i]), ['放回去', () => this.close()]], false); }
  leave() { const T = this.g.toys; if (T?.sit?.xh) T.leave(); this.close(); }
  close() { this.releaseAll(); if (this.mode && /drums|cello|wall/.test(this.mode.k)) this.drop(); this.mode = null; this.pan.off(); }
  releaseAll() { for (const i of [...this.hold.keys()]) this.release(i); }
  // ---------- 自己弹：马上响，再攒进一条里发出去 ----------
  press(i) {
    const m = this.mode; if (!m || i < 0) return; const D = this.D; if (m.k === 'piano') this.mineNote(1, m.i, clamp(D.piano.idx[m.i] + this.oct * 5 + i, 0, 30)); else if (m.k === 'drums') this.mineNote(4, 0, Math.min(4, i)); else if (m.k === 'stool') this.mineNote(8, m.i, Math.min(1, i)); else if (m.k === 'harp') this.mineNote(2, 0, clamp(i + 3, 0, 30));
    else if (m.k === 'cello') { if (i > 4) return; for (const j of [...this.hold.keys()]) this.release(j, true); const n = i + 5; this.hold.set(i, { n, t: xhNow(), h: this.sound(3, 0, n, null, 0, true) }); this.show(3, 0, n, this.my()); this.out.add(3, 0, n); }
  }
  release(i, slur) { const h = this.hold.get(i); if (!h) return; this.hold.delete(i); h.h?.stop?.(slur ? 0.12 : 0.3); if (!slur) this.out.add(3, 0, STOP); }
  mineNote(inst, sub, i) { this.sound(inst, sub, i, null, 0, true); this.show(inst, sub, i, this.my()); this.out.add(inst, sub, i); this.heard(inst); }
  gliss(me) { const t = xhNow(); if (t - (this.glT || 0) < 450) return; this.glT = t; const up = (this.glUp = !this.glUp); this.mineNote(9, 0, up ? 1 : 0); void me; }
  march() { const m = this.mode; if (m?.k !== 'wall') return; const t = xhNow(); if (t - (this.mT || 0) < 190) return; this.mT = t; const L = this.D.wall.song; let n = L[this.tune++ % L.length]; if (!n) n = L[this.tune++ % L.length]; const d = Math.max(0, PENTA.indexOf(n % 12)) + (Math.floor(n / 12) - 5) * 5; this.mineNote(5 + m.i, 0, clamp(d, 0, 30)); }
  my() { return this.color(this.g.net.look?.[0]); }
  color(c) { return this.hue[(((c | 0) % 8) + 8) % 8]; }
  // ---------- 别人弹的到了 ----------
  got(s, u) { this.stat.收++; if (document.hidden || !this.g.net.who.has(s)) return; let q = this.inn.get(s); if (!q) this.inn.set(s, (q = new XhIn())); const now = this.g.net.clock(), L = q.read(u, now); if (!L) return; for (const e of L) { const wait = (e.at - now) / 1000; if (wait < -0.4) { this.stat.晚丢++; continue; } this.remote(s, e, Math.max(0, wait)); } }
  remote(s, e, wait) {
    const o = this.g.net.who.get(s); if (!o) return; const at = this.spot(e.inst, e.sub, o); this.due.push([this.L.t + wait, () => { this.show(e.inst, e.sub, e.i, this.color(o.c), o); this.heard(e.inst); if (e.inst !== 3) return; const h = this.far.get(s); if (e.i === STOP) { h?.h?.stop?.(0.3); this.far.delete(s); return; } if (h && h.n === e.i) { h.t = xhNow(); return; } h?.h?.stop?.(0.12); this.far.set(s, { n: e.i, t: xhNow(), h: this.sound(3, 0, e.i, at, 0) }); }]); if (this.due.length > 90) this.due.shift(); if (e.inst !== 3) this.sound(e.inst, e.sub, e.i, at, wait);
  }
  spot(inst, sub, o) { const D = this.D, p = inst === 1 ? D.piano.at : inst === 2 || inst === 9 ? D.harp.at : inst === 3 ? D.cello.at : inst === 4 ? D.drums.at : inst === 8 ? D.stools.seats[sub % D.stools.seats.length].p : null; return p ? { x: p[0], y: p[1] + 0.5, z: p[2] } : { x: o.m.x, y: o.m.y + 0.8, z: o.m.z }; }
  // ---------- 出声：全从这里过，同时响的有上限 ----------
  room(ms, fill, me) { const t = xhNow(); this.v = this.v.filter((e) => e > t); const n = this.v.length; if (n >= (me ? 18 : fill ? 8 : 14)) { this.stat.省++; return false; } this.v.push(t + ms); return true; }
  snd() { const s = this.g.sound?.snd; return s && !s.muted && s.vols?.sfx !== 0 ? s : null; }
  tone(inst, m, o = {}) { // o：vol 大小、at 在哪、dur 响几秒、delay、fill 陪衬音、me
    const s = this.snd(); if (!s) return null; if (!s.on) { if (o.me && !o.again && s.ctx) { s.wake?.(); let k = 0; const id = setInterval(() => { if (s.on || ++k > 6) { clearInterval(id); if (s.on) this.tone(inst, m, { ...o, again: true }); } }, 50); } return null; } // 苹果手机第一下：先开声，再补这一声
    const d = o.dur || 0.9; if (o.at && s.dist(o.at) > (o.far || 30)) return null; if (!this.room(((o.delay || 0) + d) * 1000 + 150, o.fill, o.me)) return null; this.stat.响++;
    if (inst === '小号' || inst === '尤克里里') { const b = (this.syn[inst] ||= xhSynth(s.ctx, inst)); return s.fire('会响_' + inst, b, { at: o.at || null, far: o.far || 30, raw: inst === '小号' ? 0.42 : 0.6, vol: o.vol ?? 1, rate: 2 ** ((m - 67) / 12), delay: o.delay }); }
    if (m == null) return s.play(inst, { at: o.at || undefined, vol: o.vol, rate: o.rate || 1, delay: o.delay, jitter: 0, far: o.far }); return s.note(inst, m, { vel: o.vel ?? 0.85, vol: o.vol ?? 1, at: o.at || undefined, dur: o.long ? undefined : d, delay: o.delay, far: o.far || 30 });
  }
  /** 弹的那几样，第几个音变成声 */
  sound(inst, sub, i, at, delay, me = false) {
    const o = { at, delay, me }; if (inst === 1) return this.tone('钢琴', xhDeg(ROOT.钢琴, i), { ...o, dur: 1.8, far: 42 }); if (inst === 2) return this.tone('竖琴', xhDeg(ROOT.竖琴, i), { ...o, dur: 1.4 }); if (inst === 3) return this.tone('大提琴', xhDeg(ROOT.大提琴, i), { ...o, dur: 3, long: true, vol: 0.9 }); if (inst === 4) return this.tone(DRUM[i] || DRUM[0], null, { ...o, dur: [0.7, 0.5, 0.5, 0.2, 1.4][i] || 0.5, vol: [1, 0.85, 1, 0.7, 0.6][i], far: 36 });
    if (inst === 8) return this.tone(i ? '军鼓' : '低桶', null, { ...o, rate: STOOL[sub % 5] * (i ? 1.5 : 1), dur: 0.45, vol: i ? 0.5 : 1 }); if (inst === 9) { for (let k = 0; k < 12; k++) this.tone('竖琴', xhDeg(ROOT.竖琴, 3 + (i ? k : 11 - k)), { ...o, delay: (delay || 0) + k * 0.042, dur: 0.7, vol: 0.75, vel: 0.6 + k * 0.02 }); return null; }
    if (inst === 6) return this.tone('铃鼓', null, { ...o, dur: 0.4 }); return this.tone(XH_INST[inst], xhDeg(60, i), { ...o, dur: inst === 5 ? 0.45 : 0.8 });
  }
  /** 弹的那几样，亮哪里、动哪里 */
  show(inst, sub, i, col, o) {
    const D = this.D, L = this.L; if (i === STOP && inst === 3) return; if (inst === 1) { const a = D.piano.area, m = xhDeg(ROOT.钢琴, i), z = a.c[2] - a.s[1] / 2 + (clamp((m - 21) / 87, 0, 1)) * a.s[1]; L.flat(a.c[0], a.c[1] + 0.012, z, a.s[0] * 0.5, 0.034, col, 0, 0.9); L.spark(a.c[0] + 0.1, a.c[1] + 0.08, z, col, 2, 0.6); }
    else if (inst === 2 || inst === 9) { const p = D.harp.at, n = inst === 9 ? 12 : 1; for (let k = 0; k < n; k++) { const q = inst === 9 ? (i ? k : 11 - k) : i - 3; L.spark(p[0] - 0.25 + q * 0.045, p[1] + 0.7 + q * 0.05, p[2], col, inst === 9 ? 2 : 4, 0.8, k * 0.042); } } else if (inst === 3) L.spark(D.cello.at[0], D.cello.at[1] + 0.8, D.cello.at[2], col, 4, 0.7);
    else if (inst === 4) { const p = D.drums.parts[i]?.p; this.boun[i] = 1; if (p) { L.flat(p[0], p[1] + 0.03, p[2], 0.24, 0.24, col, 1, 0.5); L.spark(p[0], p[1] + 0.05, p[2], col, 3, 0.8); } } else if (inst === 8) { const p = D.stools.seats[sub % D.stools.seats.length].p; L.flat(p[0], p[1] + 0.02, p[2], 0.5, 0.5, col, 1, 0.6); } else { const p = o ? o.m : this.g.view || this.g.body; L.spark(p.x, p.y + 1.0, p.z, col, 4, 1); }
  }
  /** 坐在旁边听的人：弹完了自己鼓掌 */
  heard(inst) { if (inst !== 1) return; this.count.n++; this.count.t = xhNow(); }
  // ---------- 踩的几样 ----------
  step12(k, e) {
    const me = e.id === '我', o = me ? null : this.g.net.who.get(e.id), col = me ? this.my() : this.color(o?.c), at = me || !e.p ? null : { x: e.p.x, y: e.p.y, z: e.p.z }, D = this.D, L = this.L, vol = me ? 1 : 0.8;
    if (k === 'pass') { this.pad(e.z, e.c, col, 0.6); return; }
    if (k === 'done') { D.stair.end.forEach((m, i) => this.tone(D.stair.inst, m, { at, me, vol, delay: 0.25 + i * 0.13, dur: 1.4 })); L.spark(e.p.x, e.p.y + 0.6, e.p.z, col, 14, 1.6, 0.2); if (me) this.g.hud.toast('到顶啦！你弹完了一首《茉莉花》', 3200); return; }
    if (k === 'song') { const y = this.floorY(); D.floor.keys.forEach((q, i) => L.flat(q[0], y + 0.02, q[1] ? (D.floor.z[0] + D.floor.z[1] * 3) / 4 : (D.floor.z[0] + D.floor.z[1]) / 2, q[1] ? 0.08 : D.floor.w * 0.47, q[1] ? 0.3 : 0.66, this.hue[i % 8], 0, 1.4, 0.35 + i * 0.05)); const b = this.g.body, c = this.core.Z.find((q) => q.k === '琴').b; if (Math.hypot(b.x - (c[0] + c[3]) / 2, b.z - (c[2] + c[5]) / 2) < 12 && Math.abs(b.y - D.floor.y) < 2) { this.g.hud.toast('《小星星》弹完啦！', 3000); this.snd()?.play('大得分', { delay: 0.4 }); } return; }
    if (k === 'star') { const c = D.star.c; for (let i = 0; i < 2; i++) L.put([c[0] - 9 + i * 5, c[1] + 11 + i * 2, c[2] - 13], [3.4, -0.9, 0], [0, 0.28, 0], 1, [1, 0.95, 0.75], 4, 1.5, 0.2 + i * 0.5); this.snd()?.play('哇', at ? { at } : {}); if (me) this.g.hud.toast('看天上！流星！', 2600); return; }
    if (k === 'frog') { this.snd()?.play('青蛙', { at: { x: e.p.x + (R() - 0.5) * 3, y: e.p.y - 0.8, z: e.p.z + (R() - 0.5) * 3 }, vol: 1.2 }); L.flat(e.p.x + (R() - 0.5) * 2, e.p.y + 0.02, e.p.z + (R() - 0.5) * 2, 0.5, 0.5, [0.55, 0.95, 0.45], 1, 1); return; }
    const z = e.z, t = this.core.t, g = (this.last[e.id] ||= {}); this.pad(z, e.c, col, 1, e.land);
    if (z.k === '梯') { const [m, v] = D.stair.notes[e.c], main = v > 0.9; if (!main && t - (g.梯 || -9) < 0.045) return; g.梯 = t; this.tone(D.stair.inst, m, { at, me, vol: vol * v * (main ? 1 : 0.9), dur: main ? 1.1 : 0.4, fill: !main }); }
    else if (z.k === '桥') { if (t - (g.桥 ?? -9) < 0.072) return; g.桥 = t; this.tone(z.q.inst, z.q.notes[e.c], { at, me, vol: vol * 0.8, dur: 0.4 }); }
    else if (z.k === '琴') { const m = D.floor.keys[e.c][2]; this.snd()?.play('地板琴踩下', { at: at || undefined, vol: 0.45 }); for (let i = 0; i < e.n; i++) this.tone(D.floor.inst, m, { at, me, vol, dur: 1.3, delay: i * 0.3, far: 36 }); if (e.land) { const m2 = m + (TWO[m % 12] || 12); this.tone(D.floor.inst, m2, { at, me, vol: vol * 0.8, dur: 1.3, far: 36 }); const j = D.floor.keys.findIndex((q) => q[2] === m2 && !q[1]); if (j >= 0) { this.pad(z, j, col, 0.8); this.sink[j] = 1; } } }
    else if (z.k === '雨') { const n = Math.round(D.rain.s[0] / D.rain.cell), v = ((e.c % n) + 2 * Math.floor(e.c / n)) % 18, d = v > 9 ? 18 - v : v; this.tone(D.rain.inst, xhDeg(67, d), { at, me, vol: vol * 0.8, dur: 0.9 }); }
    else if (z.k === '星') this.tone(D.star.inst, D.star.notes[e.c], { at, me, vol, dur: 1 }); else this.tone('钢琴', xhDeg(24, e.c), { at, me, vol: vol * 0.8, dur: 0.9 });
  }
  floorY() { if (this.fy == null || this.fyN !== this.parts.floor.length) { this.fyN = this.parts.floor.length; const c = this.D.floor, h = this.g.col?.down?.(c.keys[0][0], c.y + 0.6, (c.z[0] + c.z[1]) / 2, 1.2); this.fy = h ? Math.max(h.y, this.fyN ? c.y : h.y) : c.y; } return this.fy; }
  /** 亮一格 */
  pad(z, c, col, k = 1, land) {
    const D = this.D, L = this.L; if (z.k === '梯') { const s = D.stair, q = s.steps.find((v) => c >= v[3] && c < v[3] + v[4]), w = q[1] / q[4], a = ((q[0] + (c - q[3] + 0.5) * w) * Math.PI) / 180, r0 = s.r[0] + 0.12, r1 = s.r[1] - 0.18, r = (r0 + r1) / 2, hw = Math.tan(((w / 2) * Math.PI) / 180), C = Math.cos(a), S2 = -Math.sin(a); L.put([s.c[0] + C * r, q[2] + 0.014, s.c[1] + S2 * r], [-S2 * r1 * hw * 0.97, 0, C * r1 * hw * 0.97], [(C * (r1 - r0)) / 2, 0, (S2 * (r1 - r0)) / 2], r0 / r1, this.dim(col, s.glow * k * 1.2), 0, D.stair.notes[c][1] > 0.9 ? 1.3 : 0.85); if (D.stair.notes[c][1] > 0.9 && k === 1) L.spark(s.c[0] + C * r, q[2] + 0.1, s.c[1] + S2 * r, col, 3, 0.8); }
    else if (z.k === '桥') { const p = z.q.pts[c]; L.put([p[0], p[1] + 0.035, p[2]], [z.q.w * 0.75, 0, 0], [0, 0, Math.abs(z.dz) * 0.46], 1, this.dim(col, k), 0, 0.7); }
    else if (z.k === '琴') { const f = D.floor, q = f.keys[c], y = this.floorY() + 0.016, zm = (f.z[0] + f.z[1]) / 2, h = (f.z[1] - f.z[0]) / 2; if (q[1]) L.flat(q[0], y + 0.025, zm + h / 2, 0.095, h * 0.48, this.dim(col, k), 0, 1.1); else L.flat(q[0], y, zm, f.w * 0.48, h * 0.98, this.dim(col, f.glow * k * 1.2), 0, 1.1); L.spark(q[0], y + 0.05, zm, col, land ? 6 : 2, 0.9); }
    else if (z.k === '雨') { const p = [z.b[0] + ((c % 12) + 0.5) * D.rain.cell, D.rain.c[1] + 0.02, z.b[2] + (Math.floor(c / 12) + 0.5) * D.rain.cell], r = D.rain.ripple; L.flat(p[0], p[1], p[2], r, r, this.dim(col, 0.95), 1, 1.5); L.flat(p[0], p[1], p[2], 0.46, 0.46, this.dim(col, 0.6), 0, 0.8); }
    else if (z.k === '星') { const p = D.star.pts[c]; L.flat(p[0], D.star.c[1] + 0.025, p[1], 0.36, 0.36, [1, 0.88, 0.45], 2, 2.6); L.spark(p[0], D.star.c[1] + 0.1, p[1], col, 5, 1); } else { const a = D.piano.area; L.flat(a.c[0], a.c[1] + 0.012, a.c[2] - a.s[1] / 2 + ((c - 6) / 22) * a.s[1], a.s[0] * 0.5, 0.04, col, 0, 0.8); }
  }
  dim(c, k) { return c.map((v) => v * Math.min(1, k)); }
  // ---------- 会动的件；模型还没到时的临时件 ----------
  bind() {
    const M = this.g.world?.movers || []; if (this.nM === M.length) return; this.nM = M.length; const cl = (s) => THREE.PropertyBinding.sanitizeNodeName(s), F = new Map(M.map((m) => [cl(m.o.name).replace(/_身$/, ''), m.o])), take = (n) => { const o = F.get(cl(n || '')); return o ? { o, y: o.position.y, s: (() => { o.updateWorldMatrix(true, false); const e = o.parent.matrixWorld.elements; return Math.hypot(e[4], e[5], e[6]) || 1; })() } : null; };
    this.parts.floor = this.D.floor.node.map(take); this.parts.drum = this.D.drums.parts.map((q) => take(q.node)); if (!this.parts.floor.some(Boolean)) this.parts.floor = []; if (!this.parts.drum.some(Boolean)) this.parts.drum = [];
    for (const o of [this.fake?.floor, this.fake?.drum]) if (o && ((o === this.fake.floor && this.parts.floor.length) || (o === this.fake.drum && this.parts.drum.length))) { o.removeFromParent(); o.traverse((q) => { q.geometry?.dispose(); q.material?.dispose(); }); o.dead = true; }
  }
  /** 琴房新模型还没换上：先摆一副简单的地板钢琴和鼓，模型一到自己收走 */
  stand() {
    const g = this.g, D = this.D, b = g.body, c = [(D.floor.keys[0][0] + D.floor.keys.at(-1)[0]) / 2, (D.floor.z[0] + D.floor.z[1]) / 2], near = Math.abs(b.y - D.floor.y) < 2.5 && Math.hypot(b.x - c[0], b.z - c[1]) < 14, ready = Object.keys(g.world.pk?.groups || {}).some((k) => /^furn_.*PIANO/.test(k)); if (!this.fake) this.fake = {}; const f = this.fake;
    if (near && ready && !f.floor && !this.parts.floor.length) { const y = this.floorY(), geo = new THREE.BoxGeometry(1, 1, 1), m = new THREE.InstancedMesh(geo, new THREE.MeshBasicMaterial(), D.floor.keys.length), C = new THREE.Color(); D.floor.keys.forEach((q, i) => m.setColorAt(i, q[1] ? C.setRGB(0.05, 0.045, 0.06) : C.setRGB(0.78, 0.74, 0.68))); m.frustumCulled = false; m.name = '临时地板钢琴'; this.G.add(m); f.floor = m; f.y = y; this.keys(true); }
    if (near && ready && !f.drum && !this.parts.drum.length) { const G = (f.drum = new THREE.Group()), y = D.drums.at[1], cy = (r1, r2, h, n) => new THREE.CylinderGeometry(r1, r2, h, n); D.drums.parts.forEach((q, i) => { const cym = i > 2, r = cym ? 0.2 : [0.27, 0.18, 0.22][i], h = cym ? 0.02 : [0.3, 0.16, 0.3][i], leg = q.p[1] - y - h, L = [[cy(r, cym ? r * 0.9 : r, h, 24), cym ? 0xd9b24a : 0xb8434e, [0, -h / 2, 0]], [cy(0.012, 0.012, Math.max(0.05, leg), 6), 0x8c8c90, [0, -h - leg / 2, 0]]]; if (!cym) L.push([cy(r * 0.97, r * 0.97, 0.012, 24), 0xf2ead8, [0, 0.004, 0]]); const o = xhMesh(L); o.position.set(...q.p); G.add(o); }); const s = D.drums.seats[0].p, st = xhMesh([[cy(0.17, 0.14, s[1] - y, 20), 0x4a3a34, [s[0], y + (s[1] - y) / 2, s[2]]]]); G.add(st); G.name = '临时架子鼓'; this.G.add(G); }
    for (const o of [f.floor, f.drum]) if (o && !o.dead) o.visible = near;
  }
  keys(all) { const m = this.fake?.floor, D = this.D.floor, M = (this.mm ||= new THREE.Matrix4()); if (!m || m.dead) return; const zm = (D.z[0] + D.z[1]) / 2, h = D.z[1] - D.z[0]; D.keys.forEach((q, i) => { if (!all && !(this.sink[i] > 0.001 || this.was?.[i])) return; const y = this.fake.y - this.sink[i] * D.sink * (q[1] ? 1.4 : 0.8); if (q[1]) M.makeScale(0.17, 0.05, h * 0.5).setPosition(q[0], y + 0.012, zm + h / 4); else M.makeScale(D.w - 0.012, 0.03, h).setPosition(q[0], y - 0.001, zm); m.setMatrixAt(i, M); }); m.instanceMatrix.needsUpdate = true; if (all) m.instanceColor.needsUpdate = true; }
  move(dt) {
    let on = false; const D = this.D; for (let i = 0; i < this.sink.length; i++) { const w = this.down.has(i) ? 1 : 0, s = this.sink[i]; if (!w && s < 0.002) { if (s) { this.sink[i] = 0; on = true; } continue; } on = true; this.sink[i] = s + (w - s) * (1 - Math.exp(-dt * (w ? 38 : 13))); const p = this.parts.floor[i]; if (p) p.o.position.y = p.y - (this.sink[i] * D.floor.sink) / p.s; } if (on) { this.keys(); this.was = this.sink.map((v) => v > 0.001); }
    for (let i = 0; i < this.boun.length; i++) { const b = this.boun[i]; if (!b) continue; const n = (this.boun[i] = b < 0.02 ? 0 : b * Math.exp(-dt * 7)), y = Math.sin(n * 14) * n * D.drums.bounce * (i > 2 ? 1 : 0.4), p = this.parts.drum[i], f = !p && this.fake?.drum?.children[i]; if (p) p.o.position.y = p.y + y / p.s; else if (f && !this.fake.drum.dead) f.position.y = D.drums.parts[i].p[1] + y; }
  }
  /** 走近了先把声音下好，第一脚就不迟 */
  warm(n) { const s = this.g.sound?.snd; if (!s?.on || (this.wm ||= new Set()).has(n)) return; this.wm.add(n); s.load(n === '鼓' ? '乐器' : n, true); }
  // ---------- 底座每帧叫 ----------
  input(I, inp) {
    const T = this.g.toys; if (this.mode && T?.sit?.xh && inp.jump) { inp.jump = false; this.leave(); } if (this.mode?.k === 'wall' && I.k?.has?.('use') && !T?.near && xhNow() - (this.mT || 0) > 290) this.march(); // 按住就一直奏
  }
  view(m) { const k = this.mode?.k; if (k === 'cello' && this.hold.size && !m.act) m.act = 'push'; }
  event(k) { const b = this.g.body, p = this.D.drums.at; if ((k === 'bonk' || k === 'wall') && Math.hypot(b.x - p[0], b.z - p[2]) < 1.3 && Math.abs(b.y - p[1]) < 1.6) this.mineNote(4, 0, 4); } // 用头撞镲片
  frame(dt) {
    const g = this.g, b = g.body, v = g.view || b, net = g.net, T = g.toys, t = xhNow(), C = this.core; this.look12(); this.L.tick(dt); C.tick(dt); this.down.clear(); const quiet = t < this.quietT, D = this.D;
    const go = (id, p, on, q) => { const s = C.walk(id, p, on, dt, q); if (s.now?.z.k === '琴') this.down.add(s.now.c); };
    go('我', b, b.ground && (b.st === S.GROUND || b.st === S.ROLL || b.st === S.SLIDE), quiet);
    for (const o of net?.who?.values?.() || []) { if (o.off || o.drawn === false || !o.m || o.m.y < -50) { this.inn.delete(o.slot); continue; } const m = o.m, fresh = !C.P.has(o.slot); go(o.slot, m, m.st === S.GROUND || m.st === S.ROLL || m.st === S.SLIDE, quiet || fresh); }
    // 坐上来、下去、走开
    const x = T?.sit?.xh; if (x && !(this.mode?.k === x.k && this.mode.i === x.i)) this.open(x.k, x.i); else if (!x && this.mode && /piano|drums|stool/.test(this.mode.k)) this.close(); if (this.mode && /harp|cello/.test(this.mode.k)) { const p = D[this.mode.k].at; if (Math.hypot(b.x - p[0], b.z - p[2]) > 1.9 || T?.sit || b.st === S.HELD || b.st === S.TUMBLE) this.close(); } if (this.mode?.k === 'wall' && g.hands && !this.held()) this.close();
    this.near = null; if (!this.mode && !T?.sit && b.st === S.GROUND) for (const k of ['harp', 'cello', 'wall']) { const q = D[k], d = Math.hypot(b.x - q.at[0], b.z - q.at[2]) / q.r; if (d < 1 && Math.abs(b.y - q.at[1]) < 1.6 && (!this.near || d < this.near.d)) this.near = { k, d, tip: q.tip }; }
    if (this.near) H12(g.hud, this); this.out.tick(); for (let i = this.due.length - 1; i >= 0; i--) if (this.due[i][0] <= this.L.t) this.due.splice(i, 1)[0][1]();
    for (const h of this.hold.values()) if (t - h.t > 1500) { h.t = t; this.out.add(3, 0, h.n); } for (const [s, h] of this.far) if (t - h.t > 4500 || !net.who.has(s) || net.who.get(s).off) { h.h?.stop?.(0.3); this.far.delete(s); }
    this.stand(); this.move(dt);
    if ((this.slow = (this.slow || 0) - dt) < 0) { this.slow = 0.55; this.hint(v); if (this.count.n >= 12 && t - this.count.t > 2200) { this.count.n = 0; const p = D.piano.at; if (T?.sit && !T.sit.xh && Math.hypot(b.x - p[0], b.z - p[2]) < 7 && Math.abs(b.y - p[1]) < 2) T.play('clap', 2.4); } else if (t - this.count.t > 6000) this.count.n = 0; }
  }
  /** 下一个键上轻轻一点光；走近时把声音下好 */
  hint(v) {
    const D = this.D, L = this.L, C = this.core, d = (c) => (Math.abs(v.y - c[1]) < 3 ? Math.hypot(v.x - c[0], v.z - c[2]) : 99), F = [(D.floor.keys[0][0] + D.floor.keys.at(-1)[0]) / 2, D.floor.y, (D.floor.z[0] + D.floor.z[1]) / 2];
    if (d(F) < 7) { const y = this.floorY() + 0.03, z = D.floor.z[0] + 0.3; for (let j = 0; j < 3; j++) { const k = D.floor.keys[C.next(j)], s = [0.2, 0.12, 0.08][j]; if (k) L.flat(k[0], y, z + j * 0.02, s, s, this.dim([1, 0.8, 0.35], [1, 0.6, 0.4][j]), 3, 1.1); } } if (d(D.star.c) < 6) { const p = D.star.pts[C.t - C.snT > 20 ? 0 : C.sn]; if (p) L.flat(p[0], D.star.c[1] + 0.02, p[1], 0.3, 0.3, [1, 0.85, 0.5], 3, 1.1); }
    if (d(F) < 16 || d(D.piano.at) < 14) this.warm(D.floor.inst); if (d(D.harp.at) < 6) this.warm('竖琴'); if (d(D.cello.at) < 6) this.warm('大提琴'); if (d(D.drums.at) < 8 || d(D.stools.seats[0].p) < 9) this.warm('鼓'); if (Math.hypot(v.x - D.stair.c[0], v.z - D.stair.c[1]) < 14 || d(D.rain.c) < 14 || d(D.star.c) < 10) this.warm(D.stair.inst); for (const q of D.bridges) if (d(q.pts[q.pts.length >> 1]) < 22) this.warm(q.inst);
  }
  dispose() { this.close?.(); for (const h of this.far.values()) h.h?.stop?.(0.05); this.un?.(); removeEventListener('keydown', this.kd, true); removeEventListener('keyup', this.kd, true); removeEventListener('blur', this.hid); document.removeEventListener('visibilitychange', this.hid); this.L?.dispose(); this.G?.traverse((o) => { o.geometry?.dispose?.(); o.material?.dispose?.(); }); this.G?.removeFromParent(); this.pan?.el.remove(); }
}
/** 底座这一帧先写过提示了；旁边是我的东西时，换成我的字 */
function H12(hud, r) { const q = r.mine(); if (q && hud.tipT !== q.tip) hud.tip(q.tip); }

// ---------- 手里拿的小样：几个简单形状，一样一次画完 ----------
function xhMesh(list) { const pos = [], col = [], idx = []; for (const [g, c, p, r] of list) { if (r) g.rotateX(r[0]).rotateY(r[1]).rotateZ(r[2]); g.translate(...p); const a = g.attributes.position, b = pos.length / 3, q = new THREE.Color(c), n = g.attributes.normal; for (let i = 0; i < a.count; i++) { pos.push(a.getX(i), a.getY(i), a.getZ(i)); const l = 0.72 + 0.28 * n.getY(i); col.push(q.r * l, q.g * l, q.b * l); } const I = g.index; for (let i = 0; i < I.count; i++) idx.push(b + I.getX(i)); g.dispose(); } const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3)); g.setIndex(idx); const m = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ vertexColors: true })); m.userData.own = true; return m; }
const cyl = (a, b, h, n = 12) => new THREE.CylinderGeometry(a, b, h, n), X90 = [Math.PI / 2, 0, 0];
function horn() { return xhMesh([[cyl(0.012, 0.012, 0.3), 0xe0b040, [0, 0, 0.06], X90], [cyl(0.075, 0.014, 0.12, 18), 0xf0c454, [0, 0, 0.26], X90], [cyl(0.018, 0.012, 0.03), 0xd8d8d8, [0, 0, -0.1], X90], [new THREE.TorusGeometry(0.045, 0.01, 6, 16), 0xe0b040, [0, -0.04, 0.05], [0, Math.PI / 2, 0]]]); }
function tamb() { const L = [[new THREE.TorusGeometry(0.1, 0.018, 8, 22), 0xc98a4b, [0, 0, 0.04]], [new THREE.CircleGeometry(0.098, 20), 0xf4ead6, [0, 0, 0.05]]]; for (let i = 0; i < 6; i++) { const a = (i / 6) * TAU; L.push([cyl(0.022, 0.022, 0.012, 10), 0xe8c860, [Math.cos(a) * 0.104, Math.sin(a) * 0.104, 0.04], X90]); } return xhMesh(L); }
function uke() { return xhMesh([[cyl(0.085, 0.085, 0.05, 18), 0xd08a48, [0, 0, 0.05], X90], [cyl(0.065, 0.065, 0.05, 18), 0xd08a48, [0, 0.1, 0.05], X90], [cyl(0.024, 0.024, 0.055, 12), 0x3a2418, [0, 0.03, 0.05], X90], [new THREE.BoxGeometry(0.03, 0.2, 0.02), 0x6a4028, [0, 0.24, 0.06]], [new THREE.BoxGeometry(0.05, 0.06, 0.022), 0x8a5636, [0, 0.36, 0.06]]]); }
function sticks() { return xhMesh([[cyl(0.007, 0.01, 0.28, 8), 0xe2c08a, [0.02, 0, 0.1], X90], [cyl(0.007, 0.01, 0.28, 8), 0xe2c08a, [-0.03, 0.01, 0.1], [Math.PI / 2, 0.16, 0]]]); }
function bow() { return xhMesh([[cyl(0.006, 0.008, 0.5, 8), 0x8a4b2a, [0, 0.012, 0.16], X90], [new THREE.BoxGeometry(0.01, 0.003, 0.46), 0xf4efe2, [0, -0.008, 0.16]]]); }
