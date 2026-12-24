// 平面图：显示构建时拷入的 00-设计/平面图/*.svg；还没有就按总图自动画示意平面。可拖动、滚轮/双指缩放。
import { getJSON, loadScene, loadPlan } from '../data.js';
import { esc } from '../ui/toast.js';

const COLORS = { 右: '#f3e3cf', 左: '#e3ecdf', 中: '#f6efe2', 后: '#e6e3ef' };

function schematicSVG(plan, levelId) {
  const b = plan.building || {};
  const fp = b.footprint || [[-20, 0], [20, 0], [20, 30], [-20, 30]];
  const xs = fp.map((p) => p[0]).concat((b.towers || []).flatMap((t) => [t.center[0] - t.radius, t.center[0] + t.radius]));
  const ys = fp.map((p) => p[1]).concat((b.towers || []).flatMap((t) => [t.center[1] - t.radius, t.center[1] + t.radius]));
  const pad = 4, x0 = Math.min(...xs) - pad, x1 = Math.max(...xs) + pad, y0 = Math.min(...ys) - pad - 4, y1 = Math.max(...ys) + pad;
  const S = 20; // 1 米 = 20 像素
  const W = (x1 - x0) * S, H = (y1 - y0) * S;
  const X = (x) => ((x - x0) * S).toFixed(1), Y = (y) => ((y1 - y) * S).toFixed(1); // 北朝上
  const pts = (poly) => poly.map((p) => `${X(p[0])},${Y(p[1])}`).join(' ');
  const s = [`<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" font-family="PingFang SC, sans-serif">`, `<rect width="${W}" height="${H}" fill="#fffdf8"/>`];
  for (const t of b.towers || []) s.push(`<circle cx="${X(t.center[0])}" cy="${Y(t.center[1])}" r="${t.radius * S}" fill="#efe7da" stroke="#8a7a66" stroke-width="3"/>`);
  s.push(`<polygon points="${pts(fp)}" fill="#f8f3ea"/>`);
  for (const r of (plan.rooms || []).filter((r) => r.level === levelId && r.polygon)) {
    s.push(`<polygon points="${pts(r.polygon)}" fill="${COLORS[r.side] || '#f6efe2'}" stroke="#cbbba5" stroke-width="1"/>`);
  }
  for (const w of (b.walls || []).filter((w) => w.level === levelId)) {
    const col = w.kind === 'glass' ? '#7fb0c8' : '#3a332c';
    s.push(`<line x1="${X(w.p0[0])}" y1="${Y(w.p0[1])}" x2="${X(w.p1[0])}" y2="${Y(w.p1[1])}" stroke="${col}" stroke-width="${Math.max(2, w.thickness * S)}" stroke-linecap="square"/>`);
  }
  // 门洞：白色缺口
  const walls = Object.fromEntries((b.walls || []).map((w) => [w.id, w]));
  for (const o of b.openings || []) {
    const w = walls[o.wall];
    if (!w || w.level !== levelId) continue;
    const dx = w.p1[0] - w.p0[0], dy = w.p1[1] - w.p0[1], L = Math.hypot(dx, dy) || 1;
    const ux = dx / L, uy = dy / L, c = o.center_offset, h = o.width / 2;
    const isDoor = (o.sill ?? 0) < 0.3;
    s.push(`<line x1="${X(w.p0[0] + ux * (c - h))}" y1="${Y(w.p0[1] + uy * (c - h))}" x2="${X(w.p0[0] + ux * (c + h))}" y2="${Y(w.p0[1] + uy * (c + h))}" stroke="${isDoor ? '#fffdf8' : '#a9cfe0'}" stroke-width="${Math.max(2, w.thickness * S) + 1}"/>`);
  }
  if (b.atrium && levelId !== 'RF') s.push(`<circle cx="${X(b.atrium.center[0])}" cy="${Y(b.atrium.center[1])}" r="${b.atrium.radius * S}" fill="none" stroke="#b88a4a" stroke-dasharray="8 6" stroke-width="2"/>`);
  if (b.stair) s.push(`<circle cx="${X(b.stair.center[0])}" cy="${Y(b.stair.center[1])}" r="${b.stair.r_outer * S}" fill="#dfeef5" stroke="#7fb0c8" stroke-width="2"/><circle cx="${X(b.stair.center[0])}" cy="${Y(b.stair.center[1])}" r="${b.stair.r_inner * S}" fill="#cfe3c4"/>`);
  if (b.elevator) { const [w, d] = b.elevator.size; s.push(`<rect x="${X(b.elevator.center[0] - w / 2)}" y="${Y(b.elevator.center[1] + d / 2)}" width="${w * S}" height="${d * S}" fill="#e8f3f8" stroke="#4b8fb0" stroke-width="2"/>`); }
  if (levelId === 'RF' && plan.rooftop?.infinity_pool) s.push(`<polygon points="${pts(plan.rooftop.infinity_pool.polygon)}" fill="#9fd3e6" stroke="#4b8fb0" stroke-width="2"/>`);
  for (const r of (plan.rooms || []).filter((r) => r.level === levelId && r.polygon)) {
    const cx = r.polygon.reduce((a, p) => a + p[0], 0) / r.polygon.length, cy = r.polygon.reduce((a, p) => a + p[1], 0) / r.polygon.length;
    s.push(`<text x="${X(cx)}" y="${Y(cy)}" text-anchor="middle" font-size="22" fill="#2e2a26">${esc(r.name_zh)}</text>`);
    if (r.area_m2) s.push(`<text x="${X(cx)}" y="${+Y(cy) + 24}" text-anchor="middle" font-size="15" fill="#8a8075">${r.area_m2} m²</text>`);
  }
  s.push(`<text x="20" y="34" font-size="24" fill="#8a8075">↑ 北（进门方向） · 比例 1 m = ${S} px · 由总图自动绘制的示意图</text>`);
  s.push('</svg>');
  return s.join('');
}

export async function mount(el, { arg } = {}) {
  let list = { exists: false, items: [] };
  try { list = await getJSON('data/plans/plans.json'); } catch (e) { console.warn(e); }
  let tabs = list.items.map((it) => ({ title: it.title, img: it.url }));
  let note = '';
  if (!tabs.length) {
    const plan = await loadPlan(await loadScene());
    tabs = (plan.levels || []).map((l) => ({ title: `${l.name_zh}（示意）`, svg: schematicSVG(plan, l.id) }));
    note = '<p class="placeholder-note">正式平面图还在画，先显示按总图自动画的示意平面。</p>';
  }
  el.innerHTML = `<section class="page"><h1>平面图</h1><p class="lead">拖动可以移动，滚轮或双指可以放大缩小。</p>${note}
    <div class="plan-tabs">${tabs.map((t, i) => `<button data-i="${i}">${esc(t.title)}</button>`).join('')}</div>
    <div class="plan-stage"><div class="inner"></div><div class="plan-zoom"><button data-z="1.25" aria-label="放大">＋</button><button data-z="0.8" aria-label="缩小">－</button><button data-z="0" aria-label="复位">⤢</button></div></div></section>`;
  const stage = el.querySelector('.plan-stage'), inner = el.querySelector('.inner');
  let sc = 1, tx = 0, ty = 0, cw = 1, ch = 1;
  const apply = () => { inner.style.transform = `translate(${tx}px,${ty}px) scale(${sc})`; };
  const fit = () => { const r = stage.getBoundingClientRect(); sc = Math.min(r.width / cw, r.height / ch) * 0.95; tx = (r.width - cw * sc) / 2; ty = (r.height - ch * sc) / 2; apply(); };
  const zoomAt = (f, px, py) => { const ns = Math.min(8, Math.max(0.05, sc * f)); tx = px - (px - tx) * (ns / sc); ty = py - (py - ty) * (ns / sc); sc = ns; apply(); };
  const select = (i) => {
    el.querySelectorAll('.plan-tabs button').forEach((b) => b.classList.toggle('on', +b.dataset.i === i));
    const t = tabs[i];
    if (t.svg) { inner.innerHTML = t.svg; const sv = inner.querySelector('svg'); cw = +sv.getAttribute('width'); ch = +sv.getAttribute('height'); fit(); }
    else {
      inner.innerHTML = `<img src="${esc(t.img)}" alt="${esc(t.title)}">`;
      const im = inner.querySelector('img');
      im.onload = async () => {
        cw = im.naturalWidth; ch = im.naturalHeight;
        // SVG 常常只有 viewBox、没写像素宽高，浏览器会按 300×150 显示；这里读 viewBox 定尺寸
        if (/\.svg$/i.test(t.img)) {
          try {
            const head = (await (await fetch(t.img)).text()).slice(0, 4000);
            const vb = head.match(/viewBox\s*=\s*["']\s*[-\d.]+[\s,]+[-\d.]+[\s,]+([\d.]+)[\s,]+([\d.]+)/i);
            if (vb) { const k = Math.max(1, 2400 / +vb[1]); cw = +vb[1] * k; ch = +vb[2] * k; }
          } catch { /* 读不到就用图片自带尺寸 */ }
        }
        cw = cw || 1200; ch = ch || 900;
        im.style.width = `${cw}px`; im.style.height = `${ch}px`;
        fit();
      };
    }
  };
  el.querySelectorAll('.plan-tabs button').forEach((b) => b.addEventListener('click', () => select(+b.dataset.i)));
  el.querySelectorAll('.plan-zoom button').forEach((b) => b.addEventListener('click', () => { const z = +b.dataset.z; if (!z) fit(); else { const r = stage.getBoundingClientRect(); zoomAt(z, r.width / 2, r.height / 2); } }));
  stage.addEventListener('wheel', (e) => { e.preventDefault(); const r = stage.getBoundingClientRect(); zoomAt(e.deltaY < 0 ? 1.12 : 0.89, e.clientX - r.left, e.clientY - r.top); }, { passive: false });
  const ptrs = new Map(); let pinch = 0;
  stage.addEventListener('pointerdown', (e) => { if (e.target.closest('.plan-zoom')) return; stage.setPointerCapture(e.pointerId); ptrs.set(e.pointerId, [e.clientX, e.clientY]); });
  stage.addEventListener('pointermove', (e) => {
    if (!ptrs.has(e.pointerId)) return;
    const prev = ptrs.get(e.pointerId); ptrs.set(e.pointerId, [e.clientX, e.clientY]);
    if (ptrs.size === 1) { tx += e.clientX - prev[0]; ty += e.clientY - prev[1]; apply(); }
    else if (ptrs.size === 2) {
      const [a, b] = [...ptrs.values()]; const d = Math.hypot(a[0] - b[0], a[1] - b[1]);
      const r = stage.getBoundingClientRect();
      if (pinch) zoomAt(d / pinch, (a[0] + b[0]) / 2 - r.left, (a[1] + b[1]) / 2 - r.top);
      pinch = d;
    }
  });
  const up = (e) => { ptrs.delete(e.pointerId); if (ptrs.size < 2) pinch = 0; };
  stage.addEventListener('pointerup', up); stage.addEventListener('pointercancel', up);
  window.addEventListener('resize', fit);
  // #/plans/二层 或 #/plans/2：直接打开那一张（原话对照页跳过来用）
  const pickIdx = (a) => { if (!a) return 0; const n = tabs.findIndex((t) => t.title.includes(a)); return n >= 0 ? n : /^\d+$/.test(a) && +a < tabs.length ? +a : 0; };
  if (tabs.length) select(pickIdx(arg));
  return { update({ arg: a }) { if (tabs.length) select(pickIdx(a)); }, destroy() { window.removeEventListener('resize', fit); } };
}
