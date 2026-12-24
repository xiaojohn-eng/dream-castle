// 小人的小份：形状一点不减，数存得省一些；图缩小。先用它，细的到了再换。
//   LIB=<有 node_modules 的夹子> node 压小份.mjs <designer-phone.glb> <出.glb> [图最长边，默认 160]        要 gltf-transform、meshoptimizer、sharp
// 位置还是小数（只把末尾抹平到 0.1 毫米），所以几块身子能照旧合成一块；名字、骨头、表情键都不动，少一样就退 1。
import path from 'node:path'; import fs from 'node:fs'; import zlib from 'node:zlib'; import { pathToFileURL } from 'node:url'; import { createRequire } from 'node:module';
const [src, out, px = '160'] = process.argv.slice(2), L = path.resolve(process.env.LIB || '.'), R = createRequire(path.join(L, 'x.js'));
const get = async (n) => { let d = path.join(L, 'node_modules', n), p = JSON.parse(fs.readFileSync(path.join(d, 'package.json'), 'utf8')), e = p.exports?.['.'] ?? p.exports ?? p.module ?? p.main; while (e && typeof e === 'object') e = e.import ?? e.default ?? e.node ?? e.require; return import(pathToFileURL(path.join(d, e || p.module || p.main)).href); };
const { NodeIO } = await get('@gltf-transform/core'), { ALL_EXTENSIONS, EXTMeshoptCompression, EXTTextureWebP } = await get('@gltf-transform/extensions'), { quantize, reorder, dedup, weld } = await get('@gltf-transform/functions'), { MeshoptEncoder, MeshoptDecoder } = await get('meshoptimizer'), sharp = R('sharp'); await MeshoptEncoder.ready; await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder }), doc = await io.read(src), root = doc.getRoot();
const sum = (r) => ({ 节点: r.listNodes().map((n) => n.getName()).sort().join(), 网格: r.listMeshes().map((m) => `${m.getName()}:${m.listPrimitives().map((p) => `${(p.getIndices() || p.getAttribute('POSITION')).getCount()}/${p.listTargets().length}`)}`).sort().join(), 附加: JSON.stringify(r.listMeshes().map((m) => m.getExtras())), 骨: r.listSkins().map((s) => s.listJoints().length).join() }), was = sum(root);
const G = 2 ** 13;
for (const m of root.listMeshes()) for (const p of m.listPrimitives()) {
  for (const q of [p, ...p.listTargets()]) { const a = q.getAttribute('POSITION'); if (a) { const v = a.getArray().slice(); for (let i = 0; i < v.length; i++) v[i] = Math.round(v[i] * G) / G; a.setArray(v); } }
  if (p.getAttribute('TANGENT')) p.setAttribute('TANGENT', null);
}
for (const t of root.listTextures()) { const im = sharp(Buffer.from(t.getImage())), md = await im.metadata(), k = Math.min(1, +px / Math.max(md.width, md.height)), b = await im.resize(Math.round(md.width * k), Math.round(md.height * k)).webp({ quality: 78 }).toBuffer(); console.log('图', t.getName(), `${md.width}x${md.height}`, (t.getImage().length / 1000).toFixed(0), '→', (b.length / 1000).toFixed(1), 'KB'); t.setImage(new Uint8Array(b)).setMimeType('image/webp'); }
doc.createExtension(EXTTextureWebP).setRequired(true);
await doc.transform(dedup({ propertyTypes: ['Accessor', 'Texture'] }), weld(), reorder({ encoder: MeshoptEncoder, target: 'size' }), quantize({ pattern: /^(NORMAL|TEXCOORD|JOINTS|WEIGHTS)(_\d+)?$/, patternTargets: /^NORMAL$/, quantizeNormal: 8, quantizeTexcoord: 12, quantizeWeight: 8 }));
doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.QUANTIZE }); await io.write(out, doc);
const now = sum((await io.read(out)).getRoot()), bad = Object.keys(was).filter((k) => was[k] !== now[k]), b = fs.readFileSync(out);
console.log(path.basename(out), (b.length / 1000).toFixed(0), 'KB，压', (zlib.gzipSync(b, { level: 9 }).length / 1000).toFixed(0), 'KB', bad.length ? `不对：${bad.map((k) => `\n${k}\n${was[k]}\n${now[k]}`)}` : '名字、骨头、表情键都在'); if (bad.length) process.exit(1);
