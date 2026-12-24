// 哪几位小人的模型做好了。没做好的先不让选：灰着、点不动，写「快来了」。模型一放进 数据/人物/ 自己就亮。
// 开门页最先出来，这里不能带三维库，所以名字次序抄了一份（和 人物.js 的 PEOPLE 一样，游戏.js 开头会核）。
const FILES = Object.keys(import.meta.glob('./数据/人物/*.glb', { query: '?url', import: 'default', eager: true })).join('|');
export const ORDER = ['designer', 'sister', 'dad', 'mom', 'waigong', 'waipo', 'yeye', 'nainai'];
export const made = (n) => { n = typeof n === 'number' ? ORDER[n] : n; return !!n && new RegExp(`/${n}(-phone)?\\.glb`).test(FILES); };
export const FIRST = Math.max(0, ORDER.findIndex((n) => made(n)));
/** 以前存过的、网址里带的，要是没模型就换掉。改 params，也改这台设备记着的 */
export function onlyMade(params = {}) {
  if (params.color != null && !made(+params.color)) params.color = String(FIRST);
  try { const k = 'castle-我', v = JSON.parse(localStorage.getItem(k) || 'null'); if (v && v.c != null && !made(+v.c)) { delete v.c; localStorage.setItem(k, JSON.stringify(v)); } } catch { /* 存不了东西的手机 */ }
}
/** 这一块里的选人钮、「一起玩」窗口里的名字：没模型的灰掉 */
export function grey(root) {
  if (!document.getElementById('g-soon')) { const s = document.createElement('style'); s.id = 'g-soon'; s.textContent = ".k-kid[disabled]{pointer-events:none}.k-kid[disabled] img{filter:grayscale(1);opacity:.4}.k-kid[disabled] b{opacity:.75}@keyframes g-tap{0%,60%,100%{transform:none}30%{transform:translateY(-12px) scale(.88)}}.k-rows .k-hand.g-at{animation:g-tap 1.8s ease-in-out infinite;left:var(--hx);top:var(--hy)}.k-kid[disabled] b::after{content:' 快来了';font-size:.72em;font-weight:400}"; document.head.append(s); }
  root.querySelectorAll('.k-kid').forEach((b) => { const v = !made(b.dataset.who); if (b.disabled !== v) b.disabled = v; }); root.querySelectorAll('.k-rows').forEach((r) => { // 教人点的小手：有人还没到，就只指着能选的那位
    const h = r.querySelector('.k-hand'), k = r.querySelector('.k-kid:not([disabled])'); if (!h || !k || !r.querySelector('.k-kid[disabled]')) { h?.classList.remove('g-at'); return; } const a = r.getBoundingClientRect(), b = k.getBoundingClientRect(); if (!a.width || !b.width) return;
    const x = `calc(${((b.left + b.width / 2 - a.left) / a.width * 100).toFixed(1)}% - 14px)`, y = `${((b.top + b.height * 0.55 - a.top) / a.height * 100).toFixed(1)}%`; if (h.style.getPropertyValue('--hx') !== x) { h.style.setProperty('--hx', x); h.style.setProperty('--hy', y); } h.classList.add('g-at');
  });
  root.querySelectorAll('.cs button').forEach((b, i) => { b.hidden = !made(i); });
}
