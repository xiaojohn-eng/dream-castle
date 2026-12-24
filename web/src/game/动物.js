// 动物会理人：摸小狗、喂羊驼、骑羊驼、抱兔子、小鸭子排队跟着走。底座加一行：this.mods.push(animalMod());（放在 handsMod() 和 tapMod() 后面）
// 件名、按钮、号码全从 数据/动物.json 读（由 qa/游戏/动物/做数据.mjs 从互动表做出来）。
// 两台一样：平时走到哪、鱼游到哪，用大家共用的钟算；摸、喂发 5 号事件；谁骑、谁抱、谁后面跟着鸭子，记在服务端的物件里，晚来的人也看得到。
// 模型没有骨头：头转、点头、喘气、甩尾巴、迈腿，都在显卡里弯顶点；跳、摇摆动整只。一次最多动 set.move 只，远的停下。
import * as THREE from 'three';
import { S, inPoly } from './身体.js';
import { MovingBox } from './碰撞.js';
import { OP, MAXP, evt as anPack } from './网规.js';
import { SH, shPack } from './手上.js';
import { SAYS } from './界面.js';
import { chain } from './透.js';
import AN from './数据/动物.json';

const AN_TAP = 5, AN_SAY = 2, AN_TOUCH = /^(喂|鹿|抱|球|翻肚|舔|慢猫|洗|喂鱼|摸鱼)$/, anTAU = Math.PI * 2, AN_SIT = 0.24, SET = AN.set, EAT = AN.eat || null;
const anV = new THREE.Vector3(), anV2 = new THREE.Vector3(), anM = new THREE.Matrix4(), anM2 = new THREE.Matrix4(), anM3 = new THREE.Matrix4(), anQ = new THREE.Quaternion(), anE = new THREE.Euler(0, 0, 0, 'YXZ'), anOne = new THREE.Vector3(1, 1, 1), anUP = new THREE.Vector3(0, 1, 0);
const anC = (v, a, b) => Math.min(b, Math.max(a, v)), anW = (a) => Math.atan2(Math.sin(a), Math.cos(a)), anSt = (a, b, x) => { const t = anC((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); }, anX = (k, dt) => 1 - Math.exp(-k * dt);
// 别人发来的数，先过这几道门再用：不认识的一律当没有，不拿去查表，不当坐标
const anNum = Number.isFinite, anInt = (v, a, b) => Number.isInteger(v) && v >= a && v <= b;
/** 是不是一个正经位置 [x,y,z,朝向]，还在这块地 [x小,z小,x大,z大] 里 */
const anIn = (p, b) => Array.isArray(p) && p.length > 3 && p.every(anNum) && p[0] > b[0] && p[0] < b[2] && p[2] > b[1] && p[2] < b[3];
/** 过去多少毫秒了；时间不像话（不是数、还没到）就当很久以前 */
const anAgo = (now, o) => { const t = o?.t; if (!anNum(t) || t < 0 || t >= 4294967296) return 1e9; const a = (now - t) | 0; return a > -5000 ? Math.max(0, a) : 1e9; };
/** 大家算出来都一样的「随机」 */
export const anRnd = (a, b, c = 0) => { let h = Math.imul(a ^ 0x9e3779b9, 0x85ebca6b) ^ Math.imul((b + 0x7f4a7c15) | 0, 0xc2b2ae35) ^ Math.imul((c + 1) | 0, 0x27d4eb2f); h ^= h >>> 15; h = Math.imul(h, 0x2c1b3c6d); h ^= h >>> 12; h = Math.imul(h, 0x297a2d39); h ^= h >>> 15; return (h >>> 0) / 4294967296; };
const anSeed = (s) => { let h = 2166136261; for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619); return h | 0; };
const anClean = (n) => THREE.PropertyBinding.sanitizeNodeName(n || '');
/** 名字后面的 ~2、_体、_身 去掉再比 */
export const anBase = (n) => anClean(n).replace(/~\d+$/, '').replace(/_身$/, '').replace(/_体$/, '');
export const anKind = (n) => (/ALPACA|羊驼/i.test(n) ? 'alpaca' : /DEER|鹿/i.test(n) ? 'deer' : /RABBIT|兔/i.test(n) ? 'rabbit' : /DUCK|鸭/i.test(n) && !/池/.test(n) ? 'duck' : /DOG|狗/i.test(n) ? 'dog' : /CAT|猫/i.test(n) ? 'cat' : /鹦鹉/.test(n) ? 'parrot' : /FISH|鱼_|鱼群/i.test(n) && !/玻璃|WATER/.test(n) ? 'fish' : null);

// ====================== 一、样子：脸朝哪、多长多高、怎么弯 ======================
/** 看顶点认：身子最长的那条是前后；头在最高的那一端（鱼是粗的那一端） */
export function anShape(o, kind) {
  const P = []; o.updateWorldMatrix(true, true); o.traverse((m) => { const a = m.isMesh && m.geometry?.attributes?.position; if (!a) return; const st = Math.max(1, Math.floor(a.count / 2500)); for (let i = 0; i < a.count; i += st) { anV.fromBufferAttribute(a, i).applyMatrix4(m.matrixWorld); P.push(anV.x, anV.y, anV.z); } });
  const n = P.length / 3; if (!n) return null; let cx = 0, cz = 0, y0 = 1e9, y1 = -1e9; for (let i = 0; i < P.length; i += 3) { cx += P[i] / n; cz += P[i + 2] / n; y0 = Math.min(y0, P[i + 1]); y1 = Math.max(y1, P[i + 1]); }
  let xx = 0, zz = 0, xz = 0; for (let i = 0; i < P.length; i += 3) { const x = P[i] - cx, z = P[i + 2] - cz; xx += x * x; zz += z * z; xz += x * z; } const th = 0.5 * Math.atan2(2 * xz, xx - zz); let dx = Math.cos(th), dz = Math.sin(th);
  let a0 = 1e9, a1 = -1e9, b0 = 1e9, b1 = -1e9, top = 0, nt = 0, mean = 0; const H = y1 - y0; for (let i = 0; i < P.length; i += 3) { const s = (P[i] - cx) * dx + (P[i + 2] - cz) * dz, t = (P[i] - cx) * dz - (P[i + 2] - cz) * dx; a0 = Math.min(a0, s); a1 = Math.max(a1, s); b0 = Math.min(b0, t); b1 = Math.max(b1, t); mean += s / n; if (P[i + 1] > y0 + H * 0.88) { top += s; nt++; } }
  const mid = (a0 + a1) / 2, L = (a1 - a0) / 2, off = (kind === 'fish' ? mean : top / Math.max(1, nt)) - mid, bm = (b0 + b1) / 2, x = cx + dx * mid + dz * bm, z = cz + dz * mid - dx * bm; if (off < 0) { dx = -dx; dz = -dz; }
  let back = y0; for (let i = 0; i < P.length; i += 3) { const s = (P[i] - x) * dx + (P[i + 2] - z) * dz; if (Math.abs(s) < L * 0.25) back = Math.max(back, P[i + 1]); }
  return { x, y: y0, z, yaw: Math.atan2(dx, dz), H, L, W: (b1 - b0) / 2, back: back - y0, sure: Math.abs(off) / Math.max(L, 1e-3) };
}
const AN_COM = 'uniform mat4 uAnA, uAnB; uniform vec4 uAnS, uAnN, uAnT, uAnH, uAnG, uAnF;\nvec3 anRot(vec3 p, vec3 a) { float c = cos(a.z), s = sin(a.z); p.xy = mat2(c, s, -s, c) * p.xy; c = cos(a.y); s = sin(a.y); p.yz = mat2(c, s, -s, c) * p.yz; c = cos(a.x); s = sin(a.x); p.xz = mat2(c, -s, s, c) * p.xz; return p; }\n';
const AN_LEG = `vec3 anBend(vec3 p) {
 float w = uAnS.w > 0.001 ? 1.0 - smoothstep(0.2, 1.0, p.y / uAnS.w) : 0.0, sg = (p.x > 0.0 ? 1.0 : -1.0) * (p.z > 0.0 ? 1.0 : -1.0), ph = uAnG.x + (sg > 0.0 ? 0.0 : 3.14159);
 float b = smoothstep(uAnS.w * 0.7, uAnS.w * 1.3, p.y) * (1.0 - smoothstep(0.3, 0.62, abs(p.z) / uAnS.y)); p.x *= 1.0 + uAnH.w * b; p.y += uAnH.w * 0.5 * b * (p.y - uAnS.w);
 p.z += sin(ph) * uAnG.y * w; p.y += max(0.0, cos(ph)) * uAnG.y * 0.5 * w;
 float t = smoothstep(uAnT.y, uAnT.y - uAnS.y * 0.45, p.z) * smoothstep(uAnS.w * 0.6, uAnS.w, p.y); p.x += uAnG.z * t * t * uAnS.y; p.y += uAnG.w * t * t * uAnS.y;
 float h = smoothstep(0.0, uAnT.z, dot(vec2(p.y - uAnN.x, p.z - uAnN.y), uAnN.zw)); vec3 c = vec3(0.0, uAnN.x, uAnN.y); return anRot(p - c, uAnH.xyz * h) + c; }\n`;
const AN_FIN = 'vec3 anBend(vec3 p) { float k = p.z / uAnS.y; p.x += sin(k * 3.0 + uAnF.x) * uAnF.y * (0.22 + 0.78 * smoothstep(0.6, -1.0, k)) * uAnS.y; return p; }\n';
/** 给一个网格换上会弯的材质（自己一份，着色器大家共用） */
function anSkin(mesh, A, U, fin) {
  const m = mesh.material, ud = m.userData; m.userData = {}; const c = m.clone(); m.userData = ud; c.userData = ud; c.onBeforeCompile = m.onBeforeCompile; c.customProgramCacheKey = m.customProgramCacheKey; const own = { ...U, uAnA: { value: A.clone() }, uAnB: { value: A.clone().invert() } };
  chain(c, fin ? '动物鱼' : '动物', (s) => { Object.assign(s.uniforms, own); s.vertexShader = s.vertexShader.replace('#include <common>', `#include <common>\n${AN_COM}${fin ? AN_FIN : AN_LEG}vec3 anPos(vec3 p) { return (uAnB * vec4(anBend((uAnA * vec4(p, 1.0)).xyz), 1.0)).xyz; }\nvec3 anNrm(vec3 p, vec3 n) { vec3 q = (uAnA * vec4(p, 1.0)).xyz, d = normalize(mat3(uAnA) * n); return normalize(transpose(mat3(uAnA)) * (anBend(q + d * 0.01) - anBend(q))); }`).replace('#include <beginnormal_vertex>', '#include <beginnormal_vertex>\n objectNormal = anNrm(position, objectNormal);').replace('#include <begin_vertex>', 'vec3 transformed = anPos(position);'); });
  return c;
}
const anUni = (sh, K) => { const v = (a, b, c, d) => ({ value: new THREE.Vector4(a, b, c, d) }), H = sh.H, L = sh.L; if (!K) return { uAnS: v(H, L, sh.W, 0), uAnN: v(0, 0, 1, 0), uAnT: v(0, 0, 1, 0), uAnH: v(0, 0, 0, 0), uAnG: v(0, 0, 0, 0), uAnF: v(0, 0, 0, 0) }; const ny = K.neck[0] * H, nz = K.neck[1] * L, dy = K.head[0] * H - ny, dz = K.head[1] * L - nz, d = Math.hypot(dy, dz) || 1; return { uAnS: v(H, L, sh.W, sh.lie ? 0.0009 : K.leg * H), uAnN: v(ny, nz, dy / d, dz / d), uAnT: v(K.tail[0] * H, K.tail[1] * L, d, 0), uAnH: v(0, 0, 0, 0), uAnG: v(0, 0, 0, 0), uAnF: v(0, 0, 0, 0) }; };

/** 一只 */
class AnOne {
  constructor(name, kind, it, i) { Object.assign(this, { name, kind, it, i, K: AN.kinds[kind] || null, sd: anSeed(name), o: null, x: 0, y: 0, z: 0, yaw: 0, v: 0, ph: 0, ly: 0, lp: 0, job: null, mood: null, held: false, ride: -1, d: 1e9, wait: 0, spots: null, way: [], fast: 0 }); }
  bind(o, g) {
    const sh = anShape(o, this.kind); if (!sh) return false; this.o = o; this.sh = sh; if (this.kind === 'parrot') { let l, r; o.traverse((q) => { if (/翅左/.test(q.name)) l ||= q; if (/翅右/.test(q.name)) r ||= q; }); if (l && r) { const a = new THREE.Box3().setFromObject(l).getCenter(new THREE.Vector3()), b = new THREE.Box3().setFromObject(r).getCenter(new THREE.Vector3()); sh.yaw = Math.atan2(-(a.z - b.z), a.x - b.x); this.wings = [[l, 1], [r, -1]]; } }
    const f = SET.face[this.name]; if (f !== undefined) sh.yaw = (f * Math.PI) / 180; const nm = anBase(this.name), low = SET.low?.includes(nm); if (low || SET.flip?.includes(nm)) sh.yaw = anW(sh.yaw + Math.PI); // 低头吃草的、尾巴翘最高的：最高那头不是头
    if (low) { this.low = true; this.K = { ...this.K, ...SET.lowK }; } const stay = SET.stay?.includes(nm);
    if (this.K) sh.lie = this.kind !== 'parrot' && sh.H < this.K.h * 0.62 && sh.L > sh.H * 0.75 && this.kind !== 'cat' && this.kind !== 'rabbit' && this.kind !== 'duck'; if (stay) sh.lie = true;
    this.hx = this.x = sh.x; this.hy = this.y = sh.y; this.hz = this.z = sh.z; this.hyaw = this.yaw = sh.yaw; this.H = sh.H; this.L = sh.L; this.U = anUni(sh, this.K);
    const can = new THREE.Matrix4().makeRotationY(-sh.yaw).multiply(new THREE.Matrix4().makeTranslation(-sh.x, -sh.y, -sh.z)); this.C0 = can.clone().multiply(o.matrixWorld); this.PI = o.parent.matrixWorld.clone().invert(); this.meshes = [];
    o.traverse((m) => { if (m.isMesh && !m.isSkinnedMesh && !Array.isArray(m.material)) { const A = can.clone().multiply(m.matrixWorld); this.meshes.push([m, A, m.material]); if (this.K || sh.L < 0.6) m.material = anSkin(m, A, this.U, !this.K); m.castShadow = m.castShadow && !!this.K; } });
    if (this.wings) for (const w of this.wings) { w[2] = this.C0.clone().multiply(new THREE.Matrix4().copy(o.matrixWorld).invert().multiply(w[0].matrixWorld)); w[0].matrixAutoUpdate = false; }
    o.matrixAutoUpdate = false; o.matrixWorldAutoUpdate = true; void g; return true;
  }
  /** 抱在手里、叼着走时用的另一份（形状共用，不多占内存） */
  copy() { const g = new THREE.Group(); this.U2 = anUni(this.sh, this.K); for (const [m, A, mat] of this.meshes) { const q = new THREE.Mesh(m.geometry, anSkin({ material: mat }, A, this.U2, false)); q.matrixAutoUpdate = false; q.matrix.makeTranslation(0, -this.H / 2, 0).multiply(A); g.add(q); } return g; }
  put(m) { this.o.matrix.copy(this.PI).multiply(m).multiply(this.C0); this.o.updateMatrixWorld(true); }
  gone() { this.put(anM.makeTranslation(this.hx, -80, this.hz)); this.hid = true; }
  /** 身上某一点在世界哪儿：高占几成、前后占几成 */
  at(h, z, v = new THREE.Vector3()) { const s = Math.sin(this.yaw), c = Math.cos(this.yaw), f = z * this.L; return v.set(this.x + s * f, this.y + h * this.H + (this.hop || 0), this.z + c * f); }
  head(v) { return this.K ? this.at(this.K.head[0], this.K.head[1], v) : this.at(0.5, 0.8, v); }
}

// ====================== 二、小东西：爱心、水珠、泡泡、鱼食，一次画完；没有时不画 ======================
const AN_FX = ['心', '星', '水', '泡', '叶', '食', '音', '叹', '烟'];
class AnFx {
  constructor(scene, n) {
    this.n = n; this.i = 0; this.end = 0; this.t = 0; const g = (this.g = new THREE.BufferGeometry()), a = (k, s) => { const q = new THREE.BufferAttribute(new Float32Array(n * s), s).setUsage(THREE.DynamicDrawUsage); g.setAttribute(k, q); return q; }; this.P = a('position', 3); this.V = a('iV', 4); this.K = a('iK', 4); g.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e6);
    this.m = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, uniforms: { uT: { value: 0 }, uH: { value: 600 }, uMap: { value: typeof document === 'undefined' ? null : this.map() } }, vertexShader: 'attribute vec4 iV, iK; uniform float uT, uH; varying vec3 vK;\nvoid main() { float t = uT - iK.x, a = t / iV.w; if (iV.w <= 0.0 || t < 0.0 || a >= 1.0) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); gl_PointSize = 1.0; return; } vec3 p = position + iV.xyz * t; p.y -= 0.5 * iK.w * t * t; vec4 mv = modelViewMatrix * vec4(p, 1.0); gl_Position = projectionMatrix * mv; gl_PointSize = clamp(iK.z * smoothstep(0.0, 0.18, a) * uH / max(0.3, -mv.z), 1.0, 160.0); vK = vec3(mod(iK.y, 4.0), floor(iK.y / 4.0), 1.0 - smoothstep(0.7, 1.0, a)); }', fragmentShader: 'uniform sampler2D uMap; varying vec3 vK;\nvoid main() { vec2 q = clamp(gl_PointCoord, 0.02, 0.98); vec4 c = texture2D(uMap, vec2((vK.x + q.x) / 4.0, 1.0 - (vK.y + q.y) / 4.0)); if (c.a * vK.z < 0.02) discard; gl_FragColor = vec4(c.rgb, c.a * vK.z);\n#include <colorspace_fragment>\n}' });
    this.o = new THREE.Points(g, this.m); this.o.name = '动物的小东西'; this.o.visible = false; this.o.renderOrder = 6; scene?.add(this.o);
  }
  map() {
    const N = 512, T = N / 4, c = document.createElement('canvas'); c.width = c.height = N; const g = c.getContext('2d'), cell = (i, f) => { g.save(); g.translate((i % 4) * T + T / 2, (i >> 2) * T + T / 2); g.scale(T / 2.3, T / 2.3); f(); g.restore(); }, ball = (x, y, r, s) => { const q = g.createRadialGradient(x - r * 0.3, y - r * 0.3, 0, x, y, r); s.forEach(([k, v]) => q.addColorStop(k, v)); g.fillStyle = q; g.beginPath(); g.arc(x, y, r, 0, 7); g.fill(); };
    cell(0, () => { g.fillStyle = '#ff5b7f'; g.strokeStyle = '#fff'; g.lineWidth = 0.12; g.beginPath(); g.moveTo(0, 0.8); g.bezierCurveTo(-1.3, -0.1, -0.75, -1, 0, -0.35); g.bezierCurveTo(0.75, -1, 1.3, -0.1, 0, 0.8); g.fill(); g.stroke(); });
    cell(1, () => { g.fillStyle = '#ffd45a'; g.strokeStyle = '#fff'; g.lineWidth = 0.1; g.beginPath(); for (let i = 0; i < 10; i++) { const a = (i / 10) * anTAU - Math.PI / 2, r = i % 2 ? 0.4 : 0.9; g[i ? 'lineTo' : 'moveTo'](Math.cos(a) * r, Math.sin(a) * r); } g.closePath(); g.fill(); g.stroke(); });
    cell(2, () => ball(0, 0, 0.7, [[0, 'rgba(255,255,255,.95)'], [0.5, 'rgba(170,220,255,.8)'], [1, 'rgba(120,190,240,.15)']])); cell(3, () => { ball(0, 0, 0.9, [[0, 'rgba(255,255,255,.1)'], [0.75, 'rgba(210,235,255,.25)'], [0.93, 'rgba(255,255,255,.95)'], [1, 'rgba(255,255,255,0)']]); ball(-0.35, -0.4, 0.2, [[0, 'rgba(255,255,255,1)'], [1, 'rgba(255,255,255,0)']]); });
    cell(4, () => { g.fillStyle = '#6fb544'; g.beginPath(); g.ellipse(0, 0, 0.85, 0.42, -0.6, 0, 7); g.fill(); }); cell(5, () => { for (const [x, y] of [[-0.4, 0], [0.3, -0.35], [0.25, 0.4]]) ball(x, y, 0.27, [[0, '#d9a066'], [1, '#8a5a2c']]); });
    const txt = (s, k) => () => { g.font = '900 1.7px system-ui'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.lineWidth = 0.22; g.strokeStyle = '#fff'; g.strokeText(s, 0, 0.05); g.fillStyle = k; g.fillText(s, 0, 0.05); }; cell(6, txt('♪', '#7b5bd6')); cell(7, txt('!', '#ff8a3c')); cell(8, () => ball(0, 0, 0.95, [[0, 'rgba(255,255,255,.85)'], [0.6, 'rgba(255,250,240,.5)'], [1, 'rgba(255,250,240,0)']]));
    const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
  }
  /** 撒：哪种、在哪、几个；o：{ v 往外多快, up 往上多快, g 往下坠, life, s 多大, r 散多开, wait } */
  add(k, p, n = 1, o = {}) { const R = Math.random; for (let j = 0; j < n; j++) { const i = this.i++ % this.n, r = o.r ?? 0.15, a = R() * anTAU, v = (o.v ?? 0.25) * (0.5 + R() * 0.7), life = (o.life ?? 1.3) * (0.8 + R() * 0.4), b = this.t + (o.wait || 0) + (o.gap || 0) * j; this.P.setXYZ(i, p.x + (R() - 0.5) * r * 2, p.y + (R() - 0.5) * r, p.z + (R() - 0.5) * r * 2); this.V.setXYZW(i, Math.cos(a) * v + (o.dx || 0), (o.up ?? 0.55) * (0.75 + R() * 0.5), Math.sin(a) * v + (o.dz || 0), life); this.K.setXYZW(i, b, AN_FX.indexOf(k), (o.s ?? 0.2) * (0.85 + R() * 0.3), o.g ?? 0); this.end = Math.max(this.end, b + life); } this.P.needsUpdate = this.V.needsUpdate = this.K.needsUpdate = true; }
  tick(dt, h) { this.t += dt; this.o.visible = this.t < this.end; if (this.o.visible) { this.m.uniforms.uT.value = this.t; this.m.uniforms.uH.value = h; } }
  dispose() { this.o.removeFromParent(); this.g.dispose(); this.m.uniforms.uMap.value?.dispose?.(); this.m.dispose(); }
}

// ====================== 三、蝴蝶：平时乱飞，站住就停到头上，跑起来排成一串 ======================
class AnFly {
  constructor(scene, areas) {
    this.B = []; areas.forEach((A, k) => { for (let i = 0; i < A.n; i++) this.B.push({ A, i, sd: k * 100 + i, x: A.x, y: A.y + 1.4, z: A.z, yaw: 0, f: 1, seen: false }); }); const n = this.B.length, g = (this.g = new THREE.InstancedBufferGeometry()), P = [], U = [], I = [];
    for (const s of [-1, 1]) { const b = P.length / 3; P.push(0, 0, 0.5, s, 0, 0.62, s, 0, -0.62, 0, 0, -0.5); U.push(0, 0.9, 1, 1, 1, 0, 0, 0.1); I.push(b, b + 1, b + 2, b, b + 2, b + 3); } g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(U, 2)); g.setIndex(I);
    this.a = new THREE.InstancedBufferAttribute(new Float32Array(n * 4), 4).setUsage(THREE.DynamicDrawUsage); this.c = new THREE.InstancedBufferAttribute(new Float32Array(n * 4), 4).setUsage(THREE.DynamicDrawUsage); g.setAttribute('iA', this.a); g.setAttribute('iC', this.c); g.instanceCount = 0; g.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e6);
    this.m = new THREE.ShaderMaterial({ side: THREE.DoubleSide, vertexShader: 'attribute vec4 iA, iC; varying vec2 vU; varying vec3 vC;\nvoid main() { float f = iC.w, c = cos(f), s = sin(f); vec3 p = vec3(position.x * c, abs(position.x) * s, position.z) * 0.075; c = cos(iA.w); s = sin(iA.w); p = vec3(p.x * c + p.z * s, p.y, -p.x * s + p.z * c); vU = uv; vC = iC.rgb; gl_Position = projectionMatrix * viewMatrix * vec4(p + iA.xyz, 1.0); }', fragmentShader: 'varying vec2 vU; varying vec3 vC;\nvoid main() { vec2 a = (vU - vec2(0.52, 0.72)) / vec2(0.46, 0.28), b = (vU - vec2(0.4, 0.27)) / vec2(0.36, 0.26); float d = min(dot(a, a), dot(b, b)); if (d > 1.0) discard; gl_FragColor = vec4(mix(vC, vec3(0.09, 0.06, 0.08), smoothstep(0.62, 0.86, d)), 1.0);\n#include <colorspace_fragment>\n}' });
    this.o = new THREE.Mesh(g, this.m); this.o.name = '跟人的蝴蝶'; this.o.visible = false; scene?.add(this.o); this.COL = [[1, 0.42, 0.08], [0.16, 0.5, 0.95], [1, 0.8, 0.2], [0.93, 0.4, 0.68], [0.55, 0.38, 0.9], [0.98, 0.95, 0.9]];
  }
  tick(dt, T, P, cam) {
    let n = 0; for (const b of this.B) {
      const A = b.A; if (Math.hypot(A.x - cam.x, A.z - cam.z) > 45 || Math.abs(A.y - cam.y) > 14) { b.seen = false; continue; } const w = 0.35 + anRnd(b.sd, 1) * 0.3, p1 = anRnd(b.sd, 2) * 9; let tx = A.x + Math.sin(T * w + p1) * A.w * 0.42, ty = A.y + 1.35 + Math.sin(T * w * 1.7 + p1 * 2) * 0.55, tz = A.z + Math.cos(T * w * 0.83 + p1 * 1.3) * A.d * 0.42, flap = 1, sit = false, who = null;
      const L = A.P; if (L.length) { const q = L[b.i % L.length], k = Math.floor(b.i / L.length); if (q.still > 1.5 || q.act === 'pet') { who = q; const h = q.y + q.top; if (k === 0) { tx = q.x + Math.sin(q.yaw) * 0.27; ty = h - 0.3; tz = q.z + Math.cos(q.yaw) * 0.27; sit = true; } else { const a = T * 0.5 + (k / Math.max(1, Math.ceil(A.n / L.length) - 1)) * anTAU; tx = q.x + Math.sin(a) * 0.3; ty = h + 0.05 + Math.sin(T * 1.6 + k) * 0.03; tz = q.z + Math.cos(a) * 0.3; flap = 0.5; } } else if (q.sp > 1.2) { const s = q.back(0.6 + k * 0.42); if (s) { who = q; tx = s.x + Math.sin(T * 5 + k) * 0.12; ty = s.y + 1.15 + Math.sin(T * 4 + k * 1.3) * 0.14; tz = s.z + Math.cos(T * 4.4 + k) * 0.12; } } }
      if (!b.seen) { b.seen = true; b.x = tx; b.y = ty; b.z = tz; } const dx = tx - b.x, dy = ty - b.y, dz = tz - b.z, d = Math.hypot(dx, dy, dz), v = Math.min(d * 5, who ? 7 : 2.2), s = d > 1e-4 ? Math.min(1, (v * dt) / d) : 0; b.x += dx * s; b.y += dy * s; b.z += dz * s; if (d > 0.06) b.yaw += anW(Math.atan2(dx, dz) - b.yaw) * anX(7, dt); else if (sit && who) b.yaw += anW(who.yaw + Math.PI - b.yaw) * anX(5, dt);
      if (sit && d < 0.07 && !b.on) { b.on = true; A.on?.(who); } else if (!sit || d > 0.4) b.on = false; const slow = sit && d < 0.1, a = slow ? 0.75 + Math.sin(T * 2.2 + b.i) * 0.6 : Math.sin(T * (17 + (b.i % 4) * 2) + b.sd) * 0.95 * flap + 0.25, c = this.COL[b.sd % this.COL.length]; this.a.setXYZW(n, b.x, b.y, b.z, b.yaw); this.c.setXYZW(n, c[0], c[1], c[2], a); n++;
    }
    this.g.instanceCount = n; this.o.visible = n > 0; if (n) this.a.needsUpdate = this.c.needsUpdate = true;
  }
  dispose() { this.o.removeFromParent(); this.g.dispose(); this.m.dispose(); }
}

/** 几个小块拼成一件，一次画完 */
const anMerge = (L) => { const P = [], N = [], C = [], c = new THREE.Color(); for (const [q, k] of L) { const g = q.index ? q.toNonIndexed() : q, n = g.attributes.position.count; for (const v of g.attributes.position.array) P.push(v); for (const v of g.attributes.normal.array) N.push(v); c.set(k); for (let i = 0; i < n; i++) C.push(c.r, c.g, c.b); } const o = new THREE.BufferGeometry(); o.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); o.setAttribute('normal', new THREE.Float32BufferAttribute(N, 3)); o.setAttribute('color', new THREE.Float32BufferAttribute(C, 3)); return o; };
const anPen = (p, x, z) => x > p[0] && x < p[2] && z > p[1] && z < p[3];

/** 绕开墙和桌椅找一条路。一次只算几十格，分到好几帧里，不卡 */
class AnPath {
  constructor(p, a, x, z) { Object.assign(this, { p, y: a.y, r: a.K.r * 0.85, x0: a.x, z0: a.z, x, z, C: 0.35, n: 0, best: null, done: false, way: null }); this.G = new Map([['0,0', { i: 0, j: 0, g: 0, f: 0, up: null }]]); this.open = [this.G.get('0,0')]; }
  step(k) {
    const C = this.C, tx = (this.x - this.x0) / C, tz = (this.z - this.z0) / C, h = (i, j) => Math.hypot(i - tx, j - tz); while (k-- > 0 && !this.done) {
      const o = this.open.pop(); if (!o || this.n > 1600) { this.done = true; break; } if (o.shut) continue; o.shut = true; if (h(o.i, o.j) < 1.1) { const W = []; for (let q = o; q; q = q.up) W.push([this.x0 + q.i * C, this.z0 + q.j * C]); this.way = W.reverse(); this.done = true; break; }
      for (let i = -1; i < 2; i++) for (let j = -1; j < 2; j++) { if (!i && !j) continue; const I = o.i + i, J = o.j + j, key = `${I},${J}`; let q = this.G.get(key); if (!q) { this.n++; k -= 0.5; this.G.set(key, (q = { i: I, j: J, g: 1e9, f: 0, up: null, shut: !this.p.walkable(this.x0 + I * C, this.z0 + J * C, this.y, this.r) })); } if (q.shut) continue; const g = o.g + Math.hypot(i, j); if (g < q.g) { q.g = g; q.f = g + h(I, J) * 1.15; q.up = o; let e = this.open.length; while (e > 0 && this.open[e - 1].f < q.f) e--; this.open.splice(e, 0, q); } }
    } return this.done;
  }
}

/** 一个人：走过的脚印、站了多久、多久没跑过 */
class AnMan {
  constructor(slot) { this.slot = slot; this.tr = []; this.s = 0; this.still = 0; this.calm = 9; this.x = 1e9; this.y = this.z = this.yaw = this.sp = 0; this.top = 1.1; this.act = null; this.live = false; }
  see(m, av, dt, w) {
    const jump = Math.hypot(m.x - this.x, m.z - this.z) > 3 || Math.abs(m.y - this.y) > 4; this.x = m.x; this.y = m.y; this.z = m.z; this.yaw = m.yaw; this.st = m.st; this.act = m.act || null; this.top = av?.top || 1.1; this.sp = Math.hypot(m.vx || 0, m.vz || 0); this.still = this.sp < 0.3 && m.st !== S.HELD ? this.still + dt : 0; this.calm = this.sp > 3.4 ? 0 : this.calm + dt; this.live = true;
    if (jump) { this.tr.length = 0; this.s = 0; } if (m.st === S.HELD) return; const l = this.tr.at(-1), d = l ? Math.hypot(m.x - l.x, m.z - l.z) : 9; if (d < 0.16) return; const wet = w.water(m.x, m.y, m.z), g = m.st === S.GROUND || wet ? m.y : w.col?.down(m.x, m.y + 0.3, m.z, 9)?.y ?? m.y; if (l) this.s += d; this.tr.push({ x: m.x, y: wet ? wet.y : g, z: m.z, s: this.s, wet: !!wet }); while (this.tr.length > 110) this.tr.shift();
  }
  /** 身后 D 米的那个脚印 */
  back(D) { const T = this.tr, l = T.at(-1); if (!l) return null; let s = this.s + Math.hypot(this.x - l.x, this.z - l.z) - D; if (s < T[0].s) return D < 2.6 ? T[0] : null; for (let i = T.length - 1; i > 0; i--) if (T[i - 1].s <= s) { const a = T[i - 1], b = T[i], k = anC((s - a.s) / Math.max(1e-4, b.s - a.s), 0, 1); return { x: a.x + (b.x - a.x) * k, y: a.y + (b.y - a.y) * k, z: a.z + (b.z - a.z) * k, wet: a.wet || b.wet }; } return l; }
}

// ====================== 四、玩法 ======================
export function animalMod() { return new AnPlay(); }
export class AnPlay {
  init(g) {
    this.g = g; this.net = g.net; this.T = g.toys; this.col = g.col; g.animals = this; Object.assign(this, { now: 0, t: 0, list: [], fish: [], P: [], mem: new Map(), todo: [], lim: {}, cool: {}, log: [], defs: new Map(), raw: new Map(), bub: new Map(), homes: [], seen: new Map(), pickT: 0, cur: null, hint: '' }); this.low = g.world.tierName === 'low';
    this.waters = (g.meta?.waters || []).map((q) => { const xs = q.poly.map((p) => p[0]), zs = q.poly.map((p) => p[1]); return { y: q.y, node: q.node, poly: q.poly, b: [Math.min(...xs), Math.max(...xs), Math.min(...zs), Math.max(...zs)] }; });
    this.items = AN.items.map((q) => ({ ...q, A: [], things: {} })); this.byIx = new Map(this.items.map((q) => [q.ix, q])); this.of = (k) => this.items.filter((q) => q.k === k);
    this.fx = new AnFx(g.world.scene, this.low ? 220 : 480); const me = this; this.near = { get t() { me.press(); return ''; } }; this.names(); this.looks(); this.hookModel(); this.hookNet(); this.hookTip(); this.eatInit();
    const areas = []; for (const it of this.of('蝶')) for (const a of it.area || []) areas.push({ it, x: a[0], y: a[1], z: a[2], w: a[3], d: a[4], n: Math.min(it.p?.follow || 6, this.low ? 6 : 8), P: [], on: (q) => { if (q?.me) this.say('叮', null, 0.7); } }); this.fly = areas.length ? new AnFly(g.world.scene, areas) : null;
    for (const it of this.of('喂鱼')) it.F = (it.s || []).map((s) => this.shore(s)); this.sync();
  }
  // ---------- 找模型 ----------
  names() {
    this.want = new Map(); const put = (n, w) => { const b = anBase(n); if (!this.want.has(b)) this.want.set(b, w); };
    for (const it of this.items) { let i = 0; for (const n of it.node) { if (/_翅[左右]$/.test(n)) { this.want.set(anClean(n), { wing: true }); continue; } const kind = it.k === '蝶' ? null : /网球/.test(n) ? 'ball' : anKind(n) || 'thing'; if (kind) put(n, { it, i, kind, raw: n }); i++; } }
    const a = this.g.world.sceneDef?.anim || {}; for (const d of a.animals || []) { const k = anKind(d.node); if (k) put(d.node, { it: null, i: 0, kind: k, raw: d.node }); } for (const f of a.fish || []) for (const n of f.nodes || [f.node]) if (n) { put(n, { it: null, i: 0, kind: 'fish', raw: n }); this.want.set(anClean(n), this.want.get(anBase(n))); }
    this.carrots = [...this.want].filter(([, w]) => /^(rabbit|alpaca|deer)$/.test(w.kind)).map(([n]) => n).sort().slice(0, 28);
  }
  hookModel() {
    const w = this.g.world, K = w.keepNames, A = w.anims, put = (n) => { K?.add(n); K?.add(anClean(n)); }; for (const [n, q] of this.want) { if (q.kind === 'thing') continue; put(n); if (q.raw) { put(q.raw); put(q.raw.replace(/_体$/, '')); } }
    if (A) { const oa = A.addAnimal, of = A.addFish; if (oa) A.addAnimal = (n, an) => { let sk = false; n.traverse((q) => { if (q.isSkinnedMesh) sk = true; }); if (sk || !this.want.has(anBase(an.node))) oa.call(A, n, an); }; if (of) A.addFish = (n, f) => { let sk = false; n.traverse((q) => { if (q.isSkinnedMesh) sk = true; }); if (sk) of.call(A, n, f); else this.defs.set(n, f); }; } // 带骨头的还给原来那套管
    w.hooks?.push((id, p, group) => this.scan(group)); if (w.scene) this.scan(w.scene);
  }
  scan(root) {
    let got = 0; const go = (o) => { const b = anBase(o.name), w = b && (this.want.get(b) || this.want.get(anClean(o.name))); if (w && !w.wing && !this.seen.has(o)) { let sk = false, mesh = false; o.traverse((q) => { if (q.isSkinnedMesh) sk = true; if (q.isMesh) mesh = true; }); if (sk) return; if (mesh) { this.seen.set(o, 1); this.bindOne(o, b, w); got++; return; } } for (const c of [...o.children]) go(c); }; go(root); if (got) this.sync(); return got;
  }
  bindOne(o, name, w) {
    if (w.kind === 'thing' || w.kind === 'ball') { const b = new THREE.Box3().setFromObject(o), c = b.getCenter(new THREE.Vector3()), q = { x: c.x, y: b.min.y, top: b.max.y, z: c.z, o }; if (w.it) w.it.things[name] = q; if (w.kind === 'ball') this.ballAt(q); return; }
    const dup = anClean(o.name).match(/~(\d+)$/), a = new AnOne(dup ? `${name}~${dup[1]}` : name, w.kind, w.it, dup && w.it ? w.it.A.length : w.i); if (!a.bind(o, this.g)) return; this.homes.push(a); if (w.kind === 'fish') { this.lane(a, this.defs.get(o)); this.fish.push(a); } else this.list.push(a); if (w.it) w.it.A[a.i] = a; if (w.it?.k === '骑') this.saddle(a); if (w.it?.k === '抱') this.cuddly(a);
    if (a.kind !== 'fish' && a.sh.sure < 0.12) this.log.push(['脸朝哪拿不准', a.name, +a.sh.sure.toFixed(2)]);
  }
  // ---------- 地方 ----------
  water(x, y, z) { for (const w of this.waters) if (x > w.b[0] && x < w.b[1] && z > w.b[2] && z < w.b[3] && y < w.y + 0.05 && y > w.y - 2.6 && inPoly(x, z, w.poly)) return w; return null; }
  pond(x, y, z) { let r = null; for (const w of this.waters) if (x > w.b[0] && x < w.b[1] && z > w.b[2] && z < w.b[3] && Math.abs(y - w.y) < 2.6 && inPoly(x, z, w.poly) && (!r || Math.abs(y - w.y) < Math.abs(y - r.y))) r = w; return r; }
  /** 撞到硬东西了吗。动物自己的身子有些也算进了硬东西里，不算它 */
  hits(x, y, z, r) { const c = this.col?.deepest(x, y, z, r); if (!c) return false; for (const h of this.homes) if (h.K && Math.abs(c.x - h.hx) < 0.75 && Math.abs(c.z - h.hz) < 0.75 && Math.abs(c.y - h.hy) < 1.8) return false; return true; }
  flat(x, y, z) { const q = this.col?.down(x, y + 0.7, z, 1.4); return !!q && q.ny > 0.86 && Math.abs(q.y - y) < 0.16 && !this.water(x, q.y - 0.02, z); }
  clear(x0, z0, x1, z1, y, r) { const d = Math.hypot(x1 - x0, z1 - z0), n = Math.ceil(d / 0.35); for (let i = 0; i <= n; i++) { const k = n ? i / n : 0, x = x0 + (x1 - x0) * k, z = z0 + (z1 - z0) * k; if (this.hits(x, y + r + 0.14, z, r) || !this.flat(x, y, z)) return false; } return true; }
  /** 这只平时去的几个地方：两两之间都走得通，才算 */
  nooks(a) { const K = a.K, L = [[a.hx, a.hz]]; if (K.roam && !a.sh.lie && this.flat(a.hx, a.hy, a.hz)) for (let j = 0; j < 14 && L.length < 5; j++) { const an = anRnd(a.sd, 10, j) * anTAU, r = K.roam * (0.35 + 0.65 * anRnd(a.sd, 11, j)), x = a.hx + Math.sin(an) * r, z = a.hz + Math.cos(an) * r; if (L.every((q) => this.clear(q[0], q[1], x, z, a.hy, K.r))) L.push([x, z]); } a.spots = L; }
  /** 岸边这一点，往哪儿撒算撒进水里 */
  shore(s) { let best = null; for (let i = 0; i < 24; i++) { const an = (i / 24) * anTAU; for (let r = 0.5; r < 4.5; r += 0.25) { if (best && r >= best[3]) break; const x = s[0] + Math.sin(an) * r, z = s[2] + Math.cos(an) * r, w = this.pond(x, s[1], z); if (w) { best = [x + Math.sin(an) * 0.7, w.y, z + Math.cos(an) * 0.7, r]; if (!this.pond(best[0], s[1], best[2])) { best[0] = x; best[2] = z; } break; } } } return best || [s[0], s[1], s[2], 0]; }
  // ---------- 鱼 ----------
  lane(a, f) {
    const pj = f?.range || f?.x_swim_poly; let poly = pj ? pj.map((p) => [p[0], -p[1]]) : null; const w = this.pond(a.hx, a.hy, a.hz); poly ||= w?.poly; const m = a.L + 0.12; a.pool = w || null; a.top = w ? w.y - a.H - 0.03 : 1e9;
    if (!poly) { a.lane = (T) => [a.hx + Math.sin(T * 0.5 + a.sd) * 0.5, a.hz + Math.cos(T * 0.41 + a.sd) * 0.5]; return; } const xs = poly.map((p) => p[0]), zs = poly.map((p) => p[1]), b = [Math.min(...xs), Math.max(...xs), Math.min(...zs), Math.max(...zs)], X = b[1] - b[0], Z = b[3] - b[2], cx = (b[0] + b[1]) / 2, cz = (b[2] + b[3]) / 2, v = 0.22 + anRnd(a.sd, 1) * 0.3, p1 = anRnd(a.sd, 2) * anTAU, p2 = anRnd(a.sd, 3) * anTAU; a.box = b;
    if (a.L > 0.6) { const room = Math.max(0, Math.min(1.2, a.hx - a.L - b[0], b[1] - a.hx - a.L)); a.big = true; a.lane = (T) => [a.hx + Math.sin(T * 0.2 + p1) * room, a.hz]; } // 一整群做成一件的
    else if (Math.min(X, Z) < a.L * 6) { const long = X >= Z, R = Math.max(0, (long ? X : Z) / 2 - m); a.lane = (T) => { const u = Math.sin((T * v) / Math.max(R, 0.3) + p1) * R; return long ? [cx + u, a.hz] : [a.hx, cz + u]; }; }
    else if (poly.length === 4) { const Rx = Math.max(0, X / 2 - m), Rz = Math.max(0, Z / 2 - m); a.lane = (T) => [cx + Math.sin((T * v) / Math.max(1, Rx) + p1) * Rx, cz + Math.sin((T * v * 0.8) / Math.max(0.6, Rz) + p2) * Rz]; }
    else { const G = 48, D = []; for (let i = 0; i < G; i++) { const an = (i / G) * anTAU; let r = 0; while (r < 40 && inPoly(cx + Math.sin(an) * (r + 0.2), cz + Math.cos(an) * (r + 0.2), poly)) r += 0.2; D.push(Math.max(0, r - m)); } const mean = D.reduce((s, q) => s + q, 0) / G, fr = 0.3 + anRnd(a.sd, 4) * 0.55, dir = anRnd(a.sd, 5) < 0.5 ? -1 : 1; a.lane = mean < 0.3 ? () => [a.hx, a.hz] : (T) => { const an = p1 + (dir * T * v) / (mean * fr + 0.4), u = ((((an / anTAU) % 1) + 1) % 1) * G, i = Math.floor(u) % G, k = u - Math.floor(u), r = (D[i] * (1 - k) + D[(i + 1) % G] * k) * (fr + Math.sin(T * 0.23 + p2) * 0.1); return [cx + Math.sin(an) * r, cz + Math.cos(an) * r]; }; } // 弯弯的池子：绕着中间游
  }
  swim(dt, T) {
    const c = this.g.world.camera.position, max = this.low ? 12 : 24; let n = 0; for (const a of this.fish) a.d = Math.hypot(a.x - c.x, a.z - c.z, (a.y - c.y) * 0.5); if ((this.fishT = (this.fishT || 0) - dt) < 0) { this.fishT = 0.5; this.fish.sort((p, q) => p.d - q.d); }
    const glass = this.P.filter((q) => q.still > 0.25 || q.act === 'push'), fed = this.fed || []; for (let i = fed.length; i--; ) if (((this.now - fed[i].t1) | 0) > 0) fed.splice(i, 1);
    for (const a of this.fish) {
      if (a.d > 30 || n >= max) { a.off = true; continue; } n++; const p = a.lane(T); let tx = p[0], tz = p[1], ty = Math.min(a.top, a.hy + Math.sin(T * 0.7 + a.sd) * 0.03), v = 0.7, eat = 0; const s = anRnd(a.sd, 7), it = a.it;
      for (const f of fed) if (Math.hypot(f.x - a.x, f.z - a.z) < 14 && (!a.pool || inPoly(f.x, f.z, a.pool.poly)) && Math.abs(f.y - a.y) < 2.6) { const an = s * anTAU + T * (s < 0.5 ? 0.5 : -0.5), r = 0.18 + anRnd(a.sd, 8) * 0.75; tx = f.x + Math.sin(an) * r; tz = f.z + Math.cos(an) * r; if (a.pool && !inPoly(tx, tz, a.pool.poly)) { tx = f.x; tz = f.z; } ty = Math.min(a.top, f.y - 0.06); v = anC(Math.hypot(tx - a.x, tz - a.z) * 1.6, 1.6, 6); eat = 1; }
      if (!eat && a.box && (a.big || /F1B/.test(a.name))) for (const q of glass) { const R = a.big ? 4.2 : 2.2; if (Math.abs(q.y - a.hy) > 2.6 || Math.hypot(q.x - a.hx, q.z - a.hz) > R + 1) continue; const l = a.big ? a.L * 0.6 : 0.12, lo = a.box[0] + (a.big ? a.L : a.L + 0.05), hi = a.box[1] - (a.big ? a.L : a.L + 0.05), an = T * (a.big ? 0.8 : 3) + s * 6; tx = anC(q.x + Math.sin(an) * l * 2, Math.min(lo, hi), Math.max(lo, hi)); ty = Math.min(a.top, a.hy + Math.cos(an) * (a.big ? 0.15 : 0.1)); v = 1.3; break; }
      if (a.off !== false) { a.off = false; if (Math.hypot(tx - a.x, tz - a.z) > 1) { a.x = tx; a.z = tz; } } const dx = tx - a.x, dz = tz - a.z, d = Math.hypot(dx, dz), k = d > 1e-5 ? Math.min(1, (v * dt) / d) : 0; a.x += dx * k; a.z += dz * k; a.y += (ty - a.y) * anX(3, dt); a.v += (Math.min(d / Math.max(dt, 1e-3), v) - a.v) * anX(5, dt); if (!a.big && d > 0.003) a.yaw += anC(anW(Math.atan2(dx, dz) - a.yaw), -5 * dt, 5 * dt); void it;
      a.ph -= dt * (5 + a.v * 9); a.U.uAnF.value.set(a.ph, 0.13 + Math.min(0.12, a.v * 0.08), 0, 0); a.put(anM.compose(anV.set(a.x, a.y, a.z), anQ.setFromEuler(anE.set(eat ? -0.35 : 0, a.yaw, a.big ? Math.sin(T * 0.6 + s * 6) * 0.05 : 0)), anOne));
    }
  }
  // ---------- 平时 ----------
  walk(a, x, z, y, sp, dt, near = 0.05) {
    const dx = x - a.x, dz = z - a.z, d = Math.hypot(dx, dz); let v = 0; if (d > near) { const off = anW(Math.atan2(dx, dz) - a.yaw); a.yaw += anC(off, -7 * dt, 7 * dt); if (Math.abs(off) < 1.2) { const s = Math.min(1, (sp * dt) / d); v = sp; a.x += dx * s; a.z += dz * s; } } if (y != null) { const e = y - a.y; a.y += Math.abs(e) > 1.5 ? e : e * anX(12, dt); } a.v += (v - a.v) * anX(10, dt); a.ph += ((v * dt) / a.K.step) * anTAU; return d;
  }
  stand(a, dt) { a.v += -a.v * anX(10, dt); }
  goal(a, T) { const K = a.K, P = K.stay[0] + (K.stay[1] - K.stay[0]) * anRnd(a.sd, 0), n = Math.floor(T / P + anRnd(a.sd, 1)), L = a.spots || [[a.hx, a.hz]], i = Math.floor(anRnd(a.sd, 2, n) * L.length); return { x: L[i][0], z: L[i][1], yaw: i || a.K.roam ? a.hyaw + (anRnd(a.sd, 3, n) - 0.5) * (i ? 5 : 0.9) : a.hyaw }; }
  idle(a, dt, T) {
    if (!a.spots) this.nooks(a); const g = a.sh.lie || a.kind === 'parrot' ? { x: a.hx, z: a.hz, yaw: a.hyaw } : this.goal(a, T); if (a.fresh !== false) { a.fresh = false; if (!a.way.length) { a.x = g.x; a.z = g.z; a.y = a.hy; a.yaw = g.yaw; } }
    const m = this.close(a), face = a.mood?.who != null ? this.mem.get(a.mood.who) : null; if (this.shy(a, m, T)) return; if (face && !a.sh.lie && a.kind !== 'parrot' && a.mood.k !== '翻') a.yaw += anC(anW(Math.atan2(face.x - a.x, face.z - a.z) - a.yaw), -3 * dt, 3 * dt);
    const d = Math.hypot(g.x - a.x, g.z - a.z); if (a.mood || d < 0.05) { this.stand(a, dt); if (d < 0.05 && !a.mood) a.yaw += anC(anW(g.yaw - a.yaw), -0.8 * dt, 0.8 * dt); return; }
    if (d > a.K.roam * 2.2 + 1) { this.end(a); return; } this.walk(a, g.x, g.z, a.hy, a.K.sp, dt);
  }
  /** 离它最近的人 */
  close(a) { let r = null; for (const q of this.P) { if (Math.abs(q.y - a.y) > 2.4) continue; const d = Math.hypot(q.x - a.x, q.z - a.z); if (!r || d < r.d) r = { q, d }; } return r; }
  /** 胆小的：有人跑过来就躲；都慢下来了，自己走过来 */
  shy(a, m, T) {
    if (!/^(deer|cat|rabbit)$/.test(a.kind) || !m || a.sh.lie) return false; const R = a.kind === 'deer' ? 3 : 1.7, L = a.spots || [];
    if (m.d < R && m.q.calm < 0.05 && L.length > 1 && ((this.now - (a.shyT || -1e9)) | 0) > 2500) { a.shyT = this.now; let b = L[0], bd = -1; for (const s of L) { const d = Math.hypot(s[0] - m.q.x, s[1] - m.q.z); if (d > bd) { bd = d; b = s; } } a.mood = null; a.job = { k: '躲', x: b[0], z: b[1], t0: this.now }; if (a.kind === 'deer') this.say('鹿_咩', a, 0.5); return true; }
    const b = a.kind === 'deer' && !a.mood && T % 12 < 9 ? this.bold(T).get(a) : null; if (b && b.still > 1.6) { const g = this.goal(a, Math.floor(T / 12) * 12), gd = Math.hypot(g.x - b.x, g.z - b.z) || 1; a.job = { k: '来', slot: b.slot, dist: 1.15, ux: (g.x - b.x) / gd, uz: (g.z - b.z) / gd, t1: this.now + (12 - (T % 12)) * 1000, shy: true }; return true; } return false;
  }
  /** 这 12 秒里，哪只鹿胆子大走过来：离这个人最近的那只。只看共用的钟和人站的地方，所以每台挑的是同一只 */
  brave(q, T, M) { const t0 = Math.floor(T / 12) * 12; let r = null, bd = 6; for (const a of this.list) { if (a.kind !== 'deer' || a.sh.lie || M.has(a) || Math.hypot(a.hx - q.x, a.hz - q.z) > 14) continue; if (!a.spots) this.nooks(a); const g = this.goal(a, t0), d = Math.hypot(g.x - q.x, g.z - q.z); if (d < bd && this.clear(g.x, g.z, q.x + ((g.x - q.x) / d) * 1.2, q.z + ((g.z - q.z) / d) * 1.2, a.hy, a.K.r)) { bd = d; r = a; } } return r; }
  /** 先给每个站住的人分一只鹿，按几号人排着分：每台分出来一样 */
  bold(T) { const n = Math.floor(T / 12); if (this.bK === n && this.t - this.bT < 0.3) return this.bM; this.bK = n; this.bT = this.t; const M = (this.bM = new Map()); for (const q of [...this.P].sort((a, b) => a.slot - b.slot)) { if (q.still < 1) continue; const a = this.brave(q, T, M); if (a) M.set(a, q); } return M; }
  note(a) { const W = a.way, p = [a.x, a.y, a.z]; if (!W.length) { W.push(p); return; } const l = W.at(-1); if (Math.hypot(l[0] - a.x, l[2] - a.z) < 0.5) return; for (let i = 0; i < W.length - 3; i++) if (Math.hypot(W[i][0] - a.x, W[i][2] - a.z) < 0.55 && Math.abs(W[i][1] - a.y) < 0.6) { W.length = i + 1; return; } W.push(p); if (W.length > 300) W.shift(); }
  walkable(x, z, y, r) { const q = this.col?.down(x, y + 0.6, z, 1.2); if (!q || q.ny < 0.8 || Math.abs(q.y - y) > 0.3) return false; const gy = q.y; return !this.water(x, gy - 0.02, z) && !this.hits(x, gy + r + 0.14, z, r); }
  /** 事情做完了：原路走回去 */
  end(a) { a.job = { k: '回', t0: this.now }; }
  puff(a, x, y, z) { const near = (p) => this.P.some((q) => Math.hypot(q.x - p.x, q.z - p.z) < 30); const b = a.at(0.4, 0); if (near(b)) this.fx.add('烟', b, 5, { s: 0.45, life: 0.6, v: 0.5, up: 0.3 }); a.x = x; a.y = y; a.z = z; a.v = 0; const c = a.at(0.4, 0); if (near(c)) this.fx.add('烟', c, 5, { s: 0.45, life: 0.6, v: 0.5, up: 0.3 }); }
  job(a, dt, T) {
    const j = a.job, K = a.K, q = j.slot != null ? this.mem.get(j.slot) : null, late = (t) => ((this.now - t) | 0) > 0;
    if (j.k === '跟') { if (late(j.t1) || !q || (!q.live && late((j.lost ||= this.now) + 3000))) { this.end(a); return; } this.note(a); const p = q.back(j.gap); if (!p || (p.wet && a.kind !== 'duck')) { this.stand(a, dt); return; } const d = Math.hypot(p.x - a.x, p.z - a.z); if (d > 9 || Math.abs(p.y - a.y) > 3.2) { a.way.length = 0; a.lost = true; this.puff(a, p.x, p.y, p.z); return; } this.walk(a, p.x, p.z, p.wet ? p.y - a.H * 0.22 : p.y, anC(d * 2.4, K.sp, 6), dt, 0.07); return; }
    if (j.k === '躲') { const d = this.walk(a, j.x, j.z, a.hy, K.run, dt); if (d < 0.1 && late(j.t0 + 2600)) a.job = null; return; }
    if (j.k === '来') { if (j.shy && q?.live && late(j.t1 - 40) && q.still > 1 && this.bold(T + 0.05).get(a) === q) { const g = this.goal(a, Math.floor((T + 0.05) / 12) * 12), gd = Math.hypot(g.x - q.x, g.z - q.z) || 1; j.ux = (g.x - q.x) / gd; j.uz = (g.z - q.z) / gd; j.t1 += 12000; } if (!q?.live || late(j.t1) || (j.shy && q.calm < 0.05)) { j.shy && !q?.live ? (a.job = null) : this.end(a); return; } const dx = a.x - q.x, dz = a.z - q.z, d = Math.hypot(dx, dz) || 1, x = q.x + (j.ux ?? dx / d) * j.dist, z = q.z + (j.uz ?? dz / d) * j.dist; if (Math.hypot(x - a.x, z - a.z) > (j.near ? 0.3 : 0.12) && (j.ux !== undefined || d > j.dist) && !a.mood) { this.note(a); this.walk(a, x, z, this.col?.down(a.x, a.y + 0.6, a.z, 1.5)?.y ?? a.y, j.v || K.sp, dt); if (this.hits(a.x, a.y + K.r + 0.16, a.z, K.r * 0.7)) this.end(a); return; } this.stand(a, dt); a.yaw += anC(anW(Math.atan2(-dx, -dz) - a.yaw), -5 * dt, 5 * dt); if (j.hit) { const f = j.hit; j.hit = null; f(); } else if (j.shy && !j.sniff) { j.sniff = true; this.mood(a, '闻', 1.6, q.slot); } return; }
    if (j.k === '洗') { if (late(j.t1)) { this.puff(a, a.hx, a.hy, a.hz); a.job = null; a.wash = 0; return; } const k = anC(((this.now - j.t0) | 0) / 500, 0, 1); a.x = j.from[0] + (j.x - j.from[0]) * k; a.z = j.from[2] + (j.z - j.from[2]) * k; a.y = j.from[1] + (j.y - j.from[1]) * k; a.jump = Math.sin(k * Math.PI) * 0.35; a.v = 0; if (k >= 1 && j.done) { a.job = null; a.wash = 0; a.jump = 0; } return; }
    if (j.k === '叼') { this.fetch(a, j, dt); return; } if (j.k === '吃') { this.dine(a, j, dt, T); return; }
    if (j.k === '回') { const W = a.way; if (!W.length) { if (!a.lost && !j.dir && Math.hypot(a.x - a.hx, a.z - a.hz) < 9 && Math.abs(a.y - a.hy) < 0.3 && this.clear(a.x, a.z, a.hx, a.hz, a.hy, K.r)) j.dir = true; if (j.dir) { if (this.walk(a, a.hx, a.hz, a.hy, K.run * 0.7, dt) < 0.1) a.job = null; } else if (late(j.t0 + 1100)) { a.lost = false; this.puff(a, a.hx, a.hy, a.hz); a.job = null; } else this.stand(a, dt); return; } const m = this.close(a); if (late(j.t0 + 60000) || ((!m || m.d > 24) && W.length > 8)) { W.length = 0; a.lost = true; j.t0 = this.now - 2000; return; } const p = W.at(-1); if (this.walk(a, p[0], p[2], p[1], K.run * 0.75, dt, 0.12) < 0.35) W.pop(); if (!W.length && !a.lost) a.job = null; }
  }
  mood(a, k, sec, who = null) { a.mood = { k, t0: this.now, ms: sec * 1000, who }; }
  // ---------- 画 ----------
  draw(a, dt, T, full) {
    const K = a.K, U = a.U, m = a.mood; let age = 0; if (m) { age = (this.now - m.t0) | 0; if (age > m.ms || age < -4000) { a.mood = null; } age /= 1000; } const mk = a.mood?.k || '', left = a.mood ? m.ms / 1000 - age : 0; let hy = 0, hp = 0, hr = 0, br = 0, wag = 0, tail = 0, amp = 0, ph = a.ph, roll = 0, pit = 0, up = a.jump || 0, tw = 0;
    if (full) {
      const n = a.kind === 'parrot' && !mk ? null : this.eye(a); if (n) { hy = anC(anW(Math.atan2(n.x - a.x, n.z - a.z) - a.yaw), -1.05, 1.05); const h = a.y + K.head[0] * a.H, d = Math.max(0.35, Math.hypot(n.x - a.x, n.z - a.z)); hp = anC(-Math.atan2(n.y + n.top * 0.75 - h, d) * 0.6, -0.55, 0.4); } else { const s = Math.floor(T / 2.7 + a.sd * 1e-4), q = anRnd(a.sd, 20, s); hy = q < 0.45 ? (anRnd(a.sd, 21, s) - 0.5) * 1.5 : 0; hp = q > 0.75 ? 0.35 : (anRnd(a.sd, 22, s) - 0.5) * 0.2; hr = q > 0.45 && q < 0.6 ? 0.22 : 0; }
      a.ly += (hy - a.ly) * anX(5, dt); a.lp += (hp - a.lp) * anX(5, dt); a.lr = (a.lr || 0) + (hr - (a.lr || 0)) * anX(5, dt); hy = a.ly; hp = a.lp; hr = a.lr; if (a.low) { hy *= 0.45; hp *= 0.4; } br = Math.sin(T * 2.3 + a.sd) * 0.013; const gait = Math.min(1, a.v / Math.max(0.1, K.sp)), happy = K.wag && (mk || (n && a.kind === 'dog')) ? 1 : 0; wag = Math.sin(T * (happy ? 15 : 2.1) + a.sd) * (happy ? 0.34 : 0.09); amp = gait * K.step * (a.v > K.sp * 1.6 ? 0.26 : 0.17);
      if (K.hop && a.v > 0.05) { up += Math.abs(Math.sin(ph / 2)) * K.hop * gait; pit = -Math.cos(ph / 2) * Math.sign(Math.sin(ph / 2)) * 0.22 * gait; amp = 0; } else if (K.sway) { roll = Math.sin(ph) * K.sway * gait; amp *= 0.7; } else up += Math.abs(Math.sin(ph)) * 0.02 * a.H * gait;
      if (mk === '摸') { hp += -0.12 + Math.sin(age * 6) * 0.1; hr += Math.sin(age * 3.1) * 0.2; br += Math.sin(age * 9) * 0.012; } else if (mk === '吃') { hp += 0.28 + Math.sin(age * 12) * 0.1; } else if (mk === '闻') { hp += 0.12 + Math.sin(age * 15) * 0.05; } else if (mk === '蹭') { hr += Math.sin(age * 2.6) * 0.34; hy += Math.sin(age * 2.6) * 0.25; } else if (mk === '舔') { hp += -0.2 + Math.sin(age * 10) * 0.16; pit = -0.1; } else if (mk === '抖') { roll = Math.sin(age * 40) * 0.15 * anSt(0, 0.15, age) * anSt(0, 0.3, left); wag *= 1.6; } else if (mk === '学') { hr += Math.sin(age * 7) * 0.4; hp += Math.sin(age * 14) * 0.12; } else if (mk === '翻') { const k = anSt(0, 0.55, age) * anSt(0, 0.55, left); roll = 2.75 * k; up += (a.sh.back * (1 - Math.cos(roll))) / 2 + a.sh.W * Math.abs(Math.sin(roll)) * 0.7; hy *= 1 - k; hp *= 1 - k; if (age > 0.8 && left > 0.7) { tw = 1; ph = age * 21; amp = K.step * 0.2; } } if (a.job?.k === '躲') hp = -0.3;
    }
    let ox = 0, oz = 0; if (full && a.ride < 0 && !a.sh.lie && K.roam) for (const q of this.P) { const dx = a.x - q.x, dz = a.z - q.z, d = Math.hypot(dx, dz), R = K.r + 0.4; if (d < R && Math.abs(q.y - a.y) < 1.2) { ox += (d > 0.02 ? dx / d : 1) * (R - d); oz += (d > 0.02 ? dz / d : 0) * (R - d); } } a.ox = (a.ox || 0) + (ox - (a.ox || 0)) * anX(6, dt); a.oz = (a.oz || 0) + (oz - (a.oz || 0)) * anX(6, dt); a.hop = up; if (full && (a.fd > 0.002 || a.job?.k === '吃')) [hy, hp, hr, wag] = this.nibble(a, T, dt, [hy, hp, hr, wag]); const s = 1 - (a.held ? 0 : tw * 0.01); U.uAnH.value.set(hy, hp, hr, br); U.uAnG.value.set(ph, amp, wag, tail); a.put(anM.compose(anV.set(a.x + a.ox, a.y + up, a.z + a.oz), anQ.setFromEuler(anE.set(pit, a.yaw, roll)), anV2.set(s, s, s)));
    if (a.wings) { const f = mk === '学' ? 0.25 + Math.abs(Math.sin(age * 16)) * 0.9 : full && anRnd(a.sd, 30, Math.floor(T / 5)) < 0.12 ? Math.abs(Math.sin(T * 14)) * 0.5 : 0; if (f || a.flap) { a.flap = f; for (const [o, sg, m0] of a.wings) { anM.makeTranslation(sg * 0.03, a.H * 0.62, 0).multiply(anM2.makeRotationZ(sg * f)).multiply(anM3.makeTranslation(-sg * 0.03, -a.H * 0.62, 0)).multiply(m0); o.matrix.copy(o.parent.matrixWorld).invert().multiply(anM2.copy(a.o.matrixWorld).multiply(anM3.copy(a.C0).invert())).multiply(anM); o.updateMatrixWorld(true); } } }
  }
  /** 它在看谁：骑着它的不算 */
  eye(a) { const w = a.mood?.who; if (w != null && this.mem.get(w)?.live) return this.mem.get(w); if (a.v > a.K.sp * 1.5 || a.ride >= 0) return null; const m = this.close(a); return m && m.d < 4.6 ? m.q : null; }
  pick(dt) {
    if ((this.pickT -= dt) > 0) return; this.pickT = 0.25; const c = this.g.world.camera; c.getWorldDirection(anV2); const L = this.list.filter((a) => !a.held); for (const a of L) { a.d = Math.hypot(a.x - c.position.x, a.z - c.position.z, (a.y - c.position.y) * 1.5); const f = ((a.x - c.position.x) * anV2.x + (a.z - c.position.z) * anV2.z) / Math.max(1, a.d); a.s = a.d < SET.near && (f > 0.2 || a.d < 5) ? a.d * (a.job || a.ride >= 0 ? 0.5 : 1) : 1e6; } L.sort((p, q) => p.s - q.s).forEach((a, i) => { a.on = i < SET.move && a.s < 1e5; });
  }
  // ---------- 来吃：食槽（吃喝.js 管）、兔盆、鹿桶里有吃的，同一个圈里的走过来吃。谁来、站哪都用共用的钟算，每台差不多 ----------
  eatInit() {
    this.meals = new Map(); this.eatT = 0; this.piles = []; if (!EAT) return; const q = Math.sin, P = [[new THREE.SphereGeometry(0.17, 12, 6).scale(1, 0.3, 1), 0xd9b060]], C = [0xe8c572, 0xc9953f, 0x8fb552]; for (let i = 0; i < 46; i++) { const a = i * 2.4, r = i < 26 ? 0.17 * Math.sqrt(i / 26) : 0.17 + ((i * 7) % 20) / 110, y = i < 26 ? 0.052 * (1 - (r / 0.18) ** 2) + 0.004 : 0.006; P.push([new THREE.OctahedronGeometry(0.02, 0).scale(1, 0.7, 0.8).rotateY(i).translate(q(a) * r, y, Math.cos(a) * r), C[i % 3]]); } this.pileG = anMerge(P); this.pileM = new THREE.MeshLambertMaterial({ vertexColors: true });
    this.tubs = EAT.own.filter((o) => o.tub).map((o) => { const [r, h] = o.tub, y = this.col?.down(o.p[0], o.p[1] + 0.6, o.p[2], 2)?.y ?? 0, L = [[new THREE.CylinderGeometry(r, r * 0.84, h, 16, 1, true).translate(0, h / 2, 0), 0xa9713f], [new THREE.CylinderGeometry(r * 0.88, r * 0.88, 0.02, 16).translate(0, h - 0.07, 0), 0x6b4527], [new THREE.TorusGeometry(r, 0.022, 6, 20).rotateX(Math.PI / 2).translate(0, h, 0), 0xc58b52]]; for (const k of [0.25, 0.75]) L.push([new THREE.TorusGeometry(r * (0.84 + 0.16 * k) + 0.004, 0.012, 5, 20).rotateX(Math.PI / 2).translate(0, h * k, 0), 0x4d4a47]); const m = new THREE.Mesh(anMerge(L), new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide })); m.name = o.name; m.castShadow = m.receiveShadow = true; m.position.set(o.p[0], y, o.p[2]); this.g.world.scene?.add(m); const B = new MovingBox(o.name, o.p[0], y, y + h, o.p[2], r * 0.88, r * 0.88, 0); B.noCam = true; this.col?.addMoving?.(B); return m; });
  }
  /** 现在哪儿有吃的 */
  foods() { const R = [], q = EAT.trough; for (const f of this.g.feed?.list?.() || []) if (f.no === q.no && Math.abs(f.x - q.x) < 0.6 && Math.abs(f.y - q.y) < 0.6 && f.z > q.z[0] - 0.4 && f.z < q.z[1] + 0.4 && f.left > 0 && f.left < EAT.sec + 5) R.push(f); /* 只认真的在槽里的 */ for (const o of EAT.own) { const s = this.net.objs?.get(o.no); if (s?.val !== 1) continue; const a = anAgo(this.now, s) / 1000; if (a < EAT.sec) R.push({ no: o.no, x: o.p[0], y: o.p[1], z: o.p[2], left: EAT.sec - a, own: o }); } return R; }
  /** 没人喂的时候，每 0.4 秒看一眼，别的什么都不做 */
  feeding(dt) {
    if (!EAT || (this.eatT -= dt) > 0) return; this.eatT = 0.4; const L = this.foods(); if (!L.length && !this.meals.size) return; for (const [no, M] of this.meals) if (!L.some((f) => f.no === no)) { this.meals.delete(no); M.pile.visible = false; this.piles.push(M.pile); }
    const c = this.g.world.camera.position; for (const f of L) { let M = this.meals.get(f.no); if (!M) { if (Math.hypot(f.x - c.x, f.z - c.z) > 60) continue; M = { no: f.no, A: [], tried: new Set(), pile: this.piles.pop() || new THREE.Mesh(this.pileG, this.pileM) }; if (!M.pile.parent) this.g.world.scene?.add(M.pile); if (!f.own) { M.spill = M.pile.children[0] || new THREE.Mesh(this.pileG, this.pileM); M.pile.add(M.spill); M.spill.visible = true; } else if (M.pile.children[0]) M.pile.children[0].visible = false; this.meals.set(f.no, M); } const t0 = this.now - (EAT.sec - f.left) * 1000; if (M.t0 === undefined || Math.abs((t0 - M.t0) | 0) > 900) this.serve(M, f, t0); const k = anC(f.left / EAT.sec, 0, 1); M.pile.visible = true; M.pile.scale.set(0.6 + 0.4 * k, 0.25 + 0.75 * k, 0.6 + 0.4 * k); if (M.spill && M.n) M.spill.position.set(-M.n[0] / (0.6 + 0.4 * k), M.dy / (0.25 + 0.75 * k), 0); this.callIn(M, f.left); }
  }
  /** 刚倒下（或者又倒了一次） */
  serve(M, f, t0) {
    const moved = M.t0 === undefined || Math.hypot(f.x - M.x, f.z - M.z) > 0.3, n = f.own ? null : EAT.trough.no === f.no ? EAT.trough.n : null; Object.assign(M, { x: f.x, y: f.y, z: f.z, t0, n, own: f.own || null }); const gx = f.x + (n ? n[0] * 0.5 : 0), gz = f.z + (n ? n[1] * 0.5 : 0), sx = n ? gx : f.x + (f.own?.tub?.[0] || 0) + 0.3; M.gy = this.col?.down(sx, f.y + 0.4, gz, 2)?.y ?? 0; M.G = [gx, M.gy, gz]; M.pen = EAT.pens.find((p) => anPen(p, f.x + (n ? n[0] * 0.7 : 0), f.z + (n ? n[1] * 0.7 : 0))) || null; M.late = ((this.now - t0) | 0) > 2500; M.tried.clear();
    M.pile.position.set(M.G[0], n ? M.gy : f.y, M.G[2]); if (M.spill && n) { const y = this.col?.down(f.x - n[0] * 0.5, f.y + 0.4, f.z, 2)?.y ?? M.gy; M.dy = y - M.gy; } if (moved) for (const a of M.A) if (a.job?.k === '吃' && a.job.st < 3) Object.assign(a.job, { st: 0, spot: null, path: null, t0: this.now, wait: 0.3, late: false });
  }
  /** 叫谁来：同一个圈、离得近、没被骑没被抱、不是一直卧着的 */
  callIn(M, left) {
    const j0 = (a) => !!a.job;
    M.A = M.A.filter((a) => a.job?.k === '吃' && a.job.no === M.no && a.job.st < 3); if (M.A.length >= EAT.max || left < 7 || !M.pen) return; const T0 = (((M.t0 % 4294967296) + 4294967296) % 4294967296) / 1000, C = []; let nk = 4;
    for (const a of this.list) { const j = a.job; if (!a.K || !EAT.sp[a.kind] || a.sh.lie || a.held || a.ride >= 0 || M.tried.has(a) || (j && !(j.k === '回' && !a.lost) && !(j.k === '来' && j.shy)) || !anPen(M.pen, a.hx, a.hz) || Math.abs(a.hy - M.gy) > 1.2) continue; if (!a.spots) { if (nk-- <= 0) return; this.nooks(a); } const g = this.goal(a, T0), d = Math.hypot(g.x - M.x, g.z - M.z); if (d < EAT.hear) C.push([d + (a.low ? 5 : 0), a]); }
    C.sort((p, q) => p[0] - q[0] || (p[1].name < q[1].name ? -1 : 1)); for (const [, a] of C.slice(0, EAT.max - M.A.length)) { a.mood = null; a.fresh = false; const old = ((this.now - M.t0) | 0) > 2500; const g = this.goal(a, T0); if (M.late && !j0(a)) { a.x = g.x; a.z = g.z; a.y = a.hy; } a.job = { k: '吃', no: M.no, st: 0, at: [g.x, g.z], t0: M.late || !old ? M.t0 : this.now, late: M.late, wait: 0.5 + anRnd(a.sd, 60) * 1.1, hold: 0, re: 0 }; M.A.push(a); } M.late = false;
  }
  /** 头要低多少、离吃的多远，嘴才正好碰到 */
  reach(a, y) { const K = a.K, ny = K.neck[0] * a.H, nz = K.neck[1] * a.L, dy = K.head[0] * a.H - ny, dz = K.head[1] * a.L - nz, d = Math.hypot(dy, dz) || 1; if (a.low) return [K.head[1] * a.L, 0.08]; const q = Math.acos(anC((y + a.H * 0.05 - ny) / d, -0.96, 0.9)); return [nz + d * Math.sin(q), q - Math.atan2(dz, dy)]; }
  /** 路上不能进的地方：圈外、墙、别的动物（人只在被挡住以后才算） */
  road(a, M, j) {
    const B = []; for (const b of this.list) { if (b === a || !b.K || b.held || Math.abs(b.y - a.y) > 1.2) continue; const e = b.job?.k === '吃' && b.job.st < 2; if (e) continue; const r = (b.sh.lie ? Math.max(b.K.r, b.L * 0.6) : b.K.r) + a.K.r * 0.7; if (Math.hypot(b.x - a.x, b.z - a.z) > r) B.push([b.x, b.z, r]); } if (j.re) for (const q of this.P) if (Math.hypot(q.x - a.x, q.z - a.z) > a.K.r + 0.3) B.push([q.x, q.z, a.K.r + (a.kind === 'rabbit' ? 0.24 : 0.42)]);
    const pen = j.guest ? null : M.pen, free = (x, z, y, r) => (!pen || anPen(pen, x, z)) && B.every((b) => Math.hypot(b[0] - x, b[1] - z) > b[2]) && this.walkable(x, z, y, r); return { walkable: free, line: (x0, z0, x1, z1) => { const n = Math.ceil(Math.hypot(x1 - x0, z1 - z0) / 0.3); for (let i = 1; i <= n; i++) if (!free(x0 + ((x1 - x0) * i) / n, z0 + ((z1 - z0) * i) / n, a.y, a.K.r * 0.85)) return false; return true; } };
  }
  /** 站哪儿吃：食槽边一字排开，中间留给人；盆和桶围一圈 */
  seatFor(a, M, j) {
    const K = a.K, [ax, az] = !j.re && j.at ? j.at : [a.x, a.z], bun = a.kind === 'rabbit', low = a.low || (M.n && bun), y = (low ? M.gy + 0.03 : M.y + 0.03) - M.gy, [D0, pit] = this.reach(a, y), R = [], used = M.A.filter((b) => b !== a && b.job?.spot).map((b) => b.job.spot); let D = D0;
    if (M.n && !bun) { const s = [-M.n[1], M.n[0]]; if (a.low) D += 0.16; for (const u of [-1, 1, -1.85, 1.85, -2.7, 2.7]) { const x = M.x + M.n[0] * D + s[0] * u, z = M.z + M.n[1] * D + s[1] * u; R.push({ x, z, yaw: Math.atan2(-M.n[0], -M.n[1]), w: Math.hypot(x - ax, z - az) + Math.abs(u) * 1.5 }); } }
    else { const sg = M.n && (a.x - M.x) * M.n[0] + (a.z - M.z) * M.n[1] < 0 ? -1 : 1, cx = M.n ? M.x + M.n[0] * 0.5 * sg : M.x, cz = M.n ? M.z + M.n[1] * 0.5 * sg : M.z, b0 = Math.atan2(ax - cx, az - cz); if (a.low && M.own?.tub) D += M.own.tub[0]; if (bun) D += 0.09; /* 站在盆边沿吃，三只才围得下 */  for (let k = 0; k < 12; k++) { const an = b0 + (k % 2 ? -1 : 1) * Math.ceil(k / 2) * 0.524; R.push({ x: cx + Math.sin(an) * D, z: cz + Math.cos(an) * D, yaw: an + Math.PI, w: k }); } }
    const gap = M.n && !bun ? 0.75 : Math.max(0.24, K.r * 1.9), rd = this.road(a, M, { ...j, re: 1 }), S0 = R.filter((s) => !(j.bad || []).slice(-9).some((q) => Math.hypot(q.x - s.x, q.z - s.z) < 0.12) && used.every((q) => Math.hypot(q.x - s.x, q.z - s.z) > gap) && rd.walkable(s.x, s.z, M.gy, K.r * 0.75)).sort((p, q) => p.w - q.w)[0]; return S0 ? { ...S0, D: D0, y: (M.n && bun ? a.y : M.gy) + y, pit } : null;
  }
  /** 抱来的兔子放在食槽边：有吃的先吃，没有就闻一闻，等一会儿 */
  guest(a) { const q = EAT?.trough; if (!q || a.kind !== 'rabbit' || Math.abs(a.x - q.x) > 2.4 || a.z < q.z[0] - 1.2 || a.z > q.z[1] + 1.2 || a.y > q.y) return; a.job = { k: '吃', no: q.no, guest: true, st: -1, t0: this.now, wait: 0.2, hold: 0, re: 0, t1: this.now + 12000 }; }
  join(a, j, M) { M.A = M.A.filter((b) => b.job?.k === '吃' && b.job.no === M.no && b.job.st < 3); if (M.A.length >= EAT.max) { const b = M.A.pop(); Object.assign(b.job, { st: 3, t1: this.now + 200 }); } M.A.push(a); a.mood = null; j.st = 0; j.t0 = this.now; }
  miss(a, j, M) { if (j.guest) { const z = M.G[2], sg = (a.x - M.x) * M.n[0] < 0 ? -1 : 1, cx = M.x + M.n[0] * 0.5 * sg; if (Math.hypot(cx - a.x, z - a.z) < 1.4) { j.spot = { x: a.x, z: a.z, yaw: Math.atan2(cx - a.x, z - a.z), D: this.reach(a, 0.03)[0], y: a.y + 0.03, pit: this.reach(a, 0.03)[1] }; j.route = []; j.path = null; j.st = 2; return; } } /* 抱来的没位子，就在原地吃 */ if (j.spot) (j.bad ||= []).push(j.spot); j.spot = j.path = null; if (j.re && ++j.re < 14) { j.again = this.now + (j.bad?.length % 4 ? 300 : 1500); return; } M.tried.add(a); M.A = M.A.filter((b) => b !== a); if (j.guest || a.way.length) this.end(a); else a.job = null; }
  dine(a, j, dt, T) {
    const M = this.meals.get(j.no), K = a.K, sp = EAT.sp[a.kind], aft = (t) => ((this.now - t) | 0) >= 0, turn = (w, v) => { a.yaw += anC(anW(w - a.yaw), -v * dt, v * dt); };
    if (j.st === -1) { this.stand(a, dt); if (M && Math.hypot(M.x - a.x, M.z - a.z) < 4) this.join(a, j, M); else if (aft(j.t1)) this.end(a); else if (!a.mood && Math.floor(T / 2) % 2) this.mood(a, '闻', 1.5); return; }
    if (!M && j.st < 3) { j.st = 3; j.t1 = this.now + 500 + anRnd(a.sd, 61) * 1300; if (j.ate) { this.mood(a, '蹭', 1.4); this.love(a, 1); } }
    if (j.st === 3) { this.stand(a, dt); if (aft(j.t1)) this.end(a); return; }
    if (j.st === 0) {
      this.stand(a, dt); turn(Math.atan2(M.x - a.x, M.z - a.z), 1.3); if (j.again && !aft(j.again)) return; if (!j.spot) { j.again = 0; j.spot = this.seatFor(a, M, j); if (!j.spot) { this.miss(a, j, M); return; } j.rd = this.road(a, M, j); const s = j.spot; j.route = j.rd.line(a.x, a.z, s.x, s.z) ? [[s.x, s.z]] : null; j.path = j.route ? null : new AnPath(j.rd, a, s.x, s.z); }
      if (j.path) { j.path.step(90); if (!j.path.done) return; const W = j.path.way; if (!W) { this.miss(a, j, M); return; } W.push([j.spot.x, j.spot.z]); j.path = null; j.route = []; let x = a.x, z = a.z, i = 1; while (i < W.length) { let k = Math.min(W.length - 1, i + 14); while (k > i && !j.rd.line(x, z, W[k][0], W[k][1])) k = Math.max(i, k - 3); j.route.push(W[k]); [x, z] = W[k]; i = k + 1; } }
      if (!aft(j.t0 + j.wait * 1000)) return; j.st = 1; j.hold = 0; if (j.late) { j.late = false; let go = sp * (((this.now - j.t0) | 0) / 1000 - j.wait); this.note(a); while (go > 0 && j.route.length) { const p = j.route[0], d = Math.hypot(p[0] - a.x, p[1] - a.z), k = Math.min(1, go / Math.max(d, 1e-3)); a.yaw = Math.atan2(p[0] - a.x, p[1] - a.z); a.x += (p[0] - a.x) * k; a.z += (p[1] - a.z) * k; this.note(a); go -= d; if (k >= 1) j.route.shift(); } if (!j.route.length) { j.st = 2; a.yaw = j.spot.yaw; } } return;
    }
    if (j.st === 1) {
      const p = j.route[0]; if (!p) { j.st = 2; return; } const left = Math.hypot(j.spot.x - a.x, j.spot.z - a.z), dx = p[0] - a.x, dz = p[1] - a.z, d = Math.hypot(dx, dz) || 1, ahead = (q, R) => { const x = q.x - a.x, z = q.z - a.z, l = Math.hypot(x, z); return l < R && (x * dx + z * dz) / (l * d || 1) > 0.4; };
      if (left < 1.8 && this.P.some((q) => Math.hypot(q.x - j.spot.x, q.z - j.spot.z) < K.r * 0.8 + 0.25)) { j.re++; j.spot = null; j.st = 0; return; } // 有人站了它的位子：换一个
      if (left > 0.25 && (this.P.some((q) => Math.abs(q.y - a.y) < 1.2 && ahead(q, K.r + (a.kind === 'rabbit' ? 0.12 : j.re ? 0.24 : 0.5))) || M.A.some((b) => b !== a && b.job?.k === '吃' && (b.job.st === 2 || M.A.indexOf(b) < M.A.indexOf(a)) && ahead(b, K.r + b.K.r)))) { this.stand(a, dt); if ((j.hold += dt) > 1) { j.hold = 0; j.re++; j.spot = null; j.st = 0; } return; } // 前面有人：等一下，再绕开
      this.note(a); const y = this.col?.down(a.x, a.y + 0.6, a.z, 1.5)?.y ?? a.y; if (this.walk(a, p[0], p[1], y, sp, dt, 0.04) < (j.route.length > 1 ? 0.3 : 0.06)) j.route.shift(); if (!j.route.length) j.st = 2; return;
    }
    const s = j.spot; this.stand(a, dt); a.x += (s.x - a.x) * anX(5, dt); a.z += (s.z - a.z) * anX(5, dt); turn(s.yaw, 4); j.ate = true; const b = Math.floor((T + anRnd(a.sd, 62) * 3) / 2.1); if (a.on && b !== j.b) { j.b = b; this.fx.add('食', { x: a.x + Math.sin(a.yaw) * s.D, y: s.y + 0.06, z: a.z + Math.cos(a.yaw) * s.D }, 3, { s: 0.06, up: 0.5, v: 0.3, g: 4, life: 0.45, r: 0.05 }); this.say('吃', a, 0.45, 0.8); }
  }
  /** 听见了先抬头；吃的时候低头一口一口，隔一会儿抬头嚼一嚼，尾巴甩一甩，耳朵抖一抖 */
  nibble(a, T, dt, V) { const j = a.job?.k === '吃' ? a.job : null, eat = j?.st === 2, u = (T + anRnd(a.sd, 63) * 9) % 5.6, f = a.fd || 0; a.fd = f + ((eat ? (u < 4.4 ? 1 : 0.3) : 0) - f) * anX(eat ? 5 : 7, dt); if (eat) a.fp = j.spot.pit; const k = a.fd; if (j?.st === 0) V[1] = V[1] * 0.3 - 0.27; V[0] *= 1 - k; V[1] = V[1] * (1 - k) + ((a.fp || 0) + Math.sin(T * 10.5 + a.sd) * 0.07) * k; V[2] = V[2] * (1 - k) + (eat && anRnd(a.sd, 64, Math.floor(T * 1.3)) < 0.3 ? Math.sin(T * 32) * 0.09 : 0); if (eat) V[3] = Math.sin(T * (u < 1.8 ? 14 : 2.4) + a.sd) * (u < 1.8 ? 0.32 : 0.1); return V; }
  /** 往兔盆、鹿桶里倒 */
  pour(o) { const H = this.g.hands, k = H?.what?.()?.kind; if (!k) this.lend(SET.look.feed, 0.9); this.play('push', 0.6); this.net.objOp(o.no, OP.SET, 1, [...o.p, 0]); this.say('撒'); const b = this.g.body; this.fx.add('食', { x: (o.p[0] + b.x) / 2, y: o.p[1] + 0.5, z: (o.p[2] + b.z) / 2 }, 10, { dx: (o.p[0] - b.x) * 0.7, dz: (o.p[2] - b.z) * 0.7, up: 0.5, g: 4, s: 0.08, life: 0.7 }); if (k === 22) this.g.eat?.away?.(); }
  // ---------- 骑羊驼：谁骑、别人看到在哪、下来 ----------
  saddle(a) {
    const T = this.T, it = a.it, h = a.sh.back; a.rid = it.no + a.i; if (!T?.seat || a.sh.lie) { this.log.push(['卧着的，先不给骑', a.name]); return; }
    a.seat = T.seat({ id: a.rid, kind: 'alpaca', label: it.t, reach: it.r + 0.15, scale: 1, cam: { dist: 5.2, pitch: 0.3 }, act: () => 'ride', pose: (p, q) => { p.set(a.x, a.y + h + (a.hop || 0) - AN_SIT, a.z); q.setFromAxisAngle(anUP, a.yaw); }, exit: () => { const w = a.sh.W + 0.6; return [a.x + Math.cos(a.yaw) * w, a.y, a.z - Math.sin(a.yaw) * w, a.yaw]; } }); T.changed?.('动物', null);
  }
  riding(dt) {
    for (const it of this.of('骑')) for (const a of it.A) {
      if (!a?.seat) continue; const o = this.net.objs?.get(a.rid), w = o ? o.owner : 255, mine = w === this.net.slot && this.T.sit === a.seat, other = w !== 255 && w !== this.net.slot && !!this.mem.get(w)?.live;
      if (mine || other) { if (a.ride < 0) { a.job = null; a.mood = null; a.rv = 0; a.rt = this.now; a.fresh = false; this.say('羊驼_哼', a); } a.ride = w; this.note(a); if (other) this.trail(a, this.raw.get(w), dt); else this.mine = a; if (a.v > 0.6 && Math.floor(a.ph / Math.PI) !== a.hoof) { a.hoof = Math.floor(a.ph / Math.PI); this.say('蹄子', a, 0.5, 0.12); } }
      else if (a.ride >= 0) { a.ride = -1; this.end(a); if (this.mine === a) { this.mine = null; if (w === 255) this.net.objOp(a.rid, OP.SET, 0, [a.x, a.y, a.z, a.yaw]); } } // 告诉晚来的人它停在哪
      else if (a.fresh !== false && anIn(o?.pos, SET.zoo) && Math.abs(o.pos[1] - a.hy) < 3 && anAgo(this.now, o) < 60000) { a.fresh = false; [a.x, a.y, a.z] = o.pos; a.yaw = o.pos[3]; this.end(a); }
    }
  }
  trail(a, r, dt) { if (!r || !anIn([r.x, r.y, r.z, r.yaw], SET.zoo)) { this.stand(a, dt); return; } /* 骑的人跑到园子外面去了：羊驼不跟 */ const dx = r.x - a.x, dz = r.z - a.z, d = Math.hypot(dx, dz), k = d > 4 ? 1 : anX(16, dt), v = Math.min(6, (d * k) / Math.max(dt, 1e-3)); a.x += dx * k; a.z += dz * k; a.yaw += anW(r.yaw - a.yaw) * anX(14, dt); const g = this.col?.down(a.x, r.y + 0.4, a.z, 3); if (g && Math.abs(g.y - a.hy) < 3) a.y += (g.y - a.y) * (Math.abs(g.y - a.y) > 1.5 ? 1 : anX(12, dt)); a.v += (v - a.v) * anX(8, dt); a.ph += ((a.v * dt) / a.K.step) * anTAU; }
  /** 这一步走得过去吗：回地面高，走不过去回 null */
  pass(a, x, z) { const Z = SET.zoo; if (x < Z[0] || x > Z[2] || z < Z[1] || z > Z[3]) return null; const q = this.col.down(x, a.y + 0.8, z, 1.6); if (!q || q.ny < 0.7 || Math.abs(q.y - a.y) > 0.34) return null; const gy = q.y, w = this.pond(x, gy, z); if (w && w.y - gy > 0.22) return null; const s = Math.sin(a.yaw) * a.L * 0.5, c = Math.cos(a.yaw) * a.L * 0.5; for (const f of [0, 1]) if (this.hits(x + s * f, gy + 0.68, z + c * f, 0.3) && !this.hits(a.x + s * f, a.y + 0.68, a.z + c * f, 0.3)) return null; for (const p of this.P) if (!p.me && Math.abs(p.y - gy) < 1.2) { const d = Math.hypot(p.x - x - s, p.z - z - c); if (d < 0.7 && d < Math.hypot(p.x - a.x - s, p.z - a.z - c)) return null; } return gy; }
  drive(a, dt) {
    const R = SET.ride, i = this.inp || { x: 0, z: 0 }, b = this.g.body, len = Math.min(1, Math.hypot(i.x, i.z)); let want = len > 0.08 ? (i.run ? R.trot : R.walk) * Math.max(0.4, len) : 0; if (want) { const off = anW(Math.atan2(i.x, i.z) - a.yaw); a.yaw = anW(a.yaw + anC(off, -2.8 * dt, 2.8 * dt)); want *= anC(1.2 - Math.abs(off) / 2, 0.15, 1); }
    a.rv += anC(want - a.rv, -8 * dt, 5 * dt); let ok = false; if (a.rv > 0.02) for (const t of [0, 0.5, -0.5, 1, -1]) { const y = a.yaw + t, s = a.rv * dt * (t ? 0.7 : 1), x = a.x + Math.sin(y) * s, z = a.z + Math.cos(y) * s, g = this.pass(a, x, z); if (g != null) { a.x = x; a.z = z; a.gy = g; ok = true; break; } }
    if (!ok) { if (a.rv > 1.2) this.say('羊驼_哼', a, 0.7, 1.5); a.rv = 0; } a.y += ((a.gy ?? a.y) - a.y) * anX(12, dt); a.v = ok ? a.rv : 0; a.ph += ((a.v * dt) / a.K.step) * anTAU; b.vx = Math.sin(a.yaw) * a.v; b.vz = Math.cos(a.yaw) * a.v; b.vy = 0;
    if (this.t - (this.gateT || -9) > 0.8) for (const q of this.T.doors || []) if (!q.open && !q.heavy && Math.hypot(q.cx - a.x, q.cz - a.z) < 2.5 && Math.abs((q.y0 || 0) - a.y) < 1.5) { this.gateT = this.t; this.net.objOp(q.id, OP.SET, 1); }
    if (((this.now - a.rt) | 0) > R.sec * 1000) { this.fx.add('水', a.head(), 8, { dx: Math.sin(a.yaw), dz: Math.cos(a.yaw), up: 0.6, g: 5, s: 0.1, life: 0.7 }); this.say('噗', a); this.g.hud.toast('噗！羊驼累啦，让它歇一会儿'); this.T.leave(); }
  }
  // ---------- 抱、球、胡萝卜：都用 手上.js ----------
  looks() {
    const H = this.g.hands, L = SET.look; if (!H?.look) { this.log.push(['没有 手上.js，喂和抱先不拿东西', '', 0]); return; } const mat = (c) => new THREE.MeshLambertMaterial({ color: c }), M = (g, c, x = 0, y = 0, z = 0) => { const m = new THREE.Mesh(g, mat(c)); m.position.set(x, y, z); return m; }, G = (...a) => { const g = new THREE.Group(); g.add(...a); return g; }, reg = (k, o) => { if (!H.looks.has(k)) H.look(k, o); };
    reg(L.leaf, { name: '菜叶', on: 'hand', r: 0.1, h: 0.04, snd: { take: '窸窣' }, make: () => { const a = M(new THREE.SphereGeometry(0.09, 10, 6), 0x7cc04a), b = M(new THREE.CylinderGeometry(0.012, 0.016, 0.1, 6), 0xe6f0c8, 0, 0, -0.1); a.scale.set(0.85, 0.16, 1.2); b.rotation.x = Math.PI / 2; return G(a, b); } });
    reg(L.feed, { name: '鱼食', on: 'hand', r: 0.1, h: 0.05, snd: { take: '窸窣' }, make: () => G(M(new THREE.CylinderGeometry(0.055, 0.042, 0.075, 12), 0x6aa6c9), M(new THREE.CylinderGeometry(0.048, 0.048, 0.012, 12), 0xa8703c, 0, 0.036, 0)) });
    reg(L.carrot, { name: '胡萝卜', on: 'hand', r: 0.1, h: 0.06, at: [0, 0.05, 0.02], snd: { take: '啵' }, make: () => { const a = M(new THREE.ConeGeometry(0.036, 0.2, 10), 0xff8a2a, 0, -0.02, 0), g = G(a); a.rotation.x = Math.PI; for (let i = 0; i < 3; i++) { const l = M(new THREE.ConeGeometry(0.012, 0.1, 5), 0x4fa33a, 0, 0.12, 0); l.rotation.set(Math.sin(i * 2.1) * 0.35, 0, Math.cos(i * 2.1) * 0.35); g.add(l); } return g; } });
    const ball = () => M(new THREE.SphereGeometry(0.065, 14, 10), 0xcfe84a); reg(L.ball, { name: '网球', on: 'hand', r: 0.09, h: 0.065, e: 0.55, roll: 3.2, make: ball }); reg(L.rabbit, { name: '小兔子', on: 'carry', r: 0.15, h: 0.15, slow: 0.8, rot: [0, 1.1, 0], e: 0, snd: { take: '兔_咕', land: '窸窣' }, act: null }); reg(L.cat, { name: '小猫', on: 'carry', r: 0.15, h: 0.15, slow: 0.8, rot: [0, 1.2, 0], e: 0, snd: { take: '猫_喵', land: '窸窣' }, act: null });
    const it = this.of('球')[0], bi = it ? it.node.findIndex((n) => /网球/.test(n)) : -1; if (bi >= 0 && it.s?.[bi]) { const s = it.s[bi], y = this.col?.down(s[0], s[1] + 0.5, s[2], 2)?.y ?? s[1], m = ball(); m.position.set(s[0], y + 0.065, s[2]); this.g.world.scene.add(m); this.ball = { no: it.no + bi, home: [s[0], y, s[2]], m }; this.ball.u = H.unit(this.ball.no, { kind: L.ball, home: this.ball.home, back: 45 }); }
    const c = this.of('萝卜')[0]; if (c) this.root = H.unit(c.no, { kind: L.carrot, home: [0, -60, 0], back: 60 }); H.watch.push((this.onH = (k, u, s) => this.handed(k, u, s)));
  }
  ballAt(q) { q.o.matrixAutoUpdate = false; q.o.matrix.makeTranslation(0, -90, 0); q.o.updateMatrixWorld(true); } // 模型里那颗太小，换成大一点的，孩子才看得见
  cuddly(a) {
    const H = this.g.hands; if (!H?.unit) return; a.no = a.it.no + a.i; const tell = (home) => { if (!home) { if (!a.held) { a.held = true; a.job = null; a.mood = null; a.last = null; a.gone(); } } else if (a.held) { a.held = false; a.o.traverse((o) => { o.visible = true; }); a.hid = false; a.fresh = false; if (a.last) { [a.x, a.y, a.z] = a.last; a.way.length = 0; this.end(a); this.guest(a); } else { a.x = a.hx; a.y = a.hy; a.z = a.hz; } } };
    a.u = H.unit(a.no, { kind: a.kind === 'cat' ? SET.look.cat : SET.look.rabbit, home: [a.hx, a.hy, a.hz], h: a.H / 2, d: Math.min(0.17, a.sh.W * 1.3), back: 2.6, build: () => a.copy(), tell });
  }
  handed(k, u, s) { const me = this.net.slot; if (this.ball && u.no === this.ball.no) { if (k === '拿') this.mouth = null; if (k === '落' || k === '水') this.sendDog(u, u.from ?? s); } if (this.root && u === this.root && k === '拿' && s === me) this.lead(); }
  sendDog(u, from) { const it = this.of('球')[0], L = it.A.filter((a) => a?.kind === 'dog' && !a.sh.lie && (!a.job || a.job.k === '回')); if (!L.length || from == null || from === 255) return; L.sort((p, q) => Math.hypot(p.x - u.pos.x, p.z - u.pos.z) - Math.hypot(q.x - u.pos.x, q.z - u.pos.z)); const a = L[0]; if (!(Math.hypot(a.x - u.pos.x, a.z - u.pos.z) < 22)) return; a.job = { k: '叼', st: 0, from, t1: this.now + 20000, bad: 0 }; a.mood = null; this.say('狗_汪', a); }
  fetch(a, j, dt) {
    const B = this.ball, u = B?.u, q = this.mem.get(j.from), stop = () => { if (this.mouth === a) this.mouth = null; this.end(a); }; if (!u || u.st === '手' || u.st === '飞' || ((this.now - j.t1) | 0) > 0) { stop(); return; } this.note(a); const go = (x, z, near) => { const k = `${j.st}`; if (j.pk !== k || (j.px !== undefined && Math.hypot(j.px - x, j.pz - z) > 1.6)) { j.pk = k; j.px = x; j.pz = z; j.route = null; j.path = this.clear(a.x, a.z, x, z, a.y, a.K.r * 0.85) ? null : new AnPath(this, a, x, z); } if (j.path) { if (!j.path.done) { this.stand(a, dt); j.path.step(60); return 99; } if (!j.path.way) { j.bad = 9; return 99; } j.route = j.path.way; j.path = null; } const y = this.col?.down(a.x, a.y + 0.5, a.z, 1.6)?.y ?? a.y; if (j.route?.length) { const p = j.route[0]; if (this.walk(a, p[0], p[1], y, a.K.run, dt, 0.05) < 0.3) j.route.shift(); return 99; } return this.walk(a, x, z, y, a.K.run, dt, near); };
    if (j.st === 0) { if (u.st === '家') { stop(); return; } if (go(u.pos.x, u.pos.z, 0.2) < 0.38) { j.st = 1; j.bad = 0; this.mouth = a; this.say('狗_哼哼', a); } else if (j.bad > 0.6) { this.say('狗_汪', a); stop(); } return; }
    if (j.st === 1) { if (!q?.live) { stop(); return; } const x = q.x + Math.sin(q.yaw) * 0.55, z = q.z + Math.cos(q.yaw) * 0.55; if (go(x, z, 0.4) < 0.75 || j.bad > 0.6) { j.st = 2; j.t = this.now; j.old = u.rest; if (q.me) { const y = this.col?.down(a.x, a.y + 0.5, a.z, 2)?.y ?? a.y, h = a.head(anV), p = [h.x, y, h.z]; this.net.objOp(B.no, OP.SET, SH.REST, [...p, shPack(a.yaw, u.kind)]); this.g.hands.lay(u, SH.REST, ...p, a.yaw); } this.mood(a, '摸', 2.4, j.from); this.love(a, 2); this.say('狗_汪', a); } return; }
    this.stand(a, dt); if (u.rest !== j.old || ((this.now - j.t) | 0) > 900) { if (this.mouth === a) this.mouth = null; } if (!a.mood) stop();
  }
  // ---------- 排队跟着走：鸭子一队、闻到胡萝卜的一队。记在服务端，晚来的人也看得到 ----------
  sync() { for (const i of [0, 1]) this.state(i, this.net.objs?.get(SET.state + i)); }
  state(i, o) {
    const it = this.of(i ? '萝卜' : '鸭')[0]; if (!it) return; const now = this.net.clock(), sec = it.p?.sec || 20, ago = anAgo(now, o), on = !!o && anInt(o.val, 1, MAXP) && ago < sec * 1000, who = on ? o.val - 1 : -1, q = on && ago < 2000 ? this.mem.get(who) : null; let L; if (!i) L = it.A.filter(Boolean); else { const m = on && Array.isArray(o.pos) ? [Math.round(o.pos[0] * 200), Math.round(o.pos[1] * 200)] : [0, 0]; L = this.carrots.map((n, b) => ((m[b < 14 ? 0 : 1] >> b % 14) & 1 ? this.list.find((a) => a.name === n) : null)).filter((a) => a && !a.sh.lie).slice(0, it.p?.line || 6).reverse(); } if (q) L = L.filter((a) => a.job?.k === '跟' || Math.hypot(a.x - q.x, a.z - q.z) < 24); // 刚叫的：离得老远的不会一下飞过去
    let gap = 0.55; for (const a of on ? L : []) { const g = (a.K.gap || 0.6) / 2; gap += g; if (!a.held && a.ride < 0 && !(a.job?.k === '跟' && a.job.g === i && a.job.t === o.t)) { a.job = { k: '跟', g: i, slot: who, gap, t: o.t, t1: o.t + sec * 1000 }; a.mood = null; a.fresh = false; } gap += g; } for (const a of this.list) if (a.job?.k === '跟' && a.job.g === i && (!on || !L.includes(a))) this.end(a);
  }
  call() { this.net.objOp(SET.state, OP.SET, (this.net.slot & 7) + 1, [0, 0, 0, 0]); for (const a of this.of('鸭')[0].A) if (a) this.say('鸭_嘎', a, 0.8, 0, anRnd(a.sd, 40) * 0.7); }
  lead() { const p = this.of('萝卜')[0].p || {}, I = this.I; if (!I) return; const L = this.list.filter((a) => this.carrots.includes(a.name) && !a.held && a.ride < 0 && !a.sh.lie && Math.abs(a.y - I.y) < 1.2).map((a) => [a, Math.hypot(a.x - I.x, a.z - I.z)]).filter(([a, d]) => d < (p.near || 6) && this.clear(a.x, a.z, I.x, I.z, a.y, a.K.r * 0.8)).sort((x, y) => x[1] - y[1]).slice(0, p.line || 6); if (!L.length) return; const m = [0, 0]; for (const [a] of L) { const b = this.carrots.indexOf(a.name); m[b < 14 ? 0 : 1] |= 1 << b % 14; this.say(a.kind === 'rabbit' ? '兔_咕' : a.kind === 'deer' ? '鹿_咩' : '羊驼_哼', a, 0.6); this.love(a, 1); } this.cool.carrot = this.t; this.net.objOp(SET.state + 1, OP.SET, (this.net.slot & 7) + 1, [m[0] / 200, m[1] / 200, 0, 0]); }
  // ---------- 联网 ----------
  hookNet() {
    const N = this.net, T = this.T; (N.watch ||= []).push((this.onW = (k, o) => { if (k === '同步') { this.cool = {}; this.sync(); } else if (o && (o.id === SET.state || o.id === SET.state + 1)) this.state(o.id - SET.state, o); }));
    if (N.evt) { const old = N.evt; N.evt = (s, k, a, u) => { if (k === AN_TAP) { const it = u?.length > 1 ? this.byIx.get(u[0] | (u[1] << 8)) : null; if (it) { this.heed(it, u[2] || 0, u[3] || 0, s); return undefined; } } if (k === AN_SAY) this.heard(s, SAYS[u?.[0]]); return old.call(N, s, k, a, u); }; } if (N.say) { const say = N.say; N.say = (i) => { say.call(N, i); this.heard(N.slot, SAYS[i]); }; }
    if (T?.poseRider) { const pr = T.poseRider; T.poseRider = (s, M) => { let r = this.raw.get(s); if (!r) this.raw.set(s, (r = {})); r.x = M.x; r.y = M.y; r.z = M.z; r.yaw = M.yaw; pr.call(T, s, M); }; }
  }
  /** 别人说「我拍了第几只」：先看有没有这只、他是不是真在旁边，不像话的当没有 */
  heed(it, i, n, s) { const q = this.mem.get(s); if (!q?.live || !anInt(i, 0, 63) || !anInt(n, 0, 2) || !AN_TOUCH.test(it.k)) return; const f = it.k === '喂鱼' ? it.F[i] : it.k === '摸鱼' ? it.area?.[i] : null, a = f ? { x: f[0], z: f[2] } : it.A[i]; if (!a || Math.hypot(a.x - q.x, a.z - q.z) > (f ? 16 : 9)) return; this.hit(it, i, n, s); }
  tap(it, i, n = 0) { const N = this.net; if (N.on && N.net) N.net.send(anPack(AN_TAP, it.ix & 255, it.ix >> 8, i, n)); this.hit(it, i, n, N.slot); }
  // ---------- 按钮 ----------
  hookTip() { const H = this.g.hud; if (!H?.tip) return; const tip = H.tip; H.tip = (t) => tip.call(H, this.offer(t)); }
  offer(t) {
    const T = this.T, b = this.g.body; this.cur = null; if (!this.I || T.sit || T.near?.go != null || b.rail || (b.st !== S.GROUND && b.st !== S.SWIM)) return t; const q = this.best(b); if (!q) return t; const n = T.near; if (t && n) { let s = 9; if (n.door) s = (n.door.dist / n.door.r) * 0.7 + 0.1; else if (n.seat) s = 0.42; if (s < q.s) return t; } this.cur = q; if (!q.go) { if (t) return t; T.near = null; return q.t; } T.near = this.near; return q.t;
  }
  press() { const q = this.cur, b = this.g.body; if (!q?.go || this.t - (this.pressT || -9) < 0.35) return; this.pressT = this.t; if (q.x !== undefined && b.speed < 2.5 && Math.hypot(q.x - b.x, q.z - b.z) > 0.25) b.yaw = Math.atan2(q.x - b.x, q.z - b.z); q.go(); }
  best(b) {
    const H = this.g.hands, L = SET.look, have = H?.what?.() || null, hk = have?.kind, food = hk === L.carrot || hk === L.leaf, I = this.I; let r = null; const put = (x, z, R, t, go, k = 0) => { const dx = x - b.x, dz = z - b.z, d = Math.hypot(dx, dz); if (d > R) return; const s = (d / R) * 0.62 + (d > 0.3 ? 0.14 * (1 - Math.cos(Math.atan2(dx, dz) - b.yaw)) : 0) + k; if (!r || s < r.s) r = { s, t, go, x, z }; };
    const pet = (a, R, t, go, k) => { if (a && !a.held && a.ride < 0 && Math.abs(a.y - b.y) < 1.8 && !(a.job?.k === '躲')) put(a.x, a.z, R + a.L * 0.55, t, go, k); };
    for (const it of this.items) {
      const k = it.k, A = it.A;
      if (k === '喂') A.forEach((a, i) => pet(a, it.r, food ? '喂它吃' : it.t, () => { if (!have) this.lend(L.leaf, 1.5); this.play('pet', 1.8); this.tap(it, i, have && !food ? 1 : 0); }));
      else if (k === '鹿') A.forEach((a, i) => (I.calm < 0.7 ? pet(a, it.r, '慢慢来，别跑', null, 0.1) : pet(a, it.r, food ? '喂小鹿' : it.t, () => { this.play('pet', 2.2); this.tap(it, i, food ? 1 : 0); })));
      else if (k === '抱') A.forEach((a, i) => { if (a?.kind === 'cat' && I.calm < 0.5) pet(a, it.r, '慢慢来，别跑', null, 0.1); else if (have && !food) return; else if (have || !a?.u) pet(a, it.r, food && a?.kind === 'rabbit' ? '喂兔子' : '摸摸它', () => { this.play('pet', 1.8); this.tap(it, i, food ? 1 : 0); }, 0.05); else pet(a, it.r, it.t, () => { if (H.take(a.no)) this.love(a, 1); }); });
      else if (k === '球') { A.forEach((a, i) => a && pet(a, it.r, '摸小狗', () => { this.play('pet', 1.8); this.tap(it, i); }, 0.12)); const u = this.ball?.u; if (u && !have && !this.mouth && H.can(u) && Math.abs(u.pos.y - b.y) < 1.2) put(u.pos.x, u.pos.z, 1.4, '捡球', () => H.take(u.no)); }
      else if (k === '翻肚' || k === '舔') A.forEach((a, i) => pet(a, it.r, it.t, () => { this.play('pet', 2.6); this.tap(it, i); }));
      else if (k === '慢猫') A.forEach((a, i) => pet(a, it.r, I.calm < 0.5 ? '站好再摸' : it.t, I.calm < 0.5 ? null : () => { this.play('pet', 2.6); this.tap(it, i); }));
      else if (k === '洗') { const a = A[0], st = a?.wash || 0; pet(a, it.r + 0.3, ['给狗洗澡', '搓泡泡', '冲水', ''][st] || '', st > 2 || (st && a.job && ((this.now - a.job.t0) | 0) < 600) ? null : () => { this.play(st ? 'pet' : 'grab', st ? 1.8 : 0.6); this.tap(it, 0, st); }, -0.1); if (r && !r.t) r = null; }
      else if (k === '鸭') A.forEach((a) => a && !(a.job?.k === '跟' && a.job.slot === this.net.slot) && pet(a, 1.9, it.t, () => { this.play('wave', 1.2); this.call(); }));
      else if (k === '喂鱼') (it.s || []).forEach((s, i) => { if (it.F?.[i]?.[3] && Math.abs(s[1] - b.y) < 1.6 && b.st === S.GROUND && this.swims(s, b, 18)) put(s[0], s[2], it.r, it.t, () => { if (!have) this.lend(L.feed, 0.9); this.play('throw', 0.7); this.tap(it, i); }, 0.08); });
      else if (k === '摸鱼') (it.area || []).forEach((q, i) => { if (Math.abs(b.x - q[0]) < q[3] / 2 + 0.9 && Math.abs(b.z - q[2]) < q[4] / 2 + 0.9 && Math.abs(b.y - q[1]) < 1.3 && this.swims(q, b, 9)) put(b.x, b.z, 1, it.t, () => { this.play('pet', 2.6); this.tap(it, i); }, 0.4); });
      else if (k === '鱼群' || k === '鱼墙') (it.s || []).forEach((s) => { if (Math.abs(s[1] - b.y) < 2.4 && I.act !== 'push' && this.swims(s, b, k === '鱼墙' ? 3 : 10)) put(s[0], s[2], it.r + 0.2, it.t, () => { this.play('push', 7); this.say('咕噜', { x: s[0], y: s[1], z: s[2] }); }, 0.1); });
      else if (k === '蝶') (it.area || []).forEach((q) => { if (Math.abs(b.x - q[0]) < q[3] / 2 && Math.abs(b.z - q[2]) < q[4] / 2 && Math.abs(b.y - q[1]) < 2 && I.act !== 'pet') put(b.x, b.z, 1, it.t, () => this.play('pet', 6), 0.6); });
      else if (k === '学舌') A.forEach((a) => a && Math.abs(a.y - b.y) < 3.8 && put(a.x, a.z, it.r + 1.6, it.t, () => { this.play('wave', 1); this.g.input?.unlock?.(); this.g.hud.emotes?.(true); }, 0.05));
      else if (k === '萝卜' && this.root) { if (!have && this.root.st === '歇' && Math.abs(this.root.pos.y - b.y) < 1.2) put(this.root.pos.x, this.root.pos.z, 1.3, '借胡萝卜', () => H.take(it.no)); else if (!have && this.root.st === '家' && (this.net.look?.[0] ?? -1) === SET.sister && this.t - (this.cool.carrot ?? -99) > (it.p?.cool || 6) && this.list.some((a) => this.carrots.includes(a.name) && !a.held && Math.hypot(a.x - b.x, a.z - b.z) < (it.p?.near || 6))) put(b.x, b.z, 1, it.t, () => { if (H.take(it.no)) this.play('wave', 1.2); }, 0.45); }
    }
    if (EAT && (!have || hk === 22)) for (const o of EAT.own) { if (Math.abs(b.x - o.p[0]) > 3 || Math.abs(b.y - o.p[1]) > 1.3) continue; const s = this.net.objs?.get(o.no), ago = s?.val === 1 ? anAgo(this.now, s) : 1e9; if (ago < 8000) continue; const left = ago < EAT.sec * 1000; put(o.p[0], o.p[2], o.r, '倒饲料', () => this.pour(o), have || !left ? -0.35 : 0.05); }
    if (have && (hk === L.rabbit || hk === L.cat || hk === L.ball || hk === L.carrot)) { let to = null; for (const q of this.P) if (!q.me && Math.abs(q.y - b.y) < 1 && Math.hypot(q.x - b.x, q.z - b.z) < 1.5 && !H.what(q.slot)) to = q; if (to && hk !== L.ball) put(to.x, to.z, 1.6, '递给他', () => H.give(to.slot), 0.05); if (hk === L.ball) put(b.x, b.z, 1, '扔球', () => H.toss({ v: 9, up: 0.5 }), 0.3); else if (hk === L.carrot) put(b.x, b.z, 1, '收起来', () => { H.free(have, SH.HOME); H.goHome(have); }, 0.8); else put(b.x, b.z, 1, '放下', () => H.drop(), 0.55); } return r;
  }
  /** 这儿真有鱼吗（手机档有的缸里没放鱼）：没有就不出按钮 */
  swims(s, b, R) { return Math.hypot(s[0] - b.x, s[2] - b.z) < 8 && this.fish.some((a) => Math.hypot(a.hx - s[0], a.hz - s[2]) < R); }
  play(act, sec) { this.T.play?.(act, sec); }
  /** 手里变出一样，过一会儿自己没了 */
  lend(k, sec) { const H = this.g.hands; if (!H?.take || H.what() || !H.take(k)) return; this.later(sec, () => { const u = H.what(); if (u && u.kind === k && !u.home) H.drop(); }); }
  later(s, f) { if (this.todo.length < 600) this.todo.push([this.t + s, f]); }
  love(a, n) { this.fx.add('心', a.head(), n, { s: 0.2, up: 0.5, v: 0.12, gap: 0.22, life: 1.4 }); }
  /** 出声：同一个声音不挤在一起 */
  say(n, a, vol = 1, gap = 0.18, delay = 0, rate) { const s = this.g.sound?.snd; if (!s || this.t - (this.lim[n] ?? -9) < gap) return; this.lim[n] = this.t; const o = { vol }; if (a) o.at = { x: a.x, y: a.y + 0.4, z: a.z }; if (delay) o.delay = delay; if (rate) o.rate = rate; s.play(n, o); }
  // ---------- 摸了、喂了以后（自己按的、别人按的都走这里） ----------
  hit(it, i, n, who) {
    const a = it.A[i], q = this.mem.get(who), k = it.k, near = !q || !this.I || Math.hypot(q.x - this.I.x, q.z - this.I.z) < 40; this.log.push([Math.round(this.now), k, i, n, who]); if (this.log.length > 60) this.log.shift(); if (!near) return;
    if (k === '喂鱼' || k === '摸鱼') { let f; if (k === '喂鱼') { f = it.F[i]; if (!f?.[3]) return; } else { const c = it.area?.[i]; if (!c || !q) return; f = [anC(q.x + Math.sin(q.yaw) * 0.6, c[0] - c[3] / 2 + 0.3, c[0] + c[3] / 2 - 0.3), c[1], anC(q.z + Math.cos(q.yaw) * 0.6, c[2] - c[4] / 2 + 0.3, c[2] + c[4] / 2 - 0.3)]; } const sec = k === '喂鱼' ? it.p?.sec || 6 : 7, p = { x: f[0], y: f[1], z: f[2] }; (this.fed ||= []).push({ ...p, t1: this.now + sec * 1000 }); if (this.fed.length > 6) this.fed.shift(); if (k === '喂鱼') { if (q) this.fx.add('食', { x: q.x + (p.x - q.x) * 0.3, y: q.y + 0.9, z: q.z + (p.z - q.z) * 0.3 }, 10, { dx: (p.x - q.x) * 0.75, dz: (p.z - q.z) * 0.75, up: 1.2, g: 5.5, s: 0.09, life: 0.95 }); this.say('撒', p); } else { this.say('水花', p, 0.5); if (who === this.net.slot) this.later(1, () => this.say('笑', null, 0.7)); } for (let j = 1; j < sec - 0.5; j++) this.later(j + 0.4, () => { this.fx.add('水', p, 5, { r: 0.55, up: 1.3, g: 6, s: 0.1, life: 0.5 }); if (j < 4) this.say('水花', p, 0.35, 0.5); }); return; }
    if (!a || a.held) return; if (a.job && a.job.k !== '来' && a.job.k !== '洗' && k !== '舔') { this.love(a, 1); return; } const kind = a.kind;
    if (k === '喂' || (n && (k === '鹿' || k === '抱'))) { this.mood(a, n && k === '喂' ? '闻' : '吃', 2, who); if (!n || k !== '喂') { this.later(0.5, () => { this.fx.add('叶', a.head(), 5, { s: 0.09, up: 0.4, g: 3, life: 0.7 }); this.say('吃', a); }); } this.later(2.05, () => { this.mood(a, '蹭', 1.8, who); this.love(a, it.p?.love || 2); this.say(kind === 'rabbit' ? '兔_咕' : kind === 'deer' ? '鹿_咩' : '羊驼_哼', a, 0.8); }); }
    else if (k === '鹿') { this.mood(a, '闻', 1, who); this.later(1.05, () => { this.mood(a, '摸', 2.4, who); this.love(a, 2); }); }
    else if (k === '翻肚') { this.mood(a, '翻', 4.4, who); this.say('狗_哼哼', a); this.later(1, () => this.love(a, it.p?.love || 3)); this.later(4.3, () => { this.mood(a, '摸', 1.4, who); this.say('狗_汪', a); }); }
    else if (k === '慢猫') { this.mood(a, '闻', 0.9, who); this.say('猫_喵', a, 0.7); this.later(0.95, () => { this.mood(a, '蹭', 3, who); this.love(a, 2); this.say('猫_呼噜', a); }); }
    else if (k === '舔' && kind === 'dog') { if (a.job?.k === '来') return; a.mood = null; a.job = { k: '来', slot: who, dist: 0.62, v: a.K.run * 0.8, t1: this.now + 9000, hit: () => { this.mood(a, '舔', 2.6, who); this.love(a, 3); this.say('狗_汪', a); } }; this.later(4.5, () => { if (a.job?.k === '来') this.end(a); }); }
    else if (k === '洗') this.wash(it, a, n, who); else { this.mood(a, '摸', 2.4, who); this.love(a, 2); this.say(kind === 'dog' ? '狗_哼哼' : kind === 'cat' ? '猫_呼噜' : '兔_咕', a, 0.9); }
  }
  /** 洗澡：抱进池子 → 搓 → 冲，冲完自己一抖，水甩出去 */
  wash(it, a, n, who) {
    const tub = Object.values(it.things)[0]; if (n === 0 && !a.wash) { const x = tub ? tub.x : it.s[1][0], z = tub ? tub.z : it.s[1][2], y = this.col?.down(x, (tub ? tub.top : it.s[1][1]) + 0.6, z, 1.6)?.y ?? a.hy; a.wash = 1; a.job = { k: '洗', x, z, y, from: [a.x, a.y, a.z], t0: this.now, t1: this.now + 40000 }; this.say('狗_哼哼', a); return; }
    if (!a.wash || a.job?.k !== '洗') return; if (n === 1 && a.wash === 1) { a.wash = 2; this.mood(a, '摸', 2.4, who); this.say('泡泡', a); for (let j = 0; j < 5; j++) this.later(j * 0.4, () => this.fx.add('泡', a.at(0.7, 0), 5, { r: 0.3, up: 0.45, v: 0.15, s: 0.17, life: 1.5 })); }
    else if (n === 2 && a.wash === 2) { a.wash = 3; this.say('水花', a); for (let j = 0; j < 6; j++) this.later(j * 0.18, () => this.fx.add('水', a.at(2, 0), 6, { r: 0.22, up: -0.3, v: 0.1, g: 5, s: 0.1, life: 0.55 })); this.later(1.4, () => { this.mood(a, '抖', 1.3, who); this.say('狗_汪', a); this.say('水花', a, 0.8, 0); for (let j = 0; j < 4; j++) this.later(j * 0.22, () => this.fx.add('水', a.at(0.6, 0), 12, { r: 0.2, v: 2, up: 1.5, g: 6, s: 0.1, life: 0.8 })); if (this.I && Math.hypot(this.I.x - a.x, this.I.z - a.z) < 2.6) this.play('laugh', 1.6); }); this.later(3, () => { const j = a.job; if (j?.k !== '洗') return; a.job = { k: '洗', x: a.hx, y: a.hy, z: a.hz, from: [a.x, a.y, a.z], t0: this.now, t1: this.now + 4000, done: true }; this.love(a, 3); }); }
  }
  /** 有人在鹦鹉旁边说了那 12 句里的一句，它学一遍 */
  heard(s, text) { const it = this.of('学舌')[0], q = this.mem.get(s); if (!it || !q || !text) return; let a = null, bd = 7; for (const p of it.A) if (p && Math.abs(p.y - q.y) < 4.5) { const d = Math.hypot(p.x - q.x, p.z - q.z); if (d < bd) { bd = d; a = p; } } if (!a) return; this.later(1.1, () => { this.mood(a, '学', 1.8, s); this.say('鹦鹉', a, 1, 0.3, 0, it.p?.pitch || 1.5); this.fx.add('音', a.head(), 3, { s: 0.2, gap: 0.25 }); this.bubble(a, text); }); }
  bubble(a, text) { if (typeof document === 'undefined') { this.said = [a.name, text]; return; } let b = this.bub.get(a); if (!b) { b = document.createElement('div'); b.className = 'g-say'; this.g.hud.hud.append(b); this.bub.set(a, b); } b.textContent = text; b.until = this.t + 3; }
  // ---------- 底座每帧叫 ----------
  input(I, inp) { this.inp = { x: inp.x, z: inp.z, run: inp.roll }; void I; }
  view(m, dt) { const s = this.T?.sit; if (s?.kind !== 'alpaca') return; const a = this.of('骑').flatMap((it) => it.A).find((q) => q?.seat === s); if (!a || a.ride < 0) return; this.T.from = null; this.drive(a, Math.min(dt || 0.016, 0.05)); void m; }
  men(dt) {
    const g = this.g, L = this.P; L.length = 0; const add = (s, m, av, me) => { let q = this.mem.get(s); if (!q) this.mem.set(s, (q = new AnMan(s))); q.me = me; q.see(m, av, dt, this); L.push(q); return q; }; this.I = add(this.net.slot, g.view?.x !== undefined ? { ...g.view, vx: g.body.vx, vz: g.body.vz } : g.body, g.me, true); for (const [s, o] of this.net.who || []) if (o.drawn !== false && !o.off && !o.lost && s !== this.net.slot && anNum(o.m.x + o.m.y + o.m.z + o.m.yaw)) add(s, o.m, o.av, false); for (const [s, q] of this.mem) if (!L.includes(q)) { q.live = false; if (!this.net.who?.has(s)) this.mem.delete(s); }
  }
  frame(dt) {
    dt = Math.min(dt, 0.1); this.t += dt; this.now = this.net.clock(); const T = (this.now % 4294967296) / 1000, g = this.g; this.men(dt); for (let i = this.todo.length; i--; ) if (this.todo[i][0] <= this.t) { const f = this.todo[i][1]; this.todo.splice(i, 1); f(); }
    this.riding(dt); this.pick(dt); this.feeding(dt); let nooks = 1; for (const a of this.list) {
      if (a.held) { const u = a.u; if (u && u.st !== '家') { const y = u.rest?.y ?? this.col?.down(u.pos.x, u.pos.y + 0.2, u.pos.z, 3)?.y ?? a.hy, p = [u.pos.x, y, u.pos.z, 0]; if (anIn(p, this.g.body.bounds || SET.zoo) && y > -5 && y < 40) a.last = p; /* 在园子外面、半空里的不算 */ if (a.U2) { const s = Math.floor(T * 0.7 + a.sd * 1e-4); a.U2.uAnH.value.set(Math.sin(T * 0.8) * 0.3, 0.1 + (anRnd(a.sd, 50, s) < 0.6 ? Math.sin(T * 17) * 0.05 : 0), 0, Math.sin(T * 3) * 0.02); } } continue; }
      if (!a.spots && a.d < 60) { if (nooks-- <= 0) continue; this.nooks(a); } const busy = a.job || a.ride >= 0; a.wait += dt; if (!busy && !a.on && (a.d > 95 || a.wait < 0.4)) continue; const d = Math.min(a.wait, 0.5); a.wait = 0; if (a.ride < 0) { if (a.job) this.job(a, d, T); else if (a.on || a.spots) this.idle(a, d, T); } this.draw(a, d, T, a.on || (busy && a.d < 60));
    }
    this.swim(dt, T); const cam = g.world.camera, B = this.ball; if (B) { const u = B.u, m = this.mouth; if (m) { m.at(m.K.head[0] - 0.12, m.K.head[1] + 0.3, B.m.position); B.m.visible = true; if (u.o3) u.o3.visible = false; B.hid = true; } else { if (B.hid) { B.hid = false; if (u.o3) u.o3.visible = u.show; } B.m.visible = u.st === '家'; B.m.position.set(B.home[0], B.home[1] + 0.065, B.home[2]); } }
    if (this.fly) { for (const A of new Set(this.fly.B.map((b) => b.A))) A.P = this.P.filter((q) => Math.abs(q.y - A.y) < 3.5 && Math.abs(q.x - A.x) < A.w / 2 + (q.sp > 1.2 ? 6 : 1) && Math.abs(q.z - A.z) < A.d / 2 + (q.sp > 1.2 ? 6 : 1)); this.fly.tick(dt, T, this.P, cam.position); }
    const h = g.root?.clientHeight || 600; this.fx.tick(dt, (h * (g.world.renderer?.getPixelRatio?.() || 1)) / (2 * Math.tan((cam.fov * Math.PI) / 360))); for (const [a, b] of this.bub) { if (this.t > b.until) { b.remove(); this.bub.delete(a); continue; } a.at(1.35, 0, anV).project(cam); const ok = anV.z < 1 && Math.abs(anV.x) < 1.1; b.style.display = ok ? '' : 'none'; if (ok) { b.style.left = `${((anV.x + 1) / 2) * g.root.clientWidth}px`; b.style.top = `${((1 - anV.y) / 2) * h}px`; } }
  }
  dispose() { for (const m of this.tubs || []) { m.removeFromParent(); m.geometry.dispose(); m.material.dispose(); } for (const M of this.meals?.values() || []) M.pile.removeFromParent(); for (const m of this.piles || []) m.removeFromParent(); this.pileG?.dispose(); this.pileM?.dispose(); this.fx.dispose(); this.fly?.dispose(); this.ball?.m.removeFromParent(); for (const b of this.bub.values()) b.remove(); const W = this.net.watch, i = W?.indexOf(this.onW) ?? -1; if (i >= 0) W.splice(i, 1); if (this.g.animals === this) delete this.g.animals; }
}
