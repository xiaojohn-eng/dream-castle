// 压图.mjs —— 光照图 PNG → KTX2。约定 v2 第三节：桌面档 UASTC + Zstd；手机档 ETC1S。
// 用法：node 压图.mjs <in.png> <out.ktx2> <d|m> [rdo质量|ETC1S质量] [nomip|mip] [预算字节]
// 库用 合装/压缩/工具 里装的（先在那里 npm ci）。
import fs from 'node:fs';
import zlib from 'node:zlib';

const NM = (process.env.CASTLE_ROOT || decodeURIComponent(new URL('../..', import.meta.url).pathname).replace(/\/$/, '')) + '/合装/压缩/工具/node_modules/';
const { encodeToKTX2 } = await import(NM + 'ktx2-encoder/dist/node/index.js');
const { createRequire } = await import('node:module');
const sharp = createRequire(NM + 'x.js')('sharp');

const [inp, out, tier, rdoArg, mipArg, budgetArg] = process.argv.slice(2);
const BUDGET = Number(budgetArg || 0);   // 给了预算（gzip 后字节）就超了先降边长：1、7/8、3/4、5/8、1/2
const MIP = mipArg !== 'nomip';   // 室内光照图纹素比屏幕像素大，桌面档可不带 mip 省约 30%
if (!inp || !out || !['d', 'm'].includes(tier)) {
  console.error('用法：node 压图.mjs <in.png> <out.ktx2> <d|m> [rdo质量]');
  process.exit(2);
}
const imageDecoder = async (buf) => {
  const { data, info } = await sharp(buf).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
  return { width: info.width, height: info.height, data: new Uint8Array(data) };
};
const common = { isKTX2File: true, generateMipmap: MIP, isPerceptual: true, isSetKTX2SRGBTransferFunc: true, imageDecoder };
const opt = tier === 'd'
  ? { ...common, isUASTC: true, needSupercompression: true, uastcLDRQualityLevel: 2, enableRDO: true, rdoQualityLevel: Number(rdoArg || 2) }
  : { ...common, isUASTC: false, qualityLevel: Number(rdoArg || 160), compressionLevel: 2 };   // 手机档第 4 个参数是 ETC1S 质量
const src = fs.readFileSync(inp);
const meta = await sharp(src).metadata();
const t0 = Date.now();
let ktx, gz, px = meta.width, tried = [];
for (const s of BUDGET ? [1, 0.875, 0.75, 0.625, 0.5] : [1]) {
  px = Math.max(4, Math.round(meta.width * s / 4) * 4);
  const buf = s === 1 ? src : await sharp(src).resize(px, px, { kernel: 'cubic' }).png().toBuffer();
  ktx = await encodeToKTX2(new Uint8Array(buf), opt);
  gz = zlib.gzipSync(ktx, { level: 9 }).length;
  tried.push([px, gz]);
  if (!BUDGET || gz <= BUDGET) break;
}
fs.writeFileSync(out, ktx);
console.log(JSON.stringify({ in: inp, out, tier, px, src_px: meta.width, bytes: ktx.length, gz_bytes: gz, budget: BUDGET || null, over: BUDGET ? gz > BUDGET : null, tried, ms: Date.now() - t0, opt: { ...opt, imageDecoder: undefined } }));
