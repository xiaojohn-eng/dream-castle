// 上线时最后一步（出哪间表.mjs 会叫它）：
//   一、给 play.html 加「先打招呼」：网页一到，就把开门页、小人小图一起要了；代码的名单也写在网页里，小人图到齐、能挑人了，开门页喊一声 castle码()，十来件一起开口，不再一件带出一件（省两三趟来回）
//   二、出一份只留游戏用得着的总表 data/models/总.<档>.<号>.json，名字记进段表。整份的 data/scene.json 不动
//   二又、哪间表、解图小工具（libs/basis 两件）各抄一份名字带号的，放进「存一年」的夹；段表直接写在网页里。第二回来只问网页这一声
//   三、给 出哪间表.mjs 算「光先」：电脑的光照图先用手机那张。只挑两档亮度的数差不到 2% 的：到屏幕上最多差一级半（满分 255），换的时候看不出变亮变暗
//   四、首页 index.html 末尾加几行：首页自己的东西都到了、闲下来，再悄悄把能跑以前要的都取来存着（开门页、代码、脚下的地、全园简样，约 1.8 MB）。点「进城堡玩」时大半不用再下
//   node 先招呼.mjs <网页根> [--核]。可以重跑，结果一样
import fs from 'node:fs'; import path from 'node:path'; import crypto from 'node:crypto';
const 头 = '<!--先打招呼-->', 尾 = '<!--/先打招呼-->', sha8 = (s) => crypto.createHash('sha256').update(s).digest('hex').slice(0, 8);
/** 总表瘦身：别的档的名字、上线自己记的账、看房页才用的，都不带 */
export function 瘦(s, 档) {
  const 不带 = new Set(['textures_shared', 'pois', 'cameras', 'notes_zh', 'packages_note_zh', 'lightmaps_note_zh', 'sources']), 件不带 = new Set(['uses_tex_by_tier', 'uses_tex', 'files_unlit', 'sha8', 'gz_with_tex', 'verdict', 'tris', 'budget_mb_note_zh', 'lm_package', 'budget_mb', 'budget_waiver_zh', 'budget_note_zh', 'area_m2', 'mesh_glb', 'inputs_sha8', 'px', 'src_px', 'over_budget', 'part_zh', 'mesh_extras_zh', 'layers', 'color_space']), o = {};
  const 件 = (p) => { const q = {}; for (const [k, v] of Object.entries(p)) { if (件不带.has(k)) continue; if (v && typeof v === 'object' && !Array.isArray(v) && (k === 'files' || k === 'bytes' || k === 'gz_bytes')) q[k] = v[档] !== undefined ? { [档]: v[档] } : v; else q[k] = k === 'lamp' && v ? 件(v) : v; } return q; };
  for (const [k, v] of Object.entries(s)) if (!不带.has(k)) o[k] = k === 'packages' || k === 'lightmaps' ? v.map(件) : v; return o;
}
/** 电脑的光照图，哪几张可以先用手机那张：{细的名: [粗的名, 几字节]} */
export function 光先(root, s) { const o1 = {}, 名 = (x) => x.split('/').pop(), 大 = (v) => (fs.existsSync(path.join(root, v)) ? fs.statSync(path.join(root, v)).size : 0); let 省 = 0; for (const l of s.lightmaps || []) for (const o of [l, l.lamp]) { const a = o?.files?.d, b = o?.files?.m; if (!a || !b || a === b || !(o.intensity > 0) || Math.abs((o.intensity_m ?? o.intensity) / o.intensity - 1) > 0.02) continue; const x = 大(a), y = 大(b); if (y && x > y * 2 && x - y > 20000) { o1[名(a)] = [名(b), y]; 省 += x - y; } } return [o1, 省]; }
/** play.html 头一批要哪几件：入口 → 开门页 → 游戏 → 它们连着的 */
function 要哪几件(root, h) {
  const A = path.join(root, 'assets'), 有 = fs.readdirSync(A), 读 = (n) => fs.readFileSync(path.join(A, n), 'utf8'), 口 = /<script type="module"[^>]*src="\.\/assets\/([^"]+)"/.exec(h)?.[1]; if (!口) throw new Error('play.html 里没找到入口');
  const 深 = (n, S) => { if (S.has(n) || !有.includes(n)) return S; S.add(n); for (const m of 读(n).matchAll(/(?:from|import)\s*["'`]\.\/([^"'`]+\.js)["'`]/g)) 深(m[1], S); return S; }; // 只跟写死的 import，点了才下的不算
  const 带 = (n) => [...读(n).matchAll(/["'`]\.\/([^"'`$]+\.(?:js|css))["'`]/g)].map((m) => m[1]).filter((x) => 有.includes(x)), 页 = 带(口).find((x) => /^page-.*\.js$/.test(x)); if (!页) throw new Error('没找到开门页的代码'); const 次 = 带(页), 游 = 次.find((x) => /^游戏-.*\.js$/.test(x)); if (!游) throw new Error('没找到游戏的代码');
  const 先 = [...深(页, new Set())].filter((x) => x !== 口), S = new Set(); for (const x of 次) if (/^(游戏|分片地|正在盖|等一等|碰撞)-.*\.js$/.test(x)) 深(x, S); for (const x of 有) if (/^草坪图-.*\.js$/.test(x)) S.add(x); /* 开场要等这张图才开门，跟着代码一起要，别等到最后才想起它 */ for (const x of [...先, 口]) S.delete(x);
  const 晚 = [...new Set(带(游).filter((x) => /^玩法们-/.test(x)))]; // 飘下来的时候才要的那件
  return { 晚, 先, 页样: 带(口).filter((x) => /^page-.*\.css$/.test(x)), 游样: 次.filter((x) => /^游戏-.*\.css$/.test(x)), 码: [...S], 图: ['designer', 'sister', 'dad', 'mom', 'waigong', 'waipo', 'yeye', 'nainai'].map((p) => ['avif', 'webp'].map((k) => 有.find((x) => new RegExp(`^${p}-s-[0-9a-f]{8}\\.${k}$`).test(x))).find(Boolean) /* 有新图就招呼新图；写明是 avif，认不得的浏览器自己会跳过 */).filter(Boolean) };
}
/** 代码什么时候开口：平时等开门页喊（图到齐了）；不用挑人的（直接进、半小时里回来的）一打开就要。只用老写法，旧浏览器也读得懂 */
const 码段 = (L) => `<script>(function(L){var on=0,q=location.search,s=null,m=/[?&]room=([^&]+)/.exec(q);function go(){if(on)return;on=1;for(var i=0;i<L.length;i++){var l=document.createElement('link');l.rel='modulepreload';l.crossOrigin='';l.href='./assets/'+L[i];document.head.appendChild(l)}}window.castle码=go;try{s=JSON.parse(localStorage.getItem('castle-房')||'null')}catch(e){}if(/[?&](solo=1|room=new|at=|play=|open=0)/.test(q)||(s&&s.p&&Date.now()-s.at<18e5&&(!m||m[1].toUpperCase()===s.code)))go()})(${JSON.stringify(L)})</script>`;
export function 招呼(root, 核 = false) {
  let bad = 0; const f = path.join(root, 'play.html'), 段 = path.join(root, 'data/段表.json'), 不对 = (t) => { bad++; console.error('✗', t); }, 在 = (n) => path.join(root, n); let 表 = null;
  if (fs.existsSync(段)) { // 名字带号的，服务器让浏览器存一年：第二回来一声都不用问
    const T = JSON.parse(fs.readFileSync(段)), s = JSON.parse(fs.readFileSync(在('data/scene.json'))), 总 = {}, 间 = {}, 库 = {}, 要 = new Map(), 大 = [];
    for (const 档 of ['m', 'd']) { const b = Buffer.from(JSON.stringify(瘦(s, 档))); 总[档] = `data/models/总.${档}.${sha8(b)}.json`; 要.set(总[档], b); 大.push(Math.round(b.length / 1000)); const q = 在(`data/哪间.${档}.json`); if (fs.existsSync(q)) { const c = fs.readFileSync(q); 间[档] = `data/models/哪间.${档}.${sha8(c)}.json`; 要.set(间[档], c); } }
    for (const n of ['basis_transcoder.js', 'basis_transcoder.wasm']) { const q = 在(`libs/basis/${n}`); if (!fs.existsSync(q)) continue; const c = fs.readFileSync(q); 库[n] = `assets/解图-${n.replace('.', `-${sha8(c)}.`)}`; /* 名字前头加「解图」：assets 里本来就有三维库自己带的 basis_transcoder-*，那两件不归我，不能碰 */ 要.set(库[n], c); }
    for (const [d, 样] of [['data/models', /^(总|哪间)\.[md]\.[0-9a-f]{8}\.json$/], ['assets', /^解图-basis_transcoder-[0-9a-f]{8}\.(js|wasm)$/]]) for (const n of fs.existsSync(在(d)) ? fs.readdirSync(在(d)) : []) if (样.test(n) && !要.has(`${d}/${n}`)) { if (核) 不对(`多出一份旧的：${d}/${n}`); else fs.rmSync(在(`${d}/${n}`)); }
    for (const [n, b] of 要) if (核) { if (!fs.existsSync(在(n)) || !fs.readFileSync(在(n)).equals(b)) 不对(`${n} 对不上：要重出`); } else fs.writeFileSync(在(n), b);
    表 = { ...T, 总, 间, 库 }; if (核) { if (JSON.stringify(T) !== JSON.stringify(表)) 不对('段表里记的名字对不上：要重出'); } else fs.writeFileSync(段, JSON.stringify(表)); console.log(`小总表：手机 ${大[0]} KB、电脑 ${大[1]} KB（没压）；名字带号的 ${要.size} 件`);
  }
  if (fs.existsSync(f)) {
    const 原 = fs.readFileSync(f, 'utf8'), 净 = 原.replace(new RegExp(`\\s*${头}[\\s\\S]*?${尾}`), ''), q = 要哪几件(root, 净), u = (n) => `./assets/${n}`;
    const L = [...q.页样.map((n) => `<link rel="preload" as="style" crossorigin href="${u(n)}">`), ...q.先.map((n) => `<link rel="modulepreload" crossorigin href="${u(n)}" fetchpriority="high">`), ...q.图.map((n) => `<link rel="preload" as="image"${/\.avif$/.test(n) ? ' type="image/avif"' : ''} href="${u(n)}" fetchpriority="high">`), 码段(q.码), ...(表 ? [`<script type="application/json" id="k-段表">${JSON.stringify(表).replace(/</g, '\\u003c')}</script>`] : [])];
    const 新 = 净.replace(/(\s*)<script type="module"/, (m, a) => `${a}${头}${L.join('')}${尾}${a}<script type="module"`); if (新 === 净) throw new Error('play.html 里没处放'); if (核) { if (新 !== 原) 不对('play.html 的「先打招呼」和现在的代码对不上：要重出'); } else fs.writeFileSync(f, 新); console.log(`先打招呼：${q.先.length + q.页样.length} 件开门页、${q.图.length} 张小图、${q.码.length} 件代码${表 ? '，段表写在网页里' : ''}`);
  }
  const 首 = 在('index.html'); if (fs.existsSync(f) && fs.existsSync(首)) {
    const 原 = fs.readFileSync(首, 'utf8'), a = '<!--先取开门页-->', b = '<!--/先取开门页-->', 净 = 原.replace(new RegExp(`\\s*${a}[\\s\\S]*?${b}`), ''), q = 要哪几件(root, fs.readFileSync(f, 'utf8').replace(new RegExp(`\\s*${头}[\\s\\S]*?${尾}`), ''));
    const 夹 = (d) => (fs.existsSync(在(d)) ? fs.readdirSync(在(d)) : []), 挑 = (样) => 夹('assets').filter((x) => 样.test(x)).map((x) => `assets/${x}`), 分段 = (n) => (n ? (表?.件?.[n] ? Array.from({ length: 表.件[n][2] }, (_, i) => `${n}.${i}.seg`) : [n]) : []), 坐 = 表 ? JSON.parse(fs.readFileSync(在('data/scene.json'))).anim?.coaster?.file : null;
    const A = [...q.页样, ...q.先, ...q.图, ...q.码, ...q.游样].map((n) => `assets/${n}`), 末 = q.晚.map((n) => `assets/${n}`), 数 = (档) => (表 ? [...挑(/^world-col-[0-9a-f]{8}\.json$/), ...挑(/^片-落地-[0-9a-f]{8}\.bin$/), 表.总?.[档], ...分段(表.先?.[档]), ...挑(/^(动作-先|图纸)-[0-9a-f]{8}\.(glb|json)$/), 坐, ...挑(/^(sky-day|grass)\.m-[0-9a-f]{8}\.webp$/), 表.间?.[档]].filter((n) => n && fs.existsSync(在(n))) : []);
    /* 名单里的次序：开门页、小图 → 代码 → 脚下的地、全园简样这些 → 玩法。都是名字带号、存一年的件 */
    const 段码 = `<script>/* 首页的东西都到了、闲下来，才悄悄取「进城堡玩」那一页能跑以前要的，四件四件来，点过去就接着用。省流量的不取 */(function(A,D,Z){var on=0,d=document,u=navigator.userAgent;function run(L){var i=0,l=d.createElement('link'),P=l.relList&&l.relList.supports&&l.relList.supports('prefetch');function n(){if(i>=L.length||d.hidden)return;var h='./'+L[i++];if(!P){fetch(h,{priority:'low'}).then(function(r){return r.arrayBuffer()}).catch(function(){}).then(n);return}var k=d.createElement('link');k.rel='prefetch';k.href=h;k.onload=k.onerror=n;d.head.appendChild(k)}n();n();n();n();d.addEventListener('visibilitychange',function(){if(!d.hidden){n();n()}})}function go(){var c=navigator.connection;if(on||(c&&c.saveData)||/^#\\/[a-z]/i.test(location.hash))return;on=1;var m=matchMedia('(pointer: coarse)').matches||/Android|iPhone|iPad|Mobile/i.test(u)||(/Macintosh/.test(u)&&navigator.maxTouchPoints>1);run(A.concat(D[m?'m':'d'],Z))}addEventListener('load',function(){setTimeout(go,600)})})(${JSON.stringify(A)},${JSON.stringify({ m: 数('m'), d: 数('d') })},${JSON.stringify(末)})</script>`;
    const 新 = 净.replace(/(\s*)<\/body>/, (m, k) => `${k}${a}${段码}${b}${k}</body>`); if (新 === 净) throw new Error('index.html 里没处放'); if (核) { if (新 !== 原) 不对('index.html 的「先取开门页」和现在的代码对不上：要重出'); } else fs.writeFileSync(首, 新); console.log(`首页先取：开门页和代码 ${A.length + 末.length} 件，地和样子 手机 ${数('m').length} 件、电脑 ${数('d').length} 件`);
  }
  return bad;
}
if (process.argv[1] && path.basename(process.argv[1]) === '先招呼.mjs') { const a = process.argv.slice(2), root = a.find((x) => !x.startsWith('--')); if (!root) { console.error('用法：node 先招呼.mjs <网页根> [--核]'); process.exit(2); } process.exit(招呼(root, a.includes('--核')) ? 1 : 0); }
