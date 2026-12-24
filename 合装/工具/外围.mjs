// 合装：网页版外围地面包 out_far（派：照 渲染/外围地面.blend 做，≤2,000 三角、1 套贴图，进 scene.json，边缘靠雾藏）。
// 照 渲染/第 3 版小样-说明.md 六之二②：
//  草地：庄园边界（x −130～130、y −112～140）外面一圈，到边界外 150 m 切边（网页不做渐隐，靠雾盖）；z −0.03；
//        内边往庄园里缩 1 m 压在庄园地面下，不留缝。材质 = 材质库「草坪」（Grass001）底色 + 法线，略压饱和、带一点枯黄；UV 用米坐标 / 1.4 m。
//  车道：接大门往南，x −3～3、y −112 → −262，z 0；米黄常数色，不占贴图。草地在车道处挖开，不叠面。
// 用法：nice -n 10 node 外围.mjs     输出 合装/导出/out_far.d.glb（贴图 1024）、out_far.m.glb（512），统计同合包格式
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import crypto from 'node:crypto';
import sharp from 'sharp';
import { NodeIO, Document } from '@gltf-transform/core';

const ROOT = (process.env.CASTLE_ROOT || decodeURIComponent(new URL('../..', import.meta.url).pathname).replace(/\/$/, ''));
const OUTD = path.join(ROOT, '合装/导出');
const TEX = path.join(ROOT, 'assets/textures/Grass001');
const B = [-130, -112, 130, 140], FAR = 150, IN = 1.0, CELL = 25, TILE = 1.4;
const HOLE = [B[0] + IN, B[1] + IN, B[2] - IN, B[3] - IN];
const OUT = [B[0] - FAR, B[1] - FAR, B[2] + FAR, B[3] + FAR];
const ROAD = [-3, OUT[1], 3, B[1]];
const io = new NodeIO();

// 一块矩形按约 CELL 米分格，出项目坐标的三角（x, y, z）
function rect(x0, y0, x1, y1, z, tris) {
  const nx = Math.max(1, Math.round((x1 - x0) / CELL)), ny = Math.max(1, Math.round((y1 - y0) / CELL));
  for (let i = 0; i < nx; i++) for (let j = 0; j < ny; j++) {
    const a = [x0 + (x1 - x0) * i / nx, y0 + (y1 - y0) * j / ny], b = [x0 + (x1 - x0) * (i + 1) / nx, y0 + (y1 - y0) * (j + 1) / ny];
    tris.push([[a[0], a[1], z], [b[0], a[1], z], [b[0], b[1], z]], [[a[0], a[1], z], [b[0], b[1], z], [a[0], b[1], z]]);
  }
}
const grass = [], road = [];
rect(OUT[0], OUT[1], ROAD[0], HOLE[1], -0.03, grass);      // 南：车道西
rect(ROAD[2], OUT[1], OUT[2], HOLE[1], -0.03, grass);      // 南：车道东
rect(ROAD[0], ROAD[3], ROAD[2], HOLE[1], -0.03, grass);    // 车道接庄园那 1 m 压在庄园地面下
rect(OUT[0], HOLE[3], OUT[2], OUT[3], -0.03, grass);       // 北
rect(OUT[0], HOLE[1], HOLE[0], HOLE[3], -0.03, grass);     // 西
rect(HOLE[2], HOLE[1], OUT[2], HOLE[3], -0.03, grass);     // 东
rect(ROAD[0], ROAD[1], ROAD[2], ROAD[3], 0.0, road);       // 车道

function prim(doc, buf, tris, uvScale) {
  const n = tris.length * 3; const P = new Float32Array(n * 3), N = new Float32Array(n * 3), U = new Float32Array(n * 2);
  let k = 0;
  for (const t of tris) for (const [x, y, z] of t) {
    P.set([x, z, -y], 3 * k); N.set([0, 1, 0], 3 * k); U.set([x / uvScale, -y / uvScale], 2 * k); k++;
  }
  return doc.createPrimitive()
    .setAttribute('POSITION', doc.createAccessor().setType('VEC3').setArray(P).setBuffer(buf))
    .setAttribute('NORMAL', doc.createAccessor().setType('VEC3').setArray(N).setBuffer(buf))
    .setAttribute('TEXCOORD_0', doc.createAccessor().setType('VEC2').setArray(U).setBuffer(buf));
}

for (const [tier, px] of [['d', 1024], ['m', 512]]) {
  const doc = new Document(); const buf = doc.createBuffer();
  doc.getRoot().getAsset().generator = '合装 外围.mjs';
  const col = await sharp(path.join(TEX, 'Grass001_color.jpg')).resize(px, px).jpeg({ quality: 88 }).toBuffer();
  const nrm = await sharp(path.join(TEX, 'Grass001_normal_gl.jpg')).resize(px, px).jpeg({ quality: 92 }).toBuffer();
  const tCol = doc.createTexture('外围_草坪_底色').setImage(new Uint8Array(col)).setMimeType('image/jpeg');
  const tNrm = doc.createTexture('外围_草坪_法线').setImage(new Uint8Array(nrm)).setMimeType('image/jpeg');
  const mGrass = doc.createMaterial('外围_草坪').setBaseColorTexture(tCol).setNormalTexture(tNrm)
    .setBaseColorFactor([0.93, 0.9, 0.74, 1]).setRoughnessFactor(0.95).setMetallicFactor(0);
  const mRoad = doc.createMaterial('外围_车道').setBaseColorFactor([0.58, 0.48, 0.33, 1]).setRoughnessFactor(0.85).setMetallicFactor(0);
  const scene = doc.createScene('out_far');
  const g = doc.createNode('外围_草地').setMesh(doc.createMesh('外围_草地').addPrimitive(prim(doc, buf, grass, TILE).setMaterial(mGrass)))
    .setExtras({ module: '外围', x_part: 'outer_ground', x_fog_edge_m: FAR, x_hole: HOLE, x_outer: OUT, label_zh: '庄园外草地' });
  const r = doc.createNode('外围_车道').setMesh(doc.createMesh('外围_车道').addPrimitive(prim(doc, buf, road, 1.96).setMaterial(mRoad)))
    .setExtras({ module: '外围', x_part: 'outer_road', label_zh: '大门外车道' });
  scene.addChild(g).addChild(r);
  const out = path.join(OUTD, `out_far.${tier}.glb`);
  await io.write(out + '.tmp.glb', doc); fs.renameSync(out + '.tmp.glb', out); fs.chmodSync(out, 0o644);
  const b = fs.readFileSync(out);
  const st = { 包: 'out_far', 档: tier, 块: ['外围地面'], 文件: path.relative(ROOT, out), 字节: b.length, gzip9字节: zlib.gzipSync(b, { level: 9 }).length,
    sha8: crypto.createHash('sha256').update(b).digest('hex').slice(0, 8), 三角: grass.length + road.length, 网格节点: 2, 实例: 0, 材质: 2, 贴图: 2, 贴图边长: px,
    依据: '渲染/外围地面.blend（六之二②）', 带anim节点: 0, 灯: 0, 动画: 0 };
  fs.writeFileSync(path.join(OUTD, '统计', `out_far.${tier}.json`), JSON.stringify(st, null, 1));
  fs.writeFileSync(path.join(OUTD, '动画', `out_far.${tier}.json`), '[]');
  console.log(JSON.stringify(st));
}
