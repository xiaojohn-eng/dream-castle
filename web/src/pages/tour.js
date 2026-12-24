// 三维看房页面：界面按钮 + 查看器。路由 #/tour、#/tour/level?l=F2、#/tour/walk、#/tour/coaster、#/tour/walk?at=P32（从全景点进漫游）。
// 「10 秒出画面」（第 3 版计划第五节）：先铺一张图当底（首页大图，或从全景点进来时铺那个点的全景）+ 进度条写 MB 和秒数；
// 下不动（8 秒没进展，或预计手机 >45 秒、电脑 >60 秒）就提示「网速慢，先看全景」；开不了三维就退成图片模式。
import { loadScene, loadPlan, loadMedia, loadFamily } from '../data.js';
import { Viewer } from '../viewer/viewer.js';
import { esc, toast } from '../ui/toast.js';
import { mb, secs, speed, noteSpeed, sizeLabel, webglOK } from '../net.js';

const MODES = [['overview', '总览'], ['level', '分层看'], ['walk', '走进去'], ['coaster', '坐过山车']];
const TIMES = [['day', '☀️ 白天'], ['dusk', '🌇 黄昏'], ['night', '🌙 夜晚']];
const QUALS = [['auto', '自动'], ['low', '省电'], ['medium', '标准'], ['high', '精细']];
const BG_NAME = { facade: '城堡外立面', out_s: '南边花园', out_w: '西边花园', out_n: '北边花园', out_nw: '西北角', out_far: '外围' };

/** 开不了三维：图片模式（效果图 + 全景平铺 + 平面图入口） */
function imageMode(el, media, why) {
  const hero = (media?.renders || []).find((r) => r.hero) || media?.renders?.[0];
  el.innerHTML = `<section class="page narrow img-mode">
    <h1>三维看房 · 图片模式</h1>
    <p class="placeholder-note">${esc(why)}先看图片：效果图、全景（平铺）和平面图都能看。</p>
    ${hero ? `<img class="img-hero" src="${esc(hero.files.m || hero.files.s || hero.files.thumb)}" alt="${esc(hero.name_zh)}">` : ''}
    <div class="entries">
      <a class="entry" href="#/gallery"><span class="ico">🖼️</span><b>效果图</b><span>${(media?.renders || []).length} 张</span></a>
      <a class="entry" href="#/pano"><span class="ico">🧭</span><b>全景（平铺看）</b><span>${(media?.panos || []).length} 个点位</span></a>
      <a class="entry" href="#/plans"><span class="ico">📐</span><b>平面图</b><span>每层房间布置</span></a>
      <a class="entry" href="#/words"><span class="ico">💬</span><b>你说的每句话在哪里</b><span>点原话跳到图</span></a>
    </div></section>`;
  return { destroy() {} };
}

export async function mount(el, { arg, params, signal }) {
  const t0 = performance.now();
  const times = (window.__tourTimes = { start: 0, t0Abs: Math.round(t0) });
  const media = await loadMedia().catch(() => null);
  if (signal?.aborted) return { destroy() {} }; // 还没开始就离开了
  if (!webglOK()) return imageMode(el, media, '这台设备或浏览器开不了三维（WebGL）。');
  const coarse = matchMedia('(pointer: coarse)').matches;
  const atPano = params?.at && media?.panos?.find((p) => p.id === params.at);
  const hero = (media?.renders || []).find((r) => r.hero);
  const backdrop = atPano ? atPano.files.m || atPano.files.thumb : hero ? (coarse ? hero.files.m : hero.files.d || hero.files.m) : 'data/_hero_day.svg';
  el.innerHTML = `<div class="viewer-wrap"><canvas tabindex="0" aria-label="三维城堡"></canvas>
    <div class="v-labels"></div>
    <div class="v-ui">
      <div class="v-top" role="tablist">${MODES.map(([k, t]) => `<button data-mode="${k}">${t}<small class="v-sz"></small></button>`).join('')}</div>
      <div class="v-seg row levels v-levels" style="display:none"></div>
      <button class="btn v-furn" style="display:none"></button>
      <button class="v-gear" aria-label="时间和画质" aria-expanded="false">⚙︎</button>
      <div class="v-side">
        <div class="v-seg row times">${TIMES.map(([k, t]) => `<button data-time="${k}" title="${t}">${t.split(' ')[0]}</button>`).join('')}</div>
        <div class="v-seg row quals">${QUALS.map(([k, t]) => `<button data-q="${k}">${t}</button>`).join('')}</div>
      </div>
      <div class="v-elev"><b>🛗 坐电梯</b></div>
      <div class="v-ride"><button class="btn primary" data-a="exit-ride">下车</button></div>
      <div class="v-info"><button class="x" aria-label="关闭">×</button><h3></h3><div class="body"></div></div>
      <div class="v-hint"></div>
      <div class="v-bg" style="display:none"><span></span><div class="v-bar"><i></i></div></div>
      <div class="joy" aria-label="移动摇杆"><i></i></div>
      <div class="v-fade"></div>
      <div class="v-loading"><img class="v-backdrop" alt="" src="${esc(backdrop)}">
        <div class="v-load-box"><b>梦想城堡</b><div class="v-bar"><i></i></div><small>正在准备…</small>
          <div class="v-slow" style="display:none"><p>网速慢，先看全景？</p><button class="btn" data-a="keep">仍要下载</button> <a class="btn primary" data-a="pano" href="#/pano${atPano ? `/${atPano.id}` : ''}">回全景</a></div>
        </div></div>
    </div></div>`;
  const $ = (s) => el.querySelector(s);
  const wrap = $('.viewer-wrap'), info = $('.v-info'), hint = $('.v-hint'), loading = $('.v-loading'), fadeEl = $('.v-fade');
  $('.v-backdrop').addEventListener('load', () => { times.backdrop = Math.round(performance.now() - t0); }, { once: true });
  let hintTimer = 0;
  // 慢网看门狗：首屏包 8 秒没进展，或按当前速度预计太久，就给「回全景」
  const watch = { last: performance.now(), got: 0, total: 0, t: performance.now(), dismissed: false, done: false };
  const dog = setInterval(() => {
    if (watch.done || watch.dismissed) return;
    const now = performance.now(), el2 = (now - watch.t) / 1000;
    const rate = watch.got > 0 && el2 > 3 ? watch.got / 1e6 / el2 : speed(); // 头 3 秒样本太少，用估计值
    const eta = watch.total ? (watch.total - watch.got) / 1e6 / Math.max(rate, 1e-3) : 0;
    if (now - watch.last > 8000 || eta > (coarse ? 45 : 60)) $('.v-slow').style.display = '';
  }, 1000);
  const ui = {
    onProgress(f, text, small, bytes) { if (!wrap.isConnected) return; /* 已经离开这一页（下载还在收尾） */
      if (small) { if (text) { hint.textContent = text; hint.style.display = ''; } return; }
      $('.v-load-box .v-bar i').style.width = `${Math.round(f * 100)}%`;
      if (bytes) {
        if (bytes.loaded > watch.got) { watch.got = bytes.loaded; watch.last = performance.now(); }
        watch.total = bytes.total || watch.total;
        const el2 = (performance.now() - watch.t) / 1000, rate = watch.got > 0 && el2 > 3 ? watch.got / 1e6 / el2 : speed();
        const left = Math.max(0, (watch.total - watch.got) / 1e6 / Math.max(rate, 1e-3));
        text = `首屏模型 ${mb(watch.got)} / ${mb(watch.total)} MB · 还要约 ${Math.ceil(left)} 秒`;
      }
      if (text) $('.v-loading small').textContent = text;
      if (f >= 1) {
        watch.done = true; clearInterval(dog);
        if (watch.got) noteSpeed(watch.got, performance.now() - watch.t);
        setTimeout(() => loading.classList.add('done'), 250);
      }
    },
    onBg(d, tot, id) {
      const box = $('.v-bg');
      if (!box) return; // 页面已经换走（比如退成图片模式）
      if (!id || d >= tot) { box.style.display = 'none'; refreshSizes(); return; }
      box.style.display = '';
      const name = BG_NAME[id] || (id.startsWith('shell_') ? '房间墙面' : id.startsWith('furn_') ? '家具' : id.startsWith('col_') ? '走路用的碰撞' : id);
      box.querySelector('span').textContent = `后台加载 ${mb(d)} / ${mb(tot)} MB · 正在下${name}`;
      box.querySelector('i').style.width = `${Math.round((d / tot) * 100)}%`;
    },
    onHint(t) { if (!wrap.isConnected) return; /* 已经离开这一页（下载还在收尾） */ hint.textContent = t; hint.style.display = ''; clearTimeout(hintTimer); hintTimer = setTimeout(() => { hint.style.display = 'none'; }, 6000); },
    onInfo(d) { if (!wrap.isConnected) return; /* 已经离开这一页（下载还在收尾） */
      if (!d) { info.classList.remove('show'); return; }
      info.querySelector('h3').textContent = d.title;
      // 给家人看的三段：这间有什么、孩子原话（照原文，点了跳到原话页那一句）、我们补了什么
      info.querySelector('.body').innerHTML = (d.area ? `<p class="muted">约 ${esc(d.area)} 平方米</p>` : '')
        + (d.has ? `<p>${esc(d.has)}</p>` : '')
        + (d.said?.length ? `<p class="i-h">小设计师说：</p>${d.said.map((x) => `<a class="i-said" href="#/words/${x.n}">「${esc(x.text.replace(/。$/, ''))}」</a>`).join('')}` : '')
        + (d.added?.length ? `<p class="i-h">我们补了：</p><ul class="i-add">${d.added.map((a) => `<li>${esc(a.replace(/^(补了|调整)：/, ''))}</li>`).join('')}</ul>` : '')
        + (d.inside ? '<p class="muted small">拖动看四周；点上面「一层/二层」回到剖开的楼层</p>' : '')
        + (d.action === 'coaster' ? '<p style="margin-top:8px"><button class="btn primary" data-a="ride">坐上去 🎢</button></p>' : '');
      info.querySelector('[data-a=ride]')?.addEventListener('click', () => setMode('coaster'));
      info.classList.add('show');
    },
    onMode(mode, level) { if (!wrap.isConnected) return; /* 已经离开这一页（下载还在收尾） */
      el.querySelectorAll('[data-mode]').forEach((b) => b.classList.toggle('on', b.dataset.mode === mode));
      $('.levels').style.display = mode === 'level' ? '' : 'none';
      el.querySelectorAll('[data-level]').forEach((b) => b.classList.toggle('on', b.dataset.level === level));
      $('.v-elev').classList.toggle('show', mode === 'walk' && !!(viewer.anims?.elevator || scene?.anim?.elevator));
      $('.joy').classList.toggle('show', mode === 'walk' && coarse);
      $('.v-ride').classList.toggle('show', mode === 'coaster');
      if (mode !== 'level') info.classList.remove('show');
      refreshSizes();
      const want = mode === 'overview' ? '#/tour' : mode === 'level' ? `#/tour/level?l=${level || ''}` : `#/tour/${mode}`;
      if (location.hash !== want && !location.hash.includes('at=')) history.replaceState(null, '', want);
    },
    onTime(t) { if (!wrap.isConnected) return; /* 已经离开这一页（下载还在收尾） */ el.querySelectorAll('[data-time]').forEach((b) => b.classList.toggle('on', b.dataset.time === t)); },
    onQuality(c, tier) { if (!wrap.isConnected) return; /* 已经离开这一页（下载还在收尾） */ el.querySelectorAll('[data-q]').forEach((b) => { b.classList.toggle('on', b.dataset.q === c); if (b.dataset.q === 'auto') b.textContent = `自动(${({ low: '省电', mobile: '手机', medium: '标准', high: '精细' })[tier]})`; }); },
    onElevator(l) { if (!wrap.isConnected) return; /* 已经离开这一页（下载还在收尾） */ el.querySelectorAll('[data-stop]').forEach((b) => b.classList.toggle('on', b.dataset.stop === l)); },
    fade(on) { fadeEl.classList.toggle('on', on); return new Promise((r) => setTimeout(r, 380)); },
  };
  $('[data-a=keep]').addEventListener('click', () => { watch.dismissed = true; $('.v-slow').style.display = 'none'; });
  const viewer = new Viewer(wrap, ui);
  let scene, plan, rd = null;
  const endDrag = () => { rd = null; };
  const destroy = () => { clearInterval(dog); clearTimeout(hintTimer); window.removeEventListener('pointerup', endDrag); viewer.dispose(); if (window.__viewer === viewer) delete window.__viewer; };
  signal?.addEventListener('abort', destroy, { once: true }); // 模型没下完就离开：停画面，不再往下装
  // 按钮上写还要下多少（已下的不算）
  function refreshSizes() {
    if (!viewer.pk || !$('.v-furn')) return;
    const pk = viewer.pk;
    const walkIds = ['col_out', 'col_F1'];
    const lvl = viewer.level || 'F1';
    const sz = { walk: pk.sizeOf(walkIds), level: pk.sizeOf(pk.levelShells(lvl)), coaster: 0, overview: 0 };
    el.querySelectorAll('[data-mode]').forEach((b) => { const n = sz[b.dataset.mode]; b.querySelector('.v-sz').textContent = n ? ` ${mb(n)} MB` : ''; b.title = n ? sizeLabel(n) : ''; });
    const fb = $('.v-furn');
    if (viewer.mode === 'level' && viewer.level) {
      const ids = pk.levelFurn(viewer.level), n = pk.sizeOf(ids);
      fb.style.display = n ? '' : 'none';
      fb.textContent = `显示这一层家具（约 ${mb(n)} MB · 约 ${secs(n)} 秒）`;
      fb.onclick = () => { fb.disabled = true; pk.loadMany(ids, (d, t) => ui.onBg(d, t, `furn_${viewer.level}`)).then(() => { fb.disabled = false; ui.onBg(1, 1, null); }); };
    } else fb.style.display = 'none';
  }
  try {
    scene = await loadScene(); plan = await loadPlan(scene).catch(() => null);
    viewer.family = await loadFamily().catch(() => null);
    if (viewer.disposed) return { destroy };
    if (atPano) viewer.walkAt = { pos: atPano.pos, heading_deg: atPano.heading_deg || 0, level: atPano.level, room: atPano.room };
    watch.t = performance.now(); watch.last = watch.t;
    await viewer.init(scene, plan);
    if (viewer.disposed) return { destroy };
    times.first3d = Math.round(performance.now() - t0);
    times.firstMs = Math.round(viewer.firstMs || 0);
    times.firstBytes = viewer.pk?.size('first') || 0;
  } catch (e) {
    if (viewer.disposed) return { destroy }; // 离开后才冒出来的错，不算没打开
    clearInterval(dog);
    console.error('三维查看器启动失败', e);
    viewer.dispose();
    return imageMode(el, media, '三维没打开。');
  }
  // 楼层按钮、电梯按钮
  $('.levels').insertAdjacentHTML('beforeend', (scene.levels || []).map((l) => `<button data-level="${esc(l.id)}">${esc(l.name_zh)}</button>`).join(''));
  const stops = viewer.anims.elevator?.stops || (scene.anim?.elevator?.cab?.x_stops || []).map((s) => ({ level: s.level || s }));
  $('.v-elev').insertAdjacentHTML('beforeend', stops.slice().reverse().map((s) => `<button data-stop="${esc(s.level)}">${esc((scene.levels || []).find((l) => l.id === s.level)?.name_zh || s.level)}</button>`).join(''));
  function setMode(m, a) { viewer.setMode(m, a); }
  el.querySelectorAll('[data-mode]').forEach((b) => b.addEventListener('click', () => setMode(b.dataset.mode)));
  el.querySelectorAll('[data-level]').forEach((b) => b.addEventListener('click', () => viewer.setLevel(b.dataset.level)));
  el.querySelectorAll('[data-stop]').forEach((b) => b.addEventListener('click', () => viewer.rideElevator(b.dataset.stop)));
  el.querySelectorAll('[data-time]').forEach((b) => b.addEventListener('click', () => viewer.setTime(b.dataset.time)));
  el.querySelectorAll('[data-q]').forEach((b) => b.addEventListener('click', () => { viewer.setQuality(b.dataset.q); toast(`画质：${b.textContent}`); }));
  $('[data-a=exit-ride]').addEventListener('click', () => setMode('overview'));
  info.querySelector('.x').addEventListener('click', () => info.classList.remove('show'));
  const gear = $('.v-gear'), side = $('.v-side');
  gear.addEventListener('click', () => { const open = !side.classList.contains('open'); side.classList.toggle('open', open); gear.setAttribute('aria-expanded', String(open)); });
  const canvas = $('canvas');
  canvas.addEventListener('pointerdown', (e) => { if (viewer.mode === 'coaster') rd = { x: e.clientX, y: e.clientY }; });
  canvas.addEventListener('pointermove', (e) => { if (!rd || viewer.mode !== 'coaster') return; viewer.rideLook.yaw = Math.max(-2.4, Math.min(2.4, viewer.rideLook.yaw - (e.clientX - rd.x) * 0.005)); viewer.rideLook.pitch = Math.max(-0.9, Math.min(0.9, viewer.rideLook.pitch - (e.clientY - rd.y) * 0.005)); rd = { x: e.clientX, y: e.clientY }; });
  window.addEventListener('pointerup', endDrag);
  const go = (a, p) => {
    if (a === 'level') setMode('level', p?.l || undefined);
    else if (['walk', 'coaster'].includes(a)) setMode(a);
    else setMode('overview');
  };
  go(atPano ? 'walk' : arg, params);
  if (atPano) ui.onHint(`站在「${atPano.name_zh}」这里。点门可以开关`);
  if (scene.placeholder) toast('现在是体块占位模型，真模型做好后自动换上', 4000);
  refreshSizes();
  window.__viewer = viewer;
  return {
    update({ arg: a, params: p }) { const want = a === 'level' ? 'level' : a || 'overview'; if (want !== viewer.mode || (a === 'level' && p?.l && p.l !== viewer.level)) go(a, p); },
    destroy,
  };
}
