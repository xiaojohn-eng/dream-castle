// 给整站用的一页：mount(el, {params, signal}) → { destroy() }。整站接它的办法见「要开的口子.md」。
import { mount as open } from './快进.js'; // 先出开门页，再边选边下（先后.js）
import { grey, onlyMade } from './有谁.js';
export async function mount(el, o = {}) { // 没模型的小人先不让选：开门页一出来就灰掉
  o.params ||= {}; onlyMade(o.params); const eye = new MutationObserver(() => grey(el)); eye.observe(el, { childList: true, subtree: true });
  try { return await open(el, o); } finally { grey(el); eye.disconnect(); }
}
