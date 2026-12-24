// 致谢：构建时 scripts/build_credits.py 生成 data/credits.json，scripts/收许可.py 生成 licenses.txt。
// 每条：作品名、作者、原网址、许可（点到条文）、改过没有。给大人看，字不小于 15px；手机上一条一条往下排，不横着滚。
import { getJSON } from '../data.js';
import { esc } from '../ui/toast.js';

const CSS = `
.cd-nav { display: flex; flex-wrap: wrap; gap: 8px; margin: 0 0 8px; }
.cd-nav button { font: inherit; font-size: 15px; min-height: 44px; padding: 6px 16px; border: 1px solid var(--line); border-radius: 22px; background: var(--paper); color: var(--ink2); cursor: pointer; }
.cd-nav button:hover, .cd-nav button:focus-visible { border-color: var(--gold); color: var(--ink); }
.cd-group { margin: 34px 0 0; scroll-margin-top: calc(var(--header-h) + 12px); }
.cd-group h2 { font-family: var(--serif); font-size: 24px; margin: 0 0 4px; }
.cd-group h2 span { font-family: var(--sans); font-size: 15px; font-weight: normal; color: var(--ink2); margin-left: 8px; }
.cd-group h3 { font-size: 16px; margin: 20px 0 0; color: var(--ink2); }
.cd-list { list-style: none; margin: 0; padding: 0; }
.cd-list li { display: grid; grid-template-columns: minmax(0, 5fr) minmax(0, 3fr) minmax(0, 5fr); gap: 2px 24px; padding: 12px 0; border-bottom: 1px solid var(--line); font-size: 16px; line-height: 1.6; overflow-wrap: anywhere; }
.cd-list b { font-weight: 600; }
.cd-list a, .cd-more a { color: #80581c; text-underline-offset: 3px; }
.cd-list .cd-s { font-size: 15px; color: var(--ink2); }
.cd-page .lead { margin-bottom: 12px; }
.cd-page p.cd-more { color: var(--ink2); font-size: 16px; margin: 0 0 16px; }
@media (max-width: 720px) {
  .cd-list li { grid-template-columns: minmax(0, 1fr); padding: 14px 0; }
  .cd-list .cd-lic a { display: inline-block; padding: 4px 0; }
}`;

const a = (u, t) => (/^https?:\/\//.test(u || '') ? `<a href="${esc(u)}" target="_blank" rel="noopener">${esc(t)}</a>` : esc(t));

/** 一条。没有作者名就写「没留名字」；原页下架就不给死链接，作者和许可照写。 */
export function row(x) {
  const own = x.license === '自己做的';
  const free = x.license === '不用许可';
  const name = `${x.name}${x.version ? ` ${x.version}` : ''}`;
  const who = own || free ? '' : `作者：${esc(x.author || '没留名字')}`;
  const page = x.gone ? '原页已下架' : x.url ? a(x.url, '原页') : '';
  const lic = own || free ? esc(x.license) : `许可：${a(x.license_url, x.license || '没写')}`;
  const more = [x.used_for && `用在：${x.used_for}`, x.changed && `改过：${x.changed}`, x.note].filter(Boolean);
  return `<li><div><b>${esc(name)}</b>${page ? ` <span class="cd-s">${page}</span>` : ''}</div>
    <div class="cd-lic">${who ? `${who}<br>` : ''}${lic}</div>
    <div class="cd-s">${more.map(esc).join('<br>')}</div></li>`;
}
const list = (items) => `<ul class="cd-list">${items.map(row).join('')}</ul>`;

export async function mount(el) {
  const c = await getJSON('data/credits.json');
  const groups = [...(c.asset_groups || []), ...(c.web_groups || [])].filter((g) => g.items?.length);
  const parts = [...new Set((c.tools || []).map((t) => t.part || ''))];
  const all = [...groups.map((g) => ({ t: g.title_zh, n: g.items.length, html: list(g.items) })),
    { t: '程序', n: (c.tools || []).length, html: parts.map((p) => `${p ? `<h3>${esc(p)}</h3>` : ''}${list(c.tools.filter((t) => (t.part || '') === p))}`).join('') }];
  el.innerHTML = `<style>${CSS}</style><section class="page cd-page">
    <h1>致谢</h1>
    <p class="lead">谢谢小设计师的想象力。也谢谢下面这些把作品分享出来的人。</p>
    <p class="cd-more">${esc(c.notes_zh || '')}${c.licenses_url ? ` 程序库和字体的许可原文在<a href="${esc(c.licenses_url)}" target="_blank" rel="noopener">这一份</a>。` : ''}${c.bundle_licenses_url ? `打包时自动收的在<a href="${esc(c.bundle_licenses_url)}" target="_blank" rel="noopener">另一份</a>。` : ''}</p>
    <nav class="cd-nav" aria-label="分组">${all.map((g, i) => `<button type="button" data-i="${i}">${esc(g.t)}</button>`).join('')}</nav>
    ${all.map((g, i) => `<section class="cd-group" data-g="${i}"><h2>${esc(g.t)}<span>${g.n} 条</span></h2>${g.html}</section>`).join('')}
  </section>`;
  el.querySelector('.cd-nav').addEventListener('click', (e) => {
    const b = e.target.closest('button');
    if (b) el.querySelector(`[data-g="${b.dataset.i}"]`).scrollIntoView({ block: 'start' });
  });
  return { destroy() {} };
}
