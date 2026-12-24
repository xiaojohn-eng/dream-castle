// 整站入口：hash 路由的单页应用。每个页面是一个模块，导出 mount(el, ctx) → { destroy(), update?(ctx) }。
// ctx.signal 在离开这一页时触发（哪怕 mount 还没跑完）；开了画面循环的页面要靠它马上停。
import './styles/main.css';
import './pages/home-play.css'; // 首页大钮的样式跟着总样式先下，不等首页那份脚本
import { toast } from './ui/toast.js';

const routes = {
  '': () => import('./pages/home.js'),
  tour: () => import('./pages/tour.js'),
  pano: () => import('./pages/pano.js'),
  gallery: () => import('./pages/gallery.js'),
  doc: () => import('./pages/doc.js'),
  plans: () => import('./pages/plans.js'),
  credits: () => import('./pages/credits.js'),
  how: () => import('./pages/how.js'), // 怎么玩：大字图文，首页「一起玩」卡片里点进来
  words: () => import('./pages/words.js'),
  climate: () => import('./pages/climate.js'),
  splat: () => import('./pages/splat.js'),
  texcheck: () => import('./pages/texcheck.js'), // 自用：贴图抽查，不在导航里
};
const TITLES = { '': '梦想城堡 · 小设计师的别墅', tour: '三维看房', pano: '360° 全景', gallery: '效果图', doc: '设计说明', plans: '平面图', credits: '致谢', how: '怎么玩', words: '你说的每句话在哪里', climate: '冬暖夏凉', splat: '照片级漫游', texcheck: '贴图抽查' };

const app = document.getElementById('app');
const first = app.querySelector('.hero'); // index.html 里先写好的标题和大钮：离开首页就收着，回来再拿出来，从头到尾是同一个
const nav = document.getElementById('siteNav');
const navToggle = document.getElementById('navToggle');
let current = null;
let seq = 0;
let leaving = null; // 当前这一页的「离开」信号：切页时先触发，没加载完的旧页靠它收尾

export function parseHash() {
  const raw = decodeURIComponent(location.hash.replace(/^#\/?/, ''));
  const [pathPart, query = ''] = raw.split('?');
  const segs = pathPart.split('/').filter(Boolean);
  const params = Object.fromEntries(new URLSearchParams(query));
  return { name: segs[0] || '', arg: segs[1] || '', params };
}

// 页面那包没拿到（网不好）就先探路，探通了自己整页重开，十分钟里最多 2 回（线僵住时一回要四五十秒才报错，窗短了数不到 2）。
// 回数记在 sessionStorage，真要重开那一下才记（count）；记不住就当已经够了，免得一圈圈停不下来
const LOST = /Failed to fetch dynamically imported module|Importing a module script failed|error loading dynamically imported module|Unable to preload CSS for/i;
const REOPEN = 'castle-页面重开';
function mayReopen(count) {
  try {
    const now = Date.now();
    const recent = JSON.parse(sessionStorage.getItem(REOPEN) || '[]').filter((t) => Math.abs(now - t) < 600000);
    if (recent.length >= 2) return false;
    const next = JSON.stringify(count ? [...recent, now] : recent);
    sessionStorage.setItem(REOPEN, next);
    return sessionStorage.getItem(REOPEN) === next;
  } catch { return false; }
}
// 探路：首页这张网页（不用旧存货）和这一页要的那几包、样式，都重新取到、读完，才算通；一回合起来限 20 秒。
// 线没好就重开，会换来浏览器自己的错误页，连黄钮都没了。包要用 reload 取：苹果的浏览器会记住没拿到的那件，不换掉存货，重开几回都白开
async function reachable(key) {
  const stop = new AbortController();
  const timer = setTimeout(() => stop.abort(), 20000);
  const get = async (url, cache) => {
    const res = await fetch(url, { cache, signal: stop.signal });
    const text = await res.text();
    if (!res.ok) throw new Error(`${res.status}`);
    return text;
  };
  try {
    const html = await get(location.href, 'no-store');
    if (!html.includes(new URL(import.meta.url).pathname.split('/').pop())) return true; // 刚发了新版：旧包已经没了，重开就换成新的
    const urls = new Set([...document.querySelectorAll('link[rel="modulepreload"], link[rel="stylesheet"], link[rel="preload"]')].map((l) => l.href));
    const own = /import\(\s*["'`]([^"'`]+)/.exec(String(routes[key])); // 只有一包的页不带 link，从上面那张表里认
    if (own) urls.add(new URL(own[1], import.meta.url).href);
    await Promise.all([...urls].map((u) => get(u, 'reload')));
    return true;
  } catch { return false; } finally { clearTimeout(timer); stop.abort(); }
}
// 点过离开这一页的链接（黄钮这类，不以 # 开头的），这一页就再也不自己重开，免得把那一下冲掉。
// 黄钮写死在网页里，这份脚本没到就能点，那一下听不到：看光标是不是落在这种链接上。挂在 window 上，断网时被拦下的那种点不算
const away = (el) => !!el?.closest?.('a[href]:not([href^="#"])');
let going = away(document.activeElement);
window.addEventListener('click', (e) => { if (away(e.target) && !e.defaultPrevented) going = true; });

async function render() {
  const my = ++seq;
  const { name, arg, params } = parseHash();
  const key = routes[name] ? name : '';
  document.body.dataset.page = key || 'home';
  nav.querySelectorAll('a').forEach((a) => a.classList.toggle('active', a.dataset.route === key));
  closeNav();
  if (current && current.name === key && current.instance?.update) {
    current.instance.update({ arg, params });
    return;
  }
  leaving?.abort();
  const { signal } = (leaving = new AbortController());
  if (current?.instance?.destroy) {
    try { current.instance.destroy(); } catch (e) { console.warn('页面卸载出错', e); }
  }
  current = null;
  // 每次打开都给页面一个自己的容器：没加载完就切走时，旧页晚到的内容只会写进已经摘掉的容器，盖不到新页
  const host = document.createElement('div');
  host.style.display = 'contents';
  document.documentElement.classList.remove('sub');
  if (key || !first) { host.innerHTML = '<div class="page-loading"><span class="spinner"></span>正在打开…</div>'; app.replaceChildren(host); }
  else if (first.parentNode === app) { for (const c of [...app.children]) if (c !== first) c.remove(); app.append(host); } // 大钮不动，只换它下面的
  else app.replaceChildren(first, host);
  try {
    const mod = await routes[key]();
    if (my !== seq) return;
    host.innerHTML = '';
    document.title = key ? `${TITLES[key]} · 梦想城堡` : TITLES[''];
    const instance = await mod.mount(host, { arg, params, signal });
    if (my !== seq) { instance?.destroy?.(); return; }
    current = { name: key, instance };
    try { sessionStorage.removeItem(REOPEN); } catch { /* 用不了就没记过 */ }
    if (!['tour', 'pano', 'splat'].includes(key) && (key || my > 1)) window.scrollTo(0, 0); // 头一回开首页不拉回顶上：可能已经在看、在点了
  } catch (e) {
    if (my !== seq) return; // 已经切到别的页，旧页的失败不用管
    console.warn('页面加载失败', e);
    if (LOST.test(e?.message) && !going && mayReopen()) {
      host.innerHTML = '<div class="page-loading"><span class="spinner"></span>网有点慢，正在再试…</div>';
      for (const wait of [1500, 4000, 8000]) {
        await new Promise((r) => setTimeout(r, wait));
        const ok = my === seq && !going && await reachable(key);
        if (my !== seq) return; // 等的时候人点去了别的页
        if (going) break;
        if (!ok) continue;
        if (mayReopen(true)) { location.reload(); return; }
        break;
      }
    }
    host.innerHTML = `<section class="page narrow"><h1>页面没打开</h1><p>可能是网络不稳定，请刷新再试。</p><p class="muted small">${String(e && e.message || e)}</p></section>`;
    if (!going) toast('页面没打开，请刷新再试'); // 点过黄钮的不弹：游戏页正在来，照着刷新反倒冲掉了
  }
}

function closeNav() {
  document.body.classList.remove('nav-open');
  navToggle.setAttribute('aria-expanded', 'false');
}
navToggle.addEventListener('click', () => {
  const open = !document.body.classList.contains('nav-open');
  document.body.classList.toggle('nav-open', open);
  navToggle.setAttribute('aria-expanded', String(open));
});
// 「进城堡玩」「一起玩」都通到 play.html（和首页同一层）。记一下是从首页去的，那边按返回就不用再垫一页；断着网就先别走，免得走到浏览器的错误页
document.addEventListener('click', (e) => {
  const a = e.target.closest?.('a[href^="play.html"]');
  if (!a) return;
  if (navigator.onLine === false) { e.preventDefault(); closeNav(); toast('网断了，连上网再点一下'); return; }
  try { sessionStorage.setItem('castle-home', '1'); } catch { /* 没关系 */ }
});
// 邀请链接少了 play.html 这一截的，也送到游戏里那间房
if (/^#room=[a-z0-9]+/i.test(location.hash)) location.replace(`play.html${location.hash}`);
else {
  window.addEventListener('hashchange', render);
  render();
}
