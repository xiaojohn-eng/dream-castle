// 图先糊后清：一张 ktx2 里，小的几层排在前头。只下前头一截，砍掉大的几层，就是一张小一号的好图；剩下的后补，合起来一个字节不多下。
// 先后.js（页面里）和 工具/出哪间表.mjs（打包时）都用这一份。只认 BasisLZ 那种（咱们的图全是）。
const 头长 = 80, 层长 = 24;
/** 读头：多宽多高、几层、每层在哪 */
export function 看图(u) {
  const v = new DataView(u.buffer, u.byteOffset, u.byteLength), g = (o) => v.getUint32(o, true), b = (o) => Number(v.getBigUint64(o, true)); if (u.length < 104 || g(0) !== 0x58544bab) return null;
  const n = Math.max(1, g(40)), q = { 宽: g(20), 高: g(24), 层: n, 压: g(44), 摞: g(32), 面: g(36), 说: [g(48), g(52)], 记: [g(56), g(60)], 共: [b(64), b(72)], 段: [] }; for (let i = 0; i < n; i++) q.段.push([b(头长 + i * 层长), b(头长 + i * 层长 + 8), b(头长 + i * 层长 + 16)]); return q;
}
/** 砍几层合适：最长边落到 160 点以下；宽高都得是 4 的倍数（显卡的规矩）。不值得砍就回 0 */
export function 几层(q, 全, 省 = 8000) {
  if (!q || q.压 !== 1 || q.摞 > 1 || q.面 > 1) return [0, 0]; let k = 0; for (let i = 1; i < q.层 && q.宽 % (4 << i) === 0 && q.高 % (4 << i) === 0; i++) { k = i; if (Math.max(q.宽, q.高) >> i <= 160) break; } if (!k) return [0, 0];
  const 尾 = Math.max(...q.段.slice(k).map((s) => s[0] + s[1]), q.共[0] + q.共[1]), 前 = Math.min(...q.段.slice(0, k).map((s) => s[0])); return 尾 <= 前 && 全 - 尾 >= 省 ? [k, 尾] : [0, 0];
}
/** 头一截 → 小一号的整图。u 至少要有「几层」说的那么长 */
export function 砍(u, k) {
  const q = 看图(u), n = q.层 - k, 剪 = 20 * k, v0 = new DataView(u.buffer, u.byteOffset, u.byteLength); let o = 头长 + n * 层长; const 说 = o; o += q.说[1]; const 记 = q.记[1] ? o : 0; o += q.记[1]; o = (o + 7) & ~7; const 共 = o; o += q.共[1] - 剪; const 位 = []; for (let i = q.层 - 1; i >= k; i--) { 位[i - k] = o; o += q.段[i][1]; }
  const r = new Uint8Array(o), v = new DataView(r.buffer), 放 = (a, l, b) => r.set(u.subarray(a, a + l), b); 放(0, 头长, 0); v.setUint32(20, q.宽 >> k, true); v.setUint32(24, q.高 >> k, true); v.setUint32(40, n, true); v.setUint32(48, 说, true); v.setUint32(56, 记, true); v.setBigUint64(64, BigInt(共), true); v.setBigUint64(72, BigInt(q.共[1] - 剪), true);
  for (let i = 0; i < n; i++) { v.setBigUint64(头长 + i * 层长, BigInt(位[i]), true); v.setBigUint64(头长 + i * 层长 + 8, BigInt(q.段[i + k][1]), true); v.setBigUint64(头长 + i * 层长 + 16, BigInt(q.段[i + k][2]), true); 放(q.段[i + k][0], q.段[i + k][1], 位[i]); }
  放(q.说[0], q.说[1], 说); if (记) 放(q.记[0], q.记[1], 记); 放(q.共[0], 20, 共); 放(q.共[0] + 20 + 剪, q.共[1] - 20 - 剪, 共 + 20); void v0; return r; // 公用那块：20 个字节的头，后面每层一条 20 个字节的账，砍掉头几条
}
