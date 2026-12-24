// 还没搬到的地方画成蓝图纸：屋子先看得见蓝底白格的墙和家具，真的到了慢慢换上；地面没到的那块，走近了有一道蓝图纸的帘子。不闪。
// 屋子的样子是从碰撞里拿的（一片地到了就有），所以不用多下东西。
import * as THREE from 'three';
import { parseCol } from './碰撞.js';
const 层 = { F1: [-0.4, 4.75], F2: [4.55, 10.1], RF: [10, 40] }, 近 = 7, V = /* glsl */`varying vec3 w; void main(){ vec4 p = modelMatrix * vec4(position, 1.0); w = p.xyz; gl_Position = projectionMatrix * viewMatrix * p; }`;
const F = /* glsl */`varying vec3 w; uniform float a; uniform vec3 me; uniform float cur;
float ln(vec2 p, float s){ vec2 q = p / s, f = abs(fract(q - 0.5) - 0.5) / max(fwidth(q), 1e-4); return 1.0 - min(min(f.x, f.y), 1.0); }
void main(){ vec3 n = normalize(cross(dFdx(w), dFdy(w))), m = abs(n); vec2 p = m.y > 0.6 ? w.xz : m.x > m.z ? w.zy : w.xy; float far = 1.0 - smoothstep(6.0, 22.0, distance(w, cameraPosition));
vec3 c = vec3(0.10, 0.27, 0.52) * (0.78 + 0.34 * abs(dot(n, vec3(0.36, 0.86, 0.36)))); c = mix(c, vec3(0.86, 0.94, 1.0), max(ln(p, 1.0) * 0.55, ln(p, 0.25) * 0.16 * far)); float k = a;
if (cur > 0.5) { k *= (1.0 - smoothstep(3.0, 11.0, distance(w.xz, me.xz))) * (1.0 - smoothstep(2.6, 5.0, w.y - me.y)) * 0.86; if (k < 0.01) discard; } gl_FragColor = vec4(c, k); }`;
const mat = (cur) => new THREE.ShaderMaterial({ vertexShader: V, fragmentShader: F, uniforms: { a: { value: 0 }, me: { value: new THREE.Vector3() }, cur: { value: cur } }, transparent: true, side: THREE.DoubleSide, depthWrite: !cur, toneMapped: false });
const inP = (x, y, p) => { let c = false; for (let i = 0, j = p.length - 1; i < p.length; j = i++) { const a = p[i], b = p[j]; if (a[1] > y !== b[1] > y && x < ((b[0] - a[0]) * (y - a[1])) / (b[1] - a[1]) + a[0]) c = !c; } return c; };
const 远 = (x, y, p) => { if (inP(x, y, p)) return 0; let d = 1e9; for (let i = 0, j = p.length - 1; i < p.length; j = i++) { const [a, b] = p[i], [e, f] = p[j], dx = a - e, dy = b - f, L = dx * dx + dy * dy, t = L ? Math.max(0, Math.min(1, ((x - e) * dx + (y - f) * dy) / L)) : 0; d = Math.min(d, Math.hypot(x - e - t * dx, y - f - t * dy)); } return d; };

export class 正在盖 {
  constructor(g, o) { this.g = g; this.o = o; this.G = new THREE.Group(); this.G.name = '正在盖'; g.world.scene.add(this.G); this.房 = new Map(); this.帘 = new Map(); this.t = 0; this.说过 = new Set(); this.存 = new Map(); this.次 = 0; }
  /** 从到了的地里，挑出这间屋子的三角：壳（墙、地、顶）和家具两份 */
  做(r) {
    const [y0, y1] = 层[r.level] || 层.F1, A = [[], []], bx = r.poly.map((p) => p[0]), bz = r.poly.map((p) => -p[1]), b = [Math.min(...bx) - 0.3, Math.max(...bx) + 0.3, Math.min(...bz) - 0.3, Math.max(...bz) + 0.3];
    for (const q of this.o.片) { if (!q.buf || !q.地 || q.box[1] < b[0] || q.box[0] > b[1] || q.box[3] < b[2] || q.box[2] > b[3] || q.y[1] < y0 || q.y[0] > y1) continue; let T = this.存.get(q.id); if (!T) this.存.set(q.id, (T = parseCol(q.buf).T)); const own = (x, y, z) => x >= q.box[0] && x < q.box[1] && z >= q.box[2] && z < q.box[3] && y >= q.y[0] && y < q.y[1]; // 边上那一圈两片都有，只认一片的
      for (let c = 0; c < 3; c++) { const { P, I } = T[c], out = A[c ? 1 : 0]; for (let i = 0; i < I.length; i += 3) { const u = I[i] * 3, v = I[i + 1] * 3, s = I[i + 2] * 3, x = (P[u] + P[v] + P[s]) / 600, z = (P[u + 2] + P[v + 2] + P[s + 2]) / 600; if (x < b[0] || x > b[1] || z < b[2] || z > b[3]) continue; const y = (P[u + 1] + P[v + 1] + P[s + 1]) / 600; if (y < y0 || y > y1 || !own(x, y, z) || (!inP(x, -z, r.poly) && 远(x, -z, r.poly) > 0.28)) continue; for (const k of [u, v, s]) out.push(P[k] / 200, P[k + 1] / 200, P[k + 2] / 200); } } }
    return A.map((p, i) => { if (!p.length) return null; const G = new THREE.BufferGeometry(); G.setAttribute('position', new THREE.Float32BufferAttribute(p, 3)); const m = new THREE.Mesh(G, mat(0)); m.renderOrder = -1; this.G.add(m); return { m, k: 0, 包: (i ? 'furn_' : 'shell_') + r.id }; }).filter(Boolean);
  }
  扔(q) { q.m.removeFromParent(); q.m.geometry.dispose(); q.m.material.dispose(); }
  frame(dt) {
    const w = this.g.world, b = this.g.body, pk = w.pk; if ((this.t -= dt) < 0) {
      this.t = 0.25; const lv = b.y < 4.3 ? 'F1' : b.y < 9.6 ? 'F2' : 'RF'; let one = false;
      for (const r of w.rooms) { const h = this.房.get(r.id), full = ['shell_', 'furn_'].every((k) => !pk.byId[k + r.id] || pk.groups[k + r.id]); if (full && !h) continue; const near = r.level === lv && 远(b.x, -b.z, r.poly) < 近; if (h) { h.要 = near; continue; } if (!near || one || full || this.o.片.some((q) => !q.地 && !q.放行 && this.o.挨着(q, b, 3) && q.y[0] > -10)) continue; one = true; this.次++; this.房.set(r.id, { 要: true, L: this.做(r) }); } // 一回只做一间，不卡
      for (const q of this.o.地?.缺 || []) if (!this.帘.has(q.id) && Math.max(q.box[0] - b.x, b.x - q.box[1], q.box[2] - b.z, b.z - q.box[3]) < 14) { const y0 = Math.max(q.y[0], -1), y1 = Math.min(q.y[1], 24), m = new THREE.Mesh(new THREE.BoxGeometry(q.box[1] - q.box[0], y1 - y0, q.box[3] - q.box[2]), mat(1)); m.position.set((q.box[0] + q.box[1]) / 2, (y0 + y1) / 2, (q.box[2] + q.box[3]) / 2); m.renderOrder = 5; this.G.add(m); this.帘.set(q.id, { m, k: 0, q }); }
    }
    const f = Math.min(1, dt * 5); for (const [id, h] of this.房) { let live = 0; for (const q of h.L) { const on = h.要 && !pk.groups[q.包] ? 1 : 0; q.k += Math.sign(on - q.k) * Math.min(Math.abs(on - q.k), f * 0.6); q.m.visible = q.k > 0.01; q.m.material.uniforms.a.value = q.k; if (q.k > 0.01 || !pk.groups[q.包]) live++; } if (!live) { h.L.forEach((q) => this.扔(q)); this.房.delete(id); } }
    for (const [id, c] of this.帘) { const on = c.q.地 || c.q.放行 || this.g.toys?.sit?.kind === 'co' ? 0 : 1; /* 坐过山车时不挡：轨道不靠地，直接开过去 */ c.k += Math.sign(on - c.k) * Math.min(Math.abs(on - c.k), f * 0.5); c.m.material.uniforms.a.value = c.k; c.m.material.uniforms.me.value.set(b.x, b.y, b.z); if (!on && c.k < 0.01) { this.扔(c); this.帘.delete(id); continue; } if (on && c.q.碰 && !this.说过.has(id)) { this.说过.add(id); this.g.hud.toast('这里正在盖，马上就好'); } c.q.碰 = false; }
  }
  dispose() { for (const h of this.房.values()) h.L.forEach((q) => this.扔(q)); for (const c of this.帘.values()) this.扔(c); this.G.removeFromParent(); this.存.clear(); }
}
