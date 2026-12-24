// 合装：用 three 0.188（照抄自 web/node_modules）的 GLTFLoader 在 node 里读回导出的包，数报错。
// 照抄改自 blender/_node/check_glb.mjs：贴图换成空 Texture（node 里没有图片解码）；不再要求必须有灯和动画；
// 读的时候 three 打出来的 console.error / console.warn 都记下来，有报错或解析失败就退出码 1。
// 用法：nice -n 10 node 读回.mjs <glb>...   结果打印一行一个文件
import fs from 'node:fs';

if (typeof globalThis.ProgressEvent === 'undefined') {
  globalThis.ProgressEvent = class ProgressEvent extends Event {
    constructor(type, init = {}) { super(type); this.lengthComputable = !!init.lengthComputable; this.loaded = init.loaded || 0; this.total = init.total || 0; }
  };
}
// three 处理 EXT_texture_webp 时会看浏览器的 self；node 里没有，补成 globalThis（贴图本来就换成空 Texture，不解码）
if (typeof globalThis.self === 'undefined') globalThis.self = globalThis;
const THREE = await import('three');
const { GLTFLoader } = await import('three/examples/jsm/loaders/GLTFLoader.js');
let fail = 0;
for (const file of process.argv.slice(2)) {
  const errs = [], warns = [];
  const oe = console.error, ow = console.warn;
  console.error = (...a) => errs.push(a.map(String).join(' ').slice(0, 300));
  console.warn = (...a) => warns.push(a.map(String).join(' ').slice(0, 300));
  const r = { 文件: file.split('/').pop(), 网格: 0, 实例网格: 0, 实例: 0, 三角: 0, 灯: 0, 动画: 0, 带extras: 0, 材质: 0 };
  try {
    const buf = fs.readFileSync(file);
    const ab = buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength);
    const loader = new GLTFLoader();
    loader.register(() => ({ name: 'stub_textures', loadTexture: () => Promise.resolve(new THREE.Texture()) }));
    // EXT_texture_webp、EXT_texture_avif 的贴图走 three 自带插件，要在 node 里解码会失败：同名插件顶掉，也换成空 Texture
    for (const nm of ['EXT_texture_webp', 'EXT_texture_avif']) loader.register(() => ({ name: nm, loadTexture: () => Promise.resolve(new THREE.Texture()) }));
    const gltf = await new Promise((res, rej) => loader.parse(ab, '', res, rej));
    const mats = new Set();
    gltf.scene.traverse(o => {
      if (o.isInstancedMesh) { r.实例网格++; r.实例 += o.count; }
      else if (o.isMesh) r.网格++;
      if (o.isMesh) {
        const g = o.geometry; const n = g.index ? g.index.count / 3 : g.attributes.position.count / 3;
        r.三角 += n * (o.isInstancedMesh ? o.count : 1);
        (Array.isArray(o.material) ? o.material : [o.material]).forEach(m => mats.add(m));
      }
      if (o.isLight) r.灯++;
      if (Object.keys(o.userData || {}).length) r.带extras++;
    });
    r.动画 = gltf.animations.length; r.材质 = mats.size; r.三角 = Math.round(r.三角);
  } catch (e) { errs.push('解析失败：' + (e && e.message || e)); }
  console.error = oe; console.warn = ow;
  r.报错 = errs.length; r.警告 = warns.length;
  if (errs.length) { r.报错例 = errs.slice(0, 3); fail++; }
  if (warns.length) r.警告例 = [...new Set(warns)].slice(0, 3);
  console.log(JSON.stringify(r));
}
process.exit(fail ? 1 : 0);
