// 构建前准备（npm run prebuild:data 会先跑 build_words.py，再跑它；改了设计说明书、平面图、总图以后才用得着）：
// 1) 把 meshopt/KTX2/Draco 解码器放进 public/libs（运行时不连外网）
// 2) 总图：有正式 00-设计/master_plan.json 就拷进来，没有就生成样例总图
// 3) 占位版场景 _样例场景.json（正式的 scene.json 由 build_scene.py 写，这里不覆盖它）
// 4) 首页大图的插画兜底（SVG；有 C01 终版时首页用 C01）
// 5) 设计说明书 .md → 网页（marked），末尾接上 web/content/安全补充.md
// 6) 平面图 *.svg 拷入并生成目录
// 7) 自己写进 public 的文件改成 644、目录 755
// 致谢（public/data/credits.json）和影像清单（public/data/media.json）是做好的，不在这里生成。
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { Marked } from 'marked';
import { buildSamplePlan } from './sample_plan.mjs';
import { sceneFromPlan } from './scene_from_plan.mjs';
import { castleSVG } from '../src/ui/castleArt.js';

const WEB = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const ROOT = path.resolve(WEB, '..');
const PUB = path.join(WEB, 'public');
const DATA = path.join(PUB, 'data');
const NM = path.join(WEB, 'node_modules');
const log = (...a) => console.log('[prebuild]', ...a);
const warn = (...a) => console.warn('[prebuild] 注意：', ...a);

const mkdir = (p) => fs.mkdirSync(p, { recursive: true });
const writeJSON = (p, obj) => { mkdir(path.dirname(p)); fs.writeFileSync(p, JSON.stringify(obj, null, 2)); };
const readJSON = (p) => JSON.parse(fs.readFileSync(p, 'utf8'));
const exists = (p) => { try { fs.accessSync(p); return true; } catch { return false; } };

// ---------- 1. 解码器 ----------
function copyDecoders() {
  const pairs = [
    ['three/examples/jsm/libs/basis', 'libs/basis', ['basis_transcoder.js', 'basis_transcoder.wasm']],
    ['three/examples/jsm/libs/draco/gltf', 'libs/draco/gltf', ['draco_decoder.js', 'draco_decoder.wasm', 'draco_wasm_wrapper.js']],
  ];
  for (const [src, dst, files] of pairs) {
    mkdir(path.join(PUB, dst));
    for (const f of files) fs.copyFileSync(path.join(NM, src, f), path.join(PUB, dst, f));
  }
  log('解码器已放入 public/libs（basis、draco；meshopt 解码器随 JS 打包）');
}

// ---------- 2/3. 总图与占位场景 ----------
function preparePlanAndScene() {
  const official = path.join(ROOT, '00-设计', 'master_plan.json');
  const sample = buildSamplePlan();
  writeJSON(path.join(DATA, '_样例总图.json'), sample);
  let plan = sample;
  let planUrl = 'data/_样例总图.json';
  let planKind = 'sample';
  if (exists(official)) {
    try {
      plan = readJSON(official);
      fs.copyFileSync(official, path.join(DATA, 'master_plan.json'));
      planUrl = 'data/master_plan.json';
      planKind = 'official';
      log('使用正式总图', official, '版本', plan.version);
    } catch (e) {
      warn('正式总图读不了，先用样例总图：', e.message);
      plan = sample;
    }
  } else {
    log('还没有正式总图，使用样例总图 public/data/_样例总图.json');
  }
  let scene;
  try {
    scene = sceneFromPlan(plan, { planUrl });
  } catch (e) {
    warn('按正式总图生成占位场景失败，改用样例总图：', e.message);
    scene = sceneFromPlan(sample, { planUrl: 'data/_样例总图.json' });
    planKind = 'sample';
  }
  writeJSON(path.join(DATA, '_样例场景.json'), scene);
  const real = path.join(DATA, 'scene.json');
  let sceneKind = exists(real) ? 'blender' : 'placeholder';
  if (exists(real)) { try { if (String(readJSON(real).contract || '').includes('v2')) sceneKind = 'v2'; } catch { /* 读不了按 blender 处理 */ } }
  log(sceneKind === 'v2' ? 'scene.json 是数据约定 v2 的分包版，网页按包加载' : sceneKind === 'blender' ? '发现 Blender 端的 scene.json，网页会优先读它' : '还没有 scene.json，网页读 _样例场景.json（体块占位）');
  return { plan, planKind, sceneKind, scene };
}

// ---------- 4. 效果图占位 ----------
function galleryPlaceholders() {
  fs.writeFileSync(path.join(DATA, '_hero_day.svg'), castleSVG({ time: 'day', uid: 'hd' }));
  fs.writeFileSync(path.join(DATA, '_hero_dusk.svg'), castleSVG({ time: 'dusk', uid: 'hk' }));
  log('首页插画兜底 2 张');
}

// ---------- 5. 设计说明书 ----------
function slug(s, used) {
  let base = String(s).trim().toLowerCase().replace(/<[^>]+>/g, '').replace(/[\s·、，。：:（）()【】[\]"'“”‘’!?！？/\\]+/g, '-').replace(/^-+|-+$/g, '') || 'sec';
  let id = base, i = 2;
  while (used.has(id)) id = `${base}-${i++}`;
  used.add(id);
  return id;
}
function buildDesignDoc() {
  const src = path.join(ROOT, '00-设计', '设计说明书.md');
  const outDir = path.join(DATA, 'content');
  const mediaDir = path.join(outDir, 'media');
  fs.rmSync(mediaDir, { recursive: true, force: true });
  mkdir(mediaDir);
  if (!exists(src)) {
    writeJSON(path.join(outDir, 'design.json'), { exists: false, html: '', toc: [], source: '00-设计/设计说明书.md' });
    log('设计说明书还没有，网页显示占位');
    return;
  }
  const extra = path.join(WEB, 'content', '安全补充.md');
  const md = fs.readFileSync(src, 'utf8') + (exists(extra) ? `\n${fs.readFileSync(extra, 'utf8')}` : '');
  if (exists(extra)) log('说明书安全一节接上 web/content/安全补充.md');
  const srcDir = path.dirname(src);
  const used = new Set();
  const toc = [];
  let mediaCount = 0;
  const copied = new Map();
  const marked = new Marked();
  marked.use({
    gfm: true,
    walkTokens(token) {
      if (token.type !== 'image' && !(token.type === 'html' && /<img/i.test(token.text))) return;
      const fix = (href) => {
        if (!href || /^(https?:|data:|\/\/)/i.test(href)) return href;
        const clean = decodeURIComponent(href.split('#')[0].split('?')[0]);
        const abs = path.resolve(srcDir, clean);
        if (!abs.startsWith(ROOT) || !exists(abs)) { warn('说明书里的图片找不到：', href); return href; }
        if (!copied.has(abs)) {
          const ext = path.extname(abs).toLowerCase();
          const name = `m${String(++mediaCount).padStart(3, '0')}${ext}`;
          fs.copyFileSync(abs, path.join(mediaDir, name));
          copied.set(abs, `data/content/media/${name}`);
        }
        return copied.get(abs);
      };
      if (token.type === 'image') token.href = fix(token.href);
      else token.text = token.text.replace(/(<img[^>]*\ssrc=")([^"]+)(")/gi, (m, a, h, c) => a + fix(h) + c);
    },
    renderer: {
      heading({ tokens, depth }) {
        const text = this.parser.parseInline(tokens);
        const plain = text.replace(/<[^>]+>/g, '');
        const id = slug(plain, used);
        if (depth <= 3) toc.push({ id, depth, text: plain });
        return `<h${depth} id="${id}">${text}</h${depth}>\n`;
      },
    },
  });
  const html = marked.parse(md);
  const title = (md.match(/^#\s+(.+)$/m) || [])[1] || '设计说明';
  writeJSON(path.join(outDir, 'design.json'), { exists: true, title, html, toc, source: '00-设计/设计说明书.md', built_at: new Date().toISOString(), media: mediaCount });
  log('设计说明书已转成网页，标题', title, '，图片', mediaCount, '张');
}

// ---------- 6. 平面图 ----------
function copyPlans() {
  const srcDir = path.join(ROOT, '00-设计', '平面图');
  const outDir = path.join(DATA, 'plans');
  fs.rmSync(outDir, { recursive: true, force: true });
  mkdir(outDir);
  const items = [];
  if (exists(srcDir)) {
    // 同名的图（如 一层.svg 和 一层.png）只留一份：SVG 优先（能无损放大）；按「总平面、一层、二层、三层、屋顶」排
    const pref = ['.svg', '.png', '.webp', '.jpg', '.jpeg'];
    const byBase = new Map();
    for (const f of fs.readdirSync(srcDir).filter((x) => /\.(svg|png|jpe?g|webp)$/i.test(x))) {
      const ext = path.extname(f).toLowerCase(), base = path.basename(f, path.extname(f));
      const cur = byBase.get(base);
      if (!cur || pref.indexOf(ext) < pref.indexOf(path.extname(cur).toLowerCase())) byBase.set(base, f);
    }
    const ORDER = ['总平面', '总图', '一层', '二层', '三层', '屋顶'];
    const rank = (f) => { const i = ORDER.findIndex((k) => f.includes(k)); return i < 0 ? 99 : i; };
    const files = [...byBase.values()].sort((a, b) => rank(a) - rank(b) || a.localeCompare(b, 'zh-CN', { numeric: true }));
    files.forEach((f, i) => {
      const ext = path.extname(f).toLowerCase();
      const safe = `plan_${String(i + 1).padStart(2, '0')}${ext}`;
      fs.copyFileSync(path.join(srcDir, f), path.join(outDir, safe));
      let title = path.basename(f, ext);
      if (ext === '.svg') {
        const t = fs.readFileSync(path.join(srcDir, f), 'utf8').match(/<title[^>]*>([^<]+)<\/title>/i);
        if (t) title = t[1].trim();
      }
      items.push({ name: f, title, url: `data/plans/${safe}`, bytes: fs.statSync(path.join(srcDir, f)).size });
    });
  }
  writeJSON(path.join(outDir, 'plans.json'), { exists: items.length > 0, items, source: '00-设计/平面图/' });
  log('平面图', items.length, '张');
}

// ---------- 7. 致谢 ----------
const pick = (o, keys) => { for (const k of keys) if (o && o[k] != null && o[k] !== '') return o[k]; return ''; };
function normItem(it, fallbackName) {
  if (!it || typeof it !== 'object') return null;
  let author = pick(it, ['author', 'authors', 'creator', 'artist', 'by', 'attribution']);
  if (Array.isArray(author)) author = author.join('、');
  else if (author && typeof author === 'object') author = Object.keys(author).join('、');
  return {
    name: String(pick(it, ['name_zh', 'name', 'title', 'id', 'asset', 'file']) || fallbackName || ''),
    author: String(author || ''),
    url: String(pick(it, ['source_url', 'url', 'source', 'link', 'page', 'homepage'])),
    license: String(pick(it, ['license', 'licence', 'license_id', 'licenseName'])),
    kind: String(pick(it, ['kind', 'type', 'category'])),
    used_for: String(pick(it, ['used_for', 'usage', 'use_zh', 'notes_zh', 'notes', 'where'])),
  };
}
function itemsFrom(json) {
  if (Array.isArray(json)) return json.map((x, i) => normItem(x, `#${i + 1}`));
  for (const k of ['items', 'assets', 'entries', 'materials', 'models', 'textures', 'hdris', 'list']) if (Array.isArray(json?.[k])) return json[k].map((x, i) => normItem(x, `#${i + 1}`));
  if (json && typeof json === 'object') return Object.entries(json).filter(([, v]) => v && typeof v === 'object' && !Array.isArray(v)).map(([k, v]) => normItem(v, k));
  return [];
}
function buildCredits() {
  const groups = [];
  const assetsDir = path.join(ROOT, 'assets');
  const files = [];
  if (exists(assetsDir)) for (const f of fs.readdirSync(assetsDir).sort()) if (/^manifest_.*\.json$/i.test(f)) files.push(path.join(assetsDir, f));
  const cat = path.join(assetsDir, 'materials', 'catalog.json');
  if (exists(cat)) files.push(cat);
  for (const f of files) {
    try {
      const items = itemsFrom(readJSON(f)).filter((x) => x && (x.name || x.url));
      groups.push({ title_zh: path.relative(ROOT, f), source_file: path.relative(ROOT, f), items });
    } catch (e) {
      warn('素材清单读不了：', f, e.message);
      groups.push({ title_zh: path.relative(ROOT, f), source_file: path.relative(ROOT, f), items: [], error: e.message });
    }
  }
  const web = readJSON(path.join(WEB, 'credits_web.json'));
  const ver = (p) => { try { return readJSON(path.join(NM, p, 'package.json')).version; } catch { return ''; } };
  const tools = [
    { name: 'Blender', version: '5.2.2', license: 'GPL-3.0（软件本身；用它做出的模型和图片不受限制）', url: 'https://www.blender.org/', used_for: '建模、材质、灯光、效果图和全景图渲染' },
    { name: 'three.js', version: ver('three'), license: 'MIT', url: 'https://threejs.org/', used_for: '网页三维显示' },
    { name: 'three-mesh-bvh', version: ver('three-mesh-bvh'), license: 'MIT', url: 'https://github.com/gkjohnson/three-mesh-bvh', used_for: '漫游时的碰撞检测' },
    { name: 'camera-controls', version: ver('camera-controls'), license: 'MIT', url: 'https://github.com/yomotsu/camera-controls', used_for: '平滑运镜' },
    { name: 'N8AO', version: ver('n8ao'), license: 'CC0-1.0', url: 'https://github.com/N8python/n8ao', used_for: '高画质下的环境光遮蔽' },
    { name: 'meshoptimizer 解码器', version: '随 three.js', license: 'MIT', url: 'https://github.com/zeux/meshoptimizer', used_for: '压缩模型解码' },
    { name: 'Basis Universal 转码器', version: '随 three.js', license: 'Apache-2.0', url: 'https://github.com/BinomialLLC/basis_universal', used_for: 'KTX2 压缩贴图解码' },
    { name: 'Draco 解码器', version: '随 three.js', license: 'Apache-2.0', url: 'https://github.com/google/draco', used_for: 'Draco 压缩模型解码（备用）' },
    { name: 'Vite', version: ver('vite'), license: 'MIT', url: 'https://vite.dev/', used_for: '网页打包' },
    { name: 'marked', version: ver('marked'), license: 'MIT', url: 'https://marked.js.org/', used_for: '设计说明书转网页' },
  ];
  writeJSON(path.join(DATA, 'credits.json'), {
    built_at: new Date().toISOString(),
    asset_groups: groups,
    web_groups: web.groups || [],
    tools,
    notes_zh: web.notes_zh || '',
  });
  log('致谢：素材清单', groups.length, '份，网页自带素材', (web.groups || []).reduce((s, g) => s + g.items.length, 0), '项');
}

// ---------- 7. 权限 ----------
// 只改自己写的目录；别家的（models、tex、tour、lm、lightmaps）只查不改，postbuild 会报
function fixModes() {
  const mine = ['libs', 'media', 'robots.txt', 'data/plans', 'data/content', 'data/anim'].map((p) => path.join(PUB, p));
  for (const f of fs.readdirSync(DATA)) if (/\.(json|svg)$/.test(f)) mine.push(path.join(DATA, f));
  let n = 0;
  const walk = (p) => {
    if (!exists(p)) return;
    const st = fs.statSync(p);
    if (st.isDirectory()) { if ((st.mode & 0o777) !== 0o755) { fs.chmodSync(p, 0o755); n++; } for (const c of fs.readdirSync(p)) walk(path.join(p, c)); }
    else if ((st.mode & 0o777) !== 0o644) { fs.chmodSync(p, 0o644); n++; }
  };
  mine.forEach(walk);
  log('权限：改了', n, '个文件或目录（文件 644、目录 755）');
}

// ---------- 8. 显示的字对上实物（只改网页这一层，00-设计、导览、media-plan 的源头不动） ----------
// 改动：喷泉顶饰从小天使改成了四条镀金海豚
const WORDING = [['顶上金色小天使', '顶上四条镀金海豚'], ['最上面是小天使', '最上面是四条镀金海豚']];
function fixWording() {
  let n = 0;
  for (const f of ['master_plan.json', 'media.json', 'content/design.json']) {
    const p = path.join(DATA, f);
    if (!exists(p)) continue;
    const old = fs.readFileSync(p, 'utf8');
    let t = old;
    for (const [a, b] of WORDING) { n += t.split(a).length - 1; t = t.replaceAll(a, b); }
    if (t.includes('小天使')) throw new Error(`${f} 里还有「小天使」，要在 WORDING 里补一条`);
    JSON.parse(t);
    if (t !== old) fs.writeFileSync(p, t);
  }
  log('喷泉顶饰的字改成四条镀金海豚', n, '处');
}

// ---------- 主流程 ----------
mkdir(DATA);
copyDecoders();
const { planKind, sceneKind, scene } = preparePlanAndScene();
galleryPlaceholders(scene);
buildDesignDoc();
copyPlans();
fixWording();
fixModes();
writeJSON(path.join(DATA, 'build-info.json'), {
  built_at: new Date().toISOString(),
  plan: planKind,
  scene: sceneKind,
  three: (() => { try { return readJSON(path.join(NM, 'three', 'package.json')).version; } catch { return ''; } })(),
});
log('完成');
