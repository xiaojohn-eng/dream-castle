// 玩水：池里游和漂、一按就泼、浴缸冒泡、球池扑进去、瀑布伸手、上岸滴水留脚印。底座加一行：this.mods.push(waterPlayMod());（放在 splashMod() 后面）
// 件名、位置、物件号都在 数据/玩水.json，由 qa/游戏/玩水/做数据.mjs 从互动表做出来。水珠、水纹、水声用 水花.js 的，不另写。
// 两台一样：游、漂、球池、湿不湿，看每个人的位置各自算，不发消息；「一按」发 11 号事件（朝向、大小、哪一样、第几下）；浴缸谁坐着、几点坐下的，听服务端的，晚来的人也看得到。
// 画法：彩球、泡泡、脚印各一次画完，小黄鸭、小船、青蛙、小鸟走近才画。没人玩的时候一次也不画。
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { S } from './身体.js';
import { FEEL } from './手感.js';
import { evt as pwPack } from './网规.js';
import { chain } from './透.js';
import { hasMotion } from './人物.js';
import PW from './数据/玩水.json';

export const PW_EV = 11, PW_KIND = { 泼: 0, 拍: 1, 伸手: 10, 缸里拍: 20, 吹泡泡: 30 };
const TAU = Math.PI * 2, R = Math.random, clamp = (v, a, b) => Math.min(b, Math.max(a, v)), rr = (a, b) => a + (b - a) * R(), wrap = (a) => Math.atan2(Math.sin(a), Math.cos(a)), smooth = (a, b, x) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
const hash = (i, j, k = 0) => { let h = (i * 374761393 + j * 668265263 + k * 2147483647) | 0; h = Math.imul(h ^ (h >>> 13), 1274126177); return ((h ^ (h >>> 16)) >>> 0) / 4294967296; };
const PW_TIER = { low: { ball: 200, fly: 34, foam: 46, print: 80 }, mid: { ball: 440, fly: 70, foam: 96, print: 180 } };

// ====================== 一、只管身体（不碰画面，Node 里能单独试） ======================
/** 朝 yaw 泼出去，够不够得着这个人 */
export function pwReach(q, yaw, o, T = PW.tune) { const dx = o.x - q.x, dz = o.z - q.z, d = Math.hypot(dx, dz); if (d > T.reach || Math.abs(o.y - q.y) > 1.5) return -1; return d < 0.55 || Math.abs(wrap(Math.atan2(dx, dz) - yaw)) < T.cone ? d : -1; }
/** 收过的不再收：直连和服务器各送一份，编号一样的第二份不理 */
export class PwOnce { constructor() { this.m = new Map(); } dup(s, n) { let L = this.m.get(s); if (!L) this.m.set(s, (L = [])); if (L.includes(n)) return true; L.push(n); if (L.length > 10) L.shift(); return false; } }

export class PwBody {
  constructor(body, waters, d = PW) {
    this.b = body; this.T = d.tune; this.pit = d.pit; this.pools = new Map(); for (const p of d.pools) { const w = (waters || []).find((q) => q.node === p.node); if (!w) continue; const x = w.poly.map((q) => q[0]), z = w.poly.map((q) => q[1]); this.pools.set(w, { ...p, w, x0: Math.min(...x), x1: Math.max(...x), z0: Math.min(...z), z1: Math.max(...z) }); }
    this.edges = [...this.pools.values()].filter((p) => p.lean === 'N'); this.idle = 0; this.push = 0; this.lp = 0; this.lean = null; this.climb = null; this.back = false; this.off = null;
  }
  inPit(x, y, z) { const p = this.pit; return !!p && x > p.box[0] - 0.05 && x < p.box[2] + 0.05 && z > p.box[1] - 0.05 && z < p.box[3] + 0.05 && y > p.bed - 0.2 && y < p.bed + 0.24; }
  /** 屋顶池最边上：能趴，翻不出去。跳、扑、滚、被人撞，都停在这条线里 */
  hold(dt) {
    const b = this.b, r = b.F.radius; for (const e of this.edges) {
      if (b.water === e.w || (b.ground && Math.abs(b.y - e.w.y) < 0.7 && b.x > e.x0 - 1 && b.x < e.x1 + 1 && b.z > e.z0 && b.z < e.z1 + 0.3)) e.on = true; else if (b.z > e.z1 + 0.6 || Math.abs(b.y - e.w.y - 1) > 4.5 || b.x < e.x0 - 2.6 || b.x > e.x1 + 2.6) e.on = false; const wide = e.on ? 2 : 0.6; // 下过水、站过池边的人，从南边走开以前，连两头的平台一起拦：别从侧边绕过玻璃
      if (b.x < e.x0 - wide || b.x > e.x1 + wide || b.y < e.w.y - 1.8 || b.y > e.w.y + 6 || b.z > e.z1 + 0.6 || b.z < e.z0 - 1.6) continue; const mid = b.x > e.x0 - 0.3 && b.x < e.x1 + 0.3, bay = e.z0 + 1.2;
      if (mid) { this.wall('z', e.z0 + r, 1, dt); if (b.z < bay) { this.wall('x', e.x0 - 0.25, 1, dt); this.wall('x', e.x1 + 0.25, -1, dt); } } else if (b.z > bay - 0.3) this.wall('z', bay, 1, dt); else if (e.on) { this.wall('z', e.z0 + r, 1, dt); this.wall('x', e.x0 - 0.25, 1, dt); this.wall('x', e.x1 + 0.25, -1, dt); } // 在拐角一下扑过两条线：推回池里
      if (e.on) { this.wall('x', e.x0 - 0.95, 1, dt); this.wall('x', e.x1 + 0.95, -1, dt); }
    }
  }
  /** 扑进球池：球把人接住，越靠近对面越慢，不会一头撞上墙 */
  caught() { const b = this.b, p = this.pit; if (!p || b.x < p.box[0] || b.x > p.box[2] || b.z < p.box[1] || b.z > p.box[3] || b.y < p.bed - 0.2 || b.y > p.bed + 1.6) return; const f = (v, at, lo, hi) => (v > 0 ? Math.min(v, Math.max(0, hi - b.F.radius - 0.1 - at) * 6) : Math.max(v, -Math.max(0, at - lo - b.F.radius - 0.1) * 6)); b.vx = f(b.vx, b.x, p.box[0], p.box[2]); b.vz = f(b.vz, b.z, p.box[1], p.box[3]); }
  /** 一道看不见的线：s=1 只许在线的大的一边，-1 只许在小的一边 */
  wall(k, at, s, dt) { const b = this.b, v = 'v' + k; if ((b[k] - at) * s < 0) { b[k] = at; if (b[v] * s < 0) b[v] = 0; } else if (b[v] * s < 0 && (b[k] + b[v] * dt - at) * s < 0) b[v] = (at - b[k]) / dt; }
  /** 掉到外面的接水台里了（比如从别处下去的）：放回池里 */
  tray() { const b = this.b; for (const e of this.edges) if (b.x > e.x0 - 0.3 && b.x < e.x1 + 0.3 && b.y < e.w.y - 0.9 && b.y > e.w.y - 2.6 && b.z < e.z0 - 0.35 && b.z > e.z0 - 2) { b.place(b.x, e.w.y - 0.5, e.z0 + 0.7, Math.PI); return true; } return false; }
  /** 挨着最边上、脸朝外，就能趴 */
  atEdge() { const b = this.b; if (!b.water) return null; const e = this.pools.get(b.water); return e?.lean === 'N' && b.z < e.z0 + b.F.radius + 0.42 && Math.cos(b.yaw) < -0.2 ? e : null; }
  /** 池边有多高。能自己上去就给出来 */
  ledge(dx, dz) {
    const b = this.b, w = b.water, c = b.w, e = this.pools.get(w); if (!e) return null; for (const d of [0.55, 0.8]) {
      const X = b.x + dx * d, Z = b.z + dz * d; if (e.lean === 'N' && Z < e.z0 + 0.05) return null; const h = c.down(X, w.y + this.T.climbMax + 0.1, Z, this.T.climbMax + 1.2); if (!h || h.ny < 0.7 || h.y < b.y + b.F.stepUp || h.y < w.y - 0.32 || h.y > w.y + this.T.climbMax) continue; const y = h.y; if (c.deepest(X + dx * 0.12, y + 0.44, Z + dz * 0.12, 0.3) || c.deepest(X + dx * 0.12, y + 0.76, Z + dz * 0.12, 0.3)) continue; return y;
    } return null;
  }
  letGo(up) { if (!this.lean) return; this.lean = null; this.lp = -0.6; if (up) this.b.vz = 1.6; }
  step(dt, inp) {
    const b = this.b, T = this.T; this.hold(dt); if (b.st === S.HELD || b.rail) { this.idle = this.push = this.lp = 0; this.lean = this.climb = null; this.back = false; return; } if (this.edges.length && this.tray()) this.lean = null;
    const ix = inp.pw ? inp.pw[0] : inp.x, iz = inp.pw ? inp.pw[1] : inp.z, len = Math.hypot(ix, iz), dx = len ? ix / len : 0, dz = len ? iz / len : 0; // 趴着时会把 inp 清零，一帧走好几步也要读得到
    if (this.lean) { // 趴着：两手搭在边上，左右能挪；往回拉、跳、扑就松开
      const e = this.lean, gone = b.water !== e.w || b.st === S.TUMBLE || b.z > e.z0 + 1.2; if (gone || inp.jump || inp.dive || (len > 0.4 && dz > 0.45)) this.letGo(!gone && !inp.jump); else { const s = Math.abs(dx) > 0.35 ? ix * T.leanSlide : 0; b.vx = 0; b.x += s * dt; b.z += (e.z0 + T.leanAt - b.z) * Math.min(1, 9 * dt); b.vz = 0; b.yaw = b.yaw + wrap(Math.PI - b.yaw) * Math.min(1, 12 * dt); this.slide = s; inp.pw = [ix, iz]; inp.x = inp.z = 0; inp.roll = false; this.idle = 0; this.back = false; return; }
    }
    if (this.climb) { const c = this.climb; c.t += dt; if (c.t > 0.75 || (b.ground && c.t > 0.12) || b.st !== S.AIR) this.climb = null; else if (b.y > c.y - 0.06) { b.vx = c.dx * T.climbPush; b.vz = c.dz * T.climbPush; } }
    if (b.st === S.DIVE || b.st === S.SLIDE) this.caught();
    if (this.inPit(b.x, b.y, b.z) && b.ground && b.st !== S.SLIDE) { const m = this.pit.speed, v = b.speed, c = this.T.pitPush / (len || 1); if (len && c < 1) { inp.x = ix * c; inp.z = iz * c; } inp.roll = false; if (v > m) { const k = Math.max(m / v, 1 - 14 * dt); b.vx *= k; b.vz *= k; } } // 球里走不快
    const wet = b.water && (b.st === S.SWIM || (b.st === S.GROUND && b.ground)), e = wet ? this.pools.get(b.water) : null; if (!e?.swim) { this.idle = this.push = this.lp = 0; this.back = false; return; }
    this.idle = len < 0.15 && !inp.jump && !inp.dive && !inp.roll && b.st === S.SWIM ? this.idle + dt : 0; this.back = this.idle > T.idle;
    if (this.back) { b.yaw = wrap(b.yaw + T.spin * dt * 6); const w = b.yaw + 0.6; b.x += Math.sin(w) * T.drift * dt; b.z += Math.cos(w) * T.drift * dt; } // 仰着漂：很慢很慢地转、漂
    if (len > 0.5) {
      if (e.lean === 'N' && dz < -0.6 && b.z < e.z0 + b.F.radius + 0.1) { this.lp += dt; if (this.lp > T.leanAfter) { this.lean = e; this.lp = 0; b.ev('趴', 1); return; } } else this.lp = Math.min(0, this.lp + dt);
      const y = this.ledge(dx, dz); this.push = y === null ? 0 : this.push + dt; if (this.push > T.climbAfter) { this.push = 0; const need = Math.max(0.2, y - b.y + T.climbExtra), v = Math.sqrt(2 * b.F.gravityUp * need) + b.F.gravityUp / 120; b.vy = v; b.ground = false; b.coy = 0; b.buf = 0; b.plat = null; b.set(S.AIR); b.cut = false; this.climb = { dx, dz, y, t: 0 }; b.ev('上岸', y); }
    } else this.push = 0;
  }
}

// ====================== 二、小模型（自己用圆球、方块搭的） ======================
function pwShape(L) { // [形, 大小 x y z, 位置 x y z, 颜色, 转 x y z]
  const c = new THREE.Color(), gs = L.map(([k, sx, sy, sz, x, y, z, col, rx = 0, ry = 0, rz = 0]) => { let g = k === '球' ? new THREE.IcosahedronGeometry(1, 2) : k === '锥' ? new THREE.ConeGeometry(1, 2, 10) : k === '半' ? new THREE.SphereGeometry(1, 14, 7, 0, TAU, Math.PI / 2, Math.PI / 2) : k === '帆' ? new THREE.BufferGeometry().setFromPoints([[0, 0, 0], [0, 1, 0], [0, 0, 1], [0, 0, 1], [0, 1, 0], [0, 0, 0]].map((p) => new THREE.Vector3(...p))) : new THREE.BoxGeometry(1, 1, 1); if (g.index) g = g.toNonIndexed(); for (const n of Object.keys(g.attributes)) if (n !== 'position' && n !== 'normal') g.deleteAttribute(n); g.scale(sx, sy, sz); if (rx) g.rotateX(rx); if (rz) g.rotateZ(rz); if (ry) g.rotateY(ry); g.translate(x, y, z); if (k === '帆' || !g.attributes.normal) g.computeVertexNormals(); c.set(col); const n = g.attributes.position.count, a = new Float32Array(n * 3); for (let i = 0; i < n; i++) c.toArray(a, i * 3); g.setAttribute('color', new THREE.BufferAttribute(a, 3)); return g; }); const m = mergeGeometries(gs); for (const g of gs) g.dispose(); return m;
}
const PW_MODEL = {
  鸭: () => pwShape([['球', 0.075, 0.055, 0.095, 0, 0.04, 0, 0xffd21f], ['球', 0.05, 0.05, 0.05, 0, 0.115, 0.055, 0xffd21f], ['锥', 0.022, 0.022, 0.012, 0, 0.106, 0.115, 0xff8a1f, Math.PI / 2], ['球', 0.03, 0.035, 0.05, 0, 0.065, -0.085, 0xffd21f, 0.7], ['球', 0.008, 0.01, 0.006, 0.024, 0.128, 0.096, 0x1c1c1c], ['球', 0.008, 0.01, 0.006, -0.024, 0.128, 0.096, 0x1c1c1c], ['球', 0.02, 0.03, 0.05, 0.068, 0.05, -0.012, 0xf5bd10], ['球', 0.02, 0.03, 0.05, -0.068, 0.05, -0.012, 0xf5bd10]]),
  船: () => pwShape([['半', 0.075, 0.075, 0.14, 0, 0.06, 0, 0xd8402f], ['方', 0.13, 0.012, 0.25, 0, 0.06, 0, 0xf3e3c2], ['方', 0.01, 0.21, 0.01, 0, 0.16, 0.01, 0x8a5a2b], ['帆', 1, 0.17, 0.095, 0, 0.085, 0.018, 0xffffff], ['帆', 1, 0.13, -0.075, 0, 0.085, 0, 0x4f9fd8]]),
  蛙: () => pwShape([['球', 0.085, 0.06, 0.095, 0, 0.055, 0, 0x4fae3c, -0.35], ['球', 0.06, 0.035, 0.05, 0, 0.05, 0.055, 0xd9efb0], ['球', 0.06, 0.042, 0.05, 0, 0.1, 0.055, 0x4fae3c], ['球', 0.022, 0.022, 0.022, 0.036, 0.138, 0.055, 0x4fae3c], ['球', 0.022, 0.022, 0.022, -0.036, 0.138, 0.055, 0x4fae3c], ['球', 0.013, 0.014, 0.01, 0.038, 0.142, 0.072, 0x16210f], ['球', 0.013, 0.014, 0.01, -0.038, 0.142, 0.072, 0x16210f], ['球', 0.03, 0.03, 0.06, 0.082, 0.032, -0.015, 0x3f9430, 0, 0.5], ['球', 0.03, 0.03, 0.06, -0.082, 0.032, -0.015, 0x3f9430, 0, -0.5], ['球', 0.016, 0.03, 0.016, 0.045, 0.03, 0.085, 0x4fae3c], ['球', 0.016, 0.03, 0.016, -0.045, 0.03, 0.085, 0x4fae3c]]),
  鸟: () => pwShape([['球', 0.042, 0.042, 0.06, 0, 0.05, 0, 0x6f8fb8, -0.3], ['球', 0.034, 0.032, 0.036, 0, 0.043, 0.026, 0xe88a4a], ['球', 0.03, 0.03, 0.03, 0, 0.098, 0.042, 0x6f8fb8], ['锥', 0.008, 0.012, 0.008, 0, 0.096, 0.078, 0xe0a030, Math.PI / 2], ['方', 0.022, 0.006, 0.05, 0, 0.058, -0.07, 0x4e6c94, 0.35], ['球', 0.005, 0.006, 0.004, 0.016, 0.105, 0.064, 0x111111], ['球', 0.005, 0.006, 0.004, -0.016, 0.105, 0.064, 0x111111]]),
  翅: () => pwShape([['球', 0.045, 0.007, 0.028, 0.045, 0, 0, 0x4e6c94]]),
};
const PRINT_V = 'uniform float uTime; attribute vec4 iP, iQ; varying vec2 vU; varying float vA; void main(){ float t = (uTime - iP.w) / iQ.z; if (t < 0.0 || t >= 1.0) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); return; } vU = position.xy; vA = iQ.w * (1.0 - t * t); float c = cos(iQ.x), s = sin(iQ.x); vec2 p = vec2(position.x * 0.085, position.y * 0.125); vec4 mv = viewMatrix * vec4(iP.x + p.x * c + p.y * s, iP.y, iP.z - p.x * s + p.y * c, 1.0); gl_Position = projectionMatrix * mv; vec4 q = projectionMatrix * vec4(mv.xyz * (1.0 - 0.05 / max(length(mv.xyz), 0.5)), 1.0); gl_Position.z = q.z / q.w * gl_Position.w; }';
const PRINT_F = 'varying vec2 vU; varying float vA; void main(){ vec2 a = (vU - vec2(0.0, 0.26)) / vec2(0.80, 0.62), b = (vU + vec2(0.0, 0.56)) / vec2(0.56, 0.38); float d = min(dot(a, a), dot(b, b)), k = (1.0 - smoothstep(0.62, 1.0, d)) * vA; if (k < 0.01) discard; float e = smoothstep(0.45, 0.9, d) * 0.10; gl_FragColor = vec4(vec3(e) * k, k * 0.42); }';

// ====================== 三、看得见的 ======================
export function waterPlayMod() { return new PwWater(); }
class PwWater {
  constructor() { this.t = 0; this.W = new Map(); this.fly = []; this.holes = []; this.once = new PwOnce(); this.seq = Math.floor(R() * 255); this.coolT = -9; this.mine = null; this.raw = { x: 0, y: -99, z: 0, yaw: 0, vx: 0, vy: 0, vz: 0, st: 0, act: null }; this.lift = 0; this.turned = []; this.duck = new Map(); this.birdK = 0; this.calm = 0; this.frogK = 0; }
  init(g) {
    this.g = g; const w = g.world, T = (this.Q = PW_TIER[w.tierName === 'low' ? 'low' : 'mid']); this.core = new PwBody(g.body, g.meta?.waters || g.body.waters); this.V = new THREE.Vector3(); this.M4 = new THREE.Matrix4(); this.q4 = new THREE.Quaternion(); this.q5 = new THREE.Quaternion(); this.C = new THREE.Color(); this.UPV = new THREE.Vector3(0, 1, 0); this.S3 = new THREE.Vector3(); this.P3 = new THREE.Vector3();
    this.G = new THREE.Group(); this.G.name = '玩水'; w.scene.add(this.G); const im = (geo, mat, n, name) => { const m = new THREE.InstancedMesh(geo, mat, n); m.name = name; m.frustumCulled = false; m.visible = false; m.castShadow = m.receiveShadow = false; m.instanceMatrix.setUsage(THREE.DynamicDrawUsage); m.count = 0; this.G.add(m); return m; };
    this.mat = new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide }); const solid = (e = 0) => new THREE.MeshLambertMaterial({ color: 0xffffff, emissive: e }); const low = w.tierName === 'low';
    this.balls = im(new THREE.IcosahedronGeometry(1, low ? 1 : 2), solid(0x161616), T.ball, '彩球'); this.balls.setColorAt(0, this.C.set(1, 1, 1)); this.balls.instanceColor.setUsage(THREE.DynamicDrawUsage); this.cols = (PW.pit?.colors || []).map((c) => new THREE.Color(...c)); if (!this.cols.length) this.cols.push(new THREE.Color(0xff6655));
    this.foam = im(new THREE.IcosahedronGeometry(1, low ? 1 : 2), solid(0x2e3a48), T.foam + 100, '泡泡'); this.foam.material.color.set(0xd3e6ff); /* 缸是白的，泡泡带一点点蓝才看得见 */ this.one = {}; for (const n of ['鸭', '船', '蛙']) { const m = new THREE.Mesh(PW_MODEL[n](), this.mat); m.name = '玩水_' + n; m.visible = false; this.G.add(m); this.one[n] = m; } this.bird = im(PW_MODEL.鸟(), this.mat, 2, '小鸟'); this.wing = im(PW_MODEL.翅(), this.mat, 4, '小鸟翅膀');
    const pg = new THREE.InstancedBufferGeometry(); pg.setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0], 3)); pg.setIndex([0, 2, 1, 0, 3, 2]); pg.instanceCount = T.print; this.pa = new Float32Array(T.print * 8); for (let i = 0; i < T.print; i++) this.pa[i * 8 + 3] = 1e9; this.pb = new THREE.InstancedInterleavedBuffer(this.pa, 8, 1); this.pb.setUsage(THREE.DynamicDrawUsage); pg.setAttribute('iP', new THREE.InterleavedBufferAttribute(this.pb, 4, 0)); pg.setAttribute('iQ', new THREE.InterleavedBufferAttribute(this.pb, 4, 4)); this.pi = 0; this.pend = 0;
    this.pU = { uTime: { value: 0 } }; this.prints = new THREE.Mesh(pg, new THREE.ShaderMaterial({ uniforms: this.pU, vertexShader: PRINT_V, fragmentShader: PRINT_F, transparent: true, premultipliedAlpha: true, depthWrite: false, fog: false, side: THREE.DoubleSide })); this.prints.name = '湿脚印'; this.prints.frustumCulled = false; this.prints.visible = false; this.prints.renderOrder = 1; this.G.add(this.prints);
    this.fU = { uPw: { value: [0, 1, 2, 3].map(() => new THREE.Vector4()) }, uPwT: { value: 0 } }; if (PW.fall) for (const n of [PW.fall.node, THREE.PropertyBinding.sanitizeNodeName(PW.fall.node)]) w.keepNames?.add(n); // 水帘要单独一件，才能分开
    this.seats(); this.hook();
  }
  // ---------- 接进底座：座位、按钮、事件、声音。都是运行时接，不改别人的文件 ----------
  seats() {
    const T = this.g.toys; if (!T?.seat) { console.warn('玩水：没有「座位」，浴缸坐不了'); return; } const sit = hasMotion('sit') ? 0 : 0.24; this.bath = new Map();
    PW.baths.forEach((d, i) => { const [x, y, z, deg] = d.seat, a = (deg * Math.PI) / 180, at = new THREE.Vector3(x, y - sit, z), q0 = new THREE.Quaternion().setFromAxisAngle(this.UPV, a), e = d.exit; const s = T.seats.get(d.no) || T.seat({ id: d.no, kind: 'seat', label: d.tip || '泡澡', reach: d.reach = Math.max(1.5, Math.hypot(x - e[0], z - e[2]) + 0.35), /* 站在表里写的下来那一点，也要够得着 */ scale: 1, center: at, far: 2, act: () => 'sit', pose: (p, q) => { p.copy(at); q.copy(q0); }, exit: () => [e[0], e[1], e[2], a] }); s.pw = i; this.bath.set(d.no, i); });
  }
  hook() {
    const g = this.g, H = g.hud, net = g.net, me = this, sd = g.sound; if (H?.tip) { const tip = H.tip; this.near = { get t() { me.press(); return ''; } }; H.tip = (t) => tip.call(H, this.offer(t)); }
    if (net?.evt) { const old = net.evt; net.evt = (s, k, a, u) => (k === PW_EV ? this.got(s, u) : old.call(net, s, k, a, u)); }
    if (sd?.other) { const o = sd.other; sd.other = (id, p, dt) => o.call(sd, id, p.act === 'cry' && this.W.get(id)?.wipe > -1.6 ? { ...p, act: null } : p, dt); } // 抹脸借的是「抹眼泪」的动作，别配哭声
  }
  get sp() { return this.g.splash; }
  slot() { return this.g.net?.slot ?? 0; }
  /** 旁边能干什么：别人没话说的时候才轮到我 */
  offer(t) {
    const T = this.g.toys, b = this.g.body; this.mine = null; if (!T || t || T.sit || b.rail || this.g.hands?.what?.() || /^carry/.test(this.g.view?.act || '') || (b.st !== S.GROUND && b.st !== S.SWIM && b.st !== S.AIR)) return t; let k = null, n = 0, x = '';
    const near = (p, r, h = 1.6) => Math.hypot(p[0] - b.x, p[2] - b.z) < r && Math.abs(p[1] - b.y) < h, full = (d) => (this.g.net.objs.get(d.no)?.owner ?? 255) !== 255; if (T.near && !T.near.t) return t;
    if (this.core.lean) { k = '起'; x = '不趴了'; } else if (this.core.atEdge()) { k = '趴'; x = '趴着看'; } else if (b.water && b.st !== S.AIR) { k = '泼'; x = '泼水'; } else {
      n = PW.taps.findIndex((d) => near(d.stand, d.r + 0.2)); if (n >= 0) { k = '拍'; x = PW.taps[n].tip || '拍水'; } else if (PW.fall && near(PW.fall.p, PW.fall.r + 0.5)) { k = '伸手'; n = 0; x = PW.fall.tip || '伸手'; } else { n = PW.baths.findIndex((d) => near(d.seat, d.reach || d.r + 0.2) && full(d)); if (n >= 0) { k = '吹泡泡'; x = '吹泡泡'; } } }
    if (!k) return t; this.mine = { k, n }; T.near = this.near; return x;
  }
  press() { const w = this.mine; if (!w) return; const c = this.core; if (w.k === '起') { c.letGo(true); return; } if (w.k === '趴') { c.lean = c.atEdge(); return; } this.send(w.k, w.n); }
  send(k, n = 0) { if (this.t - this.coolT < PW.tune.cool) return; this.coolT = this.t; const b = this.g.body, net = this.g.net?.net, kind = PW_KIND[k] + n; let yaw = b.yaw; const d = k === '拍' ? PW.taps[n].p : k === '伸手' ? [clamp(b.x, PW.fall.box[0], PW.fall.box[3]), 0, (PW.fall.box[2] + PW.fall.box[5]) / 2] : null; if (d) { yaw = Math.atan2(d[0] - b.x, d[2] - b.z); if (b.st === S.GROUND) b.yaw = yaw; } this.seq = (this.seq % 255) + 1; if (this.g.net?.on && net) { const u = pwPack(PW_EV, Math.round(((wrap(yaw) + Math.PI) / TAU) * 255), 100, kind, this.seq); net.send(u); net.near?.(u); } this.run('我', this.raw, kind, yaw, 1); this.own = { act: k === '伸手' ? 'push' : k === '吹泡泡' ? 'pet' : 'push', at: this.t, until: this.t + (k === '伸手' ? PW.tune.hand * 0.6 : 0.5) }; }
  got(s, u) { if (u.length < 4 || this.once.dup(s, u[3])) return; const o = this.g.net.who.get(s); if (!o || !o.drawn) return; this.run(s, o.m, u[2], (u[0] / 255) * TAU - Math.PI, clamp(u[1] / 100, 0.2, 1)); }
  P(id) { let p = this.W.get(id); if (!p) this.W.set(id, (p = { wet: 0, wipe: -9, wait: -1, sink: 0, lift: 0, d: 0, side: 1, x: null, z: 0, foam: 0, pit: false, fall: 0, hand: 0, st: 0, drip: 0, noise: 0 })); return p; }
  all() { const L = [['我', this.raw, this.g.me]]; for (const o of this.g.net?.who?.values?.() || []) if (!o.off && o.drawn && o.m.y > -50) L.push([o.slot, o.m, o.av]); return L; }
  /** 「一按」落到画面上。每台设备都跑这一段，所以看到的一样 */
  run(id, q, kind, yaw, size) {
    const sp = this.sp, T = PW.tune; if (!sp?.drop) return; const cam = this.g.world.camera.position, far = Math.hypot(cam.x - q.x, cam.z - q.z) > 45, fx = Math.sin(yaw), fz = Math.cos(yaw), at = id === '我' ? null : { x: q.x, y: q.y + 0.5, z: q.z };
    if (kind === 0) {
      const w = sp.s.water(q.x, q.y, q.z), y = (w && q.y < w.y + 0.05 ? w.y : q.y + 0.5) + 0.06, X = q.x + fx * 0.4, Z = q.z + fz * 0.4; if (!far) { for (let i = sp.num(58 * size); i-- > 0; ) { const a = yaw + (R() + R() - 1) * 0.42, v = rr(2.6, 6.2); sp.drop(X + rr(-0.16, 0.16), y, Z + rr(-0.16, 0.16), Math.sin(a) * v, rr(1.7, 3.9), Math.cos(a) * v, rr(0.09, 0.24), R() < 0.6 ? 4 + (R() * 4 | 0) : R() * 4 | 0, { life: rr(0.45, 0.8), g: 13, fl: y - 0.1, wait: 0.14 + R() * 0.12 }); } for (let i = sp.num(40 * size); i-- > 0; ) { const a = yaw + (R() + R() - 1) * 0.6, v = rr(2, 7); sp.drop(X, y + 0.1, Z, Math.sin(a) * v, rr(1.5, 4.6), Math.cos(a) * v, rr(0.012, 0.034), 8, { life: 0.9, g: 13, fl: y - 0.1, wait: 0.14 + R() * 0.12 }); } if (w) { sp.foam(X, w.y, Z, 0.7, 1.1, 0.1); sp.ring(X, w.y, Z, 1.5, 0.75, 1.4, 0.1); sp.ring(q.x + fx * 1.7, w.y, q.z + fz * 1.7, 1.2, 0.6, 1.3, 0.5); } } sp.say('泼水', at, { vol: 0.9 }, 3, 0.3); this.hits(id, (o) => pwReach(q, yaw, o));
    } else if (kind < 10) { const d = PW.taps[kind - 1]; if (!d) return; const [x, y, z] = d.p; this.shoo = this.t; if (!far) { for (let i = sp.num(46); i-- > 0; ) { const a = R() < 0.55 ? yaw + (R() + R() - 1) * 0.8 : R() * TAU, v = rr(0.8, 3.6); sp.drop(x + rr(-0.6, 0.6) * d.rr, y, z + rr(-0.6, 0.6) * d.rr, Math.sin(a) * v, rr(1.6, 3.6), Math.cos(a) * v, rr(0.07, 0.19), R() * 8 | 0, { life: rr(0.45, 0.85), g: 12, fl: y - 1.2, wait: R() * 0.06 }); } for (let i = sp.num(34); i-- > 0; ) { const a = R() * TAU, v = rr(0.6, 3.4); sp.drop(x, y + 0.03, z, Math.sin(a) * v, rr(1.4, 4), Math.cos(a) * v, rr(0.012, 0.03), 8, { life: 1, g: 12, fl: y - 1.2 }); } if (!d.bird) for (let i = sp.num(14); i-- > 0; ) sp.drop(x + rr(-0.25, 0.25), y + 0.05, z + rr(-0.25, 0.25), rr(-0.2, 0.2), rr(0.3, 0.8), rr(-0.2, 0.2), rr(0.03, 0.075), 10 + (R() * 2 | 0), { life: rr(1, 2), g: -0.15, drag: 0.6, st: 0, wait: R() * 0.8 }); } sp.say('泼水', { x, y, z }, { vol: 0.9 }, 3, 0.3); this.hits(id, (o) => (Math.hypot(o.x - x, o.z - z) < 1.9 && Math.abs(o.y + 0.8 - y) < 1.4 ? 0.5 : -1)); }
    else if (kind === 10) { this.P(id).hand = this.t + T.hand; this.P(id).hx = clamp(q.x, PW.fall.box[0] + 0.15, PW.fall.box[3] - 0.15); sp.say('泼水', { x: q.x, y: q.y + 0.8, z: q.z }, { vol: 0.6 }, 2, 0.4); }
    else if (kind < 30) { const i = kind - 20, d = PW.baths[i]; if (!d) return; this.duck.set(i, this.t); const y = d.box[4] - 0.06, [x, , z, deg] = d.seat, a = (deg * Math.PI) / 180, X = x + Math.sin(a) * 0.4, Z = z + Math.cos(a) * 0.4; if (!far) for (let n = sp.num(46); n-- > 0; ) { const b = R() * TAU, v = rr(0.3, 1.5); sp.drop(X, y, Z, Math.sin(b) * v, rr(1.2, 3), Math.cos(b) * v, rr(0.05, 0.13), R() < 0.4 ? 10 + (R() * 2 | 0) : R() * 8 | 0, { life: rr(0.5, 0.9), g: 9, fl: y - 0.6 }); } sp.say('泼水', { x, y, z }, { vol: 0.7 }, 2, 0.3); }
    else { const d = PW.baths[kind - 30]; if (!d || far) return; for (let n = sp.num(34); n-- > 0; ) sp.drop(q.x + fx * 0.3, q.y + 0.8, q.z + fz * 0.3, fx * rr(0.2, 1.3) + rr(-0.3, 0.3), rr(0.2, 0.9), fz * rr(0.2, 1.3) + rr(-0.3, 0.3), rr(0.03, 0.09), 10 + (R() * 2 | 0), { life: rr(1.2, 2.6), g: -0.12, drag: 0.8, st: 0, wait: R() * 0.6 }); sp.say('泡泡', at, { vol: 0.8 }, 2, 0.4); }
  }
  hits(from, f) { for (const [id, q, av] of this.all()) { if (id === from) continue; const d = f(q); if (d < 0) continue; const p = this.P(id); p.wait = this.t + 0.2 + d * 0.13; void av; } }

  // ---------- 每一步 ----------
  input(I, inp) { const s = this.g.toys?.sit; if (s?.pw != null && inp.jump) { inp.jump = false; if (this.t - this.coolT >= PW.tune.cool) this.send('缸里拍', s.pw); } }
  step(dt, inp) { this.core.step(dt, inp); }
  event(k) { if (k === '上岸') this.up = this.t + 0.4; }
  view(m, dt = 0.016) {
    this.undo(); const b = this.g.body, c = this.core, r = this.raw, p = this.P('我'), t = this.t, T = PW.tune; Object.assign(r, { x: m.x, y: m.y, z: m.z, yaw: m.yaw, vx: m.vx, vy: m.vy, vz: m.vz, st: m.st, act: m.act }); // 先记下真的位置，再改样子
    const free = !m.act; if (this.own && t < this.own.until && (free || this.own.act === 'cry') && m.st !== S.HELD) { m.act = this.own.act; m.actT = t - this.own.at; } else if (c.lean && free) { m.act = 'push'; m.vx = m.vz = 0; } else if (this.up > t && free && m.st === S.AIR) m.act = 'climb'; else if (c.back && free) m.act = 'lie_flat';
    if (p.wipe > 0) m.face = 'surprised'; else if (p.wipe > -1.2) m.face = 'happy'; r.act = m.act;
    const pit = c.inPit(m.x, m.y, m.z) && m.st !== S.HELD; p.sink += ((pit ? T.sink : 0) - p.sink) * (1 - Math.exp(-(pit ? 11 : 9) * dt)); p.lift += ((m.act === 'lie_flat' && m.st === S.SWIM ? 0.31 : 0) - p.lift) * (1 - Math.exp(-5 * dt)); if (p.sink < 0.002) p.sink = 0; m.y += p.lift - p.sink;
    const cam = this.g.cam; if (cam) { if (c.lean && !cam.ride) { cam.ride = this.look = { yaw: Math.PI, slope: 0, roof: false, dist: 3.1, pitch: 0.5 }; cam.idle = Math.max(cam.idle, 0.5); } else if (!c.lean && this.look) { if (cam.ride === this.look) cam.ride = null; this.look = null; } }
  }
  /** 头在动作放完以后再甩，下一帧开头还回去 */
  undo() { for (const [h, q] of this.turned) h.quaternion.copy(q); this.turned.length = 0; }
  shake(av, a) { const h = av?.b?.head; if (!h?.parent || !av.clips) return; this.turned.push([h, h.quaternion.clone()]); h.parent.updateWorldMatrix(true, false); h.parent.getWorldQuaternion(this.q4); this.q5.copy(this.q4).invert(); h.quaternion.premultiply(this.q5.multiply(new THREE.Quaternion().setFromAxisAngle(this.UPV, a)).multiply(this.q4)); }
  headAt(q, av, v) { const s = av?.b?.sock_head; if (s && av.ready) { s.updateWorldMatrix(true, false); return v.setFromMatrixPosition(s.matrixWorld); } return v.set(q.x, q.y + (q.st === S.HELD ? 0.86 : av?.top || 1.1), q.z); }

  frame(dt) {
    const sp = this.sp, g = this.g, T = PW.tune; this.t += dt; if (!sp?.drop) return; const t = this.t, cam = g.world.camera.position, L = this.all(), live = new Set(); this.fc = 0; const pit = [], holes = []; this.pU.uTime.value = t;
    for (const [id, q, av] of L) {
      live.add(id); const me = id === '我', p = this.P(id), d = Math.hypot(q.x - cam.x, (q.y - cam.y) * 0.7, q.z - cam.z), near = d < 32, sp2 = Math.hypot(q.vx, q.vz), jump = p.x !== null && Math.hypot(q.x - p.x, q.z - p.z) > 3; p.fall = Math.max(-q.vy, p.fall - 30 * dt, 0);
      const inPit = q.st !== S.HELD && this.core.inPit(q.x, q.y, q.z); if (!me) { p.sink += ((inPit ? T.sink : 0) - p.sink) * (1 - Math.exp(-(inPit ? 11 : 9) * dt)); if (p.sink < 0.002) p.sink = 0; p.lift += ((q.act === 'lie_flat' && q.st === S.SWIM ? 0.31 : 0) - p.lift) * (1 - Math.exp(-5 * dt)); if (av?.g?.visible) av.g.position.y += p.lift - p.sink; }
      // 湿：泡过水就湿，约 20 秒干；走路留脚印
      const w = near || me ? sp.s.water(q.x, q.y, q.z) : null, inn = !!w && q.y < w.y + 0.02, sit = q.st === S.HELD ? this.bath?.get(g.toys?.bySlot?.get(me ? this.slot() : id)?.id) : undefined, bathing = me ? g.toys?.sit?.pw ?? -1 : sit ?? -1;
      if (inn || bathing >= 0) p.wet = 1; else if (p.wet > 0) p.wet = Math.max(0, p.wet - dt / T.wet);
      if (near && !inn && bathing < 0 && p.wet > 0) { if (R() < dt * 15 * sp.T.k * p.wet) { const a = R() * TAU; sp.drop(q.x + Math.cos(a) * 0.2, q.y + rr(0.2, 0.9), q.z + Math.sin(a) * 0.2, q.vx * 0.5, 0, q.vz * 0.5, rr(0.010, 0.022), 8, { life: 0.55, fl: q.y }); } if (q.st === S.GROUND && !inPit && p.x !== null && !jump) { p.d += Math.hypot(q.x - p.x, q.z - p.z); if (p.d > T.step) { p.d = 0; p.side = -p.side; const a = sp2 > 0.3 ? Math.atan2(q.vx, q.vz) : q.yaw; this.print(q.x + Math.cos(a) * 0.095 * p.side, q.y, q.z - Math.sin(a) * 0.095 * p.side, a, Math.min(T.wet * 0.9, 4 + 16 * p.wet), 0.35 + 0.65 * p.wet); } } }
      // 在水里慢慢漂：身边一圈圈水纹，看得出是浮着的
      if (near && inn && w && q.st === S.SWIM && (p.rip = (p.rip ?? 0) - dt * (0.7 + sp2)) < 0) { p.rip = 1; sp.ring(q.x, w.y, q.z, q.act === 'lie_flat' ? 1.0 : 0.75, 0.55, 1.7); if (q.act === 'lie_flat') sp.foam(q.x + Math.sin(q.yaw) * 0.2, w.y, q.z + Math.cos(q.yaw) * 0.2, 0.42, 1.5, 0); }
      // 被泼到：抹一把脸，再甩甩头
      if (p.wait > 0 && t >= p.wait) { p.wait = -1; if (p.wipe < -1.2 || p.wipe === -9) { p.wipe = T.wipe; p.wet = Math.max(p.wet, 0.6); if (me && !this.core.lean && !/^carry/.test(q.act || '')) this.own = { act: 'cry', at: t, until: t + T.wipe }; if (near) { this.headAt(q, av, this.V); for (let i = sp.num(26); i-- > 0; ) { const a = R() * TAU, v = rr(0.4, 2); sp.drop(this.V.x, this.V.y - 0.2, this.V.z, Math.sin(a) * v, rr(0.6, 2.4), Math.cos(a) * v, i % 2 ? rr(0.05, 0.13) : rr(0.012, 0.03), i % 2 ? R() * 8 | 0 : 8, { life: 0.6, fl: q.y }); } } sp.say('哇', me ? null : { x: q.x, y: q.y + 1, z: q.z }, { delay: 0.1, vol: 0.7, ...(av?.who && !me ? { who: av.who } : {}) }, 2, 0.8); } }
      if (p.wipe > -9) { p.wipe -= dt; if (!me) q.face = p.wipe > 0 ? 'surprised' : p.wipe > -1.2 ? 'happy' : null; if (p.wipe < 0 && p.wipe > -T.shake) { const k = -p.wipe / T.shake; this.shake(av, Math.sin(p.wipe * 27) * 0.55 * Math.sin(Math.PI * k)); if (near && R() < dt * 70 * sp.T.k) { this.headAt(q, av, this.V); const a = R() * TAU; sp.drop(this.V.x, this.V.y - 0.12, this.V.z, Math.sin(a) * 2.6, rr(0.3, 1.4), Math.cos(a) * 2.6, rr(0.012, 0.03), 8, { life: 0.6, fl: q.y }); } } if (p.wipe < -2) p.wipe = -9; }
      // 球池：扑进去球四面弹开
      if (inPit !== p.pit) { p.pit = inPit; if (inPit && near) { const k = clamp(p.fall / 8 + (p.st === S.DIVE || q.st === S.SLIDE || q.st === S.DIVE ? 0.5 : 0), 0.25, 1); this.burst(q, k); sp.say('哗啦', me ? null : q, { vol: 0.5 + 0.5 * k }, 3, 0.3); if (k > 0.7) sp.say('笑', me ? null : q, { delay: 0.35, vol: 0.8, ...(av?.who && !me ? { who: av.who } : {}) }, 2, 1); } } if (inPit && near) { pit.push([q, p]); if ((p.noise += sp2 * dt) > 0.9) { p.noise = 0; sp.say('球池', me ? null : q, { vol: 0.35 }, 2, 0.4); if (R() < 0.6) this.burst(q, 0.08); } }
      // 瀑布：人钻过去、手伸进去，水都分开
      const F = PW.fall; if (F && near && Math.abs(q.x - (F.box[0] + F.box[3]) / 2) < 1.6 && q.z < F.box[5] + 2.2 && q.y > F.box[1] - 1 && q.y < F.box[4]) { if (q.x > F.box[0] - 0.25 && q.x < F.box[3] + 0.25 && Math.abs(q.z - F.box[5]) < 0.52) { holes.push([q.x, q.y + (av?.top || 1.1) + 0.12, 0.3, 1]); p.wet = 1; } else if (p.hand > t) holes.push([p.hx, q.y + 0.86, 0.15, smooth(0, 0.3, T.hand - (p.hand - t)) * smooth(0, 0.35, p.hand - t)]); }
      this.suds(id, q, av, p, bathing, dt, near); p.x = q.x; p.z = q.z; p.st = q.st;
    }
    for (const [k] of this.W) if (!live.has(k)) this.W.delete(k);
    this.pits(pit, dt, cam); this.falls(holes, dt, cam); this.tubs(dt, cam, L); this.birds(L, dt, cam); this.foam.count = this.fc; this.foam.visible = this.fc > 0; if (this.fc) this.foam.instanceMatrix.needsUpdate = true; this.prints.visible = t < this.pend;
  }
  print(x, y, z, a, life, k) { const i = this.pi * 8; this.pa.set([x, y + 0.012, z, this.t, a, 0, life, k], i); this.pi = (this.pi + 1) % this.Q.print; const b = this.pb; if (b.updateRanges.length > 8) { b.clearUpdateRanges(); b.addUpdateRange(0, this.pa.length); } else b.addUpdateRange(i, 8); b.needsUpdate = true; this.pend = Math.max(this.pend, this.t + life); }
  blob(x, y, z, r, sy = 1) { if (this.fc >= this.Q.foam + 100 || r < 0.004) return; this.M4.makeScale(r, r * sy, r).setPosition(x, y, z); this.foam.setMatrixAt(this.fc++, this.M4); }

  // ---------- 彩球 ----------
  burst(q, k) { const P = PW.pit, n = Math.round(this.Q.fly * k); for (let i = 0; i < n; i++) { if (this.fly.length >= this.Q.fly * 1.6) this.fly.shift(); const a = R() * TAU, v = rr(0.8, 3.4) * (0.4 + k * 0.7), r = rr(0.05, 0.3); this.fly.push({ x: q.x + Math.sin(a) * r, y: P.bed + rr(0.05, 0.25), z: q.z + Math.cos(a) * r, vx: Math.sin(a) * v + q.vx * 0.2, vy: rr(1.6, 4.6) * (0.35 + k * 0.65), vz: Math.cos(a) * v + q.vz * 0.2, c: R() * this.cols.length | 0, t: 0 }); } }
  pits(L, dt, cam) {
    const P = PW.pit, m = this.balls; if (!P || (!L.length && !this.fly.length)) { m.visible = false; return; } const T = PW.tune, r = Math.max(0.05, P.ball), cap = this.Q.ball, cell = L.length > 3 ? 0.13 : 0.105, seen = new Set(); let n = 0; const put = (x, y, z, s, c) => { if (n >= cap) return; this.M4.makeScale(s, s, s).setPosition(x, y, z); m.setMatrixAt(n, this.M4); m.setColorAt(n, this.cols[c % this.cols.length]); n++; };
    for (let i = this.fly.length - 1; i >= 0; i--) { const f = this.fly[i]; f.t += dt; f.vy -= 11 * dt; f.x += f.vx * dt; f.y += f.vy * dt; f.z += f.vz * dt; if (f.x < P.box[0] + r || f.x > P.box[2] - r) { f.vx *= -0.5; f.x = clamp(f.x, P.box[0] + r, P.box[2] - r); } if (f.z < P.box[1] + r || f.z > P.box[3] - r) { f.vz *= -0.5; f.z = clamp(f.z, P.box[1] + r, P.box[3] - r); } if (f.y < P.bed + r && f.vy < 0) { f.y = P.bed + r; f.vy *= -0.45; f.vx *= 0.7; f.vz *= 0.7; } if (f.t > 2.2) { this.fly.splice(i, 1); continue; } put(f.x, f.y, f.z, r * (1 - smooth(1.7, 2.2, f.t)), f.c); }
    const R0 = L.length > 3 ? 0.5 : T.pileR, near = []; for (const [q, p] of L) { const k = p.sink / T.sink; for (let i = Math.floor((q.x - R0) / cell); i <= (q.x + R0) / cell; i++) for (let j = Math.floor((q.z - R0) / cell); j <= (q.z + R0) / cell; j++) { const id = i * 4096 + j; if (seen.has(id)) continue; const x = (i + 0.5 + (hash(i, j) - 0.5) * 0.7) * cell, z = (j + 0.5 + (hash(i, j, 1) - 0.5) * 0.7) * cell, d = Math.hypot(x - q.x, z - q.z); if (d > R0 || d < 0.13 || x < P.box[0] + r || x > P.box[2] - r || z < P.box[1] + r || z > P.box[3] - r) continue; seen.add(id); near.push([d, x, z, i, j, k, q]); } }
    near.sort((a, b) => a[0] - b[0]); for (const [, x, z, i, j] of near) { if (n >= cap) break; let h = 0, s = 0; for (const [q, p] of L) { const d = Math.hypot(x - q.x, z - q.z), v = Math.min(1, Math.hypot(q.vx, q.vz) / 2.2), k = p.sink / T.sink; h = Math.max(h, k * T.pile * Math.exp(-(((d - 0.24) / 0.2) ** 2) * (d > 0.24 ? 0.75 : 1)) * (0.85 + 0.35 * v)); s = Math.max(s, k * smooth(R0, R0 - 0.16, d)); if (v > 0.1) h += Math.sin(this.t * 9 + hash(i, j, 2) * 6) * 0.012 * v * k; } put(x, P.bed + r * 0.55 + h + hash(i, j, 3) * 0.03, z, r * s, hash(i, j, 4) * this.cols.length | 0); }
    void cam; m.count = n; m.visible = n > 0; m.instanceMatrix.needsUpdate = true; m.instanceColor.needsUpdate = true;
  }

  // ---------- 浴缸：一缸泡泡、泡泡帽、小黄鸭、小船 ----------
  /** 这缸泡泡满到几成：几点坐下、几点起来都是服务端记的，晚来的人算出来也一样 */
  full(d) { const o = this.g.net?.objs?.get(d.no); if (!o || (!o.t && o.owner === 255)) return 0; const s = Math.max(0, (this.g.net.clock() - o.t) | 0) / 1000; return o.owner !== 255 ? smooth(0, PW.tune.foamUp, s) : 1 - smooth(1, PW.tune.foamDown, s); }
  tubs(dt, cam) {
    for (const n of ['鸭', '船']) this.one[n].visible = false; PW.baths.forEach((d, i) => {
      const b = d.box, cx = (b[0] + b[3]) / 2, cz = (b[2] + b[5]) / 2; if (Math.hypot(cam.x - cx, cam.z - cz) > 16 || Math.abs(cam.y - b[1]) > 5) return; const f = this.full(d); if (f <= 0.01) return; const o = this.g.net.objs.get(d.no), busy = o.owner !== 255, [sx, , sz, deg] = d.seat, a = (deg * Math.PI) / 180, A = (b[3] - b[0]) / 2 - 0.1, B = (b[5] - b[2]) / 2 - 0.12, top = b[4] - 0.05, t = this.t, N = this.Q.foam;
      for (let k = 0; k < N; k++) { const u = hash(k, i, 5) * TAU, v = Math.sqrt(hash(k, i, 6)), x = cx + Math.cos(u) * v * A, z = cz + Math.sin(u) * v * B, ds = Math.hypot(x - sx, z - sz), s = clamp(f * 1.6 - hash(k, i, 7) * 0.6, 0, 1), r = (0.055 + 0.075 * hash(k, i, 8)) * s; let h = (0.02 + 0.1 * hash(k, i, 9)) * (1 - v * 0.5); if (busy && ds < 0.4) h += 0.13 * (1 - ds / 0.4); if (busy && ds < 0.14) continue; this.blob(x, top - 0.09 * (1 - s) + h * f + Math.sin(t * 1.3 + k) * 0.004, z, r, 0.9); }
      const m = this.one[d.toy], e = t - (this.duck.get(i) ?? -99), pull = smooth(0, 0.9, e) * (1 - smooth(3.5, 6, e)), ck = (this.g.net.clock() % 6e5) / 1000, px = cx + Math.sin(ck * 0.33 + i) * (A - 0.12), pz = cz + Math.sin(a + Math.PI / 2) * 0.22 + Math.sin(ck * 0.21) * (B - 0.42), hx = sx + Math.sin(a) * 0.42, hz = sz + Math.cos(a) * 0.42; if (m) { m.visible = true; const x = px + (hx - px) * pull, z = pz + (hz - pz) * pull; m.position.set(x, top + 0.075 * f + Math.sin(t * 2.1) * 0.012, z); m.rotation.set(Math.sin(t * 1.9) * 0.08, pull > 0.3 ? a + Math.PI : ck * 0.35 + i, Math.sin(t * 1.5) * 0.1); m.scale.setScalar(smooth(0.1, 0.5, f)); }
      if (busy && R() < dt * 5 && this.sp) this.sp.drop(cx + rr(-1, 1) * A * 0.7, top + 0.12, cz + rr(-1, 1) * B * 0.7, rr(-0.1, 0.1), rr(0.15, 0.4), rr(-0.1, 0.1), rr(0.02, 0.06), 10 + (R() * 2 | 0), { life: rr(1.5, 3), g: -0.08, drag: 0.5, st: 0 });
    });
  }
  /** 头上的泡泡帽。起身以后泡泡慢慢往下掉，8 秒掉完 */
  suds(id, q, av, p, bath, dt, near) {
    const T = PW.tune; if (bath >= 0) { if (p.bath !== bath) { p.bath = bath; this.sp.say('冒泡', id === '我' ? null : q, { vol: 0.9 }, 2, 0.6); if (id === '我') this.g.hud?.toast?.('按跳，拍一下水！'); } p.foam = Math.min(1, this.full(PW.baths[bath])); } else { p.bath = -1; if (p.foam > 0) p.foam = Math.max(0, p.foam - dt / T.foamOff); } if (!(p.foam > 0) || !near || (id !== '我' && !av?.g?.visible)) return;
    const v = this.headAt(q, av, this.V), f = p.foam, x = v.x, y = v.y - 0.045, z = v.z; for (let k = 0; k < 11; k++) { const lv = k < 6 ? 0 : k < 10 ? 1 : 2, n = [6, 4, 1][lv], a = (k * TAU) / n + lv * 0.6, r = [0.105, 0.055, 0][lv], s = clamp(f * 2.2 - k * 0.1, 0, 1); this.blob(x + Math.cos(a) * r, y + [0.01, 0.075, 0.14][lv] - (1 - s) * 0.04, z + Math.sin(a) * r, [0.075, 0.066, 0.058][lv] * s); }
    if (bath < 0) { for (let k = 0; k < 7; k++) { const a = hash(k, 3) * TAU, s = clamp(f * 1.8 - k * 0.12, 0, 1); this.blob(q.x + Math.cos(a) * 0.17, q.y + 0.25 + hash(k, 4) * 0.45 - (1 - f) * 0.15, q.z + Math.sin(a) * 0.17, 0.045 * s); } if (R() < dt * 16 * f) this.sp.drop(q.x + rr(-0.2, 0.2), q.y + rr(0.4, 1.2), q.z + rr(-0.2, 0.2), rr(-0.15, 0.15), rr(-0.1, 0.2), rr(-0.15, 0.15), rr(0.03, 0.07), 10 + (R() * 2 | 0), { life: rr(1, 2), g: 0.5, drag: 1.2, st: 0, fl: q.y }); }
  }

  // ---------- 瀑布 ----------
  curtain() { const w = this.g.world, L = w.movers || []; if (this.cur || L.length === this.nM) return; this.nM = L.length; const F = PW.fall, c = (n) => THREE.PropertyBinding.sanitizeNodeName(n).replace(/_身$/, ''); for (const { o } of L) { if (c(o.name) !== c(F.node)) continue; this.cur = o; o.traverse((q) => { if (!q.isMesh) return; const m = (q.material = q.material.clone()); chain(m, '分水', (s) => { s.uniforms.uPw = this.fU.uPw; s.uniforms.uPwT = this.fU.uPwT; s.vertexShader = 'varying vec3 vPw;\n' + s.vertexShader.replace('#include <project_vertex>', '#include <project_vertex>\n vPw = (modelMatrix * vec4(transformed, 1.0)).xyz;'); s.fragmentShader = 'varying vec3 vPw; uniform vec4 uPw[4]; uniform float uPwT;\n' + s.fragmentShader.replace('void main() {', 'void main() {\n for (int i = 0; i < 4; i++) { vec4 q = uPw[i]; if (q.w < 0.02) continue; float y = q.y - vPw.y, x = abs(vPw.x - q.x), w = q.z * q.w; if (y > 0.0) { if (x < w * (0.62 + 0.38 * smoothstep(0.0, 0.45, y)) * (1.0 + 0.10 * sin(vPw.y * 19.0 + uPwT * 13.0 + float(i)) + 0.06 * sin(vPw.y * 41.0 + uPwT * 21.0))) discard; } else if (x * x + y * y < w * w * 0.36) discard; }'); }); m.needsUpdate = true; }); break; } }
  falls(L, dt, cam) {
    const F = PW.fall, U = this.fU.uPw.value, fr = this.one.蛙; if (!F || Math.hypot(cam.x - F.p[0], cam.z - F.p[2]) > 24) { fr.visible = false; return; } this.curtain(); this.fU.uPwT.value = this.t % 600; const sp = this.sp, zf = F.box[5] - 0.02; let open = 0; for (let i = 0; i < 4; i++) { const h = L[i]; if (!h) { U[i].w *= Math.exp(-7 * dt); continue; } U[i].set(h[0], h[1], h[2], U[i].w + (h[3] - U[i].w) * (1 - Math.exp(-12 * dt))); open = Math.max(open, h[3]); }
    for (const [x, y, w, k] of L) { if (k < 0.2) continue; for (let n = sp.num(dt * 90 * k); n-- > 0; ) { const s = R() < 0.5 ? -1 : 1; if (R() < 0.45) sp.drop(x + rr(-w, w) * 0.8, y + 0.02, zf + 0.05, rr(-1.3, 1.3), rr(0.3, 1.8), rr(0.2, 1.5), rr(0.05, 0.13), R() * 8 | 0, { life: rr(0.4, 0.7), g: 12, fl: F.y - 0.02 }); else { const h = R() * (y - F.y); sp.drop(x + s * w, y - h, zf + 0.03, s * rr(0.1, 0.8), rr(-2.4, -0.8), rr(0.05, 0.7), rr(0.05, 0.13), 4 + (R() * 4 | 0), { life: rr(0.3, 0.6), g: 12, fl: F.y - 0.02 }); } } if ((this.fz = (this.fz || 0) - dt) < 0) { this.fz = 0.4; sp.ring(x, F.y, zf + 0.12, 0.45, 0.7, 0.9); } }
    this.fo = open > 0.5 ? (this.fo || 0) + dt : 0; if (this.fo > 0.45 && !this.fup) { this.fup = true; this.frogT = this.t; const h = L[0]; this.frogX = h ? h[0] + (h[2] > 0.2 ? 0.27 * (h[0] > (F.box[0] + F.box[3]) / 2 ? -1 : 1) : 0) : (F.box[0] + F.box[3]) / 2; sp.say('青蛙', { x: this.frogX, y: F.y, z: zf }, { vol: 1 }, 1, 0.6); } if (!open && this.fup && this.t - this.frogT > 1.6) this.fup = false; const want = this.fup ? 1 : 0; this.frogK += (want - this.frogK) * (1 - Math.exp(-(want ? 9 : 6) * dt)); fr.visible = this.frogK > 0.03; if (fr.visible) { const e = this.t - (this.frogT || 0), hop = e < 0.5 ? Math.sin((e / 0.5) * Math.PI) * 0.12 : 0, puff = 1 + 0.12 * Math.max(0, Math.sin(e * 7)) * (e < 2.4 ? 1 : 0); fr.position.set(this.frogX, F.y + 0.04 + hop, zf - 0.01); fr.scale.set(this.frogK * 1.25 * puff, this.frogK * 1.25, this.frogK * 1.25); fr.rotation.y = 0; }
  }

  // ---------- 小鸟：旁边有人、大家都站着不动，就飞下来洗澡；一动一拍就飞走 ----------
  birds(L, dt, cam) {
    const d = PW.taps.find((q) => q.bird), T = PW.tune; if (!d || Math.hypot(cam.x - d.p[0], cam.z - d.p[2]) > 38) { this.bird.visible = this.wing.visible = false; return; } let by = 0, mv = 0; for (const [, q] of L) { const r = Math.hypot(q.x - d.p[0], q.z - d.p[2]); if (r > T.birdR || Math.abs(q.y - d.stand[1]) > 2) continue; by++; if (Math.hypot(q.vx, q.vz) > 0.3 || q.st !== S.GROUND) mv++; } if (this.t - (this.shoo ?? -9) < 1.2) mv++; this.calm = by && !mv ? this.calm + dt : 0; const want = this.calm > T.still ? 1 : 0; if (want && this.birdK < 0.02) this.sp.say('小鸟', { x: d.p[0], y: d.p[1] + 1.5, z: d.p[2] }, { vol: 0.9 }, 1, 1); this.birdK = clamp(this.birdK + (want ? dt / 1.7 : -dt / 0.8), 0, 1); const k = this.birdK; if (k <= 0) { this.bird.visible = this.wing.visible = false; return; }
    for (let i = 0; i < 2; i++) { const e = smooth(i * 0.18, 0.82 + i * 0.18, k), s = i ? 1 : -1, dn = e > 0.98, t = this.t + i * 1.7, x = d.p[0] + s * 0.13 + (1 - e) * (3.4 * s + 1), z = d.p[2] + (i ? 0.05 : -0.06) + (1 - e) * 2.6, y = d.p[1] - 0.012 + (1 - e) * 3.6 + (dn ? Math.abs(Math.sin(t * 5)) * 0.018 : Math.sin(t * 9) * 0.05), yaw = dn ? s * 1.1 + Math.sin(t * 1.1) * 0.9 : Math.atan2(-(3.4 * s + 1), -2.6) + (want ? 0 : Math.PI), sc = smooth(0, 0.12, k) * 1.25, flap = dn ? (Math.sin(t * 2.3) > 0.2 ? Math.sin(t * 46) * 0.7 : 0.1) : Math.sin(t * 34) * 1.0;
      this.q4.setFromAxisAngle(this.UPV, yaw); this.M4.compose(this.P3.set(x, y, z), this.q4, this.S3.setScalar(sc)); this.bird.setMatrixAt(i, this.M4); for (const h of [0, 1]) { this.q5.setFromEuler(new THREE.Euler(0, h ? Math.PI : 0, flap + 0.15, 'YXZ')); this.P3.set(h ? -0.032 : 0.032, 0.066, 0); const m = new THREE.Matrix4().compose(this.P3, this.q5, this.S3.set(1, 1, 1)); this.wing.setMatrixAt(i * 2 + h, m.premultiply(this.M4)); } if (dn && Math.sin(t * 2.3) > 0.2 && R() < dt * 34 * this.sp.T.k) { const a = R() * TAU; this.sp.drop(x, y + 0.05, z, Math.sin(a) * rr(0.3, 1.1), rr(0.5, 1.6), Math.cos(a) * rr(0.3, 1.1), rr(0.01, 0.024), 8, { life: 0.6, fl: d.p[1] - 0.8 }); } }
    this.bird.count = 2; this.wing.count = 4; this.bird.visible = this.wing.visible = true; this.bird.instanceMatrix.needsUpdate = this.wing.instanceMatrix.needsUpdate = true;
  }
  dispose() { this.undo(); if (!this.G) return; this.G.removeFromParent(); this.G.traverse((o) => { o.geometry?.dispose(); if (o.material && o.material !== this.mat) o.material.dispose(); o.dispose?.(); }); this.mat.dispose(); }
}
