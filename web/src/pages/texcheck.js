// 贴图抽查页（自用，不在导航里）：#/texcheck?tier=d 或 tier=m。
// 把 scene.json 里每个包挨个下、抽查底色贴图（画到 8×8 读回像素）、卸掉，列出整张接近洋红的贴图。
// 结果挂在 window.__texcheck，给自动检查读。
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { KTX2Loader } from 'three/addons/loaders/KTX2Loader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { loadScene } from '../data.js';
import { esc } from '../ui/toast.js';
import { sampleTexture, isMagenta, baseColorMaps } from '../viewer/texcheck.js';

export async function mount(el, { params }) {
  const tier = params?.tier === 'm' ? 'm' : 'd';
  const only = params?.only ? params.only.split(',') : null;
  el.innerHTML = `<section class="page narrow"><h1>贴图抽查（${tier === 'm' ? '手机档' : '桌面档'}）</h1>
    <p class="muted small">每个包下完，把底色贴图画成 8×8 读回，整张 85% 以上是洋红就记下。</p>
    <p class="tc-prog">准备…</p><canvas width="8" height="8" style="display:none"></canvas><div class="tc-out"></div></section>`;
  const prog = el.querySelector('.tc-prog'), outEl = el.querySelector('.tc-out');
  const renderer = new THREE.WebGLRenderer({ canvas: el.querySelector('canvas') });
  const ktx2 = new KTX2Loader().setTranscoderPath('libs/basis/').detectSupport(renderer);
  const loader = new GLTFLoader().setKTX2Loader(ktx2).setDRACOLoader(new DRACOLoader().setDecoderPath('libs/draco/gltf/')).setMeshoptDecoder(MeshoptDecoder);
  const scene = await loadScene();
  const pkgs = (scene.packages || []).filter((p) => p.files?.[tier] && (!only || only.includes(p.id)));
  const res = (window.__texcheck = { tier, total: pkgs.length, n: 0, maps: 0, bad: [], colorBad: [], colliders: [], errors: [], done: false });
  let stop = false;
  for (const p of pkgs) {
    if (stop) break;
    prog.textContent = `${res.n + 1} / ${pkgs.length}：${p.id}`;
    try {
      const gl = await loader.loadAsync(p.files[tier]);
      // 底色本身是洋红（没贴图）的材质；碰撞代理件（extras role=collider）混在显示包里的
      const roleOf = (o) => { for (let q = o; q && q !== gl.scene; q = q.parent) if (q.userData?.role) return q.userData.role; return ''; };
      const cb = new Map(), col = new Map();
      gl.scene.traverse((o) => {
        if (!o.isMesh) return;
        const role = roleOf(o);
        if (role === 'collider' && p.kind !== 'col') col.set(o.name, [].concat(o.material).map((m) => m.name).join('、'));
        for (const m of [].concat(o.material)) if (!m.map && m.color && m.color.r > 0.8 && m.color.g < 0.3 && m.color.b > 0.8) { const e = cb.get(m.name) || { n: 0, role, meshes: [] }; e.n++; if (e.meshes.length < 4) e.meshes.push(o.name); cb.set(m.name, e); }
      });
      for (const [mat, e] of cb) res.colorBad.push({ pkg: p.id, mat, n: e.n, role: e.role, meshes: e.meshes });
      if (col.size) res.colliders.push({ pkg: p.id, n: col.size, names: [...col.keys()].slice(0, 6), mats: [...new Set(col.values())] });
      for (const e of baseColorMaps(gl.scene)) {
        res.maps++;
        const s = sampleTexture(renderer, e.tex);
        if (isMagenta(s)) res.bad.push({ pkg: p.id, mats: e.mats, meshes: e.meshes, frac: +s.frac.toFixed(2), avg: s.avg, tex: e.tex.name || '' });
      }
      gl.scene.traverse((o) => { o.geometry?.dispose?.(); for (const m of [].concat(o.material || [])) { for (const k of ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'aoMap', 'emissiveMap']) m[k]?.dispose?.(); m.dispose?.(); } });
    } catch (e) { res.errors.push({ pkg: p.id, err: String(e?.message || e).slice(0, 200) }); }
    res.n++;
  }
  res.done = true;
  prog.textContent = `抽完 ${res.n} 个包、${res.maps} 张底色贴图：贴图接近洋红 ${res.bad.length} 张；底色就是洋红的材质 ${res.colorBad.length} 个；显示包里混着碰撞代理件的包 ${res.colliders.length} 个；读不了 ${res.errors.length} 个包`;
  outEl.innerHTML = res.bad.length ? `<table class="cr-table"><thead><tr><th>包</th><th>材质</th><th>用在</th><th>洋红占比</th></tr></thead><tbody>${res.bad.map((b) => `<tr><td>${esc(b.pkg)}</td><td>${esc(b.mats.join('、'))}</td><td>${esc(b.meshes.join('、'))}</td><td>${Math.round(b.frac * 100)}%</td></tr>`).join('')}</tbody></table>` : '<p>没有接近洋红的底色贴图。</p>';
  return { destroy() { stop = true; renderer.dispose(); ktx2.dispose(); } };
}
