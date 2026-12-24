// 底色贴图抽查：导出时丢了图源，Blender 会写一张洋红占位图，网页里地面、柱子就成了洋红。
// 做法：把贴图画到 8×8 的小画布上读回像素（压缩的 KTX2 也能读），整张大多是洋红就算坏。
import * as THREE from 'three';

let rt = null, scn = null, cam = null, quad = null;

/** 读回一张贴图的 8×8 缩小图：返回洋红占比和平均色（0–255） */
export function sampleTexture(renderer, tex) {
  if (!rt) {
    rt = new THREE.WebGLRenderTarget(8, 8, { type: THREE.UnsignedByteType });
    scn = new THREE.Scene(); cam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
    quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.MeshBasicMaterial({ toneMapped: false }));
    scn.add(quad);
  }
  quad.material.map = tex; quad.material.needsUpdate = true;
  const prev = renderer.getRenderTarget(), prevTone = renderer.toneMapping;
  renderer.toneMapping = THREE.NoToneMapping;
  renderer.setRenderTarget(rt); renderer.clear(); renderer.render(scn, cam);
  const px = new Uint8Array(8 * 8 * 4);
  renderer.readRenderTargetPixels(rt, 0, 0, 8, 8, px);
  renderer.setRenderTarget(prev); renderer.toneMapping = prevTone;
  quad.material.map = null;
  let mag = 0; const avg = [0, 0, 0];
  for (let i = 0; i < 64; i++) {
    const r = px[i * 4], g = px[i * 4 + 1], b = px[i * 4 + 2];
    avg[0] += r / 64; avg[1] += g / 64; avg[2] += b / 64;
    if (r > 190 && b > 190 && g < 70) mag++;
  }
  return { frac: mag / 64, avg: avg.map((x) => Math.round(x)) };
}

/** 整张接近洋红 */
export const isMagenta = (s) => s.frac >= 0.85;

/** 一个包里所有带底色贴图的材质，按贴图去重：[{ tex, mats: [材质名…], meshes: [网格名…] }] */
export function baseColorMaps(root) {
  const by = new Map();
  root.traverse((o) => {
    if (!o.isMesh) return;
    for (const m of [].concat(o.material)) {
      if (!m?.map) continue;
      const e = by.get(m.map) || { tex: m.map, mats: new Set(), meshes: new Set() };
      e.mats.add(m.name || '(无名材质)'); e.meshes.add(o.name || o.parent?.name || '(无名网格)');
      by.set(m.map, e);
    }
  });
  return [...by.values()].map((e) => ({ tex: e.tex, mats: [...e.mats], meshes: [...e.meshes].slice(0, 6) }));
}
