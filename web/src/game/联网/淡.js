// 让一个小人慢慢变淡、慢慢出现。大家的料子是共用的，所以变淡时给他换一份自己的，变回来再换回去。
// 复制料子要用 透.js 的 dup()：着色和「加过了」的记号一起抄，不然 屋里亮.js 把复制品当新料子再加一遍，着色器编不过，人就不见了。
// 用完不扔，收在 POOL 里下次再用：扔了着色器也跟着没了，下一个人进来又要重编，会顿一下。
import { dup } from '../透.js';
const POOL = new WeakMap(), take = (m) => { const x = POOL.get(m)?.pop() || dup(m); if (x.map !== m.map) x.map = m.map; x.transparent = true; x.depthWrite = true; return x; }, back = (m, x) => { const l = POOL.get(m); if (l) l.push(x); else POOL.set(m, [x]); }, arr = (m) => (Array.isArray(m) ? m : [m]);
export function veil(av, a) {
  let v = av.veil; if (v && v.model !== av.model) { for (const [, m, c] of v.L) arr(m).forEach((q, i) => back(q, c[i])); v = av.veil = null; } const full = a > 0.995; if (av.tag) av.tag.material.opacity = a;
  if (full) { if (v) { for (const [o, m, c] of v.L) { o.material = m; arr(m).forEach((q, i) => back(q, c[i])); } av.veil = null; } return; } if (!av.model) return;
  if (!v) { v = av.veil = { model: av.model, L: [] }; av.model.traverse((o) => { if (!o.isMesh) return; const A = Array.isArray(o.material), c = arr(o.material).map(take); v.L.push([o, o.material, c]); o.material = A ? c : c[0]; }); }
  for (const [, , c] of v.L) for (const m of c) m.opacity = a;
}
/** 多久没消息（毫秒）→ 该多淡：3 秒开始变淡，5 秒不见；回来 0.8 秒慢慢出现 */
export const QUIET = 3000, GONE = 5000;
export const step = (a, ms, dt) => (ms > QUIET ? Math.min(a, Math.max(0, 1 - (ms - QUIET) / (GONE - QUIET))) : Math.min(1, a + dt / 0.8));
