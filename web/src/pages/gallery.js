// 效果图：画廊 + 大图浏览（左右切换、键盘、手机左右滑）。读 data/media.json 的 renders。
// 大图按设备挑档：电脑 d（1920），手机 m（1280）；还是小样的用 s。每张写大小，能跳到同房间的全景。
import { loadMedia } from '../data.js';
import { esc } from '../ui/toast.js';
import { mb } from '../net.js';

export async function mount(el, { arg }) {
  const media = await loadMedia().catch(() => null);
  const coarse = matchMedia('(pointer: coarse)').matches;
  const items = (media?.renders || []).filter((r) => r.files).map((r) => {
    const k = r.files.d && !coarse ? 'd' : r.files.m ? 'm' : 's';
    // 镜头焦距（如「· 35 mm」）是出图用的，家人不用看
    return { id: r.id, title_zh: r.name_zh, desc_zh: String(r.desc_zh || '').replace(/\s*·\s*\d+\s*mm/g, ''), image: r.files[k], bytes: r.bytes?.[k] || 0, thumb: r.files.thumb || r.files[k], placeholder: r.status !== 'final', pano: r.pano };
  });
  const anyPh = items.some((g) => g.placeholder);
  el.innerHTML = `<section class="page">
    <h1>效果图</h1>
    <p class="lead">城堡在白天、黄昏和夜晚的样子。点开看大图。</p>
    ${anyPh ? '<p class="placeholder-note">标「小样」的是先出的小图，正式大图渲染好后自动替换。</p>' : ''}
    <div class="gallery">${items.map((g, i) => `<button class="g-item" data-i="${i}"><img loading="lazy" src="${esc(g.thumb || g.image)}" alt="${esc(g.title_zh)}"><div><b>${esc(g.title_zh)}</b><small>${esc(g.desc_zh || '')}${g.placeholder ? ' · 小样' : ''} · ${mb(g.bytes)} MB</small></div></button>`).join('') || '<p class="muted">还没有效果图。</p>'}</div>
  </section>
  <div class="lightbox" role="dialog" aria-modal="true" aria-label="效果图大图">
    <span class="lb-count"></span>
    <button class="lb-close" aria-label="关闭">×</button>
    <button class="lb-btn lb-prev" aria-label="上一张">‹</button>
    <img alt="">
    <div class="lb-cap"><b></b><p></p><a class="btn lb-pano" href="#/pano">🧭 看这里的全景</a></div>
    <button class="lb-btn lb-next" aria-label="下一张">›</button>
  </div>`;
  const lb = el.querySelector('.lightbox');
  const img = lb.querySelector('img');
  let cur = -1;
  const show = (i) => {
    if (!items.length) return;
    cur = (i + items.length) % items.length;
    const g = items[cur];
    img.src = g.image; img.alt = g.title_zh;
    lb.querySelector('.lb-cap b').textContent = g.title_zh;
    lb.querySelector('.lb-cap p').textContent = `${g.desc_zh || ''}${g.placeholder ? ' · 小样' : ''} · ${mb(g.bytes)} MB`;
    const pa = lb.querySelector('.lb-pano'); pa.style.display = g.pano ? '' : 'none'; pa.href = `#/pano/${g.pano || ''}`;
    pa.onclick = () => hide();
    lb.querySelector('.lb-count').textContent = `${cur + 1} / ${items.length}`;
    lb.classList.add('show');
  };
  const hide = () => { lb.classList.remove('show'); cur = -1; };
  el.querySelectorAll('.g-item').forEach((b) => b.addEventListener('click', () => show(+b.dataset.i)));
  lb.querySelector('.lb-prev').onclick = () => show(cur - 1);
  lb.querySelector('.lb-next').onclick = () => show(cur + 1);
  lb.querySelector('.lb-close').onclick = hide;
  lb.addEventListener('click', (e) => { if (e.target === lb) hide(); });
  let sx = null;
  lb.addEventListener('touchstart', (e) => { sx = e.touches[0].clientX; }, { passive: true });
  lb.addEventListener('touchend', (e) => { if (sx == null) return; const dx = e.changedTouches[0].clientX - sx; if (Math.abs(dx) > 50) show(cur + (dx < 0 ? 1 : -1)); sx = null; });
  const onKey = (e) => { if (cur < 0) return; if (e.key === 'ArrowLeft') show(cur - 1); else if (e.key === 'ArrowRight') show(cur + 1); else if (e.key === 'Escape') hide(); };
  window.addEventListener('keydown', onKey);
  if (arg) { const i = items.findIndex((g) => g.id === arg); if (i >= 0) show(i); }
  return { destroy() { window.removeEventListener('keydown', onKey); } };
}
