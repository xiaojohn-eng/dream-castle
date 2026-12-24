// 照片级漫游（高斯泼溅）：#/splat/S_KID。读 data/media.json 的 splats。
// 「10 秒出画面」照看房页：先铺这间对应全景点的全景当底，进度条写 MB 和秒；8 秒没进展或预计太久就给「回全景」。
// 显示用 Spark 2.4（@sparkjsdev/spark），按需才下这个库。走动：拖动看四周，W A S D 或左下摇杆走。
// 能走的范围：有训练那边给的 walk（多边形 + 眼高上下限 + 出生点）就照它，走不出多边形；没有就照 media-plan 的 walk_box。
import * as THREE from 'three';
import { loadMedia } from '../data.js';
import { Walker } from '../viewer/walk.js';
import { P } from '../viewer/coords.js';
import { esc } from '../ui/toast.js';
import { mb, speed, fetchWithProgress, webglOK } from '../net.js';

export async function mount(el, { arg, signal }) {
  const t0 = performance.now();
  const times = (window.__splatTimes = { t0Abs: Math.round(t0) });
  const media = await loadMedia().catch(() => null);
  if (signal?.aborted) return { destroy() {} }; // 还没开始就离开了
  const all = media?.splats || [];
  // 收起的（旧片名单里的）不拿别的房间顶替，照「还在做」显示
  const sp = all.find((s) => s.id === arg) || (media?.hidden || []).find((s) => s.id === arg && s.kind === 'splat') || all.find((s) => s.files?.m || s.files?.d);
  const pano = sp && (media.panos || []).find((p) => p.id === sp.pano && p.files?.m);
  const back = pano ? `#/pano/${pano.id}` : '#/pano';
  if (!sp || !(sp.files?.m || sp.files?.d)) {
    el.innerHTML = `<section class="page narrow"><h1>照片级漫游</h1><p class="placeholder-note">${esc(sp?.name_zh || '这间')}的照片级漫游还在做，先看全景。</p><p><a class="btn primary" href="${back}">🧭 看全景</a></p></section>`;
    return { destroy() {} };
  }
  if (!webglOK()) {
    el.innerHTML = `<section class="page narrow"><h1>${esc(sp.name_zh)}</h1><p class="placeholder-note">这台设备开不了三维，先看全景。</p><p><a class="btn primary" href="${back}">🧭 看全景</a></p></section>`;
    return { destroy() {} };
  }
  const coarse = matchMedia('(pointer: coarse)').matches;
  const tier = coarse || !sp.files.d ? 'm' : 'd';
  const url = sp.files[tier] || sp.files.m || sp.files.d, total = sp.bytes?.[tier] || 0;
  el.innerHTML = `<div class="viewer-wrap splat-wrap"><canvas tabindex="0" aria-label="照片级漫游"></canvas><div class="v-ui">
    <div class="pano-title"><b>${esc(sp.name_zh)}</b><small>照片级漫游 · 拖动看四周，${coarse ? '左下摇杆走路' : 'W A S D 走路'}</small></div>
    <div class="pano-tools"><a class="btn" href="${back}">🧭 回全景</a></div>
    <div class="joy" aria-label="移动摇杆"><i></i></div>
    <div class="v-loading"><img class="v-backdrop" alt="" src="${esc(pano?.files.m || pano?.files.thumb || '')}">
      <div class="v-load-box"><b>${esc(sp.name_zh)}</b><div class="v-bar"><i></i></div><small>准备下载 ${mb(total)} MB…</small>
        <div class="v-slow" style="display:none"><p>网速慢，先看全景？</p><button class="btn" data-a="keep">仍要下载</button> <a class="btn primary" href="${back}">回全景</a></div>
      </div></div>
  </div></div>`;
  const $ = (s) => el.querySelector(s);
  const wrap = $('.viewer-wrap'), canvas = $('canvas');
  $('.v-backdrop').addEventListener('load', () => { times.backdrop = Math.round(performance.now() - t0); }, { once: true });
  if (coarse) $('.joy').classList.add('show');
  let disposed = false;
  const watch = { got: 0, last: performance.now(), t: performance.now(), done: false, dismissed: false };
  const dog = setInterval(() => {
    if (watch.done || watch.dismissed) return;
    // 速度从开始下这个文件算，头 3 秒样本太少就用估计值，免得刚开头就误报「网速慢」
    const s = (performance.now() - watch.t) / 1000, rate = watch.got > 0 && s > 3 ? watch.got / 1e6 / s : speed();
    const eta = total ? (total - watch.got) / 1e6 / Math.max(rate, 1e-3) : 0;
    if (performance.now() - watch.last > 8000 || eta > (coarse ? 45 : 60)) $('.v-slow').style.display = '';
  }, 1000);
  $('[data-a=keep]').addEventListener('click', () => { watch.dismissed = true; $('.v-slow').style.display = 'none'; });
  const onBytes = (l, t) => {
    if (!wrap.isConnected) return;
    const tt = t || total;
    if (l > watch.got) { watch.got = l; watch.last = performance.now(); }
    const s = (performance.now() - watch.t) / 1000, rate = l > 0 && s > 3 ? l / 1e6 / s : speed();
    $('.v-load-box .v-bar i').style.width = `${tt ? Math.round((l / tt) * 100) : 0}%`;
    $('.v-loading small').textContent = `下载 ${mb(l)} / ${mb(tt)} MB · 还要约 ${Math.ceil(Math.max(0, (tt - l) / 1e6 / Math.max(rate, 1e-3)))} 秒`;
  };

  const renderer = new THREE.WebGLRenderer({ canvas, antialias: false });
  renderer.setPixelRatio(Math.min(devicePixelRatio, coarse ? 1.5 : 2));
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0xdcebf3);
  const camera = new THREE.PerspectiveCamera(coarse ? 70 : 60, 1, 0.05, 200);
  const walker = new Walker(camera, canvas, $('.joy'));
  walker.setCollider([]); // 泼溅没有碰撞网格：不加重力，只在 walk_box 里走
  walker.speed = 1.4;
  const walk = sp.walk && sp.walk.polygon?.length >= 3 ? sp.walk : null;
  const inPoly = (x, y, poly) => { let c = false; for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) { const [xi, yi] = poly[i], [xj, yj] = poly[j]; if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) c = !c; } return c; };
  const sc = (walk?.spawn?.pos && { pos: walk.spawn.pos, target: walk.spawn.target || [walk.spawn.pos[0], walk.spawn.pos[1] + 1, walk.spawn.pos[2]] })
    || sp.start_camera || { pos: [0, 0, sp.eye_z || 1.6], target: [0, 1, sp.eye_z || 1.6] };
  const clampEye = (z) => Math.max(walk?.eye_min ?? -1e9, Math.min(walk?.eye_max ?? 1e9, z));
  const p0 = P(sc.pos[0], sc.pos[1], clampEye(sc.pos[2])), tg = P(...sc.target), dir = tg.clone().sub(p0);
  const box = sp.walk_box; // 项目坐标 [x0, y0, x1, y1]
  // 没有 walk 时：walk_box 和房间多边形取交集，离墙留 WALL 米（walk_box 常会伸进隔壁一点）
  const room = !walk && sp.room_poly?.length >= 3 ? sp.room_poly : null, WALL = 0.35;
  const edgeDist = (x, y, poly) => { let d = 1e9; for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) { const [ax, ay] = poly[j], [bx, by] = poly[i], dx = bx - ax, dy = by - ay; const t = Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy || 1))); d = Math.min(d, Math.hypot(x - ax - t * dx, y - ay - t * dy)); } return d; };
  let free = false; // 找不到一处能站的地方时放开限制，免得一步都走不了
  const okXY = (x, y) => free || (walk ? inPoly(x, y, walk.polygon)
    : (!box || (x >= box[0] && x <= box[2] && y >= box[1] && y <= box[3])) && (!room || (inPoly(x, y, room) && edgeDist(x, y, room) >= WALL)));
  let eyeY = p0.y; // 三维里眼睛的高（= 项目 z）
  walker.eye = 1.6;
  walker.start(new THREE.Vector3(p0.x, p0.y - walker.eye, p0.z), Math.atan2(-dir.x, -dir.z));
  walker.pitch = Math.atan2(dir.y, Math.hypot(dir.x, dir.z));
  if (!okXY(sc.pos[0], sc.pos[1])) { // 出生点落在范围外：挪到范围里离它最近的一点（每 0.2 米试一格）
    console.warn('出生点不在能走的范围里', sc.pos);
    const pts = walk ? walk.polygon : room || (box && [[box[0], box[1]], [box[2], box[3]]]) || [];
    const xs = pts.map((q) => q[0]), ys = pts.map((q) => q[1]);
    let best = null;
    for (let x = Math.min(...xs); x <= Math.max(...xs); x += 0.2) for (let y = Math.min(...ys); y <= Math.max(...ys); y += 0.2) {
      if (!okXY(x, y)) continue;
      const d = Math.hypot(x - sc.pos[0], y - sc.pos[1]);
      if (!best || d < best[2]) best = [x, y, d];
    }
    if (best) { walker.feet.x = best[0]; walker.feet.z = -best[1]; } else free = true;
  }
  walker.applyCamera();
  const resize = () => { const w = wrap.clientWidth, h = wrap.clientHeight; renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix(); };
  window.addEventListener('resize', resize); resize();
  const clock = new THREE.Timer();
  const last = walker.feet.clone();
  // R / F 抬高、放低视线（在眼高上下限里）；没给上下限就不动
  const keys = { up: false, down: false };
  const onKey = (e) => { const on = e.type === 'keydown'; if (e.key === 'r' || e.key === 'R') keys.up = on && walk?.eye_max != null; if (e.key === 'f' || e.key === 'F') keys.down = on && walk?.eye_min != null; };
  window.addEventListener('keydown', onKey); window.addEventListener('keyup', onKey);
  renderer.setAnimationLoop(() => {
    clock.update();
    const dt = Math.min(clock.getDelta(), 0.1);
    walker.update(dt);
    {
      // 走出范围就退回：先试只走 x、只走 y，都不行就站在原地（贴着边能滑着走）
      const f = walker.feet;
      if (!okXY(f.x, -f.z)) {
        if (okXY(f.x, -last.z)) f.z = last.z;
        else if (okXY(last.x, -f.z)) f.x = last.x;
        else { f.x = last.x; f.z = last.z; }
      }
    }
    last.copy(walker.feet);
    if (keys.up) eyeY = clampEye(eyeY + 0.6 * dt); if (keys.down) eyeY = clampEye(eyeY - 0.6 * dt);
    walker.feet.y = eyeY - walker.eye;
    walker.applyCamera();
    renderer.render(scene, camera);
  });

  let splat = null, spark = null;
  const destroy = () => {
    if (disposed) return;
    disposed = true; clearInterval(dog); renderer.setAnimationLoop(null);
    window.removeEventListener('resize', resize); window.removeEventListener('keydown', onKey); window.removeEventListener('keyup', onKey); walker.dispose();
    splat?.dispose?.(); spark?.dispose?.(); renderer.dispose();
    delete window.__splat;
  };
  signal?.addEventListener('abort', destroy, { once: true }); // 没下完就离开：停画面、停下载
  try {
    watch.t = performance.now(); watch.last = watch.t; // 从这里开始算下载
    const libP = import('@sparkjsdev/spark'); libP.catch(() => {}); // 显示库和泼溅文件一起下
    const blob = await fetchWithProgress(url, onBytes, signal);
    if (disposed) return { destroy };
    times.bytesMs = Math.round(performance.now() - t0);
    const { SparkRenderer, SplatMesh } = await libP;
    if (disposed) return { destroy };
    spark = new SparkRenderer({ renderer }); scene.add(spark);
    const fileBytes = new Uint8Array(await blob.arrayBuffer());
    if (disposed) return { destroy };
    splat = new SplatMesh({ fileBytes, fileType: 'spz' });
    splat.quaternion.setFromAxisAngle(new THREE.Vector3(1, 0, 0), -Math.PI / 2); // Blender Z 朝上 → three Y 朝上
    scene.add(splat);
    await splat.initialized;
    if (disposed) return { destroy };
    times.first = Math.round(performance.now() - t0);
    watch.done = true; clearInterval(dog);
    $('.v-loading').classList.add('done');
  } catch (e) {
    if (disposed) return { destroy }; // 离开时掐断的下载，不算出错
    console.error('泼溅没打开', e);
    watch.done = true; clearInterval(dog);
    if (wrap.isConnected) { $('.v-loading small').textContent = '没打开，先回全景看。'; $('.v-slow').style.display = ''; }
  }
  window.__splat = { get feet() { return walker.feet.toArray(); }, get eye() { return eyeY; }, walk: !!walk, times,
    limit: free ? 'free' : walk ? 'walk' : room ? 'room' : box ? 'box' : 'free', ok: (x, y) => okXY(x, y) };
  return { destroy };
}
