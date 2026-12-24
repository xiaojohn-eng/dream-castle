// 世界的硬东西：读 数据/world-col.bin，建两棵 BVH（挡镜头的、不挡镜头的），再加会动的（门、电梯）。
// 只管「球推出来」「往下探地」「镜头射线」三件事。不碰画面，Node 里也能跑（自测用）。
import { MeshBVH } from 'three-mesh-bvh';
import { BufferGeometry, BufferAttribute, Vector3, Ray, DoubleSide, Box3, Triangle } from 'three';

const _p = new Vector3(), _c = new Vector3(), _n = new Vector3(), _ray = new Ray(), _box = new Box3();
export const STRUCT = 0, FURN = 1, TALL = 2;

export function parseCol(buf) {
  const h = new Uint32Array(buf, 0, 8); if (h[0] !== 0x31434747) throw new Error('碰撞文件不对');
  let o = 32; const T = [];
  for (let c = 0; c < 3; c++) { const nv = h[1 + c * 2], ni = h[2 + c * 2]; const P = new Int16Array(buf, o, nv * 3); o += Math.ceil((nv * 3) / 2) * 4; const I = new Uint32Array(buf, o, ni); o += ni * 4; T.push({ P, I }); }
  const S = new Int16Array(buf, o), cyl = []; let k = 0;
  for (let i = 0; i < h[7]; i++) { const w = S[k] & 0xffff, c = w & 255, n = w >> 8, y0 = S[k + 1] / 200, y1 = S[k + 2] / 200, p = []; for (let j = 0; j < n; j++) p.push(S[k + 3 + j * 2] / 200, S[k + 4 + j * 2] / 200); k += 3 + n * 2; cyl.push({ c, y0, y1, p }); }
  return { T, cyl };
}
// 玻璃旋转楼梯：镜头不躲它（画面上变半透），所以从「硬」里挑出来放进「软」
const stair = (P, I, k) => { let lo = 1e9; for (let j = 0; j < 3; j++) { const v = I[k + j] * 3; if (Math.hypot(P[v] / 200, P[v + 2] / 200 + 12) > 3.35) return false; lo = Math.min(lo, P[v + 1] / 200); } return lo > 0.2; };
function build(T, cyl, classes, soft) {
  let nv = 0, ni = 0; for (const c of classes) { nv += T[c].P.length / 3; ni += T[c].I.length; }
  const cs = cyl; for (const s of cs) { const n = s.p.length / 2; nv += n * 2; ni += n * 6 + (n - 2) * 6; }
  const P = new Float32Array(nv * 3), I = new Uint32Array(ni); let v = 0, i = 0;
  for (const c of classes) { const b = v; for (let k = 0; k < T[c].P.length; k++) P[v * 3 + k] = T[c].P[k] / 200; v += T[c].P.length / 3; const X = T[c].P, Y = T[c].I; for (let k = 0; k < Y.length; k += 3) { if (c === STRUCT && stair(X, Y, k) !== !!soft) continue; I[i++] = b + Y[k]; I[i++] = b + Y[k + 1]; I[i++] = b + Y[k + 2]; } }
  for (const s of cs) {
    const n = s.p.length / 2, b = v; for (let j = 0; j < n; j++) { P.set([s.p[j * 2], s.y0, s.p[j * 2 + 1], s.p[j * 2], s.y1, s.p[j * 2 + 1]], v * 3); v += 2; }
    for (let j = 0; j < n; j++) { const a = b + j * 2, d = b + ((j + 1) % n) * 2; I.set([a, d, a + 1, d, d + 1, a + 1], i); i += 6; }
    for (let j = 1; j < n - 1; j++) { I.set([b, b + j * 2, b + (j + 1) * 2, b + 1, b + (j + 1) * 2 + 1, b + j * 2 + 1], i); i += 6; }
  }
  const g = new BufferGeometry(); g.setAttribute('position', new BufferAttribute(P, 3)); g.setIndex(new BufferAttribute(I.slice(0, i), 1));
  return new MeshBVH(g, { targetLeafSize: 8, maxLeafSize: 8 });
}

/** 会动的盒子：中心、半宽、朝向（绕竖轴）。门、平台都用它 */
export class MovingBox {
  constructor(id, cx, y0, y1, cz, hx, hz, yaw) { this.id = id; this.on = true; this.set(cx, y0, y1, cz, hx, hz, yaw); }
  set(cx, y0, y1, cz, hx, hz, yaw) { Object.assign(this, { cx, y0, y1, cz, hx, hz, yaw, cos: Math.cos(yaw), sin: Math.sin(yaw), r: Math.hypot(hx, hz) }); }
  toLocal(x, z) { const dx = x - this.cx, dz = z - this.cz; return [dx * this.cos + dz * this.sin, -dx * this.sin + dz * this.cos]; }
}

export class ColWorld {
  constructor(buf) {
    const { T, cyl } = parseCol(buf); const fat = (s) => { let a = 0; const p = s.p, n = p.length / 2; for (let i = 0; i < n; i++) { const j = (i + 1) % n; a += p[i * 2] * p[j * 2 + 1] - p[j * 2] * p[i * 2 + 1]; } return Math.abs(a) / 2 > 1.1; };
    this.hard = build(T, cyl.filter((s) => s.c === STRUCT && fat(s)), [STRUCT]); this.soft = build(T, cyl.filter((s) => s.c !== STRUCT || !fat(s)), [STRUCT, TALL, FURN], true); // 硬：墙、楼板，镜头过不去；软：柱子、家具，镜头穿过去、画面上变半透
    this.trees = [this.hard, this.soft]; this.moving = []; this.groundFallback = null;
    this.hit = { y: 0, nx: 0, ny: 1, nz: 0, d: 0 }; this.con = { x: 0, y: 0, z: 0, d: 0 };
  }
  /** 水池底没建模的地方：给个看不见的底，掉进水里不会漏出世界。屋外别处也兜一层 */
  floorUnder(waters, inPoly) { const L = waters.map((q) => { const xs = q.poly.map((p) => p[0]), zs = q.poly.map((p) => p[1]); return { y: q.y - (q.y > 8 ? 1.25 : 0.62), q, b: [Math.min(...xs), Math.max(...xs), Math.min(...zs), Math.max(...zs)] }; }); this.groundFallback = (x, z, y0) => { let f = -0.75; for (const w of L) if (x > w.b[0] && x < w.b[1] && z > w.b[2] && z < w.b[3] && w.y > f && w.y <= y0 && inPoly(x, z, w.q.poly)) f = w.y; return f; }; }
  addMoving(b) { this.moving.push(b); return b; }
  removeMoving(b) { const i = this.moving.indexOf(b); if (i >= 0) this.moving.splice(i, 1); }

  /** 离球心最近的硬点；比半径远就返回 null */
  deepest(x, y, z, r, out = this.con) {
    let best = r, any = false; _p.set(x, y, z);
    for (const t of this.trees) {
      _box.min.set(x - best, y - best, z - best); _box.max.set(x + best, y + best, z + best);
      t.shapecast({
        intersectsBounds: (b) => b.intersectsBox(_box),
        intersectsTriangle: (tri) => { tri.closestPointToPoint(_p, _c); const d = _c.distanceTo(_p); if (d < best) { best = d; any = true; out.x = _c.x; out.y = _c.y; out.z = _c.z; out.d = d; } },
      });
    }
    for (const m of this.moving) {
      if (!m.on || Math.abs(m.cx - x) > m.r + r || Math.abs(m.cz - z) > m.r + r || y < m.y0 - r || y > m.y1 + r) continue;
      const [lx, lz] = m.toLocal(x, z); let qx = Math.max(-m.hx, Math.min(m.hx, lx)), qy = Math.max(m.y0, Math.min(m.y1, y)), qz = Math.max(-m.hz, Math.min(m.hz, lz));
      const inside = qx === lx && qz === lz && qy === y;
      if (inside) { if (m.hx - Math.abs(lx) < m.hz - Math.abs(lz)) qx = Math.sign(lx || 1) * m.hx; else qz = Math.sign(lz || 1) * m.hz; }
      const d = inside ? 0 : Math.hypot(qx - lx, qy - y, qz - lz);
      if (d < best || inside) { best = d; any = true; out.x = m.cx + qx * m.cos - qz * m.sin; out.z = m.cz + qx * m.sin + qz * m.cos; out.y = qy; out.d = d; out.inside = inside; }
    }
    return any ? out : null;
  }
  /** 从 y0 往下探 len 米，返回最高的能站的面 */
  down(x, y0, z, len, out = this.hit) {
    let best = len, any = false; _ray.origin.set(x, y0, z); _ray.direction.set(0, -1, 0);
    for (const t of this.trees) {
      const h = t.raycastFirst(_ray, DoubleSide, 0, best);
      if (h && h.distance <= best) { best = h.distance; any = true; out.y = y0 - h.distance; const n = h.face.normal, s = n.y < 0 ? -1 : 1; out.nx = n.x * s; out.ny = n.y * s; out.nz = n.z * s; out.d = best; out.m = null; }
    }
    for (const m of this.moving) if (m.on && y0 >= m.y1 && y0 - m.y1 < best) { const [lx, lz] = m.toLocal(x, z); if (Math.abs(lx) <= m.hx && Math.abs(lz) <= m.hz) { best = y0 - m.y1; any = true; out.y = m.y1; out.nx = 0; out.ny = 1; out.nz = 0; out.d = best; out.m = m; } }
    const f = this.groundFallback?.(x, z, y0); if (f != null && y0 - f >= 0 && y0 - f < best) { any = true; out.y = f; out.nx = 0; out.ny = 1; out.nz = 0; out.d = y0 - f; out.m = null; }
    return any ? out : null;
  }
  /** 射线：最近的硬东西有多远；cam=true 时矮家具不算 */
  ray(o, d, len, cam = false) {
    let best = len; _ray.origin.copy(o); _ray.direction.copy(d);
    for (const t of cam ? [this.hard] : this.trees) { const h = t.raycastFirst(_ray, DoubleSide, 0, best); if (h) best = Math.min(best, h.distance); }
    for (const m of this.moving) { if (!m.on || m.noCam) continue; const t = rayBox(m, o, d, best); if (t < best) best = t; }
    return best;
  }
}
function rayBox(m, o, d, max) {
  const [ox, oz] = m.toLocal(o.x, o.z), dx = d.x * m.cos + d.z * m.sin, dz = -d.x * m.sin + d.z * m.cos; let t0 = 0, t1 = max;
  for (const [p, v, a, b] of [[ox, dx, -m.hx, m.hx], [o.y, d.y, m.y0, m.y1], [oz, dz, -m.hz, m.hz]]) { if (Math.abs(v) < 1e-9) { if (p < a || p > b) return max; continue; } let q = (a - p) / v, w = (b - p) / v; if (q > w) [q, w] = [w, q]; t0 = Math.max(t0, q); t1 = Math.min(t1, w); if (t0 > t1) return max; }
  return t0;
}
void Triangle; void _n;
