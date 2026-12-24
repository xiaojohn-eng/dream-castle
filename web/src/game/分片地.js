// 一片一片到的地面。用起来和 碰撞.js 的 ColWorld 一模一样；还没到的那块地方：走不进去、掉不下去。
import { ColWorld } from './碰撞.js';
const _q = { x: 0, y: 0, z: 0, d: 0 }, 笼 = 1.1; // 人已经在没到的地方里（找家里人、下车）：先在身边 1.1 米里活动，地到了就放开
export class 分片地 extends ColWorld {
  /** o：先后。o.片 里 buf 到了的先拼上，后到的叫 添() */
  constructor(o) { const L = o.片.filter((q) => q.buf); super(L[0].buf); this.o = o; this.hards = [this.hard]; L[0].地 = this; this.缺 = []; this.听 = []; for (const q of L.slice(1)) this.添(q); this.看(); }
  添(q) { if (q.地) return; const w = new ColWorld(q.buf); q.地 = w; this.trees.push(w.hard, w.soft); this.hards.push(w.hard); this.看(); for (const f of this.听) f(q); }
  看() { this.缺 = this.o.片.filter((q) => !q.地 && !q.放行); this.笼 = null; }
  /** 这一点在哪块没到的地方里 */
  没到(x, y, z) { for (const q of this.缺) { const b = q.box; if (x > b[0] && x < b[1] && z > b[2] && z < b[3] && y > q.y[0] && y < q.y[1]) return q; } return null; }
  是我(x, y, z) { const b = this.o.g?.body; return !!b && Math.abs(x - b.x) < 1.6 && Math.abs(z - b.z) < 1.6 && Math.abs(y - b.y) < 2.4; }
  关(x, y, z) { const c = this.笼; if (c && Math.hypot(x - c.x, z - c.z) < 3 && Math.abs(y - c.y) < 4) return c; const b = this.o.g.body; return (this.笼 = { x: b.x, y: b.y, z: b.z }); }
  deepest(x, y, z, r, out = this.con) {
    let hit = super.deepest(x, y, z, r, out); if (!this.缺.length || hit?.inside) return hit; let best = hit ? hit.d : r, any = false;
    for (const q of this.缺) {
      const b = q.box, cx = Math.max(b[0], Math.min(b[1], x)), cy = Math.max(q.y[0], Math.min(q.y[1], y)), cz = Math.max(b[2], Math.min(b[3], z)), d = Math.hypot(cx - x, cy - y, cz - z); if (d >= best) continue;
      if (d > 0) { best = d; any = true; _q.x = cx; _q.y = cy; _q.z = cz; q.碰 = true; continue; }
      if (!this.是我(x, y, z)) continue; const c = this.关(x, y, z), dx = x - c.x, dz = z - c.z; // 已经在里头：四面离笼边多远
      for (const [e, X, Z] of [[笼 + r - Math.abs(dx), c.x + Math.sign(dx || 1) * (笼 + r), z], [笼 + r - Math.abs(dz), x, c.z + Math.sign(dz || 1) * (笼 + r)]]) if (e < best && e > 1e-4) { best = e; any = true; _q.x = X; _q.y = y; _q.z = Z; }
    }
    if (any) { out.x = _q.x; out.y = _q.y; out.z = _q.z; out.d = best; out.inside = false; hit = out; } return hit;
  }
  down(x, y0, z, len, out = this.hit) {
    const q = this.缺.length ? this.没到(x, y0 - 0.5, z) || this.没到(x, y0, z) : null; if (!q) return super.down(x, y0, z, len, out);
    if (!this.是我(x, y0 - 0.7, z)) { const f = this.groundFallback; this.groundFallback = null; const h = super.down(x, y0, z, len, out); this.groundFallback = f; return h; } // 问别处的：有就说有，没有就说不知道，不拿兜底的地糊弄
    const c = this.关(x, y0, z), h = super.down(x, y0, z, len, out); if (h && h.y >= c.y - 0.05) return h; if (y0 < c.y || y0 - c.y > len) return null; out.y = c.y; out.nx = 0; out.ny = 1; out.nz = 0; out.d = y0 - c.y; out.m = null; return out;
  }
  ray(o, d, len, cam = false) { if (!cam) return super.ray(o, d, len, false); let best = len; const h = this.hard; try { for (const t of this.hards) { this.hard = t; best = Math.min(best, super.ray(o, d, best, true)); } } finally { this.hard = h; } return best; }
}
