// 数据读取：查看器只读 data/scene.json（构建脚本 build_scene.py 把合装、压缩、烘焙三份合成的）；还没有就读占位版 data/_样例场景.json。
// 全景、效果图、短片、导览读 data/media.json。
const cache = new Map();

export async function getJSON(url) {
  if (cache.has(url)) return cache.get(url);
  const p = fetch(url, { cache: 'no-cache' }).then((r) => {
    if (!r.ok) throw new Error(`${url} 读不到（${r.status}）`);
    return r.json();
  });
  cache.set(url, p);
  p.catch(() => cache.delete(url));
  return p;
}

// 构建时 prebuild 已查过有没有 Blender 端的 scene.json，写在 build-info.json 里（scene: "blender" | "placeholder"），
// 这里照它选文件，不去试探一个可能不存在的地址（试探会在控制台留 404）。
let scenePromise = null;
export function loadScene() {
  if (!scenePromise) {
    scenePromise = (async () => {
      let info = null;
      try { info = await getJSON('data/build-info.json'); } catch { /* 没有就按占位处理 */ }
      if (info?.scene === 'v2' || info?.scene === 'blender') {
        try { return await getJSON('data/scene.json'); } catch (e) { console.warn('scene.json 读不了，先用占位场景', e); }
      }
      return getJSON('data/_样例场景.json');
    })();
    scenePromise.catch(() => { scenePromise = null; });
  }
  return scenePromise;
}

export async function loadPlan(scene) {
  const s = scene || (await loadScene());
  return getJSON(s.plan || 'data/_样例总图.json');
}

/** 全景、效果图、短片、泼溅、导览：data/media.json */
export function loadMedia() { return getJSON('data/media.json'); }
/** 孩子原话对照：data/words.json（build_words.py 生成） */
export function loadWords() { return getJSON('data/words.json'); }
/** 房间、景点说明框给家人看的白话：data/family.json（build_words.py 生成） */
export function loadFamily() { return getJSON('data/family.json'); }
