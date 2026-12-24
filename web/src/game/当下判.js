// 墙后看不见的，这一帧就不画：每帧拿真画出来的实墙，在处理器上画一张小小的「墙有多远」，再拿每一件的盒子去比。
// 只往「多画」那边错：小格要被一整块墙盖满才算挡；墙按最远处算，件按最近处算；玻璃、镂空、没下来的屋、正在变淡的墙，都不算挡；门板按它这一刻的位置算。
// 挡板（墙体当中的大长方）是从包里找出来、一块块打射线验过的
// 世界.js 用：① 装() 里，拼好以后、传给显卡以前  yield* 分盒(g);   ② 眼 = new 当下判(this)
// 藏只管主镜头「挑这一帧画哪些」那一小会儿：三维库先挑件、再投影子、再画，挑完马上放回。影子、草坪图、倒影、点东西、选人小窗、拍照都和全画时一样。
import * as THREE from 'three';
import { WHO, GAP, FOOT } from './透.js';

const v = new THREE.Vector3(), 层 = (a) => (a[0] = 1e9, a[1] = 1e9, a[2] = 1e9, a[3] = -1e9, a[4] = -1e9, a[5] = -1e9, a);
const 加 = (a, i, x, y, z) => { if (x < a[i]) a[i] = x; if (y < a[i + 1]) a[i + 1] = y; if (z < a[i + 2]) a[i + 2] = z; if (x > a[i + 3]) a[i + 3] = x; if (y > a[i + 4]) a[i + 4] = y; if (z > a[i + 5]) a[i + 5] = z; };
/** 每一件按地方分成几只小盒子，记在形上（传给显卡以后，网页里的点就没了，所以要先算）。带骨头的，一根骨头一只 */
export function* 分盒(g) {
  const L = []; g.traverse((o) => { if (o.isMesh) L.push(o); }); let 积 = 0;
  for (const o of L) {
    const G = o.geometry, P = G?.attributes?.position; if (!P || G.userData.盒 || G.userData.骨盒 || !(P.array || P.data?.array)?.length || o.isInstancedMesh || o.morphTargetInfluences) continue;
    if (o.isSkinnedMesh) { const S = G.attributes.skinIndex, W = G.attributes.skinWeight, inv = o.skeleton.boneInverses, n = inv.length, M = inv.map((m) => m.clone().multiply(o.bindMatrix)), B = new Float32Array(n * 6), 有 = new Uint8Array(n); for (let i = 0; i < n; i++) 层(B.subarray(i * 6, i * 6 + 6)); for (let i = 0; i < P.count; i++) for (let k = 0; k < 4; k++) { if (!(W.getComponent(i, k) > 0)) continue; const b = S.getComponent(i, k); v.fromBufferAttribute(P, i).applyMatrix4(M[b]); 有[b] = 1; 加(B, b * 6, v.x, v.y, v.z); } G.userData.骨盒 = { B, 骨: [...有.keys()].filter((i) => 有[i]) }; 积 += P.count * 4; if (积 > 20000) { 积 = 0; yield; } continue; }
    G.boundingBox || G.computeBoundingBox(); const b = G.boundingBox, X = b.max.x - b.min.x, Y = b.max.y - b.min.y, Z = b.max.z - b.min.z, I = G.index, 段 = G.userData.段, 头 = 段 ? 段[0] : 0, n = 段 ? 段[1] : I ? I.count : P.count, s = Math.max(X, Z) > 24 ? 6 : 2, nx = Math.min(16, Math.max(1, Math.round(X / s))), ny = Math.min(8, Math.max(1, Math.round(Y / (s > 2 ? 4 : 1.5)))), nz = Math.min(16, Math.max(1, Math.round(Z / s)));
    if (nx * ny * nz < 2 || n < 72) { G.userData.盒 = new Float32Array([b.min.x, b.min.y, b.min.z, b.max.x, b.max.y, b.max.z]); continue; }
    const B = new Map(), a = P.array, 直 = !P.isInterleavedBufferAttribute && !P.normalized && a instanceof Float32Array, x = [0, 0, 0], y = [0, 0, 0], z = [0, 0, 0];
    for (let i = 0; i < n; i += 3) { for (let j = 0; j < 3; j++) { const q = I ? I.array[头 + i + j] : i + j; if (直) { x[j] = a[q * 3]; y[j] = a[q * 3 + 1]; z[j] = a[q * 3 + 2]; } else { x[j] = P.getX(q); y[j] = P.getY(q); z[j] = P.getZ(q); } } const k = Math.min(nx - 1, Math.max(0, Math.floor(((x[0] + x[1] + x[2]) / 3 - b.min.x) / X * nx || 0))) + 16 * Math.min(ny - 1, Math.max(0, Math.floor(((y[0] + y[1] + y[2]) / 3 - b.min.y) / Y * ny || 0))) + 128 * Math.min(nz - 1, Math.max(0, Math.floor(((z[0] + z[1] + z[2]) / 3 - b.min.z) / Z * nz || 0))); let e = B.get(k); if (!e) B.set(k, (e = 层([]))); for (let j = 0; j < 3; j++) 加(e, 0, x[j], y[j], z[j]); if ((积 += 3) > 60000) { 积 = 0; yield; } }
    G.userData.盒 = new Float32Array([...B.values()].flat());
  }
}

const 宽 = 144, 格 = 8, 余 = 0.35, 近 = 1.002; // 小图横着多少格；变淡那圈按 8×8 格一块算；墙里斜着走的余量（米）
const 名 = (f) => String(f).replace(/^.*\//, '').replace(/[?#].*$/, '').replace(/\.glb$/, '');
/** 小图：先放墙，再问盒子 */
export class 小图 {
  constructor() { this.H = 81; this.Z = new Float32Array(宽 * 162); this.K = new Int32Array(宽 * 162); this.Q = new Float32Array(宽 * 162); this.l = new Int32Array(4); this.r = new Int32Array(4); this.M = new Float64Array(16); this.L = new Float64Array(644); this.R = new Float64Array(644); this.px = new Float64Array(12); this.py = new Float64Array(12); this.pw = new Float64Array(12); this.qx = new Float64Array(12); this.qy = new Float64Array(12); this.qw = new Float64Array(12); this.淡 = new Float32Array(32 * 22); this.有淡 = false; this.边 = new Float64Array(28); }
  开(c) {
    const P = c.projectionMatrix.elements, V = c.matrixWorldInverse.elements, M = this.M; for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) { let s = 0; for (let k = 0; k < 4; k++) s += P[k * 4 + j] * V[i * 4 + k]; M[i * 4 + j] = s; }
    this.H = Math.max(24, Math.min(160, Math.round((宽 * P[0]) / P[5]))); this.near = c.near; this.Z.fill(0, 0, 宽 * this.H); this.K.fill(0, 0, 宽 * this.H); this.P = P; this.V = V; const E = this.边; for (let i = 0; i < 4; i++) { const r = i >> 1, s = i & 1 ? -1 : 1; for (let j = 0; j < 4; j++) E[i * 7 + j] = M[j * 4 + 3] + s * M[j * 4 + r]; for (let j = 0; j < 3; j++) E[i * 7 + 4 + j] = Math.abs(E[i * 7 + j]); } const w = c.matrixWorld.elements; this.x = w[12]; this.y = w[13]; this.z = w[14]; this.算淡();
  }
  /** 挡在镜头和小人中间的墙会变淡（透.js），露出后面的东西。按着色器那条算式，算出每个方向上多近的墙可能变淡，墙比这还近就不算挡 */
  算淡() {
    const W = WHO.value; this.有淡 = W.w > 0.01; if (!this.有淡) return; const P = this.P, V = this.V, H = this.H, ux = V[4], uy = V[5], uz = V[6], L = Math.hypot(W.x, W.y, W.z), A = this.淡, sx = 2 / (宽 * P[0]), sy = 2 / (H * P[5]), r = Math.hypot(格 * sx, 格 * sy) / 2 * 1.05;
    for (let j = 0, n = 0; j * 格 < H; j++) for (let i = 0; i * 格 < 宽; i++, n++) { const X = (i * 格 + 格 / 2 - 宽 / 2) * sx + P[8] / P[0], Y = (j * 格 + 格 / 2 - H / 2) * sy + P[9] / P[5], /* 后一截：换装时画面往旁边让，镜头是偏心的 */ l = Math.sqrt(X * X + Y * Y + 1), d = (W.x * X + W.y * Y - W.z) / l, u = Math.abs((ux * X + uy * Y - uz) / l), 散 = r * (L + 0.45), s = d + 0.45 * Math.min(1, u + r) + 散 - GAP.value; let F = 0; if (s > 0) { const p = Math.sqrt(Math.max(0, L * L - d * d)) - 0.45 - 散; F = p < 1.3 ? s : Math.min(0.57 * L, s); } A[n] = 1 / (F + 余); }
  }
  角(i, x, y, z) { const M = this.M; this.px[i] = M[0] * x + M[4] * y + M[8] * z + M[12]; this.py[i] = M[1] * x + M[5] * y + M[9] * z + M[13]; this.pw[i] = M[3] * x + M[7] * y + M[11] * z + M[15]; }
  /** 四个角已经放好；nx…D 是板所在的平面（镜头坐标里的朝向、离镜头多远） */
  涂(nx, ny, nz, D, 比) {
    const H = this.H, 界 = this.near * 近, px = this.px, py = this.py, pw = this.pw; let n = 0, 左 = 0, 右 = 0, 下 = 0, 上 = 0; for (let i = 0; i < 4; i++) { const w = pw[i]; if (w >= 界) n++; if (px[i] < -w) 左++; if (px[i] > w) 右++; if (py[i] < -w) 下++; if (py[i] > w) 上++; } if (左 === 4 || 右 === 4 || 下 === 4 || 上 === 4) return 0;
    if (!n) return 0; let N = 4, X = px, Y = py, W = pw; if (n < 4) { X = this.qx; Y = this.qy; W = this.qw; N = 0; for (let i = 0; i < 4; i++) { const j = (i + 1) & 3, a0 = pw[i] - 界, a1 = pw[j] - 界; if (a0 >= 0) { X[N] = px[i]; Y[N] = py[i]; W[N++] = pw[i]; } if (a0 >= 0 !== a1 >= 0) { const t = a0 / (a0 - a1); X[N] = px[i] + (px[j] - px[i]) * t; Y[N] = py[i] + (py[j] - py[i]) * t; W[N++] = 界; } } }
    // 一格里横 8 竖 4 再分 32 小点。小点整个在板里才算盖住；几块板合起来把 32 点都盖满，这一格就算挡，远近取最远的那块
    const SW = 宽 * 8, SH = H * 4; let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9; const cw = SW / 2, ch = SH / 2; for (let i = 0; i < N; i++) { const q = 1 / W[i], x = (X[i] * q + 1) * cw, y = (Y[i] * q + 1) * ch; this.qx[i] = x; this.qy[i] = y; if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; } X = this.qx; Y = this.qy;
    if (x1 < 1 || x0 > SW - 1 || y1 < 1 || y0 > SH - 1 || x1 - x0 < 3 || y1 - y0 < 2) return 0; const j0 = Math.max(0, Math.ceil(y0 + 0.05)), j1 = Math.min(SH, Math.floor(y1 - 0.05)); if (j1 <= j0) return 0; const L = this.L, R = this.R; for (let j = j0; j <= j1; j++) { L[j] = 1e9; R[j] = -1e9; }
    for (let i = 0; i < N; i++) { const j = i + 1 === N ? 0 : i + 1; let ax = X[i], ay = Y[i], bx = X[j], by = Y[j]; if (ay > by) { let t = ax; ax = bx; bx = t; t = ay; ay = by; by = t; } const a0 = Math.max(j0, Math.ceil(ay)), a1 = Math.min(j1, Math.floor(by)); if (a1 < a0) continue; const g = by - ay > 1e-9 ? (bx - ax) / (by - ay) : 0; let x = ax + (a0 - ay) * g; for (let y = a0; y <= a1; y++, x += g) { if (x < L[y]) L[y] = x; if (x > R[y]) R[y] = x; } }
    // 1/远近 在屏幕上是平的一张斜面：由墙所在的平面直接算出来，不靠四个角凑
    const P = this.P, A = (nx / P[0]) * (2 / 宽) / D, B = (ny / P[5]) * (2 / H) / D, C = (nx * (P[8] - 1) / P[0] + ny * (P[9] - 1) / P[5] - nz) / D, 半 = (Math.abs(A) + Math.abs(B)) / 2 + 1e-7, Zb = this.Z, 淡 = this.有淡 ? this.淡 : null, 行格 = 宽 / 格; let 涂 = 0, q0 = 0;
    const Kb = this.K, Qb = this.Q, l4 = this.l, r4 = this.r;
    for (let y = j0 >> 2, ye = (j1 - 1) >> 2; y <= ye; y++) {
      let 小 = 1e9, 大 = -1, 满l = 0, 满r = 1e9; for (let k = 0; k < 4; k++) { const s = y * 4 + k; let l = 1, r = 0; if (s >= j0 && s < j1) { const a = Math.max(L[s], L[s + 1]) + 0.12, b = Math.min(R[s], R[s + 1]) - 0.12; l = a <= 0 ? 0 : Math.ceil(a); r = b >= SW ? SW : Math.floor(b); } if (r <= l) { l = 1; r = 0; 满r = -1; } else { if (l < 小) 小 = l; if (r > 大) 大 = r; if (l > 满l) 满l = l; if (r < 满r) 满r = r; } l4[k] = l; r4[k] = r; }
      if (大 < 0) continue; const c0 = 小 >> 3, c1 = (大 - 1) >> 3, f0 = (满l + 7) >> 3, f1 = 满r < 0 ? -1 : 满r >> 3, o = y * 宽, b = (y >> 3) * 行格; let q = A * (c0 + 0.5) + B * (y + 0.5) + C - 半;
      for (let c = c0; c <= c1; c++, q += A) { const n = o + c; if (q <= Zb[n] || (淡 && !(q + 半 * 2 < 比 * 淡[b + (c >> 3)]))) continue; if (c >= f0 && c < f1) { Zb[n] = q; 涂++; continue; }
        let m = 0; const x = c * 8; for (let k = 0; k < 4; k++) { const l = l4[k] - x, r = r4[k] - x; if (r <= 0 || l >= 8 || r4[k] <= l4[k]) continue; m |= ((255 >> (8 - (r > 8 ? 8 : r))) & (255 << (l < 0 ? 0 : l)) & 255) << (k * 8); } if (!m) continue; const K = Kb[n]; if (K) { m |= K; q0 = Qb[n] < q ? Qb[n] : q; } else q0 = q; if (m === -1) { if (q0 > Zb[n]) { Zb[n] = q0; 涂++; } Kb[n] = 0; } else { Kb[n] = m; Qb[n] = q0; } }
    }
    return 涂;
  }
  /** 盒子露不露：0 画面外，1 被墙挡满，2 要画 */
  问(ax, ay, az, bx, by, bz) {
    const E = this.边, mx = (ax + bx) / 2, my = (ay + by) / 2, mz = (az + bz) / 2, hx = bx - mx, hy = by - my, hz = bz - mz; for (let i = 0; i < 28; i += 7) if (E[i] * mx + E[i + 1] * my + E[i + 2] * mz + E[i + 3] + E[i + 4] * hx + E[i + 5] * hy + E[i + 6] * hz < 0) return 0; // 整只在画面一条边外头
    const M = this.M, H = this.H, 界 = this.near; let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9, w0 = 1e9, 前 = 0, 左 = 0, 右 = 0, 下 = 0, 上 = 0; const X = M[0] * ax + M[12], Y = M[1] * ax + M[13], W = M[3] * ax + M[15], dX = M[0] * (bx - ax), dY = M[1] * (bx - ax), dW = M[3] * (bx - ax);
    for (let i = 0; i < 4; i++) { const y = i & 1 ? by : ay, z = i & 2 ? bz : az; let cx = X + M[4] * y + M[8] * z, cy = Y + M[5] * y + M[9] * z, cw = W + M[7] * y + M[11] * z; for (let j = 0; j < 2; j++) { if (cx < -cw) 左++; if (cx > cw) 右++; if (cy < -cw) 下++; if (cy > cw) 上++; if (cw < w0) w0 = cw; if (cw >= 界) { 前++; const q = 1 / cw, sx = cx * q, sy = cy * q; if (sx < x0) x0 = sx; if (sx > x1) x1 = sx; if (sy < y0) y0 = sy; if (sy > y1) y1 = sy; } cx += dX; cy += dY; cw += dW; } }
    if (左 === 8 || 右 === 8 || 下 === 8 || 上 === 8 || !前) return !前 && w0 > 0 ? 2 : 0; if (前 < 8) return 2; const cw = 宽 / 2, ch = H / 2; let i0 = Math.floor((x0 + 1) * cw - 0.03), i1 = Math.floor((x1 + 1) * cw + 0.03), j0 = Math.floor((y0 + 1) * ch - 0.03), j1 = Math.floor((y1 + 1) * ch + 0.03); if (i1 < 0 || j1 < 0 || i0 >= 宽 || j0 >= H) return 0; if (i0 < 0) i0 = 0; if (j0 < 0) j0 = 0; if (i1 >= 宽) i1 = 宽 - 1; if (j1 >= H) j1 = H - 1;
    const q = (1 / w0) * 1.0005 + 1e-5, Z = this.Z; for (let j = j0; j <= j1; j++) { const o = j * 宽; for (let i = o + i0; i <= o + i1; i++) if (Z[i] <= q) return 2; } return 1;
  }
}

/** 游戏的 World 用。别家照旧能问：理()、露(g)、藏着、数、on */
export class 当下判 {
  constructor(w, T) {
    this.w = w; this.on = true; this.图 = new 小图(); this.包 = new Map(); this.藏着 = new Set(); this.排 = []; this.空 = []; this.空数 = 0; this.数 = { 藏: 0, 件: 0, 毫秒: 0, 板: 0, 用: 0 }; this.键 = new Float64Array(40); this.多少 = 400; this.门次 = 0; this.歇着 = false; this.能歇 = true; this.睡 = 100; this.醒 = 130; /* 量出来的：镜头在动时，判一回大约抵得上画 100 多件 */ this.少 = 0; this.估时 = 0; this.试时 = 0; this.补一回 = false; this.试位 = new Float64Array(16); this.单 = []; this.用着 = []; this.近板 = []; this.挑位 = new Float64Array(3); this.挑龄 = 9; this.挑键 = NaN; this.挑门 = -1; this.省问 = true; this.欠问 = false; this.换了 = [];
    this.装板(T); this.接(w.renderer, w.scene);
  }
  /** 挡板的数据：每块 11 个数打头（转角×8＋方向、在哪、四条边、四边各能伸多少、墙多厚，单位半厘米），后面跟着靠哪几间的墙。
   * 存成一长条：0–2 朝向 3 平面 4–6 当中 7 半大 8 面积 9 厚 10 脚下的地 11–13 横轴 14 15 横边 16–18 竖轴 19 20 竖边，21 起四个角（只要当中的），33 起四个角（伸了边的） */
  装板(T) {
    const s = atob(T.板), b = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) b[i] = s.charCodeAt(i); const a = new Int16Array(b.buffer), F = [], 靠 = [];
    for (let i = 0; i < a.length; ) { const n = a[i + 11], c = a[i] & 7, 轴 = c >> 1, 向 = c & 1 ? 1 : -1, th = ((T.角?.[a[i] >> 3] || 0) * Math.PI) / 180, C = Math.cos(th), S = Math.sin(th), X = [C, 0, S], Y = [0, 1, 0], Z = [-S, 0, C], N = [X, Y, Z][轴], U = 轴 === 0 ? Z : X, V = 轴 === 1 ? Z : Y, q = [...a.subarray(i + 1, i + 11)].map((v) => v / 200), [k, u0, u1, v0, v1, e0, e1, e2, e3, 厚] = q, 点 = (u, v) => [0, 1, 2].map((j) => N[j] * k + U[j] * u + V[j] * v), 四 = (a0, a1, b0, b1) => [...点(a0, b0), ...点(a1, b0), ...点(a1, b1), ...点(a0, b1)];
      F.push(...N.map((v) => v * 向), k * 向, ...点((u0 + u1) / 2, (v0 + v1) / 2), Math.hypot(u1 - u0 + e0 + e1, v1 - v0 + e2 + e3) / 2 + 0.4, (u1 - u0) * (v1 - v0), 厚, 轴 === 1 && 向 > 0 ? k + 厚 : 1e9, ...U, u0, u1, ...V, v0, v1, ...四(u0, u1, v0, v1), ...四(u0 - e0, u1 + e1, v0 - e2, v1 + e3)); 靠.push([...a.subarray(i + 12, i + 12 + n)]); i += 12 + n; }
    this.F = new Float64Array(F); this.靠 = 靠; this.墙 = T.包; this.墙版 = T.版; this.墙在 = new Uint8Array(T.包.length); this.墙对 = new Int8Array(T.包.length).fill(-1); this.门表 = T.门 || {}; this.门 = []; this.能 = new Int32Array(靠.length); this.能数 = 0; this.能键 = NaN; this.选 = Array.from({ length: 靠.length + 512 }, () => ({ b: 0, 门: null, 大: 0 }));
  }
  接(R, S) {
    const me = this, 画 = R.render, 前 = S.onBeforeRender, M = R.shadowMap, 投 = M.render;
    S.onBeforeRender = function (r, s, c, t) { 前.call(this, r, s, c, t); if (me.on && c === me.w.camera) me.判(c); };
    M.render = function (...a) { me.还(); return 投.apply(this, a); };
    R.render = function (s, c) { try { return 画.call(this, s, c); } finally { me.还(); } };
  }
  收(o) { const m = o.layers.mask; if (!m) return; const L = this.空; L[this.空数++] = o; L[this.空数++] = m; o.layers.mask = 0; }
  还() { const L = this.空; for (let i = 0; i < this.空数; i += 2) { L[i].layers.mask = L[i + 1]; L[i] = null; } this.空数 = 0; const R = this.换了; for (let i = 0; i < R.length; i += 2) R[i].children = R[i + 1]; R.length = 0; }
  /** 合并过的静件不逐件改标记：挑件那一小会儿，给这间屋换一张「没藏的件」的名单，三维库就走不到藏着的。还() 里换回原来那张 */
  换单(e) {
    const g = e.g, 原 = g.children, n = 原.length, 抄 = e.抄; let 同 = 抄.length === n; for (let i = 0; 同 && i < n; i++) if (抄[i] !== 原[i]) 同 = false; if (!同) { e.抄 = 原.slice(); const S = new Set(e.并.map((q) => q.o)); e.别的 = 原.filter((o) => !S.has(o)); const 在 = new Set(原); e.并 = e.并.filter((q) => 在.has(q.o)); }
    const A = e.单, B = e.别的; let k = 0, 藏 = 0; for (let i = 0; i < B.length; i++) A[k++] = B[i]; for (const q of e.并) if (e.全藏 || q.藏) 藏++; else A[k++] = q.o; A.length = k; if (!藏) return 0; this.换了.push(g, 原); g.children = A; return 藏;
  }
  /** 这一帧藏着谁（验的时候用） */
  藏名单() { const L = []; for (let i = 0; i < this.空数; i += 2) L.push(this.空[i]); const S = new Set(this.换了); for (const e of this.包.values()) if (S.has(e.g)) for (const q of e.并) if (e.全藏 || q.藏) L.push(q.o); return L; }
  /** 新到的包、走远又取回来的包：记下里头有哪些件，各有几只盒子 */
  理(慢) {
    if (!慢) return; // 半秒看一次有没有新包；没认之前照画
    const G = this.w.pk?.groups; if (!G) return; for (const [id, g] of Object.entries(G)) { const e = this.包.get(id); if (e?.g === g && e.n === (this.w.movers?.length || 0)) continue; if (id === 'first' || id === 'out_far') continue; this.认(id, g); } for (const [id, e] of this.包) if (G[id] !== e.g) this.包.delete(id);
  }
  认(id, g) {
    const 弯 = (m) => { const h = m?.onBeforeCompile?.had; return !!h && (h.has('动物') || h.has('动物鱼')); }, 名单 = new Set((this.w.movers || []).map((m) => m.o)), 静 = [], 动 = [], 大 = 层([]), 走 = (o, d) => { d = d || (o !== g && (o.matrixAutoUpdate || 名单.has(o)) ? o : null); if (!d && o.isMesh && 弯([].concat(o.material)[0])) for (d = o; d.parent && d.parent !== g; ) d = d.parent; if (o.isMesh && o.frustumCulled && !o.isInstancedMesh && !o.morphTargetInfluences && o.geometry && ![].concat(o.material).some((m) => m.depthTest === false)) { const G = o.geometry, U = G.userData, A = G.attributes; if (o.isSkinnedMesh) { if (U.骨盒 && o.bindMode === 'attached') 动.push({ o, 根: d || o, 骨: U.骨盒 }); } else if (U.盒 && !A.side && !A.bend) (d ? 动 : 静).push({ o, G, 根: d, 盒: U.盒 }); } for (const c of o.children) 走(c, d); }; g.updateWorldMatrix(true, true); 走(g, null);
    for (const q of 静) { const m = q.o.matrixWorld.elements, n = q.盒.length, B = (q.界 = new Float32Array(n)), 全 = (q.全 = 层([])); for (let i = 0; i < n; i += 6) { 换(q.盒, i, m, 甲); for (let k = 0; k < 6; k++) B[i + k] = 甲[k] + (k < 3 ? -1e-3 : 1e-3); 加(全, 0, B[i], B[i + 1], B[i + 2]); 加(全, 0, B[i + 3], B[i + 4], B[i + 5]); } 加(大, 0, 全[0], 全[1], 全[2]); 加(大, 0, 全[3], 全[4], 全[5]); q.上 = 0; q.藏 = false; q.下 = 0; q.位 = m.slice(); }
    const 钉 = 静.filter((q) => q.o.name === '合并').map((q) => q.o); const 间 = 大.slice(), 团 = new Map(); for (const q of 动) { this.界(q); 加(间, 0, 甲[0], 甲[1], 甲[2]); 加(间, 0, 甲[3], 甲[4], 甲[5]); const B = 团.get(q.根) || 层([]); 团.set(q.根, B); 加(B, 0, 甲[0], 甲[1], 甲[2]); 加(B, 0, 甲[3], 甲[4], 甲[5]); const m = q.o.matrixWorld.elements; q.位 = m.slice(); } for (const q of 动) { const B = 团.get(q.根); q.斜 = Math.hypot(B[3] - B[0], B[4] - B[1], B[5] - B[2]); } for (let k = 0; k < 6; k++) 间[k] += k < 3 ? -1.5 : 1.5; const 并 = [], 散 = []; for (const q of 静) { const o = q.o, b = q.G.boundingSphere; if (/合并$/.test(o.name) && o.parent === g && !o.matrixAutoUpdate && !o.children.length) { q.球 = b ? [...v.copy(b.center).applyMatrix4(o.matrixWorld).toArray(), b.radius * o.matrixWorld.getMaxScaleOnAxis()] : null; 并.push(q); } else 散.push(q); }
    this.包.set(id, { g, n: this.w.movers?.length || 0, 并, 散, 抄: [], 别的: [], 单: [], 位: g.matrixWorld.elements.slice(), 静, 动, 大, 间, 钉, 影: 动.some((q) => q.o.castShadow), 歇: false }); this.键[0] = NaN;
    // 门板也能挡：跟着门这一刻的位置走，门一动就重算
    this.门 = this.门.filter((d) => d.id !== id); if (/^(shell_|furn_|facade)/.test(id)) for (const q of 动) { if (q.骨 || !q.G.boundingBox) continue; const G = q.G, b = G.boundingBox, n = (G.userData.段 ? G.userData.段[1] : (G.index || G.attributes.position).count) / 3, r = this.门表[`${id}|${n},${Math.round((b.min.x + b.max.x) * 50)},${Math.round((b.min.y + b.max.y) * 50)},${Math.round((b.min.z + b.max.z) * 50)}`]; if (!r || [].concat(q.o.material).some((m) => m.transparent || m.alphaTest > 0)) continue; for (let i = 0; i < r.length; i += 7) this.门.push({ id, g, o: q.o, G, a: r[i] >> 1, s: r[i] & 1 ? 1 : -1, k: r[i + 1], u0: r[i + 2], u1: r[i + 3], v0: r[i + 4], v1: r[i + 5], T: r[i + 6], 角: new Float64Array(12), n: new Float64Array(3), m: new Float64Array(16).fill(NaN), 在: null, 比: 1, 远: 0, D: 0 }); }
  }
  /** 会动的件这一刻的盒子，写进 甲 */
  界(q) { if (!q.骨) { 换(q.盒, 0, q.o.matrixWorld.elements, 甲); for (let i = 6; i < q.盒.length; i += 6) { 换(q.盒, i, q.o.matrixWorld.elements, 乙); 加(甲, 0, 乙[0], 乙[1], 乙[2]); 加(甲, 0, 乙[3], 乙[4], 乙[5]); } return; } 层(甲); const K = q.o.skeleton.bones, B = q.骨.B; for (const i of q.骨.骨) { 换(B, i * 6, K[i].matrixWorld.elements, 乙); 加(甲, 0, 乙[0], 乙[1], 乙[2]); 加(甲, 0, 乙[3], 乙[4], 乙[5]); } }
  /** 会动的件露不露。它没动、镜头和墙也没动，就用上一帧的答案 */
  露着(q, 变) {
    const T = this.图; if (q.骨) { this.界(q); return T.问(甲[0] - 0.02, 甲[1] - 0.02, 甲[2] - 0.02, 甲[3] + 0.02, 甲[4] + 0.02, 甲[5] + 0.02) === 2; }
    const m = q.o.matrixWorld.elements, W = (q.W ||= new Float64Array(16).fill(NaN)), n = q.盒.length, B = (q.界 ||= new Float32Array(n)); let 动 = false; if (换料(q)) { 动 = true; } for (let i = 0; i < 16; i++) if (W[i] !== m[i]) { W[i] = m[i]; 动 = true; }
    if (动) for (let i = 0; i < n; i += 6) { 换(q.盒, i, m, 甲); for (let k = 0; k < 6; k++) B[i + k] = 甲[k] + (k < 3 ? -q.余 : q.余); } else if (!变 && q.问过 === this.次 - 1) { q.问过 = this.次; return q.答; }
    q.问过 = this.次; const u = q.上 || 0; if (T.问(B[u], B[u + 1], B[u + 2], B[u + 3], B[u + 4], B[u + 5]) === 2) return (q.答 = true); for (let i = 0; i < n; i += 6) if (T.问(B[i], B[i + 1], B[i + 2], B[i + 3], B[i + 4], B[i + 5]) === 2) { q.上 = i; return (q.答 = true); } return (q.答 = false);
  }
  /** 哪几间的墙和钉死的家具这会儿真画着、又是算挡板时的那一份 */
  看墙() { const pk = this.w.pk, G = pk.groups; let h = 0; for (let i = 0; i < this.墙.length; i++) { const id = this.墙[i], g = G[id], e = this.包.get(id); let ok = 0; if (g && g.visible && g.parent && e?.g === g) { if (this.墙对[i] < 0) { const p = pk.byId?.[id], f = p && (p.files?.[pk.variant ?? this.w.T?.pkg] || p.files?.m || p.file); this.墙对[i] = !f || this.墙版[i].includes(名(f)) ? 1 : 0; } ok = this.墙对[i]; if (ok) for (const o of e.钉) if (!o.visible || !o.layers.mask) { ok = 0; break; } } this.墙在[i] = ok; h = (h * 31 + ok + 7) % 1000003; } return h; }
  /** 门板这一刻在哪。有一扇动了、藏了，回的数就变 */
  看门() {
    for (const d of this.门) { const M = d.o.material; let 在 = d.g.visible && d.o.geometry === d.G && !!d.o.layers.mask && !(Array.isArray(M) ? M.some((q) => q.transparent) : M.transparent); for (let x = d.o; 在 && x && x !== d.g; x = x.parent) if (!x.visible) 在 = false; if (d.在 !== 在) { d.在 = 在; this.门次++; } if (!在) continue; const m = d.o.matrixWorld.elements; let 动 = false; for (let i = 0; i < 16; i++) if (d.m[i] !== m[i]) { d.m[i] = m[i]; 动 = true; } if (!动) continue; this.门次++;
      const C = d.角, a = d.a; for (let i = 0; i < 4; i++) { const u = i === 0 || i === 3 ? d.u0 : d.u1, w = i < 2 ? d.v0 : d.v1, x = a === 0 ? d.k : u, y = a === 1 ? d.k : w, z = a === 2 ? d.k : a === 0 ? u : w; for (let k = 0; k < 3; k++) C[i * 3 + k] = m[k] * x + m[4 + k] * y + m[8 + k] * z + m[12 + k]; }
      const e0 = C[3] - C[0], e1 = C[4] - C[1], e2 = C[5] - C[2], f0 = C[9] - C[0], f1 = C[10] - C[1], f2 = C[11] - C[2]; let x = e1 * f2 - e2 * f1, y = e2 * f0 - e0 * f2, z = e0 * f1 - e1 * f0; const l = Math.hypot(x, y, z) * ((x * m[a * 4] + y * m[a * 4 + 1] + z * m[a * 4 + 2]) * d.s < 0 ? -1 : 1) || 1; d.n[0] = x / l; d.n[1] = y / l; d.n[2] = z / l; }
    return this.门次;
  }
  /** 挑哪几块板来画，4 帧挑一回（隔() 说了算）；中间几帧只画上回真盖到格子的那几块。板的位置每帧都照这一帧的镜头算，少画几块只会多画几件，不会藏错 */
  放板(h, 全 = true) { if (全) this.挑板(h); this.画板(全); }
  /** 走得远了、墙或门变了、隔够 4 帧了，就重新挑 */
  隔(h, 门) { const T = this.图, p = this.挑位; if (h === this.挑键 && 门 === this.挑门 && ++this.挑龄 < 4 && Math.abs(T.x - p[0]) + Math.abs(T.y - p[1]) + Math.abs(T.z - p[2]) < 0.4) return false; this.挑键 = h; this.挑门 = 门; this.挑龄 = 0; p[0] = T.x; p[1] = T.y; p[2] = T.z; return true; }
  挑板(h) {
    const T = this.图, F = this.F, 在 = this.墙在, x = T.x, y = T.y, z = T.z, V = T.V, P = T.P, 选 = this.选, 能 = this.能, 近板 = this.近板; let m = 0; 近板.length = 0;
    if (h !== this.能键) { this.能键 = h; let n = 0; for (let i = 0; i < this.靠.length; i++) { const 靠 = this.靠[i]; let ok = true; for (let j = 0; j < 靠.length; j++) if (!在[靠[j]]) { ok = false; break; } if (ok) 能[n++] = i * 步; } this.能数 = n; }
    // 一块板在小图上大约盖几格：太小的不值得画；大的先画，最多画这么多块（少画只会多画几件，不会藏错）
    const 像 = (P[0] * P[5] * 宽 * T.H) / 4, tx = (1 + Math.abs(P[8])) / P[0], ty = (1 + Math.abs(P[9])) / P[5], 斜x = Math.sqrt(1 + tx * tx), 斜y = Math.sqrt(1 + ty * ty);
    for (let i = 0; i < this.能数; i++) { const b = 能[i], d = F[b] * x + F[b + 1] * y + F[b + 2] * z - F[b + 3], 厚 = F[b + 9]; if (d < -厚 - 0.8) continue; const dx = F[b + 4] - x, dy = F[b + 5] - y, dz = F[b + 6] - z, r = F[b + 7];
      if (d < 厚 + 0.8) { const u = F[b + 11] * x + F[b + 12] * y + F[b + 13] * z, w = F[b + 16] * x + F[b + 17] * y + F[b + 18] * z; if (u > F[b + 14] - 1 && u < F[b + 15] + 1 && w > F[b + 19] - 1 && w < F[b + 20] + 1) 近板.push(b); } // 可能会贴上的：每帧再细看
      if (d <= 厚 + 0.05) continue; const cz = -(V[2] * dx + V[6] * dy + V[10] * dz); if (cz < -r) continue; const cx = Math.abs(V[0] * dx + V[4] * dy + V[8] * dz), cy = Math.abs(V[1] * dx + V[5] * dy + V[9] * dz); if (cx - cz * tx > r * 斜x || cy - cz * ty > r * 斜y) continue;
      const q = dx * dx + dy * dy + dz * dz, 大 = q < r * r ? 1e6 : (像 * F[b + 8] * d) / (q * Math.sqrt(q)); if (大 < 1.5) continue; const e = 选[m++]; e.b = b; e.门 = null; e.大 = 大; }
    for (const d of this.门) { if (!d.在 || m >= 选.length) continue; const C = d.角, n = d.n, D = n[0] * (C[0] - x) + n[1] * (C[1] - y) + n[2] * (C[2] - z); if (-D < d.T + 0.05) continue; const mx = (C[0] + C[6]) / 2 - x, my = (C[1] + C[7]) / 2 - y, mz = (C[2] + C[8]) / 2 - z, q = mx * mx + my * my + mz * mz, e = 选[m++]; e.门 = d; e.大 = (像 * 2 * -D) / (q * Math.sqrt(q)); }
    const L = this.单; L.length = 0; for (let i = 0; i < m; i++) if (选[i].大 >= 1.5) L.push(选[i]); L.sort((p, q) => q.大 - p.大); if (L.length > this.多少) L.length = this.多少;
  }
  画板(全) {
    const T = this.图, F = this.F, x = T.x, y = T.y, z = T.z, V = T.V, 脚 = FOOT.value + 0.2, L = this.单, 用着 = this.用着; let 贴 = false, 用 = 0;
    for (const b of this.近板) { const d = F[b] * x + F[b + 1] * y + F[b + 2] * z - F[b + 3], 厚 = F[b + 9]; if (d < -厚 - 0.3 || d >= 厚 + 0.3) continue; const u = F[b + 11] * x + F[b + 12] * y + F[b + 13] * z, w = F[b + 16] * x + F[b + 17] * y + F[b + 18] * z; if (u > F[b + 14] - 0.5 && u < F[b + 15] + 0.5 && w > F[b + 19] - 0.5 && w < F[b + 20] + 0.5) { 贴 = true; break; } } // 贴：镜头紧挨着墙、或退进墙里了，这时墙角伸出去的那点不可靠，只用当中的
    const A = 全 ? L : 用着, n = A.length; if (全) this.数.板 = n; let k0 = 0;
    for (let i = 0; i < n; i++) { const e = A[i], d = e.门; let nx, ny, nz, D, 比, C, o; if (d) { C = d.角; o = 0; nx = d.n[0]; ny = d.n[1]; nz = d.n[2]; D = nx * (C[0] - x) + ny * (C[1] - y) + nz * (C[2] - z); if (-D < d.T + 0.05) continue; 比 = 1 + d.T / D; } else { const b = e.b; nx = F[b]; ny = F[b + 1]; nz = F[b + 2]; D = F[b + 3] - nx * x - ny * y - nz * z; if (-D <= F[b + 9] + 0.05) continue; C = F; o = b + (贴 ? 21 : 33); 比 = F[b + 10] < 脚 ? 1e9 : 1 + F[b + 9] / D; }
      for (let k = 0; k < 4; k++, o += 3) T.角(k, C[o], C[o + 1], C[o + 2]); if (T.涂(V[0] * nx + V[4] * ny + V[8] * nz, V[1] * nx + V[5] * ny + V[9] * nz, V[2] * nx + V[6] * ny + V[10] * nz, D, 比)) { 用++; if (全) 用着[k0++] = e; } }
    if (全) 用着.length = k0; this.数.用 = 用; this.贴 = 贴;
  }
  判(c) {
    this.还(); const t0 = performance.now(), T = this.图, K = this.键, m = c.matrixWorld.elements; let 试 = false;
    if (this.歇着) { if (this.补一回) { this.补一回 = false; for (const e of this.包.values()) this.补(e); } if (!(试 = this.该试(m, t0))) { this.数.藏 = 0; this.数.毫秒 = this.数.放 = 0; return; } K[0] = NaN; this.挑龄 = 9; }
    const P = c.projectionMatrix.elements, W = WHO.value, h = this.看墙(), 门 = this.看门(); let 变 = false; const 比 = (i, a) => { if (K[i] !== a) { K[i] = a; 变 = true; } }; for (let i = 0; i < 16; i++) 比(i, m[i]); 比(16, P[0]); 比(17, P[5]); 比(18, P[8]); 比(19, P[9]); 比(20, W.x); 比(21, W.y); 比(22, W.z); 比(23, W.w > 0.01 ? 1 : 0); 比(24, GAP.value); 比(28, FOOT.value); 比(25, h); 比(26, this.包.size); 比(27, c.near); 比(29, 门);
    if (变) { T.开(c); this.放板(h, this.隔(h, 门) || !this.省问); } // 露着的件多画几帧不会错，隔 4 帧才再问一回；藏着的每帧都问。镜头停下的那一帧，把省下没问的补问一遍
    const 补问 = !变 && this.欠问, 全问 = 补问 || 试 || !this.省问; this.欠问 = 变 && !全问 && this.挑龄 > 0; if (补问) { if (this.挑龄) { T.开(c); this.挑龄 = 9; this.放板(h, this.隔(h, 门)); } 变 = true; } const t1 = performance.now(); this.次 = (this.次 || 0) + 1; let 藏 = 0, 件 = 0; const 问 = (b) => T.问(b[0], b[1], b[2], b[3], b[4], b[5]) < 2;
    for (const e of this.包.values()) {
      if (!e.g.visible) { e.见 = false; continue; } if (变 || !e.见) { e.见 = true; e.歇 = 问(e.间); e.全藏 = e.歇 || 问(e.大); if (!e.全藏) for (const q of e.静) { if (!全问 && !q.藏 && this.次 < q.下) { this.欠问 = true; continue; } q.下 = this.次 + 2 + (相 = (相 + 1) & 3); q.藏 = 问(q.全); if (!q.藏 && q.界.length > 6) { const B = q.界, u = q.上; if (T.问(B[u], B[u + 1], B[u + 2], B[u + 3], B[u + 4], B[u + 5]) < 2) { let i = 0; while (i < B.length && T.问(B[i], B[i + 1], B[i + 2], B[i + 3], B[i + 4], B[i + 5]) < 2) i += 6; q.藏 = i >= B.length; if (!q.藏) q.上 = i; } } } }
      if (!e.歇) this.补(e); 件 += e.静.length + e.动.length; if (挪过(e.g.matrixWorld.elements, e.位)) { this.键[0] = NaN; continue; } /* 整间被挪了：盒子不作数，照画 */ 藏 += this.换单(e); for (const q of e.散) if (e.全藏 || q.藏) { if (q.o.geometry !== q.G || 动过(q)) continue; this.收(q.o); 藏++; }
      for (const q of e.动) { if (!q.o.visible) continue; if (!e.歇 || this.出框(q, e)) { if (q.G && q.o.geometry !== q.G) continue; if (!全问 && 变 && q.答 && this.次 < q.下) { q.问过 = this.次; this.欠问 = true; continue; } q.下 = this.次 + 2 + (相 = (相 + 1) & 3); if ((q.答 = this.露着(q, 变))) continue; } this.收(q.o); 藏++; }
    }
    this.估(t0, 试); this.数.藏 = 藏; this.数.件 = 件; this.数.毫秒 = performance.now() - t0; this.数.放 = t1 - t0;
  }
  /** 露天处没墙可挡，判了不赚：连着三回都省不到几件，就歇着、照旧全画。歇着时镜头动了，半秒试一回（没动三秒一回），省得多了再接着判。
   * 每一帧要么当帧判完、要么全画，没有第三种，所以歇不歇都不会藏错，也不会晚一帧。睡、醒两道门槛隔开，不来回跳 */
  估(t, 试) {
    if (!this.能歇 || (!试 && t < this.估时)) return; this.估时 = t + 300; const n = (this.数.省 = this.省了());
    if (试) { if (n >= this.醒) { this.歇着 = false; this.少 = 0; } return; }
    if (n >= this.睡) { this.少 = 0; return; } if (++this.少 < 3) return; this.少 = 0; this.歇着 = this.补一回 = true; this.试时 = t; this.试位.set(this.键.subarray(0, 16));
  }
  该试(m, t) { const p = this.试位, d = t - this.试时; if (!this.能歇) { this.歇着 = false; return true; } if (d < 500) return false; if (d < 3000) { let 动 = false; for (let i = 0; i < 16; i++) if (Math.abs(m[i] - p[i]) > (i < 12 ? 0.05 : 0.3)) { 动 = true; break; } if (!动) return false; } for (let i = 0; i < 16; i++) p[i] = m[i]; this.试时 = t; return true; }
  /** 藏掉的里头，有几件是三维库自己的圆球筛不掉、本来真会去画的 */
  省了() {
    const L = this.空, E = this.图.边, 外头 = (x, y, z, r) => { for (let k = 0; k < 28; k += 7) if (E[k] * x + E[k + 1] * y + E[k + 2] * z + E[k + 3] < -r * Math.hypot(E[k], E[k + 1], E[k + 2])) return true; return false; }; let n = 0; for (const e of this.包.values()) if (e.g.visible) for (const q of e.并) if ((e.全藏 || q.藏) && q.球 && q.o.visible && !外头(q.球[0], q.球[1], q.球[2], q.球[3])) n++;
    for (let i = 0; i < this.空数; i += 2) { const o = L[i], b = o.geometry?.boundingSphere; if (!b) continue; v.copy(b.center).applyMatrix4(o.matrixWorld); const r = b.radius * o.matrixWorld.getMaxScaleOnAxis(); if (外头(v.x, v.y, v.z, r)) continue; let q = o; while (q && q.visible) q = q.parent; if (!q) n++; }
    return n;
  }
  /** 整间都歇着时：这一件换了形，或者跑到整间的框外头去了，就得单独再判 */
  出框(q, e) { const 新 = 换料(q); if (q.G) { if (q.o.geometry !== q.G) return true; if (!新 && q.余 < 0.1 && !动过(q)) return false; } this.界(q); const r = q.余, K = e.间; return 甲[0] - r < K[0] || 甲[1] - r < K[1] || 甲[2] - r < K[2] || 甲[3] + r > K[3] || 甲[4] + r > K[4] || 甲[5] + r > K[5]; }
  /** 整间屋都在墙后、连边上一米半也看不见，屋里动物的动作就先停着；一露边，当帧就把欠的动作补上再判。会投影子的不停：影子可能伸到看得见的地方 */
  露(g) { for (const e of this.包.values()) if (e.g === g || e.g === g.parent) return !(e.歇 && e.见 && this.on && !this.歇着 && !e.影); return true; }
  补(e) { for (const m of this.w.mixers || []) if (m.欠 > 0 && (m.root === e.g || m.root.parent === e.g)) { m.mx.update(m.欠); m.欠 = 0; m.root.updateMatrixWorld(true); } }
}
/** 动物的头、尾、腿在显卡里还会动（动物.js），都绕着身上一点转，出不了一个身长：盒子往外多放这么多 */
function 换料(q) { const m = q.o.material; if (q.料 === m) return false; q.料 = m; const h = m?.onBeforeCompile?.had; q.余 = h && (h.has('动物') || h.has('动物鱼')) ? q.斜 + 0.3 : 0.02; return true; }
/** 和刚认下时比，动过没有 */
function 动过(q) { return 挪过(q.o.matrixWorld.elements, q.位); }
function 挪过(m, p) { for (let i = 0; i < 16; i++) if (m[i] !== p[i]) return true; return false; }
let 相 = 0; // 把「隔几帧再问」错开，不扎堆在同一帧
const 步 = 45, 甲 = new Float64Array(6), 乙 = new Float64Array(6);
/** 盒子跟着件转过去以后，外面套一只正的 */
function 换(B, i, m, O) { const cx = (B[i] + B[i + 3]) / 2, cy = (B[i + 1] + B[i + 4]) / 2, cz = (B[i + 2] + B[i + 5]) / 2, hx = B[i + 3] - cx, hy = B[i + 4] - cy, hz = B[i + 5] - cz; for (let k = 0; k < 3; k++) { const c = m[k] * cx + m[4 + k] * cy + m[8 + k] * cz + m[12 + k], h = Math.abs(m[k]) * hx + Math.abs(m[4 + k]) * hy + Math.abs(m[8 + k]) * hz; O[k] = c - h; O[k + 3] = c + h; } }
