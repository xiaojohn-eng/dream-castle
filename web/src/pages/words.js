// 「你说的每句话在哪里」：小设计师的每句原话点一下，跳到对应的全景、效果图或平面图。数据 data/words.json（build_words.py 生成）。
// 前后改口的句子（如先说绿色系、后来改成圆明园）在句子下面标出来，点一下跳到改后的那句。#/words/43 直接打开第 43 句。
import { loadWords } from '../data.js';
import { esc } from '../ui/toast.js';

const TAG = { 保留: ['', '照心愿做了'], 调整: ['adj', '调整得更合理'], 新增: ['add', '设计师补充'] };

export async function mount(el, { arg } = {}) {
  let w = null;
  try { w = await loadWords(); } catch (e) { console.warn('原话对照没读到', e); }
  if (!w?.items?.length) { el.innerHTML = '<section class="page narrow"><h1>你说的每句话在哪里</h1><p class="placeholder-note">原话对照还没生成。</p></section>'; return { destroy() {} }; }
  el.innerHTML = `<section class="page narrow words">
    <h1>你说的每句话在哪里</h1>
    <p class="lead">小设计师口述的原话，一句没改。点一句，看看它在城堡的哪里。</p>
    <ol class="word-list">${w.items.map((it) => `<li id="w${it.n}">
      <button class="word" aria-expanded="false"><q>${esc(it.said_zh)}</q></button>
      ${it.change_note ? `<p class="w-change k-${esc(it.change_note.kind)}"><b>${esc(it.change_note.kind)}</b> ${esc(it.change_note.note_zh)}${it.change_note.to ? ` <a href="#/words/${it.change_note.to}" data-jump="${it.change_note.to}">看第 ${it.change_note.to} 句 →</a>` : ''}</p>` : ''}
      <div class="word-more" hidden>
        ${it.design_zh.map((d, i) => { const [c, l] = TAG[it.change[i]] || TAG['保留']; return `<p><span class="tag ${c}">${l}</span>${esc(d)}${it.why_zh[i] ? `<br><small class="muted">为什么：${esc(it.why_zh[i])}</small>` : ''}</p>`; }).join('')}
        <div class="word-links">
          ${it.panos.map((p) => `<a class="wl" href="#/pano/${esc(p.id)}">${p.thumb ? `<img src="${esc(p.thumb)}" alt="" loading="lazy">` : ''}<span>🧭 ${esc(p.name_zh)}</span></a>`).join('')}
          ${it.renders.map((r) => `<a class="wl" href="#/gallery/${esc(r.id)}">${r.thumb ? `<img src="${esc(r.thumb)}" alt="" loading="lazy">` : ''}<span>🖼️ ${esc(r.name_zh)}</span></a>`).join('')}
          ${it.plans.map((p) => `<a class="wl plan" href="#/plans/${esc(p.title)}"><span>📐 平面图 · ${esc(p.title)}</span></a>`).join('')}
          ${(it.pages || []).map((p) => `<a class="wl plan" href="${esc(p.href)}"><span>❄️☀️ ${esc(p.title_zh)}</span></a>`).join('')}
        </div>
        ${it.panos_coming?.length && !it.panos.length ? '<p class="muted small">这里的全景还在渲染。</p>' : ''}
      </div></li>`).join('')}</ol>
  </section>`;
  const setOpen = (li, open) => { const b = li.querySelector('.word'), more = li.querySelector('.word-more'); more.hidden = !open; b.setAttribute('aria-expanded', String(open)); li.classList.toggle('open', open); };
  el.querySelectorAll('.word').forEach((b) => b.addEventListener('click', () => { const li = b.parentElement; setOpen(li, li.querySelector('.word-more').hidden); }));
  // 跳到某一句：打开、滚过去、闪一下
  const jump = (n) => {
    const li = el.querySelector(`#w${n}`);
    if (!li) return;
    setOpen(li, true);
    li.scrollIntoView({ behavior: 'smooth', block: 'center' });
    li.classList.remove('flash'); void li.offsetWidth; li.classList.add('flash');
  };
  el.querySelectorAll('[data-jump]').forEach((a) => a.addEventListener('click', (e) => { e.preventDefault(); history.replaceState(null, '', `#/words/${a.dataset.jump}`); jump(+a.dataset.jump); }));
  if (/^\d+$/.test(arg || '')) requestAnimationFrame(() => jump(+arg));
  return { update({ arg: a }) { if (/^\d+$/.test(a || '')) jump(+a); }, destroy() {} };
}
