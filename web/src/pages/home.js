// 首页。标题、那句话、「进城堡玩」大钮写死在 index.html 里：脚本没到也看得见、点得动，这里不重画它，手指正按着的钮不会丢。
// 这里只补下面的，谁也不等谁：入口马上画；大图到了再淡进来；心愿等数据到了再补在最下面。数据读不到，前面这些照样在。
import { loadPlan, loadMedia } from '../data.js';
import { esc } from '../ui/toast.js';

const ENTRIES = [
  { href: 'play.html', cls: 'play', ico: '🎮', t: '一起玩', d: '挑一个小人进城堡，跑、跳、捉迷藏、坐过山车；还能叫家里人一起来' },
  { href: '#/tour', ico: '🏰', t: '三维看房', d: '绕着城堡转、一层层打开看、走进去，还能坐电梯和过山车' },
  { href: '#/pano', ico: '🧭', t: '360° 全景', d: '站在喷泉前、门厅里、屋顶泳池边，四面八方都能看' },
  { href: '#/gallery', ico: '🖼️', t: '效果图', d: '白天、黄昏和夜晚的城堡' },
  { href: '#/doc', ico: '📖', t: '设计说明', d: '每个心愿是怎么变成设计的' },
  { href: '#/plans', ico: '📐', t: '平面图', d: '一层、二层和屋顶的房间布置' },
  { href: '#/words', ico: '💬', t: '你说的每句话在哪里', d: '小设计师的原话，点一句看它在城堡哪里' },
];

/** 一张入口卡片。「一起玩」里多一行「怎么玩」：卡片别处点了进游戏，点这一行看大字说明 */
const card = (e) => { const s = `<span class="ico" aria-hidden="true">${e.ico}</span><b>${e.t}</b><span>${e.d}</span>`; return e.cls === 'play' ? `<div class="entry play"><a class="go" href="${e.href}">${s}</a><a class="how-to" href="#/how">怎么玩</a></div>` : `<a class="entry" href="${e.href}">${s}</a>`; };

const tag = (c) => (c === '新增' ? ['add', '设计师补充'] : c === '调整' ? ['adj', '调整得更合理'] : ['', '照心愿保留']);

/** 大图：先是一层底色，图下完了再淡进来。离开首页再回来，图还在，不重下 */
async function paint(bg) {
  if (!bg || bg.querySelector('img')) return;
  let hr = null;
  try { hr = ((await loadMedia()).renders || []).find((r) => r.hero); } catch (e) { console.warn('首页大图的清单没读到', e); }
  if (bg.querySelector('img')) return;
  const img = new Image();
  img.alt = '梦想城堡外观';
  img.onload = () => img.classList.add('on');
  img.onerror = () => img.remove(); // 图没来就留着底色，下次回首页再试
  img.src = hr ? (matchMedia('(pointer: coarse)').matches ? hr.files.m : hr.files.d || hr.files.m) : 'data/_hero_day.svg';
  bg.append(img);
}

async function fillWishes(sec) {
  let wishes = [];
  try { wishes = ((await loadPlan())?.wishes || []).slice(0, 12); } catch (e) { console.warn('心愿没读到', e); }
  if (!wishes.length) return;
  sec.innerHTML = `
      <h2>小设计师的心愿</h2>
      <p class="muted">每一个心愿，我们都放进了城堡里；没想到的地方，帮着补全；不太合理的地方，调得更舒服。</p>
      <div class="wish-grid">${wishes.map((w) => { const [c, l] = tag(w.change); return `<div class="wish"><span class="tag ${c}">${l}</span><q>${esc(w.child_zh)}</q><p>${esc(w.design_zh)}</p></div>`; }).join('')}</div>`;
  sec.hidden = false;
}

export async function mount(el) {
  el.innerHTML = `
    <nav class="entries" aria-label="入口">
      ${ENTRIES.map(card).join('')}
    </nav>
    <section class="home-sec" hidden></section>
    <footer class="site-foot">梦想城堡 · 送给爸爸妈妈的房子 ｜ <a href="#/credits">致谢与素材来源</a></footer>`;
  paint(document.querySelector('#app > .hero .hero-bg')).then(() => fillWishes(el.querySelector('.home-sec'))); // 大图的清单只有 4 KB，先要；心愿要读两份大的，排后面
  return { destroy() {} };
}
