// 360° 全景：读 data/media.json。拖动看四周，滚轮/双指缩放，陀螺仪可选，热点跳到相邻全景点，小地图标当前位置。
// 导览模式 #/pano/P01?tour=1：27 站上一站、下一站，字幕，有配音就播；预取下一站的手机档和热点缩略图。
// 每个点的按钮写大小：走进去（泼溅，制作中灰掉）、看短片、看效果图、在模型里看这里、听讲解。
// 开不了三维（WebGL）时退成平铺图片看。
import * as THREE from 'three';
import { loadScene, loadPlan, loadMedia } from '../data.js';
import { esc, toast } from '../ui/toast.js';
import { mb, sizeLabel, fetchWithProgress, webglOK } from '../net.js';

const D2R = Math.PI / 180;
// 冬暖夏凉热点：挂在设备房（车库旁）边上的全景点，朝车库方向（第 3 版计划第五节）
const CLIMATE = { pano: 'P41', toward: [73, -25], label: '冬暖夏凉：设备房在这边' };

export async function mount(el, { arg, params, signal }) {
  const media = await loadMedia().catch(() => null);
  const scene0 = await loadScene().catch(() => null);
  const plan = scene0 ? await loadPlan(scene0).catch(() => null) : null;
  if (signal?.aborted) return { destroy() {} }; // 还没开始就离开了
  const all = media?.panos || [];
  const panos = all.filter((p) => p.files?.m);
  if (!panos.length) { el.innerHTML = '<section class="page narrow"><h1>360° 全景</h1><p class="placeholder-note">全景图还没有。</p></section>'; return { destroy() {} }; }
  const byId = Object.fromEntries(panos.map((p) => [p.id, p]));
  const tour = (media.tour || []).slice().sort((a, b) => a.order - b.order).filter((t) => byId[t.pano]);
  const tourOf = Object.fromEntries(tour.map((t) => [t.pano, t]));
  const renders = Object.fromEntries((media.renders || []).map((r) => [r.id, r]));
  const videos = Object.fromEntries((media.videos || []).map((v) => [v.id, v]));
  const splats = Object.fromEntries((media.splats || []).map((s) => [s.id, s]));
  const coarse = matchMedia('(pointer: coarse)').matches;
  const tierOf = (p) => (!coarse && p.files.d ? 'd' : 'm');
  let tourMode = params?.tour === '1' || arg === 'tour';
  const gl3d = webglOK();

  el.innerHTML = `<div class="viewer-wrap pano-wrap"><canvas></canvas><div class="pano-flat" style="display:none"><img alt=""></div><div class="v-ui">
    <div class="pano-title"><b></b><small></small></div>
    <div class="v-labels"></div>
    <div class="pano-tools"><button class="btn" data-a="gyro">📱 陀螺仪</button><button class="btn" data-a="tour">🎧 导览 ${tour.length} 站</button></div>
    <div class="pano-actions"></div>
    <div class="pano-tourbar" style="display:none"><button class="btn" data-a="prev">‹ 上一站</button><span class="pano-step"></span><button class="btn primary" data-a="next">下一站 ›</button>
      <p class="pano-sub"></p></div>
    <div class="minimap" aria-label="小地图"></div>
    <div class="pano-video" style="display:none"><button class="x" aria-label="关闭">×</button><video controls playsinline preload="none"></video></div>
    <audio class="pano-audio" preload="none"></audio>
    <div class="v-fade"></div></div></div>`;
  const $ = (s) => el.querySelector(s);
  const canvas = $('canvas'), wrap = $('.viewer-wrap'), labels = $('.v-labels'), fade = $('.v-fade'), audio = $('.pano-audio');
  let renderer = null, camera = null, mat = null, geo = null, sphere = null;
  if (gl3d) {
    renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
    renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    camera = new THREE.PerspectiveCamera(75, 1, 0.1, 100);
    geo = new THREE.SphereGeometry(50, 64, 32); geo.scale(-1, 1, 1);
    mat = new THREE.MeshBasicMaterial({ color: 0xffffff });
    sphere = new THREE.Mesh(geo, mat);
  } else {
    canvas.style.display = 'none'; $('.pano-flat').style.display = ''; $('[data-a=gyro]').style.display = 'none';
  }
  const scene = gl3d ? new THREE.Scene() : null;
  if (gl3d) scene.add(sphere);
  let lon = 0, lat = 0, cur = null, gyro = false, gyroBase = null, disposed = false, goSeq = 0;
  let hotspots = [];

  // 取图：同一个地址只下一次（预取和正式显示共用）
  const blobs = new Map();
  const getBlob = (url, onP) => { if (!blobs.has(url)) { const pr = fetchWithProgress(url, onP, signal); blobs.set(url, pr); pr.catch(() => blobs.delete(url)); } return blobs.get(url); };
  const prefetch = (url) => { if (url && !blobs.has(url)) getBlob(url).catch(() => {}); };

  // 小地图
  const mm = $('.minimap');
  const sb = plan?.site?.bounds || scene0?.site?.bounds || [-100, -130, 130, 130];
  const mw = 200, mh = Math.round(200 * (sb[3] - sb[1]) / (sb[2] - sb[0]));
  const MX = (x) => ((x - sb[0]) / (sb[2] - sb[0]) * mw).toFixed(1), MY = (y) => ((sb[3] - y) / (sb[3] - sb[1]) * mh).toFixed(1);
  const poly = (p) => p.map((q) => `${MX(q[0])},${MY(q[1])}`).join(' ');
  const fp = plan?.building?.footprint;
  mm.innerHTML = `<svg viewBox="0 0 ${mw} ${mh}"><rect width="${mw}" height="${mh}" rx="8" fill="#e6efe0"/>
    ${plan?.outdoor?.perimeter?.path ? `<polygon points="${poly(plan.outdoor.perimeter.path)}" fill="none" stroke="#fff" stroke-width="2"/>` : ''}
    ${fp ? `<polygon points="${poly(fp)}" fill="#efe4d2" stroke="#b88a4a"/>` : ''}
    ${panos.map((p) => `<circle data-id="${esc(p.id)}" cx="${MX(p.pos[0])}" cy="${MY(p.pos[1])}" r="5" fill="#fff" stroke="#b88a4a" stroke-width="2"><title>${esc(p.name_zh)}</title></circle>`).join('')}
    <path class="mm-cone" d="" fill="rgba(184,138,74,.35)"/></svg>`;
  mm.querySelectorAll('circle[data-id]').forEach((c) => c.addEventListener('click', () => go(c.dataset.id)));

  function dirOf(lonD, latD) {
    const lo = lonD * D2R, la = latD * D2R;
    return new THREE.Vector3(Math.sin(lo) * Math.cos(la), Math.sin(la), -Math.cos(lo) * Math.cos(la));
  }
  const headTo = (p, xy) => Math.atan2(xy[0] - p.pos[0], xy[1] - p.pos[1]) / D2R;
  function buildHotspots(p) {
    labels.innerHTML = '';
    const list = (p.links || []).map((id) => byId[id]).filter(Boolean).map((q) => {
      const b = document.createElement('button');
      b.className = 'hotspot';
      b.innerHTML = `<i></i><span>${q.files.thumb ? `<img src="${esc(q.files.thumb)}" alt="" loading="lazy">` : ''}${esc(q.name_zh)}</span>`;
      b.addEventListener('click', () => go(q.id));
      labels.appendChild(b);
      return { el: b, dir: dirOf(headTo(p, q.pos), -10) };
    });
    if (p.id === CLIMATE.pano) {
      const b = document.createElement('a');
      b.className = 'hotspot climate'; b.href = '#/climate';
      b.innerHTML = `<i></i><span>❄️☀️ ${esc(CLIMATE.label)}</span>`;
      labels.appendChild(b);
      list.push({ el: b, dir: dirOf(headTo(p, CLIMATE.toward), -4) });
    }
    hotspots = list;
    if (!gl3d) {
      // 平铺模式：热点改成一排按钮
      labels.classList.add('flat');
      hotspots.forEach((h) => { h.el.style.transform = ''; h.el.style.display = ''; });
    }
  }
  function walkBytes(p) {
    const pk = scene0?.packages;
    if (!pk) return 0;
    const t = coarse ? 'm' : 'd';
    const sz = (id) => { const x = pk.find((q) => q.id === id); return x ? x.gz_bytes?.[t] ?? x.bytes?.[t] ?? 0 : 0; };
    const lvl = p.level && p.level !== 'SITE' ? p.level : 'F1';
    const shells = pk.filter((q) => q.kind === 'shell' && q.level === lvl && p.level !== 'SITE').map((q) => q.id);
    const room = p.room && p.room !== 'outdoor' ? [`furn_${p.room}`] : [];
    return ['first', 'col_out', `col_${lvl}`, ...shells, ...room].reduce((s, id) => s + sz(id), 0);
  }
  function buildActions(p) {
    const B = p.buttons || {}, out = [];
    // 泼溅文件到了就能走进去（不管清单里写的是 splat 还是 splat_planned）
    const sp = splats[B.splat] || splats[B.splat_planned], spPlan = sp && !(sp.files?.m || sp.files?.d);
    if (sp?.files?.m || sp?.files?.d) { const n = sp.bytes?.[coarse || !sp.files.d ? 'm' : 'd'] || sp.bytes?.m || 0; out.push(`<a class="btn primary" href="#/splat/${esc(sp.id)}" title="${esc(sizeLabel(n))}">🚶 走进去（照片级）· ${mb(n)} MB</a>`); }
    else if (spPlan) out.push('<button class="btn" disabled title="这间的照片级漫游还在做">🚶 走进去 · 制作中</button>');
    const v = B.video && videos[B.video];
    if (v) {
      const vk = v.files?.file ? 'file' : v.files?.[coarse ? 'm' : 'd'] ? (coarse ? 'm' : 'd') : v.files?.m ? 'm' : 'd';
      const vf = v.files?.[vk], vb = v.bytes?.[vk] || 0;
      out.push(vf ? `<button class="btn" data-a="video" data-src="${esc(vf)}" title="${esc(sizeLabel(vb))}">🎬 看短片 · ${mb(vb)} MB</button>`
        : '<button class="btn" disabled title="短片还在渲染">🎬 看短片 · 制作中</button>');
    }
    const rs = (B.renders || []).map((id) => renders[id]).filter((r) => r?.files);
    if (rs.length) out.push(`<a class="btn" href="#/gallery/${esc(rs[0].id)}" title="${esc(sizeLabel(rs[0].bytes?.[coarse ? 'm' : 'd'] || rs[0].bytes?.s || 0))}">🖼️ 看效果图${rs.length > 1 ? ` ${rs.length} 张` : ''} · ${mb(rs[0].bytes?.[coarse ? 'm' : 'd'] || rs[0].bytes?.s || 0)} MB</a>`);
    if (B.model && gl3d) { const n = walkBytes(p); out.push(`<a class="btn" href="#/tour/walk?at=${esc(p.id)}" title="${esc(sizeLabel(n))}">🏰 在模型里看这里${n ? ` · 约 ${mb(n)} MB` : ''}</a>`); }
    const t = tourOf[p.id];
    if (t) out.push(t.audio ? `<button class="btn" data-a="listen" title="${esc(sizeLabel(t.bytes))}">🎧 听讲解 · ${mb(t.bytes)} MB</button>` : '<button class="btn" disabled title="配音还在做，先看字幕">🎧 听讲解 · 配音中</button>');
    const box = $('.pano-actions');
    box.innerHTML = out.join('');
    box.querySelector('[data-a=video]')?.addEventListener('click', (e) => openVideo(e.currentTarget.dataset.src));
    box.querySelector('[data-a=listen]')?.addEventListener('click', () => playAudio(t, true));
  }
  function openVideo(src) {
    const box = $('.pano-video'), vid = box.querySelector('video');
    vid.src = src; box.style.display = ''; vid.play().catch(() => {});
  }
  $('.pano-video .x').addEventListener('click', () => { const vid = $('.pano-video video'); vid.pause(); vid.removeAttribute('src'); vid.load(); $('.pano-video').style.display = 'none'; });
  function playAudio(t, force) {
    audio.pause();
    if (!t?.audio) return;
    if (!force && !tourMode) return;
    audio.src = t.audio; audio.play().catch(() => { /* 浏览器要先点一下才能出声 */ });
  }
  function updateTourBar(p) {
    const bar = $('.pano-tourbar');
    bar.style.display = tourMode ? '' : 'none';
    $('[data-a=tour]').classList.toggle('primary', tourMode);
    if (!tourMode) { audio.pause(); return; }
    const t = tourOf[p.id];
    const i = t ? tour.indexOf(t) : -1;
    $('.pano-step').textContent = i >= 0 ? `第 ${i + 1} / ${tour.length} 站` : '不在导览路线上';
    $('.pano-sub').textContent = t ? t.subtitle_zh : '';
    $('.pano-sub').title = t?.subtitle_status || '';
    bar.querySelector('[data-a=prev]').disabled = i <= 0;
    bar.querySelector('[data-a=next]').disabled = i < 0 || i >= tour.length - 1;
    playAudio(t, false);
    // 预取下一站：手机档全景 + 配音
    const nx = tour[i + 1];
    if (nx) { prefetch(byId[nx.pano].files.m); if (nx.audio) prefetch(nx.audio); }
  }
  const ptimes = (window.__panoTimes = { shown: [] });
  async function go(id) {
    const p = byId[id] || (tourMode ? byId[tour[0]?.pano] : null) || panos[0];
    if (cur && p.id === cur.id) return;
    const my = ++goSeq;
    const tg = performance.now(), wasPre = blobs.has(p.files[tierOf(p)] || p.files.m);
    fade.classList.add('on');
    const url = p.files[tierOf(p)] || p.files.m;
    const small = $('.pano-title small');
    let blob = null;
    try {
      blob = await getBlob(url, (l, t) => { if (my === goSeq && t > 2e5) small.textContent = `下载中 ${mb(l)} / ${mb(t)} MB`; });
    } catch { if (!disposed) toast('全景图没加载出来'); }
    if (disposed || my !== goSeq) return;
    if (blob) {
      const src = URL.createObjectURL(blob);
      if (gl3d) {
        const tex = await new THREE.TextureLoader().loadAsync(src).catch(() => null);
        URL.revokeObjectURL(src);
        if (disposed || my !== goSeq) { tex?.dispose(); return; }
        if (tex) { tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 4; mat.map?.dispose(); mat.map = tex; mat.needsUpdate = true; }
      } else {
        const img = $('.pano-flat img'); const old = img.src; img.src = src; img.alt = p.name_zh; if (old.startsWith('blob:')) URL.revokeObjectURL(old);
      }
    }
    if (gl3d) sphere.rotation.y = -Math.PI / 2 - (p.heading_deg || 0) * D2R;
    if (cur) { lon = headTo(cur, p.pos); lat = 0; }
    cur = p;
    $('.pano-title b').textContent = p.name_zh;
    small.textContent = p.status === 'sample' ? '小样（正式 2K 全景渲染中）' : gl3d ? '拖动看四周' : '平铺看：左右滑动';
    buildHotspots(p); buildActions(p); updateTourBar(p);
    // 预取热点缩略图（已经在 <img> 里懒加载），再预取最近一个相邻点的手机档
    const nb = (p.links || []).map((x) => byId[x]).filter(Boolean)[0];
    if (nb && !tourMode) prefetch(nb.files.m);
    mm.querySelectorAll('circle[data-id]').forEach((c) => { const on = c.dataset.id === p.id; c.setAttribute('fill', on ? '#b88a4a' : '#fff'); c.setAttribute('r', on ? 7 : 5); });
    const want = `#/pano/${p.id}${tourMode ? '?tour=1' : ''}`;
    if (location.hash !== want) history.replaceState(null, '', want);
    setTimeout(() => fade.classList.remove('on'), 60);
    requestAnimationFrame(() => ptimes.shown.push({ id: p.id, ms: Math.round(performance.now() - tg), at: Math.round(performance.now()), prefetched: wasPre, bytes: blob?.size || 0 }));
  }
  const step = (d) => { const t = tourOf[cur?.id]; const i = t ? tour.indexOf(t) : -1; const nx = tour[i + d]; if (nx) go(nx.pano); };
  $('[data-a=prev]').addEventListener('click', () => step(-1));
  $('[data-a=next]').addEventListener('click', () => step(1));
  $('[data-a=tour]').addEventListener('click', () => {
    tourMode = !tourMode;
    if (tourMode && !tourOf[cur?.id]) { cur = null; go(tour[0].pano); } else if (cur) updateTourBar(cur);
    history.replaceState(null, '', `#/pano/${cur?.id || ''}${tourMode ? '?tour=1' : ''}`);
  });
  audio.addEventListener('ended', () => { if (tourMode) toast('这一站讲完了，点「下一站」继续'); });

  // 拖动、缩放
  const ptrs = new Map(); let pinch = 0;
  if (gl3d) {
    canvas.addEventListener('pointerdown', (e) => { canvas.setPointerCapture(e.pointerId); ptrs.set(e.pointerId, [e.clientX, e.clientY]); });
    canvas.addEventListener('pointermove', (e) => {
      if (!ptrs.has(e.pointerId)) return;
      const pr = ptrs.get(e.pointerId); ptrs.set(e.pointerId, [e.clientX, e.clientY]);
      if (ptrs.size === 1) { const k = camera.fov / canvas.clientHeight; lon -= (e.clientX - pr[0]) * k; lat = Math.max(-85, Math.min(85, lat + (e.clientY - pr[1]) * k)); }
      else if (ptrs.size === 2) { const [a, b] = [...ptrs.values()]; const d = Math.hypot(a[0] - b[0], a[1] - b[1]); if (pinch) setFov(camera.fov * pinch / d); pinch = d; }
    });
    const up = (e) => { ptrs.delete(e.pointerId); if (ptrs.size < 2) pinch = 0; };
    canvas.addEventListener('pointerup', up); canvas.addEventListener('pointercancel', up);
    canvas.addEventListener('wheel', (e) => { e.preventDefault(); setFov(camera.fov * (e.deltaY > 0 ? 1.08 : 0.92)); }, { passive: false });
  }
  function setFov(f) { camera.fov = Math.max(35, Math.min(95, f)); camera.updateProjectionMatrix(); }

  // 陀螺仪（iOS 要先点按钮授权）
  const onOrient = (e) => {
    if (e.alpha == null) return;
    if (!gyroBase) gyroBase = { a: e.alpha, lon };
    lon = gyroBase.lon - (e.alpha - gyroBase.a);
    lat = Math.max(-85, Math.min(85, (e.beta ?? 90) - 90));
  };
  $('[data-a=gyro]').addEventListener('click', async (ev) => {
    const btn = ev.currentTarget;
    if (gyro) { window.removeEventListener('deviceorientation', onOrient); gyro = false; btn.classList.remove('primary'); return; }
    try {
      if (typeof DeviceOrientationEvent === 'undefined') { toast('这台设备没有陀螺仪'); return; }
      if (DeviceOrientationEvent.requestPermission) { const r = await DeviceOrientationEvent.requestPermission(); if (r !== 'granted') { toast('没有拿到陀螺仪权限'); return; } }
      gyroBase = null; window.addEventListener('deviceorientation', onOrient); gyro = true; btn.classList.add('primary');
      toast('转动手机看四周');
    } catch { toast('陀螺仪打不开'); }
  });

  const v = new THREE.Vector3();
  function resize() { if (!gl3d) return; const w = wrap.clientWidth, h = wrap.clientHeight; renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix(); }
  window.addEventListener('resize', resize); resize();
  if (gl3d) renderer.setAnimationLoop(() => {
    const d = dirOf(lon, lat); camera.lookAt(d);
    renderer.render(scene, camera);
    const w = canvas.clientWidth, h = canvas.clientHeight;
    for (const hs of hotspots) {
      v.copy(hs.dir).multiplyScalar(10).project(camera);
      const vis = v.z < 1 && Math.abs(v.x) < 1.2 && Math.abs(v.y) < 1.2 && hs.dir.dot(d) > 0;
      hs.el.style.display = vis ? '' : 'none';
      if (vis) hs.el.style.transform = `translate(${(v.x * 0.5 + 0.5) * w}px, ${(-v.y * 0.5 + 0.5) * h}px) translate(-50%,-50%)`;
    }
    if (cur) {
      const cx = +MX(cur.pos[0]), cy = +MY(cur.pos[1]), r = 22, a0 = (lon - 30) * D2R, a1 = (lon + 30) * D2R;
      mm.querySelector('.mm-cone').setAttribute('d', `M${cx},${cy} L${cx + Math.sin(a0) * r},${cy - Math.cos(a0) * r} A${r},${r} 0 0 1 ${cx + Math.sin(a1) * r},${cy - Math.cos(a1) * r} Z`);
    }
  });
  const destroy = () => {
    if (disposed) return;
    disposed = true; audio.pause();
    renderer?.setAnimationLoop(null); window.removeEventListener('resize', resize); window.removeEventListener('deviceorientation', onOrient);
    mat?.map?.dispose(); mat?.dispose(); geo?.dispose(); renderer?.dispose();
    delete window.__pano;
  };
  signal?.addEventListener('abort', destroy, { once: true }); // 图没下完就离开：停画面、停下载，晚到的图不再改网址
  await go(arg && arg !== 'tour' ? arg : tourMode ? tour[0]?.pano : panos[0].id);
  if (disposed) return { destroy };
  window.__pano = { get cur() { return cur?.id; }, tourMode: () => tourMode, prefetched: () => [...blobs.keys()] };
  return {
    update({ arg: a, params: p }) { const tm = p?.tour === '1'; if (tm !== tourMode) { tourMode = tm; if (cur) updateTourBar(cur); } if (a && a !== 'tour') go(a); },
    destroy,
  };
}
