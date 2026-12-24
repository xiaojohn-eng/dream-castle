// 设计说明：构建时已把 00-设计/设计说明书.md 转成 data/content/design.json（html + 目录）。
import { getJSON } from '../data.js';
import { esc } from '../ui/toast.js';

export async function mount(el) {
  let d = null;
  try { d = await getJSON('data/content/design.json'); } catch (e) { console.warn('设计说明没读到', e); }
  if (!d || !d.exists) {
    el.innerHTML = `<section class="page narrow"><h1>设计说明</h1>
      <p class="placeholder-note">设计说明书还在写，写好后这里会自动换成完整内容。</p>
      <p>这本说明会讲清楚：小设计师的每个心愿是怎么变成设计的；哪些地方帮着补全了；哪些地方调得更合理，以及为什么。</p>
      <p><a class="btn" href="#/plans">先看平面图</a> <a class="btn" href="#/tour">去三维看房</a></p></section>`;
    return { destroy() {} };
  }
  el.innerHTML = `<section class="page"><div class="doc-wrap">
    <details class="doc-toc" aria-label="目录"${matchMedia('(min-width: 861px)').matches ? ' open' : ''}><summary>目录</summary>${(d.toc || []).filter((t) => t.depth >= 2).map((t) => `<a class="d${t.depth}" href="#/doc" data-id="${esc(t.id)}">${esc(t.text)}</a>`).join('')}</details>
    <article class="doc-body">${d.html}</article></div></section>`;
  el.querySelectorAll('.doc-toc a').forEach((a) => a.addEventListener('click', (e) => {
    e.preventDefault();
    document.getElementById(a.dataset.id)?.scrollIntoView({ behavior: 'smooth' });
    if (!matchMedia('(min-width: 861px)').matches) a.closest('details')?.removeAttribute('open');
  }));
  return { destroy() {} };
}
