// 进游戏的入口，和 page.js 一样用：mount(el, {params, signal}) → { destroy() }。
// 次序：开门页（十来 KB）→ 八个小人的图 → 能点了 → 三维库、游戏、脚下的地、全园的样子一起下 → 能跑能跳 → 别的边玩边搬。
// 代码最大、又非有不可：小人的图一到、能挑人了，马上要（十来件一起开口，名单写在成品的 play.html 里，见 工具/先招呼.mjs 的 castle码）。再早就挤着小人的图，慢线上能挑人要晚一秒。
import { 先后 } from './先后.js';
import { 开门 } from './开门.js';
export async function mount(el, { params = {}, signal } = {}) {
  const 搬 = new 先后(params).装(), 门 = new 开门(el, params, 搬); let g = null, dead = false; const end = () => { dead = true; g?.dispose(); 门.收(); 搬.卸(); }; signal?.addEventListener('abort', end, { once: true });
  try {
    await 门.图好; if (dead) return { destroy: end }; globalThis.castle码?.(); const code = 搬.代码(() => Promise.all([import('./游戏.js'), import('./分片地.js'), import('./正在盖.js')])); code.then(() => 搬.码到(), () => {});
    搬.头一批(); 门.小人(); const [{ Game }] = await code; 搬.码到(); if (dead) return { destroy: end };
    globalThis.__先后 = 搬; 搬.门 = 门; /* 先挂名：开场那页要看城堡好了没有，才去下大图和字 */ g = new Game(el, params); g.先后 = 搬; 搬.接(g); 门.交给(g); await g.start(); try { sessionStorage.removeItem('castle-重开'); } catch { /* 没关系 */ }
  } catch (e) { 搬.出错 = e; 门.收(); throw e; }
  return { destroy: end };
}
