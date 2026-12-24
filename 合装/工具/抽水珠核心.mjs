// 喷泉的水珠：一颗颗分开的小块。按位置定死地抽掉一部分，留下的绕各自中心放大，看着水还是那么多。页面里试、打包时做，用同一份。
export const 水珠件 = /水珠|主喷水芯|主喷水落珠|顶盘滴水|落点水花/;
/** P 每点三个数、I 三角序号；留 = 留几成，大 = 放大几倍。回 {P, I, 块, 留块}，没分开的块原样留着 */
export function 抽水珠(P, I, 留, 大) {
  const N = P.length / 3, id = new Map(), w = new Int32Array(N); for (let i = 0; i < N; i++) { const s = `${Math.round(P[i * 3] * 1e4)},${Math.round(P[i * 3 + 1] * 1e4)},${Math.round(P[i * 3 + 2] * 1e4)}`; let k = id.get(s); if (k === undefined) id.set(s, (k = id.size)); w[i] = k; }
  const f = Int32Array.from({ length: id.size }, (_, i) => i), F = (x) => { while (f[x] !== x) x = f[x] = f[f[x]]; return x; };
  for (let t = 0; t < I.length; t += 3) { const a = F(w[I[t]]); f[F(w[I[t + 1]])] = a; f[F(w[I[t + 2]])] = F(a); }
  const C = new Map(); for (let i = 0; i < N; i++) { const c = F(w[i]); let q = C.get(c); if (!q) C.set(c, (q = [0, 0, 0, 0])); q[0] += P[i * 3]; q[1] += P[i * 3 + 1]; q[2] += P[i * 3 + 2]; q[3]++; }
  const L = [...C.entries()].map(([c, q]) => ({ c, x: q[0] / q[3], y: q[1] / q[3], z: q[2] / q[3] })); if (L.length < 5) return { P, I, 块: L.length, 留块: L.length };
  L.sort((a, b) => a.y - b.y || a.x - b.x || a.z - b.z); const keep = new Map(); let e = 0.5; for (const q of L) { e += 留; if (e >= 1) { e -= 1; keep.set(q.c, q); } } // 按高低排好均匀地抽，上下疏密不变
  const p = new Float32Array(P), out = []; for (let i = 0; i < N; i++) { const q = keep.get(F(w[i])); if (q) { p[i * 3] = q.x + (P[i * 3] - q.x) * 大; p[i * 3 + 1] = q.y + (P[i * 3 + 1] - q.y) * 大; p[i * 3 + 2] = q.z + (P[i * 3 + 2] - q.z) * 大; } }
  for (let t = 0; t < I.length; t += 3) if (keep.has(F(w[I[t]]))) out.push(I[t], I[t + 1], I[t + 2]); return { P: p, I: out, 块: L.length, 留块: keep.size };
}
