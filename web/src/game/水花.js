// 大喷泉的水柱和各处水花。底座加一行：this.mods.push(splashMod());（放在 Toys 后面）
// 踩灯先冒 0.9 秒泡，再把人顶上去；进水、走水、出水都有水花和水纹。别人的不发消息：看 net.who 里谁在灯上往上冲。
// 画法：水珠一次画完、水柱一次画完、水纹一次画完，一共最多三次；没水花时一次也不画。水珠的路显卡自己算。
import * as THREE from 'three';
import { FEEL } from './手感.js';
import { S, inPoly } from './身体.js';
import TOYS from './数据/toys.json';

const BASIN = 'FTN_FOUNTAIN_BASIN_WATER', WARN = 0.9, UP = FEEL.gravityUp, SOFT = 13.5; // SOFT：从天上落下来最快多少，比摔跟头的 15.5 慢
const TIER = { low: { n: 900, k: 0.42, r: 56 }, mid: { n: 2400, k: 1, r: 88 }, high: { n: 3600, k: 1.4, r: 112 } }; // n 最多几片水珠，k 撒多少，r 几圈水纹
const COLS = 18, R = Math.random, clamp = (v, a, b) => Math.min(b, Math.max(a, v)), rr = (a, b) => a + (b - a) * R();

/** 灯和水面在哪。灯的位置和弹跳用同一份数 */
export class Spots {
  constructor(waters) {
    this.W = (waters || []).map((q) => { const xs = q.poly.map((p) => p[0]), zs = q.poly.map((p) => p[1]); return { q, a: Math.min(...xs), b: Math.max(...xs), c: Math.min(...zs), d: Math.max(...zs) }; });
    this.basin = (waters || []).find((q) => q.node === BASIN); const w = this.basin; this.y = w ? w.y : 0.35;
    this.L = w ? TOYS.pads.filter((p) => inPoly(p[0], p[2], w.poly) && Math.abs(p[1] - w.y) < 0.3).map((p) => ({ x: p[0], z: p[2], lo: p[5], hi: p[6] })) : [];
  }
  /** 这是第几片水；这片水多大（圆的、长的），水纹不许画到外面去 */
  no(x, y, z) { if (this.basin && Math.abs(y - this.y) < 0.2 && this.lamp(x, z, 1) >= 0) return 22; const i = this.W.findIndex((w) => Math.abs(w.q.y - y) < 0.05 && x > w.a - 0.5 && x < w.b + 0.5 && z > w.c - 0.5 && z < w.d + 0.5); return i < 0 ? 23 : Math.min(i, 21); }
  boxes() { const L = this.W.slice(0, 22).map((w) => new THREE.Vector4((w.a + w.b) / 2, (w.c + w.d) / 2, (w.b - w.a) / 2, ((w.d - w.c) / 2) * (w.q === this.basin ? -1 : 1))); while (L.length < 24) L.push(new THREE.Vector4(0, 0, 1e6, 1e6)); const b = this.W.find((w) => w.q === this.basin); if (b) L[22].set((b.a + b.b) / 2, (b.c + b.d) / 2, (b.b - b.a) / 2 + 0.42, -(b.d - b.c) / 2 - 0.42); return L; }
  lamp(x, z, r = 0.85) { for (let i = 0; i < this.L.length; i++) if (Math.abs(this.L[i].x - x) < r && Math.abs(this.L[i].z - z) < r) return i; return -1; }
  water(x, y, z) { let best = null; for (const w of this.W) if (x > w.a && x < w.b && z > w.c && z < w.d && y > w.q.y - 2.6 && (!best || w.q.y > best.y) && y < w.q.y + 40 && inPoly(x, z, w.q.poly)) { if (y < w.q.y + 0.02) return w.q; best = w.q; } return best; }
}

/** 只管自己的身体：站满 0.9 秒就顶上去，落水不翻跟头。不碰画面，能单独试 */
export class Lift8 {
  constructor(g, spots) {
    this.g = g; this.s = spots; this.on = -1; this.t = 0; this.fly = false; const b = g.body, old = b.bounce;
    b.bounce = (q) => { const i = q.y < spots.y + 0.4 ? spots.lamp(q.x, q.z) : -1; if (i < 0) return old ? old(q) : 0; const T = g.toys; if (performance.now() - (T?.jumpAt || 0) >= 260 || !old) return 0; const v = old(q); if (v) this.go(i); return v; }; // 落水前按了跳：马上再弹，一次比一次高；没按：先冒泡
  }
  go(i) { const b = this.g.body, l = this.s.L[i]; b.vx = (l.x - b.x) * 1.1; b.vz = (l.z - b.z) * 1.1; this.fly = true; this.on = -1; this.t = 0; }
  /** 几个人一起踩，水柱更高 */
  crowd() { let n = 0; for (const o of this.g.net?.who?.values?.() || []) if (!o.off && this.s.lamp(o.m.x, o.m.z, 1.1) >= 0 && o.m.y < 10) n++; return n; }
  step(dt) {
    const b = this.g.body; if (b.st === S.HELD) { this.on = -1; this.fly = false; return; }
    if (this.fly) { if (b.ground || b.st === S.SWIM) this.fly = false; else if (b.vy < -SOFT) b.vy = -SOFT; }
    if (!b.water && b.vy < -2) { const w = this.s.water(b.x + b.vx * dt, b.y, b.z + b.vz * dt), y = b.y + (b.vy - FEEL.gravityDown * dt) * dt; if (w && b.y >= w.y + 0.02 && y < w.y + 0.02) { b.water = w; b.ev('splash', -b.vy); } } // 落得快时偶尔一步就穿过 0.3 米深的水，认不出是水就会翻跟头、没水声，所以先认
    const i = b.ground && b.y < this.s.y + 0.4 ? this.s.lamp(b.x, b.z) : -1; if (i < 0 || i !== this.on) { this.on = i; this.t = 0; return; }
    if ((this.t += dt) < WARN) return; const l = this.s.L[i], h = Math.min(l.hi, l.lo + 0.4 * this.crowd()), v = Math.sqrt(2 * UP * h);
    this.go(i); if (this.g.toys) this.g.toys.pc = h; b.vy = v; b.ground = false; b.coy = 0; b.buf = 0; b.plat = null; b.set(S.AIR); b.cut = false; b.ev('boing', v);
  }
}

// ---------- 自己画的图：水珠一张（16 格）、花纹一张 ----------
function drops() {
  const N = 1024, T = N / 4, c = document.createElement('canvas'); c.width = c.height = N; const g = c.getContext('2d');
  // 红 = 多亮，绿 = 反光点；一颗水珠：边亮、中间透、左上一点高光
  const dot = (x, y, r, a = 1) => { const q = g.createRadialGradient(x, y, 0, x, y, r); q.addColorStop(0, `rgba(150,0,0,${a * 0.55})`); q.addColorStop(0.55, `rgba(185,0,0,${a * 0.75})`); q.addColorStop(0.82, `rgba(255,40,0,${a})`); q.addColorStop(1, 'rgba(230,0,0,0)'); g.fillStyle = q; g.beginPath(); g.arc(x, y, r, 0, 7); g.fill(); if (r > 3) { const h = g.createRadialGradient(x - r * 0.3, y - r * 0.35, 0, x - r * 0.3, y - r * 0.35, r * 0.34); h.addColorStop(0, `rgba(255,255,0,${a})`); h.addColorStop(1, 'rgba(255,255,0,0)'); g.fillStyle = h; g.beginPath(); g.arc(x - r * 0.3, y - r * 0.35, r * 0.34, 0, 7); g.fill(); } };
  const cell = (i, f) => { g.save(); g.beginPath(); g.rect((i % 4) * T, (i >> 2) * T, T, T); g.clip(); g.translate((i % 4) * T + T / 2, (i >> 2) * T + T / 2); f(); g.restore(); };
  const ga = () => (R() + R() + R() - 1.5) / 1.5;
  for (let i = 0; i < 4; i++) cell(i, () => { for (let k = 0; k < 26; k++) dot(ga() * 52, ga() * 52, rr(8, 21), 0.42); for (let k = 0; k < 150; k++) { const q = 1 - R() ** 2; dot(ga() * 112, ga() * 112, rr(1.6, 9) * (0.35 + q * 0.6), rr(0.6, 1)); } }); // 一团碎水
  for (let i = 4; i < 8; i++) cell(i, () => { g.lineCap = 'round'; for (let k = 0; k < 9; k++) { const x = ga() * 46, a = rr(-104, -30), b = rr(20, 104), w = rr(1.5, 8); const q = g.createLinearGradient(0, a, 0, b); q.addColorStop(0, 'rgba(255,60,0,.95)'); q.addColorStop(0.5, 'rgba(205,0,0,.6)'); q.addColorStop(1, 'rgba(200,0,0,0)'); g.strokeStyle = q; g.lineWidth = w; g.beginPath(); g.moveTo(x, a); g.bezierCurveTo(x + ga() * 22, a / 2, x + ga() * 26, b / 2, x + ga() * 18, b); g.stroke(); } for (let k = 0; k < 60; k++) dot(ga() * 74, rr(-112, 80), rr(1.5, 6.5), rr(0.6, 1)); }); // 一缕缕甩出去的水
  for (let i = 8; i < 10; i++) cell(i, () => dot(0, 0, 70)); // 单颗
  for (let i = 10; i < 12; i++) cell(i, () => { const q = g.createRadialGradient(0, 0, 30, 0, 0, 96); q.addColorStop(0, 'rgba(200,0,0,.10)'); q.addColorStop(0.72, 'rgba(210,0,0,.22)'); q.addColorStop(0.9, 'rgba(255,90,0,.95)'); q.addColorStop(1, 'rgba(255,0,0,0)'); g.fillStyle = q; g.beginPath(); g.arc(0, 0, 96, 0, 7); g.fill(); g.fillStyle = 'rgba(255,255,0,.95)'; g.beginPath(); g.ellipse(-34, -40, 17, 9, -0.75, 0, 7); g.fill(); g.fillStyle = 'rgba(255,120,0,.6)'; g.beginPath(); g.ellipse(36, 42, 11, 5, -0.75, 0, 7); g.fill(); }); // 水泡
  for (let i = 12; i < 16; i++) cell(i, () => { for (let k = 0; k < 40; k++) { const x = ga() * 66, y = ga() * 66, r = rr(18, 46), q = g.createRadialGradient(x, y, 0, x, y, r); q.addColorStop(0, 'rgba(245,0,0,.13)'); q.addColorStop(1, 'rgba(245,0,0,0)'); g.fillStyle = q; g.fillRect(x - r, y - r, r * 2, r * 2); } }); // 水雾
  const t = new THREE.CanvasTexture(c); t.anisotropy = 2; t.colorSpace = THREE.NoColorSpace; return t;
}
function noise() {
  const N = 128, d = new Uint8Array(N * N * 4); for (let ch = 0; ch < 3; ch++) { const A = new Float32Array(N * N); let sum = 0; for (let o = 0, f = 4 << ch, a = 1; o < 4 && f < N; o++, f *= 2, a *= 0.55) { sum += a; const G = Float32Array.from({ length: f * f }, R); for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) { const u = (x / N) * f, v = (y / N) * f, i = u | 0, j = v | 0, p = u - i, q = v - j, s = p * p * (3 - 2 * p), t = q * q * (3 - 2 * q), I = (i + 1) % f, J = (j + 1) % f; A[y * N + x] += a * ((G[j * f + i] * (1 - s) + G[j * f + I] * s) * (1 - t) + (G[J * f + i] * (1 - s) + G[J * f + I] * s) * t); } } for (let i = 0; i < N * N; i++) d[i * 4 + ch] = clamp((A[i] / sum - 0.5) * 1.75 + 0.5, 0, 1) * 255; } for (let i = 0; i < N * N; i++) d[i * 4 + 3] = 255;
  const t = new THREE.DataTexture(d, N, N); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.magFilter = THREE.LinearFilter; t.minFilter = THREE.LinearMipmapLinearFilter; t.generateMipmaps = true; t.needsUpdate = true; return t;
}
const OUT = 'gl_FragColor = vec4(max(c, 0.0), 1.0);\n#include <tonemapping_fragment>\n#include <colorspace_fragment>\n gl_FragColor = vec4(gl_FragColor.rgb * a, a);'; // 先调色再乘透明度，边上不发黑
const LIT = 'uniform vec3 uSun, uSky, uSunD; uniform float uTime;';
const DROP_V = `${LIT} attribute vec4 iP, iV, iS, iG; varying vec2 vUv; varying vec4 vK;
void main() { float t = uTime - iP.w, a = t / iV.w; if (t < 0.0 || a >= 1.0) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); return; }
 float k = max(iG.y, 0.15), e = exp(-k * t); vec3 G = vec3(0.0, -iG.x / k, 0.0), vel = (iV.xyz - G) * e + G, p = iP.xyz + (iV.xyz - G) * (1.0 - e) / k + G * t;
 vec4 mv = viewMatrix * vec4(p, 1.0); vec2 vv = (viewMatrix * vec4(vel, 0.0)).xy; float sp = length(vv); vec2 ax = iS.w > 0.0 && sp > 0.05 ? vv / sp : vec2(cos(iS.z * 6.28), sin(iS.z * 6.28));
 float sz = iS.x * mix(0.5, 1.0, smoothstep(0.0, 0.2, a)) * (iS.y > 11.5 ? 1.0 + a * 1.4 : 1.0) * step(iG.z, p.y); mv.xy += (vec2(ax.y, -ax.x) * position.x + ax * position.y * (1.0 + iS.w * min(sp, 9.0) * 0.14)) * sz; gl_Position = projectionMatrix * mv;
 vUv = (vec2(mod(iS.y, 4.0), 3.0 - floor(iS.y * 0.25 + 0.01)) + position.xy * 0.485 + 0.5) * 0.25; vK = vec4(iG.w * (1.0 - smoothstep(0.6, 1.0, a)) * smoothstep(0.7, 2.2, -mv.z), pow(max(dot(normalize(p - cameraPosition), uSunD), 0.0), 5.0), iS.y > 11.5 ? 0.0 : a * 0.45, fract(iS.z * 7.3)); }`;
const DROP_F = `${LIT} uniform sampler2D uMap; varying vec2 vUv; varying vec4 vK;
void main() { vec4 s = texture2D(uMap, vUv); float a = smoothstep(vK.z, vK.z + 0.42, s.a) * vK.x; if (a < 0.012) discard; vec3 c = (uSky * 0.80 + uSun * (0.34 + 0.75 * vK.y)) * mix(vec3(0.50, 0.66, 0.72), vec3(1.0), s.r * s.r) * (0.88 + 0.2 * vK.w) + uSun * s.g * 0.9; ${OUT} }`;
const COL_V = `${LIT} attribute vec4 iA, iB, iC; varying vec3 vN, vW; varying vec4 vQ, vB;
void main() { float an = position.x, h = mix(iC.z, iA.w, position.y), f = h / max(iA.w, 0.02), t = iB.x, sd = iB.w; vec2 d = vec2(cos(an), sin(an));
 float n = sin(an * 2.0 + h * 2.1 - t * 21.0 + sd) * 0.5 + sin(an * 3.0 - h * 3.7 + t * 33.0 + sd * 2.0) * 0.32 + sin(an * 5.0 + h * 7.0 - t * 58.0) * 0.2;
 float r = iB.y * (0.29 + 0.34 * exp(-h * 4.0) + 0.24 * f * f * f) * (1.0 + n * (0.10 + 0.20 * f + 0.25 * iB.z)) * sqrt(max(0.0, 1.0 - pow(f, 9.0))) * (1.0 - 0.45 * iB.z);
 vec2 w = iC.xy * f * f + vec2(sin(h * 1.3 - t * 9.0 + sd), cos(h * 1.1 - t * 8.0)) * 0.05 * f; vec3 p = vec3(iA.x + w.x + d.x * r, iA.y + h, iA.z + w.y + d.y * r);
 vN = vec3(d.x, 0.12, d.y); vW = p; vQ = vec4(an / 6.28318, h, f, t); vB = vec4(iB.z, sd, iC.w, n); gl_Position = iC.w < 0.01 ? vec4(2.0, 2.0, 2.0, 1.0) : projectionMatrix * viewMatrix * vec4(p, 1.0); }`;
const COL_F = `${LIT} uniform sampler2D uNoise; varying vec3 vN, vW; varying vec4 vQ, vB;
void main() { float u = vQ.x, h = vQ.y, t = vQ.w; vec3 V = normalize(cameraPosition - vW); float n1 = texture2D(uNoise, vec2(u * 2.0 + vB.y, h * 0.11 - t * 1.0)).r, n2 = texture2D(uNoise, vec2(u * 3.0 - vB.y, h * 0.23 - t * 2.1)).g, n3 = texture2D(uNoise, vec2(u * 4.0, h * 0.5 - t * 4.4)).b;
 vec3 N = normalize(vN + vec3(n2 - 0.5, (n3 - 0.5) * 0.7, n1 - 0.5) * 1.3); float nv = abs(dot(normalize(vN), V)), rim = pow(1.0 - nv, 2.0), nn = n1 * 0.45 + n2 * 0.35 + n3 * 0.30;
 float foam = smoothstep(0.44, 0.74, nn + vQ.z * vQ.z * 0.20 + exp(-h * 4.0) * 0.22), sp = pow(max(dot(reflect(-V, N), uSunD), 0.0), 46.0), nl = max(dot(N, uSunD), 0.0);
 vec3 c = mix(vec3(0.42, 0.64, 0.70) * (uSky * 0.85 + uSun * 0.22), uSky * 0.86 + uSun * (0.26 + 0.46 * nl), foam) + rim * uSky * 0.30 + sp * uSun * 1.6;
 float a = (mix(0.34, 0.94, foam) + rim * 0.30 + sp) * smoothstep(0.02, 0.42, nv + (n2 - 0.5) * 0.75 + (n3 - 0.5) * 0.4); a *= smoothstep(vB.x * 0.95 - 0.12, vB.x * 0.95 + 0.14, nn); a = clamp(a, 0.0, 1.0) * vB.z * smoothstep(0.5, 1.8, distance(cameraPosition, vW)); if (a < 0.012) discard; ${OUT} }`;
const RIP_V = `${LIT} attribute vec4 iP, iV; varying vec2 vU, vP; varying vec4 vK;
void main() { float t = uTime - iP.w, a = t / iV.x; if (t < 0.0 || a >= 1.0) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); return; } vU = position.xy * iV.y; vK = vec4(a, iV.y, iV.z, iV.w + 0.001); vP = iP.xz + vU; vec4 mv = viewMatrix * vec4(iP.x + vU.x, iP.y, iP.z + vU.y, 1.0); gl_Position = projectionMatrix * mv; vec4 q = projectionMatrix * vec4(mv.xyz * (1.0 - 0.14 / max(length(mv.xyz), 0.5)), 1.0); gl_Position.z = q.z / q.w * gl_Position.w; }`;
const RIP_F = `${LIT} uniform sampler2D uNoise; uniform vec4 uBox[24]; varying vec2 vU, vP; varying vec4 vK;
void main() { vec4 B = uBox[int(vK.w)]; vec2 e = abs(vP - B.xy) / abs(B.zw); if ((B.w < 0.0 ? length(e) : max(e.x, e.y)) > 1.0) discard; float r = length(vU), a, A = vK.x; vec3 c; vec2 q = vU / max(r, 0.001);
 if (vK.z < 1.0) { float d = r - vK.y * 0.94 * (1.0 - (1.0 - A) * (1.0 - A)), w = cos(d * 17.0) * exp(-abs(d) * (d > 0.0 ? 11.0 : 2.4)) * vK.z * (1.0 - A) * (1.0 - A) * smoothstep(vK.y, vK.y * 0.86, r); w *= 0.7 + 0.6 * texture2D(uNoise, vU * 0.21 + vK.w).r; float s = w * dot(q, normalize(uSunD.xz + 0.001)); c = s + w * 0.25 > 0.0 ? uSky * 0.95 + uSun * 0.5 : vec3(0.02, 0.06, 0.07); a = clamp(abs(s) * 1.1 + abs(w) * 0.35, 0.0, 0.85); }
 else if (vK.z > 2.5) { float k = r / vK.y, n = texture2D(uNoise, vP * 0.33 + uTime * vec2(0.05, 0.03)).r, s = sin(3.14159 * A); c = vec3(1.55, 0.98, 0.34); a = exp(-k * k * 5.0) * (0.45 + 0.75 * n) * 0.85 * s * s * (1.0 - smoothstep(0.75, 1.0, k)); }
 else { float k = r / vK.y, n = texture2D(uNoise, vU * 0.42 + vK.w).r, m = texture2D(uNoise, vU * 0.95 - vK.w).g, l = 1.0 - abs(n * 2.0 - 1.0), th = mix(0.44, 1.05, A); a = smoothstep(th, th + 0.20, l * 0.62 + m * 0.55 - k * k * 0.32) * (1.0 - smoothstep(0.72, 1.0, k + (m - 0.5) * 0.4)) * 0.92 * smoothstep(0.0, 0.05, A); c = uSky * 0.82 + uSun * 0.42 * (0.7 + 0.5 * m); }
 if (a < 0.012) discard; ${OUT} }`;

/** 一条环形的单子：写满了从头盖，只传改过的那几条 */
class Ring {
  constructor(n, stride) { this.n = n; this.w = stride; this.a = new Float32Array(n * stride); this.b = new THREE.InstancedInterleavedBuffer(this.a, stride, 1); this.b.setUsage(THREE.DynamicDrawUsage); this.i = 0; this.c = 0; this.end = 0; for (let k = 0; k < n; k++) this.a[k * stride + 3] = 1e9; }
  put(end, ...v) { this.a.set(v, this.i * this.w); this.i = (this.i + 1) % this.n; this.c++; if (end > this.end) this.end = end; }
  flush() { if (!this.c) return; const c = Math.min(this.c, this.n), s = (this.i - c + this.n) % this.n, e = s + c, b = this.b; if (b.updateRanges.length > 12) { b.clearUpdateRanges(); b.addUpdateRange(0, this.a.length); } if (e <= this.n) b.addUpdateRange(s * this.w, c * this.w); else { b.addUpdateRange(s * this.w, (this.n - s) * this.w); b.addUpdateRange(0, (e - this.n) * this.w); } b.needsUpdate = true; this.c = 0; }
}

export function splashMod() { return new Splash(); }
class Splash {
  constructor() { this.t = 0; this.P = new Map(); this.cols = []; this.lim = {}; this.zoom = 1; }
  init(g) {
    this.g = g; g.splash = this; /* 口子：别的水（玩水.js）借这里的水珠、水纹、水声 */ const w = g.world, T = (this.T = TIER[w.tierName] || TIER.mid); this.s = new Spots(g.meta?.waters || g.body.waters); for (const l of this.s.L) { const q = g.col?.down?.(l.x, 1.5, l.z, 2.5); l.f = q ? q.y : 0.05; l.y = Math.max(this.s.y, Math.min(l.f + 0.03, this.s.y + 0.15)); } /* 被池沿压住的灯，水从沿上漫出来 */ this.lift = new Lift8(g, this.s); this.warm = this.s.L.map(() => ({ w: 0, a: 0, b: 0, h: null }));
    const U = (this.U = { uTime: { value: 0 }, uSun: { value: new THREE.Color() }, uSky: { value: new THREE.Color() }, uSunD: { value: new THREE.Vector3(0, 1, 0) }, uMap: { value: drops() }, uNoise: { value: noise() }, uBox: { value: this.s.boxes() } });
    const mat = (v, f, side = THREE.FrontSide) => new THREE.ShaderMaterial({ uniforms: U, vertexShader: v, fragmentShader: f, transparent: true, premultipliedAlpha: true, depthWrite: false, fog: false, side });
    const mesh = (geo, m, order, name) => { const o = new THREE.Mesh(geo, m); o.name = name; o.frustumCulled = false; o.renderOrder = order; o.visible = false; o.castShadow = o.receiveShadow = false; this.G.add(o); return o; }; this.G = new THREE.Group(); this.G.name = '水花'; w.scene.add(this.G);
    const quad = (I) => { const q = new THREE.InstancedBufferGeometry(); q.setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0], 3)); q.setIndex([0, 1, 2, 0, 2, 3]); q.instanceCount = I.n; return q; };
    const D = (this.D = new Ring(T.n, 16)), gd = quad(D); ['iP', 'iV', 'iS', 'iG'].forEach((n, i) => gd.setAttribute(n, new THREE.InterleavedBufferAttribute(D.b, 4, i * 4))); this.mD = mesh(gd, mat(DROP_V, DROP_F), 5, '水珠');
    const Q = (this.Q = new Ring(T.r, 8)), gq = quad(Q); ['iP', 'iV'].forEach((n, i) => gq.setAttribute(n, new THREE.InterleavedBufferAttribute(Q.b, 4, i * 4))); this.mQ = mesh(gq, mat(RIP_V, RIP_F, THREE.DoubleSide), 3, '水纹');
    const low = w.tierName === 'low', nr = low ? 14 : 22, nh = low ? 24 : 40, pos = [], idx = []; for (let j = 0; j <= nh; j++) for (let i = 0; i <= nr; i++) pos.push((i / nr) * Math.PI * 2, j / nh, 0); for (let j = 0; j < nh; j++) for (let i = 0; i < nr; i++) { const a = j * (nr + 1) + i, b = a + nr + 1; idx.push(a, b, a + 1, b, b + 1, a + 1); }
    const gc = new THREE.InstancedBufferGeometry(); gc.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); gc.setIndex(idx); this.cA = new Float32Array(COLS * 12); this.cB = new THREE.InstancedInterleavedBuffer(this.cA, 12, 1); this.cB.setUsage(THREE.DynamicDrawUsage); ['iA', 'iB', 'iC'].forEach((n, i) => gc.setAttribute(n, new THREE.InterleavedBufferAttribute(this.cB, 4, i * 4))); this.mC = mesh(gc, mat(COL_V, COL_F), 4, '水柱');
    const sd = g.sound; if (sd?.event) { const e = sd.event, o = sd.otherEvent; sd.event = (k, v) => { if (k !== 'boing' || v < 15) e.call(sd, k, v); }; if (o) sd.otherEvent = (id, k, v, ...a) => { if (k !== 'boing' || v < 15) o.call(sd, id, k, v, ...a); }; } // 被水顶上去不该有弹跳床的声音
    this.light();
  }
  light() { const w = this.g.world, U = this.U, s = w.sun, h = w.hemi; U.uSun.value.copy(s.color).multiplyScalar(s.intensity / Math.PI); U.uSky.value.copy(h.color).multiplyScalar(h.intensity / Math.PI); const e = s.position, q = s.target.position; U.uSunD.value.set(e.x - q.x, e.y - q.y, e.z - q.z).normalize(); }
  /** 声音：同一样在一小会儿里只放头几声，八个人一起踩也不吵 */
  say(n, p, o = {}, max = 2, sec = 0.35) { const s = this.g.sound?.snd; if (!s) return null; const L = (this.lim[n] ||= []), t = this.t; while (L.length && t - L[0] > sec) L.shift(); if (L.length >= max) return null; L.push(t); return s.play(n, p ? { at: p, ...o, vol: (o.vol ?? 1) * 0.75 } : o); }

  // ---------- 撒水珠 ----------
  drop(x, y, z, vx, vy, vz, size, tile, { life = 0.8, g = 17, drag = 0.5, st = 1, fl = -99, a = 1, wait = 0 } = {}) { const t = this.t + wait; this.D.put(t + life, x, y, z, t, vx, vy, vz, life, size, tile, R(), st, g, drag, fl, a); }
  num(n) { n *= this.T.k; return Math.floor(n) + (R() < n % 1 ? 1 : 0); }
  ring(x, y, z, size, k = 0.9, life = 1.5, wait = 0) { const t = this.t + wait; this.Q.put(t + life, x, y + 0.012, z, t, life, size, Math.min(0.99, k), this.s.no(x, y, z) + R() * 0.99); }
  foam(x, y, z, size, life = 1.6, wait = 0) { const t = this.t + wait; this.Q.put(t + life, x, y + 0.016, z, t, life, size, 2, this.s.no(x, y, z) + R() * 0.99); }
  /** 一朵水花。k 0…1 多大；vx vz 人往哪去 */
  splash(x, y, z, k, vx = 0, vz = 0) {
    const n = this.num(8 + 46 * k), f = y - 0.02, q = 0.16 + 0.26 * k; for (let i = 0; i < n; i++) { const a = R() * 6.283, c = Math.cos(a), s = Math.sin(a), o = (0.7 + 2.3 * k) * rr(0.5, 1.15), u = (1.6 + 5.0 * k) * rr(0.45, 1.1); this.drop(x + c * q, y, z + s * q, c * o + vx * 0.25, u, s * o + vz * 0.25, rr(0.07, 0.15) + 0.20 * k * R(), R() < 0.6 ? 4 + (R() * 4 | 0) : R() * 4 | 0, { life: 0.35 + 0.55 * k + R() * 0.2, fl: f, wait: R() * 0.05 }); }
    for (let i = this.num(6 + 26 * k); i-- > 0; ) { const a = R() * 6.283, o = rr(0.6, 2.6) * (0.5 + k); this.drop(x, y + 0.03, z, Math.cos(a) * o + vx * 0.2, rr(1.4, 3 + 4 * k), Math.sin(a) * o + vz * 0.2, rr(0.012, 0.034), 8, { life: 0.95, fl: f }); }
    if (k > 0.3) { for (let i = this.num(12 * k); i-- > 0; ) this.drop(x + rr(-0.1, 0.1), y, z + rr(-0.1, 0.1), rr(-0.4, 0.4), (3.2 + 3.6 * k) * rr(0.6, 1), rr(-0.4, 0.4), rr(0.1, 0.2), 4 + (R() * 4 | 0), { life: 0.75, fl: f, wait: 0.16 + R() * 0.1 }); for (let i = this.num(5 * k); i-- > 0; ) this.drop(x + rr(-0.4, 0.4), y + 0.3, z + rr(-0.4, 0.4), rr(-0.5, 0.5), rr(0.4, 1.4), rr(-0.5, 0.5), rr(0.35, 0.6), 12 + (R() * 4 | 0), { life: 0.9, g: 1.5, drag: 2, st: 0, a: 0.55 }); }
    this.ring(x, y, z, 0.7 + 2.5 * k, 0.45 + 0.5 * k, 1.0 + 0.9 * k); if (k > 0.15) this.ring(x, y, z, 0.5 + 1.8 * k, 0.4 + 0.4 * k, 1.0 + 0.9 * k, 0.2); if (k > 0.3) { this.ring(x, y, z, 0.4 + 1.5 * k, 0.6, 1.5, 0.42); this.foam(x, y, z, 0.45 + 0.9 * k, 1.1 + 1.2 * k, 0.05); }
  }

  // ---------- 看着每个人 ----------
  track(id, m, dt, me, who) {
    let p = this.P.get(id); if (!p) this.P.set(id, (p = { x: m.x, y: m.y, z: m.z, fall: 0, w: null, d: 0, drip: 0, next: 0, warm: 0, idle: 0 })); p.seen = this.tick; const mv = Math.hypot(m.x - p.x, m.z - p.z), far = mv > 3 || Math.abs(m.y - p.y) > 5 || m.st === S.HELD;
    const w = this.s.water(m.x, m.y, m.z), i = this.s.lamp(m.x, m.z, 1.5), inn = !!w && m.y < w.y + (w === this.s.basin && i >= 0 && this.s.lamp(m.x, m.z) === i ? 0.15 : 0.02), /* 有几盏灯被池沿压住一点，人踩着比水面高几厘米，也算在水里 */ sp = Math.hypot(m.vx, m.vz), k = me ? 1 : 0.8; p.fall = Math.max(-m.vy, p.fall - 40 * dt, 0); // 池子浅时，画面里人碰到水那一刻身体已经站住了，所以记着刚才落得多快
    if (!far) {
      if (inn && !p.w) { const v = p.fall; this.splash(m.x, w.y, m.z, clamp((v - 1.2) / 11, 0.05, 1), m.vx, m.vz); if (!me && v > 2) this.say('入水', m, { vol: clamp(v / 9, 0.35, 1) }, 3, 0.25); }
      else if (!inn && p.w && m.y > p.w.y) { const q = p.w; this.splash(m.x, q.y, m.z, clamp(m.vy / 26, 0.10, 0.4), m.vx, m.vz); p.drip = 1.8; if (m.vy > 2 && m.vy < 12) this.say('水花', me ? null : m, { vol: 0.5 * k }, 2, 0.3); }
      if (inn && (p.d += sp * dt) > (m.st === S.SWIM ? 0.62 : 0.5)) { p.d = 0; const yaw = m.yaw || 0, s = (p.side = -(p.side || 1)) * 0.16; this.splash(m.x + Math.cos(yaw) * s, w.y, m.z - Math.sin(yaw) * s, m.st === S.SWIM ? 0.11 : 0.05 + 0.12 * clamp(sp / 4.6, 0, 1), m.vx, m.vz); }
      if (inn && (p.idle -= dt) < 0) { p.idle = 1.3 + R() * 0.5; this.ring(m.x, w.y, m.z, 0.9, 0.4, 1.6); }
      if (!inn && p.drip > 0) { p.drip -= dt; if (R() < dt * 26 * this.T.k * p.drip) { const a = R() * 6.28; this.drop(m.x + Math.cos(a) * 0.22, m.y + rr(0.25, 0.95), m.z + Math.sin(a) * 0.22, m.vx * 0.6, Math.min(0, m.vy) * 0.5, m.vz * 0.6, rr(0.012, 0.026), 8, { life: 0.6, fl: m.y }); } }
      const still = inn && w === this.s.basin && i >= 0 && Math.abs(m.vy) < 1.5 && this.s.lamp(m.x, m.z) === i; p.warm = me ? (this.lift.on >= 0 ? this.lift.t : 0) : still ? p.warm + dt : 0; const L = i >= 0 && this.warm[i]; if (L && p.warm > 0) L.w = Math.max(L.w, Math.min(1, p.warm / WARN));
      if (i >= 0 && m.vy > 8 && m.y - p.y > 0.02 && m.y < this.s.y + 7 && this.t > p.next) { p.next = this.t + 0.55; this.shoot(i, m, me, who); }
    }
    p.x = m.x; p.y = m.y; p.z = m.z; p.w = inn && !far ? w : null; if (far) { p.warm = 0; p.drip = 0; }
  }
  /** 放一道水柱。只记下几点起、冲多快，后面自己算：人掉线了，水柱照样走完 */
  shoot(i, m, me, who) {
    const l = this.s.L[i], y = l.y, v = Math.sqrt(m.vy * m.vy + 2 * UP * Math.max(0, m.y - (l.f ?? 0.05))), t0 = this.t - (v - m.vy) / UP, c = this.cols.find((q) => q.i === i && this.t - q.t0 < 0.3); if (c) { if (v > c.v) { c.v = v; c.H = (v * v) / (2 * UP); } c.who.push(m); return; }
    if (this.cols.length >= COLS) this.cols.shift(); this.cols.push({ i, x: l.x, y, z: l.z, v, t0, H: (v * v) / (2 * UP), top: 0, who: [m], sd: R() * 9, e: 0, lx: 0, lz: 0, burst: false, land: 0 }); this.warm[i].w = 0;
    this.splash(l.x, y, l.z, 0.62); this.foam(l.x, y, l.z, 1.6, 2.6); this.say('喷水', me ? null : { x: l.x, y: 2, z: l.z }, { vol: me ? 1 : 0.8 }, 3, 0.4); this.say('耶呼', me ? null : m, { delay: 0.28, vol: me ? 0.9 : 0.7, ...(who ? { who } : {}) }, 2, 0.8);
  }
  /** 灯的暖光从水里透出来，让人知道踩哪儿。前后两份叠着，一个淡出一个淡入，亮度不跳 */
  glow() { const v = this.g.view || this.g.body, H = 1.6; if (!this.s.L.length || Math.hypot(v.x - this.s.L[0].x, v.z - this.s.L[0].z) > 50) { this.gk = 0; return; } const k = Math.floor(this.t / H); if (k === this.gk) return; for (const j of this.gk ? [k] : [k - 1, k]) for (const l of this.s.L) this.Q.put((j + 2) * H, l.x, l.y + 0.008, l.z, j * H, H * 2, 1.0, 3, this.s.no(l.x, this.s.y, l.z)); this.gk = k; }
  boil(i, dt) { // 冒泡：越来越急，水面鼓起来
    const q = this.warm[i], l = this.s.L[i], y = l.y, w = q.w; if (w <= 0) { if (q.h) { q.h.stop?.(0.2); q.h = null; } return; } if (!q.on) { q.on = true; q.h = this.say('咕噜', { x: l.x, y, z: l.z }, { vol: 1.2 }, 2, 0.5); }
    q.a += dt * (50 + 170 * w) * Math.max(0.5, this.T.k); while (q.a > 1) { q.a--; const a = R() * 6.28, r = Math.sqrt(R()) * (0.20 + 0.46 * w), x = l.x + Math.cos(a) * r, z = l.z + Math.sin(a) * r, u = R(); if (u < 0.42) this.drop(x, y + 0.02, z, 0, 0.10, 0, rr(0.03, 0.06 + 0.07 * w), 10 + (R() * 2 | 0), { life: rr(0.22, 0.5), g: 0, st: 0 }); else if (u < 0.62) this.drop(x, y, z, Math.cos(a) * 0.5, rr(0.8, 1.3 + 2.6 * w), Math.sin(a) * 0.5, rr(0.014, 0.034), 8, { life: 0.5, fl: y - 0.02 }); else this.drop(x * 0.6 + l.x * 0.4, y - 0.01, z * 0.6 + l.z * 0.4, Math.cos(a) * 0.4, rr(1.2, 1.6 + 3.4 * w * w), Math.sin(a) * 0.4, rr(0.08, 0.12 + 0.16 * w), R() * 8 | 0, { life: rr(0.35, 0.6), fl: y - 0.04 }); }
    if ((q.b -= dt) < 0) { q.b = 0.38; /* 一秒不到三下 */ this.ring(l.x, y, l.z, 0.8 + 0.9 * w, 0.4 + 0.4 * w, 1.0); this.foam(l.x, y, l.z, 0.5 + 0.6 * w, 0.8); }
  }
  spray(c, dt) { // 一道水柱这一帧撒什么
    const t = this.t - c.t0, y = c.y, up = c.v / UP, f = y - 0.02; let n;
    if (t < up) { for (n = this.num(dt * 170); n-- > 0; ) { const a = R() * 6.283, h = c.top * Math.sqrt(R()), q = h / Math.max(c.top, 0.1), r = 0.2 + 0.16 * q, o = rr(0.5, 1.6); this.drop(c.x + c.lx * q * q + Math.cos(a) * r, y + h, c.z + c.lz * q * q + Math.sin(a) * r, Math.cos(a) * o, (c.v - UP * t) * rr(0.1, 0.55), Math.sin(a) * o, rr(0.10, 0.26), R() < 0.55 ? 4 + (R() * 4 | 0) : R() * 4 | 0, { life: rr(0.5, 0.95), fl: f, a: 0.9 }); }
      for (n = this.num(dt * 120); n-- > 0; ) { const a = R() * 6.283, o = rr(1, 2.6); this.drop(c.x + c.lx + Math.cos(a) * 0.2, y + c.top - 0.12, c.z + c.lz + Math.sin(a) * 0.2, Math.cos(a) * o, (c.v - UP * t) * 0.6 + rr(-0.5, 1), Math.sin(a) * o, rr(0.12, 0.28), R() * 8 | 0, { life: rr(0.5, 0.9), fl: f }); } }
    else if (!c.burst) { c.burst = true; const X = c.x + c.lx, Y = y + c.top, Z = c.z + c.lz; for (n = this.num(74); n-- > 0; ) { const a = R() * 6.283, o = rr(0.7, 3.6); this.drop(X + Math.cos(a) * 0.15, Y - R() * 0.4, Z + Math.sin(a) * 0.15, Math.cos(a) * o, rr(0.2, 3.4 - o * 0.4), Math.sin(a) * o, rr(0.14, 0.34), R() < 0.62 ? 4 + (R() * 4 | 0) : R() * 4 | 0, { life: rr(0.8, 1.35), g: 13, drag: 0.7, fl: f }); } for (n = this.num(60); n-- > 0; ) { const a = R() * 6.283, o = rr(0.8, 4.6); this.drop(X, Y, Z, Math.cos(a) * o, rr(0.5, 4), Math.sin(a) * o, rr(0.014, 0.04), 8, { life: 1.4, g: 13, fl: f }); } for (n = this.num(9); n-- > 0; ) this.drop(X + rr(-0.5, 0.5), Y - R(), Z + rr(-0.5, 0.5), rr(-0.7, 0.7), rr(-0.4, 0.5), rr(-0.7, 0.7), rr(0.5, 0.95), 12 + (R() * 4 | 0), { life: rr(1, 1.6), g: 1.4, drag: 1.4, st: 0, a: 0.5 }); }
    else { for (n = this.num(dt * 95 * clamp(1.5 - (t - up) * 1.6, 0, 1)); n-- > 0; ) { const h = c.top * R(), a = R() * 6.283; this.drop(c.x + c.lx * 0.5 + Math.cos(a) * 0.24, y + h, c.z + c.lz * 0.5 + Math.sin(a) * 0.24, Math.cos(a) * rr(0.2, 0.9), rr(-4, 0), Math.sin(a) * rr(0.2, 0.9), rr(0.12, 0.28), R() * 8 | 0, { life: rr(0.4, 0.8), fl: f }); }
      if (t - up > 0.55 && c.land < 5) { const due = 0.55 + c.land * 0.11; if (t - up > due) { c.land++; const a = R() * 6.283, r = rr(0.3, 1.5); this.splash(c.x + Math.cos(a) * r, y, c.z + Math.sin(a) * r, rr(0.12, 0.3)); if (c.land === 1) this.foam(c.x, y, c.z, 1.7, 2.2); } } }
  }

  // ---------- 底座每帧叫 ----------
  step(dt) { this.lift.step(dt); }
  /** 飞着的时候镜头慢慢往后退，只变远近，不转 */
  view(m, dt = 0.016) { const c = this.g.cam; this.zoom += ((this.lift.fly ? 1.6 : 1) - this.zoom) * (1 - Math.exp(-3.7 * dt)); if (c) { this.z0 = c.zoom; c.zoom *= this.zoom; } }
  frame(dt) {
    const g = this.g, c = g.cam; if (c && this.z0) { c.zoom = this.z0; this.z0 = 0; } this.t += dt; this.tick = (this.tick || 0) + 1; const old = this.warm.map((q) => q.w); for (const q of this.warm) q.w = 0;
    this.track('我', g.view || g.body, dt, true); for (const o of g.net?.who?.values?.() || []) if (!o.off && o.av?.g?.visible !== false && o.m.y > -50) this.track(o.slot, o.m, dt, false, o.av?.who); for (const [k, p] of this.P) if (p.seen !== this.tick) this.P.delete(k);
    this.glow(); for (let i = 0; i < this.warm.length; i++) { const q = this.warm[i]; if (q.w <= 0) { q.w = old[i] > 0.05 && !this.cols.some((x) => x.i === i && this.t - x.t0 < 0.4) ? old[i] - dt * 3 : 0; if (q.w <= 0.05) { q.w = 0; q.on = false; } } this.boil(i, dt); } // 走开了，泡慢慢没了
    const A = this.cA; let n = 0; const row = (...v) => { A.set(v, n * 12); n++; };
    for (let j = this.cols.length - 1; j >= 0; j--) {
      const q = this.cols[j], t = this.t - q.t0, up = q.v / UP; let br = 0, al = 1, m = null; if (t < up) { q.top = q.v * t - (UP / 2) * t * t; for (const o of q.who) if (Math.hypot(o.x - q.x, o.z - q.z) < 1.3 && o.y > q.y && Math.abs(o.y - q.y - q.top) < 1.2) m = o; if (m) { q.top = m.y - q.y + 0.12; q.lx += (m.x - q.x - q.lx) * Math.min(1, dt * 14); q.lz += (m.z - q.z - q.lz) * Math.min(1, dt * 14); } q.top = Math.max(0.12, q.top); q.peak = q.top; }
      else { const e = t - up; q.top = Math.max(0, q.peak - 7.5 * e * e); br = clamp(e / 0.85, 0, 1); al = 1 - smooth(0.55, 1.0, e); }
      this.spray(q, dt); if (t > up + 1.4) { this.cols.splice(j, 1); continue; } if (al > 0.01 && q.top > 0.05) row(q.x, q.y - 0.02, q.z, q.top, t, 1 + 0.25 * (1 - br), br, q.sd, q.lx, q.lz, 0, al);
    }
    this.mC.visible = n > 0; if (n) { this.mC.geometry.instanceCount = n; this.cB.needsUpdate = true; } this.D.flush(); this.Q.flush(); this.mD.visible = this.t < this.D.end; this.mQ.visible = this.t < this.Q.end; this.U.uTime.value = this.t; if (n || this.mD.visible || this.mQ.visible) this.light();
  }
  event(k, v) { if (k === 'rescue') this.lift.fly = false; void v; }
  dispose() { for (const q of this.warm || []) q.h?.stop?.(0.05); if (!this.G) return; this.G.removeFromParent(); for (const o of this.G.children) { o.geometry.dispose(); o.material.dispose(); } this.U.uMap.value.dispose(); this.U.uNoise.value.dispose(); }
}
const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
