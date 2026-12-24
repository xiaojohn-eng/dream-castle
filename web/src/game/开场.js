// 开场：图纸涂成城堡 → 选小人 → 叫家里人来 → 举着图纸飘下来 → 追三颗铅笔星星，学会跑、学会跳进喷泉。
// 接法（底座加）：import { openMod } from './开场.js';  构造最后一句：this.mods.unshift(openMod(this));   要排第一个，在 net 前面。
// 自测不想看开场：地址加 open=0。带 at= 或 solo=1 的也自动跳过，和以前一样。
import * as THREE from 'three';
import './开场.css';
import { ERR, ERR_ZH, MAXP, NAME_A, NAME_B, nameOf, cleanCode } from './网规.js';
import { PEOPLE } from './人物.js';
import { S } from './身体.js';
import SIZE from './数据/先后/人物表.json';
import { footing } from './联网/记性.js';
import { SHUT, ASKED } from './联网/锁门.js';

// 换图只改这一处：八个人、城堡、字体都在这个文件夹。真小人出了图，用同样的名字盖掉（designer.webp、designer-s.webp……），代码不用动。
import { 小图, 摆, 摆全 } from './小图.js'; // 小图（-s 那九张）都从那边拿，和开门页同一份
const FILES = import.meta.glob('./数据/开场/*.{webp,woff}', { query: '?url', import: 'default', eager: true });
const PIC = Object.fromEntries(Object.entries(FILES).map(([k, v]) => [k.split('/').pop(), v]));
// 图有多高（米，从骨架数据读，人改高矮这里自己跟着变）、披肩的颜色、嗓音、拿手小东西。人是「童话城堡小人」，没有帽子
const TALL = (zh) => SIZE.rigs?.[SIZE.people?.[zh]?.rig]?.height || 1.1;
const LOOKS = Object.fromEntries(Object.entries({ designer: ['#8fc054', '小孩', '黄铅笔'], sister: ['#ff8fa6', '小孩', '胡萝卜包'], dad: ['#7f9be0', '爸爸', '小木槌'], mom: ['#bba4ea', '妈妈', '毛线篮'], waigong: ['#e0735a', '外公', '折扇'], waipo: ['#56c2bd', '外婆', '荷叶包'], yeye: ['#e8bb45', '爷爷', '望远镜'], nainai: ['#ff9f57', '奶奶', '小水壶'] }).map(([en, v]) => [en, [TALL(PEOPLE.find((p) => p[0] === en)[1]), ...v]]));
const ROWS = [['yeye', 'dad', 'mom', 'waigong'], ['nainai', 'designer', 'sister', 'waipo']]; // 站成两排：高的在后，矮的在前
const NO = Object.fromEntries(PEOPLE.map(([en], i) => [en, i]));
const SELF = 'castle-我', DONE = 'castle-开场'; // 前一个是 一起玩.js 存的，名字要和那边一样
const SKY = 12, FALL = 3.2, START = [0, 66]; // 从多高飘下来、飘几秒、落在哪
const STARS = [[0, 63.5], [0, 61], [0, 58.5], [0, 53.3], [2.91, 53.02]]; // 前三颗在路上；第四颗在水池里；第五颗指着水底最近的一盏灯
const POOL = [0, 46, 8.5]; // 喷泉池：中心、半径
const NOTE = [1, 1.122, 1.26, 1.498, 1.888];

const read = (s, k) => { try { return JSON.parse(s.getItem(k) || 'null'); } catch { return null; } };
const write = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* 存不了就算了 */ } };
const until = (f, ms) => new Promise((ok) => { const t0 = performance.now(), id = setInterval(() => { const v = f(); if (v || performance.now() - t0 > ms) { clearInterval(id); ok(v); } }, 50); });
const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), rnd = (n) => Math.floor(Math.random() * n);

// ---------- 白线画的城堡：照首页那张效果图量的位置（1920 × 1080），所以涂上颜色正好对得上。直接写在代码里，不用等下载 ----------
function castleLines() {
  const L = [], p = (d, c = '') => L.push(`<path pathLength="1" class="${c}" style="--i:${L.length}" d="${d}"/>`);
  const win = (x, y, w, h, arch) => p(`M${x - w / 2} ${y + h}V${y + (arch ? w / 2 : 0)}${arch ? `A${w / 2} ${w / 2} 0 0 1 ${x + w / 2} ${y + w / 2}` : `H${x + w / 2}`}V${y + h}ZM${x} ${y}V${y + h}M${x - w / 2} ${y + h * 0.36}h${w}M${x - w / 2} ${y + h * 0.68}h${w}`, 'f');
  const puff = (cx, cy, rx, ry, n, a0 = 0, a1 = Math.PI * 2) => { let d = ''; for (let i = 0; i <= n; i++) { const a = a0 + ((a1 - a0) * i) / n, x = cx + Math.cos(a) * rx, y = cy + Math.sin(a) * ry, r = (Math.hypot(rx, ry) * (a1 - a0)) / n / 2.1; d += i ? `A${r.toFixed(0)} ${r.toFixed(0)} 0 0 1 ${x.toFixed(0)} ${y.toFixed(0)}` : `M${x.toFixed(0)} ${y.toFixed(0)}`; } p(d, 't'); };
  const half = () => { // 左半边；右半边照着镜子翻
    p('M315 520V798M490 520V798M308 500h194v20h-194ZM318 500L406 330L496 500M406 330V303l15 5l-15 6'); p('M406 332L366 500M406 332L442 500M315 610h175M315 690h175', 'f');
    for (const [y, h, a] of [[538, 44, 1], [615, 57], [722, 63]]) for (const [x, w] of [[340, 14], [403, 21], [467, 14]]) win(x, y, w, h, a);
    p('M490 583H852M490 685H852M490 798H852'); p('M492 582L552 455L648 582M648 582L695 522H852'); p('M518 520V402h30v62M720 533V402h28v131M586 490v-32h24v44M522 402v-9h7v9M537 402v-9h7v9M724 402v-9h7v9M738 402v-9h7v9');
    for (const x of [537, 746]) { p(`M${x - 24} 561L${x} 540L${x + 24} 561ZM${x - 17} 561v22M${x + 17} 561v22`); win(x, 563, 18, 20, 1); }
    for (const x of [537, 641, 746, 830]) { win(x, 614, 36, 70); win(x, 723, 36, 70); p(`M${x - 24} 608h48M${x - 24} 716h48`, 'f'); }
    p('M838 345h43v135l-8 20h-26l-9 -20ZM834 345L859 285L885 345ZM859 285v-20'); p('M852 500V798');
    p('M846 858L700 940M700 940H648M575 940H0M575 893H0M846 848H812L648 893'); p('M575 880h73v65h-73ZM590 880v-38h44v38M584 842h56l-8 -18h-40ZM604 800v-58M596 742a8 8 0 1 1 1 0M611 742a8 8 0 1 1 1 0');
    p('M0 950H500L240 1080M0 1010H330', 'f');
    puff(110, 610, 125, 105, 13); p('M96 716V786M128 716V786', 't'); puff(285, 690, 42, 70, 9); p('M285 760v28', 't'); puff(60, 150, 190, 210, 12, -1.2, 1.7);
    for (let i = 0; i < 26; i++) { const x = 20 + i * 31 + (i % 3) * 5, y = 818 + (i % 4) * 17; if (x < 690) p(`M${x} ${y}a6 6 0 1 1 9 -5a6 6 0 1 1 4 9a6 6 0 1 1 -13 -4`, 'f'); }
  };
  half(); const l = L.splice(0).join('');
  p('M881 367V357h12v10h17v-10h15v10h17v-10h15v10h17v-10h15v10h17v-10h15v10h19V490M881 367V490M872 390h178v13h-178'); p('M927 519a33 33 0 1 0 66 0a33 33 0 1 0 -66 0M938 519a22 22 0 1 0 44 0a22 22 0 1 0 -44 0M960 519v-15M960 519l10 6'); win(909, 506, 22, 38); win(1011, 506, 22, 38);
  p('M697 798Q960 822 1223 798M697 798l12 40Q960 868 1211 838L1223 798'); p('M775 757Q960 775 1147 757l-9 40M775 757l9 40M838 722Q960 736 1085 722l-8 34M838 722l8 34'); p('M935 726Q950 700 938 655M986 726Q972 700 984 655M898 630Q960 646 1022 630Q1006 654 984 656H938Q914 654 898 630ZM898 630Q960 616 1022 630'); p('M950 620Q936 590 956 566L948 552h26l-9 14Q986 590 972 620');
  p('M905 640Q880 660 872 716M1016 640Q1040 660 1048 716M850 726Q812 732 800 752M1072 726Q1108 732 1120 752M782 762Q740 764 724 792M1140 762Q1180 764 1196 792', 'f');
  puff(610, 130, 230, 80, 11, 2.6, 6.8); puff(1220, 110, 260, 90, 11, 2.7, 6.7); puff(1500, 285, 150, 60, 9, 2.8, 6.6);
  return `<svg viewBox="0 0 1920 1080" preserveAspectRatio="none" aria-hidden="true"><g>${l}</g><g transform="translate(1921 0) scale(-1 1)">${l}</g><g>${L.join('')}</g><g class="n"><path d="M315 1000H1606M315 984v32M1606 984v32"/><text x="960" y="986">48 米</text><text x="960" y="905">大喷泉</text><text x="250" y="872">好多好多花</text><text x="1670" y="872">好多好多花</text></g></svg>`;
}
const HAND = '<svg class="k-hand" viewBox="0 0 64 72" aria-hidden="true"><path d="M20 40V14a8 8 0 0 1 16 0v18l14 4q8 3 7 12l-3 12H22L8 44q-4-7 2-10 5-2 10 6Z" fill="#fff4de" stroke="#7a5a3a" stroke-width="3" stroke-linejoin="round"/><rect x="19" y="58" width="37" height="12" rx="6" fill="#ffd06a" stroke="#7a5a3a" stroke-width="3"/></svg>';
const PEN = '<svg class="k-pen" viewBox="0 0 60 200" aria-hidden="true"><path d="M30 198L8 150V36h44v114Z" fill="#f0cf9e"/><path d="M8 148l11-12 11 12 11-12 11 12V36H8Z" fill="#f7bb27"/><path d="M22 141V36h16v105l-8 7Z" fill="#ffd45e"/><path d="M30 198l-7-16h14Z" fill="#4a4038"/><path d="M8 22h44v16H8Z" fill="#c9ced6"/><path d="M8 22V12Q8 2 30 2t22 10v10Z" fill="#ff9c9d"/></svg>';
const btn = (c, t) => `<button type="button" class="k-btn ${c}"><i></i><span>${t}</span></button>`;

/** 图纸：三张用同一个画法——降落伞的贴图 */
function sheetTexture() {
  const c = document.createElement('canvas'); c.width = 512; c.height = 336; const x = c.getContext('2d'); x.fillStyle = '#2f66ab'; x.fillRect(0, 0, 512, 336); x.strokeStyle = 'rgba(255,255,255,.2)'; for (let i = 0; i < 512; i += 32) { x.beginPath(); x.moveTo(i, 0); x.lineTo(i, 336); x.moveTo(0, i); x.lineTo(512, i); x.stroke(); }
  x.strokeStyle = '#fff'; x.lineWidth = 6; x.lineJoin = 'round'; x.strokeRect(9, 9, 494, 318); x.lineWidth = 5; x.stroke(new Path2D('M96 280V170h64v110M352 280V170h64v110M88 170l40-78 40 78ZM344 170l40-78 40 78ZM160 206h192M160 280h192M212 206v-92h16v14h18v-14h20v14h18v-14h16v92M236 280v-34a20 20 0 0 1 40 0v34M60 280h392'));
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; return t;
}
/** 一张当降落伞的图纸，中间鼓起来，两边有绳子 */
function makeSheet(tex) {
  const g = new THREE.PlaneGeometry(2.1, 1.38, 14, 4), a = g.attributes.position; for (let i = 0; i < a.count; i++) { const x = a.getX(i), y = a.getY(i); a.setZ(i, 0.42 - x * x * 0.42 - y * y * 0.3); } g.rotateX(-Math.PI / 2); g.computeVertexNormals();
  const o = new THREE.Group(), m = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ map: tex, side: THREE.DoubleSide, toneMapped: false })), hy = -0.95, q = []; for (const sx of [-1, 1]) for (const sz of [-0.62, 0.62]) q.push(sx * 1.03, -0.12, sz, sx * 0.3, hy, 0.08);
  const l = new THREE.LineSegments(new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(q, 3)), new THREE.LineBasicMaterial({ color: 0xfff4de })); m.castShadow = true; o.add(m, l); o.traverse((x) => { x.frustumCulled = false; }); o.kill = () => { o.removeFromParent(); g.dispose(); m.material.dispose(); l.geometry.dispose(); l.material.dispose(); }; return o;
}
function starShape() { const s = new THREE.Shape(); for (let i = 0; i < 10; i++) { const a = (i * Math.PI) / 5 + Math.PI / 2, r = i % 2 ? 0.17 : 0.34; s[i ? 'lineTo' : 'moveTo'](Math.cos(a) * r, Math.sin(a) * r); } s.closePath(); const g = new THREE.ExtrudeGeometry(s, { depth: 0.09, bevelEnabled: true, bevelSize: 0.05, bevelThickness: 0.05, bevelSegments: 3 }); g.translate(0, 0, -0.045); return g; }

export function openMod(game) {
  const P = game.params; if (P.open === '0' || P.at || P.solo === '1' || P.room === 'new' || P.play) return {};
  const link = cleanCode(P.room), by = +(location.hash.match(/[&?]by=([0-7])/)?.[1] ?? -1); game.net.home = true; const back = link ? game.net.recall?.(link) : game.net.lastRoom?.(), code = link || back?.code || null; // back：这台设备 30 分钟内来过这间房，记着是谁、站在哪。网址没带房号，就回记着的那间
  return new Opening(game, code, by, back, !link && !!code);
}

class Opening {
  constructor(g, code, by, back, auto) {
    Object.assign(this, { g, code, by, back, auto, want: 0, shown: 0, ready: false, t0: performance.now(), page: '', hold: true, sheets: new Map(), stars: [], step5: 0, t: 0 });
    const me = read(localStorage, SELF) || {}; this.who = PEOPLE[me.c] ? me.c : -1; this.name = [me.a ?? rnd(NAME_A.length), me.b ?? rnd(NAME_B.length)]; if (PEOPLE[back?.look?.[0]]) { this.who = back.look[0]; this.name = [back.look[1], back.look[2]]; } else this.back = null; this.coarse = matchMedia('(pointer: coarse)').matches;
    const h = g.hud, load = h.load.bind(h), ready = h.ready.bind(h), title = h.q('.g-load h1')?.textContent || '梦想城堡'; h.load = (f, t) => { load(f, t); this.want = Math.max(this.want, f); }; h.ready = () => { ready(); this.want = 1; this.ready = true; };
    const 字 = () => (globalThis.__先后 && (!globalThis.__先后.好了 || globalThis.__先后.等玩) ? setTimeout(字, 250) : new FontFace('k-hei', `url("${PIC['kuaile.woff']}")`).load().then((f) => document.fonts.add(f)).catch(() => {})); if (PIC['kuaile.woff']) 字(); /* 圆圆的字：和大图一样，城堡好了再下 */
    g.root.classList.add('k-on'); this.build(title); this.go('paint'); this.loop = this.loop.bind(this); this.raf = requestAnimationFrame(this.loop); this.flow();
  }
  build(title) {
    const el = (this.el = document.createElement('div')); el.className = 'k-open'; const small = this.coarse && Math.max(innerWidth, innerHeight) < 1000 ? '-s' : '';
    const kid = (en) => `<button type="button" class="k-kid" data-who="${en}" style="--h:${LOOKS[en][0] / 1.5}" aria-label="${PEOPLE[NO[en]][1]}"><img data-小="${en}" alt="" draggable="false"><b>${PEOPLE[NO[en]][1]}</b></button>`;
    el.innerHTML = `<div class="k-stage">${castleLines()}<canvas></canvas><img class="k-full" src="${small ? 小图('castle') : PIC['castle.webp']}" alt="" draggable="false">${PEN}</div><div class="k-veil"></div>
<div class="k-head"><h1>${title}</h1><p class="k-say"></p></div><div class="k-bar"><i></i><b>0%</b></div>
<section class="k-pick"><h2>你想当谁？</h2><div class="k-hero"><div class="k-spot"></div><img alt="" draggable="false"><em>嗨！</em></div><div class="k-card"><b></b><button type="button" class="k-dice"><span></span><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 9a8 8 0 0 1 14-1M19 3v5h-5M19 15a8 8 0 0 1-14 1M5 21v-5h5" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/></svg></button></div><div class="k-rows">${ROWS.map((r) => `<div>${r.map(kid).join('')}</div>`).join('')}${HAND}</div>${btn('k-go', '')}</section>
<section class="k-call"><button type="button" class="k-big k-fam"><div></div><b>叫家里人来</b><small></small></button><button type="button" class="k-big k-solo"><div></div><b>我先自己玩</b></button></section>
<section class="k-err"><div class="k-note"><div class="k-heads"></div><b></b><div class="k-acts"></div></div></section>`;
    this.q = (s) => el.querySelector(s); this.g.root.append(el); this.摆好 = 摆全(el);
    this.cv = this.q('canvas'); this.cv.width = small ? 1120 : 1600; this.cv.height = small ? 630 : 900; this.cx = this.cv.getContext('2d'); this.full = this.q('.k-full'); this.pen = this.q('.k-pen'); this.full.decode().then(() => { this.ink = this.cx.createPattern(this.full, 'repeat'); this.ink.setTransform(new DOMMatrix().scale(this.cv.width / this.full.naturalWidth)); }).catch(() => {});
    this.relay = () => { this.lay = null; }; addEventListener('resize', this.relay);
    for (const b of el.querySelectorAll('.k-kid')) b.onclick = () => this.pick(b.dataset.who); this.q('.k-dice').onclick = () => { this.name = [rnd(NAME_A.length), rnd(NAME_B.length)]; this.paintName(); this.snd('点按'); }; this.q('.k-go').onclick = () => { this.snd('选中'); this.took?.(); }; this.q('.k-solo').onclick = () => { this.snd('选中'); this.chose?.('solo'); }; this.q('.k-fam').onclick = () => this.invite();
    if (this.who >= 0) this.pick(PEOPLE[this.who][0], true);
  }
  // ---------- 一页一页走 ----------
  go(p) { this.page = p; this.el.dataset.page = p; if (p === 'call') { const h = PEOPLE[this.who][0]; this.q('.k-fam div').innerHTML = ROWS.flat().filter((x) => x !== h).map((x) => `<img data-小="${x}" style="--h:${LOOKS[x][0] / 1.5}" alt="">`).join(''); this.q('.k-solo div').innerHTML = `<img data-小="${h}" style="--h:${LOOKS[h][0] / 1.5}" alt="">`; 摆全(this.el); } }
  async flow() {
    if (!this.back) { // 先让人看几秒城堡慢慢上色，再出小人；网慢也不用等，边下边选
      await this.摆好; const kids = [...this.el.querySelectorAll('.k-kid img')].map((i) => i.decode().catch(() => {})); await Promise.all([Promise.race([Promise.all(kids), until(() => false, 6000)]), until(() => this.shown > 0.97 || this.g.先后, 3400)]); if (this.dead) return; /* 有开门页时，城堡已经看过了，不再等 */
      await until(() => this.dead || this.page !== 'err', 1e9); await new Promise((ok) => { this.took = ok; this.go('pick'); }); if (this.dead) return;
      if (!this.code && !this.solo) { const c = await new Promise((ok) => { this.chose = ok; this.go('call'); }); this.solo = c === 'solo'; if (this.dead) return; }
    } this.go('wait'); await until(() => this.dead || this.ready, 1e9); if (this.dead) return; await this.enter();
  }
  async enter() {
    const n = this.g.net; let mate = null; this.sync();
    if (this.code) { this.say('去找家里人'); await until(() => this.dead || n.on || this.bad, 1e9); if (this.dead) return; if (this.bad) { if (this.auto && this.bad === ERR.NOROOM) { this.auto = false; this.code = this.back = null; this.bad = 0; this.say(''); this.toSky(); this.goText(); n.open(); await this.flow(); return; } /* 记着的那间已经没了：照新来的走，选小人、开新房 */ this.trouble(this.word); return; } const at = this.spot(); if (at) { this.fly(null, at); return; } mate = await until(() => this.mate(), n.who.size ? 3000 : 0); } // 出错了就停在说明那一页，点了按钮再接着走
    else if (this.solo && !n.on) n.net?.close(); // 自己玩，又没连上：不再试了，免得玩到一半跳出来报错
    if (mate && (await this.g.先后?.备好(mate.m)) === false) mate = null; this.fly(mate);
  }
  /** 刚才站的地方；那儿站不住就是旁边最近的平地 */
  spot() { const p = this.back?.p, q = p && footing(this.g, p[0], p[1], p[2]); return q ? [...q, p[3], p[4]] : null; }
  /** 落在谁旁边：发链接的那个人；不在了就找号最小的 */
  mate() { const W = this.g.net.who, ok = (o) => o && !o.off && o.m.y > -50 && !(o.m.st === S.HELD && o.m.act === 'fall'); /* 还在天上飘的不算 */ const a = W.get(this.by); if (ok(a)) return a; return [...W.values()].filter(ok).sort((x, y) => x.slot - y.slot)[0] || null; }
  say(t) { this.q('.k-say').textContent = t; }
  // ---------- 选小人 ----------
  pick(en, quiet) {
    this.who = NO[en]; const im = this.q('.k-hero img'), L = LOOKS[en], big = PIC[`${en}.webp`], s = this.el.style; s.setProperty('--c', L[1]); s.setProperty('--hh', L[0] / 1.5); 摆(im, en); const 大 = () => { if (PEOPLE[this.who]?.[0] !== en) return; const b = new Image(); b.src = big; b.decode().then(() => { if (PEOPLE[this.who][0] === en) { im.dataset.小 = ''; im.src = big; } }).catch(() => {}); }, 等 = () => (globalThis.__先后 && (!globalThis.__先后.好了 || globalThis.__先后.等玩) ? setTimeout(等, 250) : 大()); 等(); /* 选人那张大图：能跑以前线最挤，小图先摆着，城堡好了再换大的 */
    for (const k of this.el.querySelectorAll('.k-kid')) k.classList.toggle('on', k.dataset.who === en); const h = this.q('.k-hero'); h.classList.remove('hop'); void h.offsetWidth; h.classList.add('hop'); this.el.classList.add('picked'); this.q('.k-card b').innerHTML = `${PEOPLE[this.who][1]}<small>${L[3]}</small>`; this.goText(); this.paintName();
    if (quiet) return; if (this.g.sound?.snd) this.g.sound.snd.me = L[2]; this.snd('选中'); this.snd('嘿', { delay: 0.12 });
  }
  goText() { this.q('.k-go span').textContent = this.code ? '去找家里人' : '就选我'; }
  paintName() { this.q('.k-dice span').textContent = nameOf(...this.name); this.sync(); }
  /** 选了谁、叫什么，告诉联网那边；还没开始连就先存着，它自己会读 */
  sync() { if (this.who < 0) return; const n = this.g.net; if (this.inited && n.look) { n.look[0] = this.who; n.look[1] = this.name[0]; n.look[2] = this.name[1]; n.keep(); n.paint?.(); } else { this.g.params.color = this.who; write(SELF, { c: this.who, a: this.name[0], b: this.name[1] }); } if (this.g.sound?.snd) this.g.sound.snd.me = LOOKS[PEOPLE[this.who][0]][2]; }
  snd(n, o) { this.g.sound?.snd?.play(n, o); }
  // ---------- 叫家里人来 ----------
  link() { const n = this.g.net; return `${n.link()}&by=${n.net.slot}`; }
  /** 发链接。回：sent 发了，copied 复制好了，wx 微信里要点右上角，tap 要再点一下，no 没发，bad 没连上 */
  async share() {
    const n = this.g.net; if (!this.能连) await until(() => this.dead || this.能连, 1e9); if (!n.on) { this.bad = 0; if (!n.net || n.net.closed || n.net.fatal) n.open(); await until(() => this.dead || n.on || this.bad, 12000); } if (!n.on) return 'bad'; const url = this.link();
    if (/MicroMessenger/i.test(navigator.userAgent)) { history.replaceState(history.state, '', url); await this.copy(url); return 'wx'; }
    if (this.coarse && navigator.share) { try { await navigator.share({ title: this.q('h1').textContent, text: '快来城堡里一起玩！', url }); return 'sent'; } catch (e) { if (e.name === 'AbortError') return 'no'; if (e.name === 'NotAllowedError' && navigator.userActivation && !navigator.userActivation.isActive) return 'tap'; } }
    return (await this.copy(url)) ? 'copied' : 'code';
  }
  async copy(t) { try { await navigator.clipboard.writeText(t); return true; } catch { const a = document.createElement('textarea'); a.value = t; a.style.cssText = 'position:fixed;opacity:0'; document.body.append(a); a.select(); let ok = false; try { ok = document.execCommand('copy'); } catch { /* 复制不了 */ } a.remove(); return ok; } }
  async invite() {
    if (this.busy) return; this.busy = true; this.snd('选中'); const b = this.q('.k-fam'), s = this.q('.k-fam small'); b.classList.add('wait'); b.classList.remove('tap'); s.textContent = this.g.net.on ? '' : '正在开门…'; const r = await this.share(); if (this.dead) return; this.busy = false; b.classList.remove('wait');
    if (r === 'bad') { s.textContent = this.page === 'call' ? '没连上，再点一下' : ''; return; } if (r === 'no') { s.textContent = '没发出去，再点一下'; return; } if (r === 'tap') { b.classList.add('tap'); s.textContent = '门开好了，再点一下'; return; }
    b.classList.add('ok'); s.textContent = { sent: '发好啦！', copied: '链接复制好了，发给家里人吧', wx: '点右上角 ··· 发给家里人', code: `房间号 ${this.g.net.net.code}` }[r]; this.snd('得分'); await until(() => this.dead, r === 'sent' ? 900 : r === 'copied' ? 2400 : 5000); this.chose?.('fam');
  }
  /** 进了城堡以后，左上角一直有这个钮 */
  async inviteLater() { if (this.busy) return; this.busy = true; const T = (t, ms) => this.g.hud.toast(t, ms); if (!this.g.net.on) T('正在开门…', 6000); const r = await this.share(); this.busy = false; if (this.dead) return; const t = { sent: '发好啦！', copied: '链接复制好了，发给家里人吧', wx: '点右上角 ··· 发给家里人', tap: '门开好了，再点一下', code: `房间号 ${this.g.net.net?.code}`, bad: '没连上，等一会儿再试' }[r]; if (t) T(t, 3600); }
  // ---------- 进不去 ----------
  /** 旧小窗要报错时，换成看图就懂的一页 */
  trouble(text) {
    const c = +Object.keys(ERR_ZH).find((k) => ERR_ZH[k] === text) || (/散了/.test(text) ? ERR.NOROOM : /^门锁/.test(text) ? SHUT : /^门关/.test(text) ? ASKED : 0); this.word = text; if (this.page === 'gone') { this.g.hud.toast(text || '没连上', 3000); return; } if (this.solo) return; this.bad = c || -1; if (this.auto && c === ERR.NOROOM) return; // 他没点链接，是咱们替他回去的，不用说关门
    if (!this.code && !this.busy) return; // 还没点「叫家里人来」，先不吓人；点了会再连一次
    const E = c === ERR.FULL ? ['坐满啦，已经有 8 个人', 8, ['再试一次', 'again'], ['我先自己玩', 'solo']] : c === SHUT ? ['门锁上啦，请家里人开门', 0, ['再试一次', 'again'], ['我先自己玩', 'solo']] : c === ASKED ? ['门关上啦，先自己玩一会儿吧', 0, ['我先自己玩', 'solo']] : c === ERR.NOROOM ? ['这间房已经关门啦', 0, ['我来开一间', 'mine'], ['我先自己玩', 'solo']] : c === ERR.VERSION || c === ERR.BAD ? ['城堡刚刚变新了', 0, ['刷新一下', 'reload']] : c === ERR.REPLACED ? ['你在另一个窗口里玩着呢', 1, ['在这里玩', 'again'], ['我先自己玩', 'solo']] : [c === ERR.BUSY || c === ERR.SLOW ? '人太多啦，歇一会儿' : '没连上，网有点慢', 0, ['再试一次', 'again'], ['我先自己玩', 'solo']];
    setTimeout(() => 摆全(this.el)); this.q('.k-heads').innerHTML = ROWS.flat().slice(0, E[1]).map((x) => `<img data-小="${x}" alt="">`).join('') || '<svg viewBox="0 0 120 100" aria-hidden="true"><path d="M12 96V44h12V32h12v12h16V32h16v12h16V32h12v12h12v52ZM42 96V70a18 18 0 0 1 36 0v26M60 82v.1" fill="none" stroke="currentColor" stroke-width="5" stroke-linejoin="round" stroke-linecap="round"/></svg>';
    this.q('.k-note b').textContent = E[0]; const A = this.q('.k-acts'); A.innerHTML = ''; if (this.page !== 'err') this.from = this.page; /* 同一回说两遍，别忘了本来在哪一页 */ E.slice(2).forEach(([t, k], i) => { A.insertAdjacentHTML('beforeend', btn(i ? 'k-soft' : '', t)); A.lastElementChild.onclick = () => { this.snd('选中'); this.retry(k); }; }); this.go('err');
  }
  retry(k) {
    const n = this.g.net; if (k === 'reload') { location.reload(); return; } this.bad = 0; if (k === 'solo') { this.solo = true; this.code = null; this.goText(); n.net?.close(); if (this.from === 'wait') this.enter(); else if (this.from === 'call') this.chose('solo'); else this.go(this.from); }
    else if (k === 'mine') { this.code = null; n.open(); this.goText(); if (this.from === 'wait') { this.chose = (c) => { this.solo = c === 'solo'; this.go('wait'); this.enter(); }; this.go('call'); } else this.go(this.from); }
    else { n.open(this.code || undefined); if (this.from === 'wait') { this.go('wait'); this.enter(); } else this.go(this.from); }
  }
  // ---------- 给城堡上色：拿铅笔来回涂，涂到几成就是下到几成 ----------
  loop(now) {
    if (this.dead || this.page === 'gone') return; this.raf = requestAnimationFrame(this.loop); const dt = Math.min(0.1, (now - (this.lt || now)) / 1000); this.lt = now; const w = this.want; this.shown = Math.min(1, w >= 1 ? this.shown + dt * Math.max(0.5, (1 - this.shown) * 2.2) : this.shown + Math.max(0, w - this.shown) * (1 - Math.exp(-2.4 * dt)) + (this.shown < Math.min(0.93, w + 0.12) ? dt * 0.006 : 0));
    const p = this.shown, t = `${Math.round(p * 100)}%`; if (t !== this.pt) { this.pt = t; this.el.style.setProperty('--p', p.toFixed(3)); this.q('.k-bar b').textContent = t; } if (!this.ink) return; if (!this.lay) this.layout(); this.draw(p); if (p >= 1 && !this.all) { this.all = true; this.el.classList.add('all'); }
    if ((this.tagT = (this.tagT || 0) + dt) > 0.5) { this.tagT = 0; this.tags(); }
  }
  layout() { // 只在看得见的那一段来回涂；手机横过来竖过去就重涂一遍
    const r = this.cv.getBoundingClientRect(), k = this.cv.width / r.width, x0 = Math.max(0, -r.left) * k - 30, x1 = Math.min(r.width, innerWidth - r.left) * k + 30, y0 = Math.max(0, -r.top) * k, y1 = Math.min(r.height, innerHeight - r.top) * k, n = 9, h = (y1 - y0) / n, pts = [];
    for (let i = 0; i < n; i++) { const m = 14, ya = y1 - (i + 0.15) * h; for (let j = 0; j <= m; j++) { const f = j / m, s = i % 2 ? 1 - f : f; pts.push([x0 + (x1 - x0) * s, ya - h * 0.8 * f + Math.sin(i * 7 + j * 2.1) * h * 0.09]); } }
    this.lay = { pts, h, k: 1 / k, at: 0 }; this.cx.clearRect(0, 0, this.cv.width, this.cv.height);
  }
  draw(p) {
    const L = this.lay, N = L.pts.length - 1, e = p * N; if (e - L.at < 0.02) return; const at = (u) => { const i = Math.min(N - 1, Math.floor(u)), f = u - i, a = L.pts[i], b = L.pts[i + 1]; return [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f]; }, x = this.cx; x.strokeStyle = this.ink; x.lineCap = 'round'; x.lineJoin = 'round';
    for (const [o, w, al] of [[0, 1.2, 1], [-0.66, 0.1, 0.8], [0.67, 0.09, 0.8], [-0.76, 0.05, 0.7], [0.78, 0.045, 0.7], [-0.86, 0.02, 0.6], [0.87, 0.02, 0.6]]) { x.globalAlpha = al; x.lineWidth = L.h * w; x.beginPath(); let u = Math.max(0, L.at - 0.05), q = at(u); const j = (v) => (o ? (Math.sin(v * 2.3 + o * 31) + Math.sin(v * 5.1 + o * 17) * 0.6) * L.h * 0.022 : 0); x.moveTo(q[0], q[1] + o * L.h + j(u)); while (u < e) { u = Math.min(e, u + 0.25); q = at(u); x.lineTo(q[0], q[1] + o * L.h + j(u)); } x.stroke(); }
    x.globalAlpha = 1; L.at = e; const q = at(e); this.pen.style.transform = `translate(${(q[0] * L.k).toFixed(1)}px,${(q[1] * L.k).toFixed(1)}px) rotate(${(28 + Math.sin(e * 5) * 5).toFixed(1)}deg)`;
  }
  /** 谁已经在里面了 */
  /** 哪几位已经有人选了。el：开门那页也用这个贴。只算已经进了城堡的人 */
  tags(el = this.el) { if ((el === this.el && this.page !== 'pick') || !this.g.net.who) return; const on = new Set([...this.g.net.who.values()].filter((o) => o.seen && !o.pick).map((o) => PEOPLE[o.av.color]?.[0])); for (const k of el.querySelectorAll('.k-kid')) { const has = on.has(k.dataset.who); if (has === !!k.tag) continue; const b = k.querySelector('b'); if (!has) { k.tag.remove(); k.tag = null; if (b) b.style.bottom = ''; continue; } if (b) b.style.bottom = '4px'; /* 名字往上让一点，牌子贴在自己名字下面 */ k.tag = document.createElement('i'); k.tag.textContent = '已经有人选了'; k.tag.style.cssText = 'position:absolute;left:50%;top:calc(100% - 3px);z-index:2;transform:translateX(-50%);font-size:11.5px;line-height:1;font-family:inherit;font-style:normal;background:#7ed58c;color:#173d22;border-radius:9px;padding:2px 6px 3px;white-space:nowrap;pointer-events:none'; k.append(k.tag); } }

  // ==================== 下面是进了城堡以后 ====================
  init(g) {
    const n = g.net, p = g.params; delete p.room; p.solo = '1'; g.input.enabled = false; this.toSky(); this.hudOn();
    // 旧小窗：报错的字先记下，要弹出来时换成咱们自己的一页
    const er = n.er.bind(n); let word = ''; n.er = (t) => { word = t || ''; if (n.el) er(t); }; const show = n.show.bind(n); n.show = () => { if (word) { const t = word; word = ''; this.trouble(t); } else show(); };
    until(() => this.dead || (this.能连 && n.look), 1e9).then(() => { if (this.dead) return; this.inited = true; this.sync(); if (!this.solo) n.open(this.code || undefined); }); // 城堡一画好就先连上：发链接时不用等，点链接来的人也早早到
  }
  /** 自己开门、从天上飘下来的：不用等玩法，先飘 */
  get 新来() { return !this.code && !this.back && !this.spot(); }
  /** 能联网了：城堡好了，玩法也都装好了（家里人发来的话，要有人听） */
  get 能连() { return this.ready && this.g.齐 !== false; }
  hudOn() { const top = this.g.hud.q('.g-top'); this.inv = document.createElement('button'); this.inv.className = 'k-inv'; this.inv.textContent = '叫家里人来'; this.inv.hidden = true; this.inv.onclick = () => this.inviteLater(); top?.after(this.inv); this.tip = document.createElement('div'); this.tip.className = 'k-tip'; this.g.hud.hud.append(this.tip); }
  toSky() { const b = this.g.body, p = this.spot(); if (p) { this.at = p.slice(0, 3); b.place(p[0], p[1], p[2], p[3]); b.set(S.HELD); this.g.cam.snap(b, p[4] - Math.PI); return; } Object.assign(b, { x: START[0], z: START[1], y: SKY + 0.2, yaw: Math.PI }); b.set(S.HELD); this.at = [b.x, b.y, b.z]; this.g.cam.snap(b, Math.PI); }
  /** 飘下来。有人等就落在他旁边三米，脸朝着他；没人就落在喷泉前面 */
  fly(mate, at) {
    const g = this.g, b = g.body, c = g.col; let x = START[0], z = START[1], y = 0, yaw = Math.PI;
    const far = mate && Math.hypot(mate.m.x - START[0], mate.m.z - START[1]) > 9; if (at) [x, y, z, yaw] = at; else if (far) { const m = mate.m, seat = m.st === S.HELD ? g.toys?.bySlot?.get(mate.slot)?.exit?.(new THREE.Vector3(m.x, m.y, m.z)) : null, o = seat || [m.x, m.y, m.z]; const q = this.beside(o[0], o[1], o[2], m.yaw); [x, y, z] = q; yaw = Math.atan2(o[0] - x, o[2] - z); this.met = mate; } else { [x, z] = g.landing(g.net.slot); /* 没熟人，或熟人就在喷泉前面：八个位置各站各的，都是平路，脸朝城堡 */ if (mate) this.met = mate; const h = c.down(x, 3, z, 6); y = h ? h.y : 0; }
    const roof = mate ? c.ray?.(new THREE.Vector3(x, y + 1.3, z), new THREE.Vector3(0, 1, 0), SKY, true) ?? SKY : SKY, top = Math.max(1.2, Math.min(SKY, roof - 0.6)); // 屋里就从天花板下面飘
    this.f = { x, y, z, yaw, top, T: Math.max(1.4, (FALL * top) / SKY), t: 0 }; b.x = b.px = x; b.z = b.pz = z; b.y = b.py = y + top; b.yaw = b.pyaw = yaw; g.cam.snap(b, at ? at[4] - Math.PI : yaw + (mate ? 0.5 : 0)); /* 镜头偏一点，不然他正好被我挡住 */ g.net.cut?.(); g.input.enabled = true; this.go('gone'); this.el.classList.add('off'); setTimeout(() => this.el.remove(), 900); this.inv.hidden = false; g.canvas.focus?.(); if (at) { this.old = true; this.land(); return; } /* 回来的：不用飘，直接站在原处 */ this.snd('斗篷', { vol: 1.6 });
    this.old = !!read(localStorage, DONE); if (!mate && !this.old) this.makeStars();
  }
  /** 旁边三米里站得下、看得见他的地方 */
  beside(x, y, z, yaw) {
    const c = this.g.col, eye = new THREE.Vector3(x, y + 0.8, z), d = new THREE.Vector3(); let water = null;
    for (const r of [3, 2.2, 4, 1.4]) for (const a of [0, 0.6, -0.6, 1.2, -1.2, 1.9, -1.9, 2.6, -2.6, 3.14]) { const X = x + Math.sin(yaw + a) * r, Z = z + Math.cos(yaw + a) * r, h = c.down(X, y + 1.0, Z, 2.2); if (!h || h.ny < 0.8 || Math.abs(h.y - y) > 0.7 || c.deepest(X, h.y + 0.62, Z, 0.36)) continue; d.set(X - x, 0, Z - z).normalize(); if (c.ray(eye, d, r, true) < r - 0.05) continue; const p = [X, h.y, Z]; if (Math.hypot(X - POOL[0], Z - POOL[1]) < POOL[2] + 0.8) { water ||= p; continue; } return p; }
    return water || this.g.toys?.spot?.(x, y, z) || [x, y, z];
  }
  makeStars() { const g = (this.geo = starShape()), m = (this.mat = new THREE.MeshStandardMaterial({ color: 0xffc62e, emissive: 0xffa800, emissiveIntensity: 0.55, roughness: 0.45 })); this.stars = STARS.map(([x, z], i) => { const o = new THREE.Mesh(g, m); o.position.set(x, i > 2 ? 1.25 : 0.95, z); o.scale.setScalar(i > 2 ? 1.35 : 1); o.castShadow = true; o.visible = i < 4; this.g.world.scene.add(o); return { o, x, z, i, y: o.position.y, s: o.scale.x, got: 0 }; }); this.lesson = 'run'; this.ran = 0; this.stuck = 0; this.demo = 0; }

  input(I, inp) {
    if (this.hold) { inp.x = inp.z = 0; inp.jump = inp.dive = inp.roll = false; return; }
    if (!this.lesson) return; const b = this.g.body, mv = Math.hypot(inp.x, inp.z); this.mv = mv; if (inp.jump) { this.stuck = 0; this.demo = 9; }
    if (this.lesson === 'jump' && !this.met && this.stuck > 3 && this.demo < 3 && b.ground) { this.demo++; this.stuck = 0; inp.jump = true; this.up = 0.3; } if (this.up > 0) { this.up -= 1 / 60; inp.jumpHeld = true; } // 不会跳：小人自己跳一下给你看
  }
  step() { if (this.hold) { const b = this.g.body; if (b.st !== S.HELD) b.set(S.HELD); b.vx = b.vy = b.vz = 0; } }
  view(m, dt) {
    if (!this.hold) return; const b = this.g.body; let [x, y, z] = this.at; const f = this.f; if (f) { f.t += Math.min(dt, 0.25); const p = clamp(f.t / f.T, 0, this.g.齐 === false ? 0.94 : 1), /* 玩法还没装好：在草地上面一点点等着 */ k = (1 - p) ** 1.25; x = f.x + Math.sin(f.t * 1.7) * 0.5 * k; z = f.z; y = f.y + f.top * k; b.yaw = b.pyaw = f.yaw; this.g.cam.zoom = 1 + 0.55 * k; if (p >= 1) { this.land(); return; } }
    b.x = b.px = x; b.y = b.py = y; b.z = b.pz = z; Object.assign(m, { x, y, z, yaw: b.yaw, vx: 0, vy: f ? -3 : 0, vz: 0, st: S.HELD, act: f || !this.back?.p ? 'fall' : null });
  }
  land() { const f = this.f, b = this.g.body; this.hold = false; b.place(f.x, f.y + 0.03, f.z, f.yaw); this.g.cam.zoom = 1; this.snd('落地'); if (this.met) this.snd('耶呼', { delay: 0.2 }); if (!this.lesson && !this.old) this.lesson = 'run'; this.ran = this.stuck = this.demo = 0; this.landed = performance.now(); write(DONE, 1); }
  event(k) { if (k === 'boing' && this.lesson === 'lamp') this.finish(); }

  frame(dt) {
    this.t += dt; const g = this.g, n = g.net; this.inv.hidden = this.page !== 'gone' || (n.who?.size || 0) + 1 >= MAXP; if (this.page !== 'gone') return; this.chutes(dt); if (this.stars.length) this.spin(dt); if (!this.lesson || this.hold) return;
    const b = g.body, r = Math.hypot(b.x - POOL[0], b.z - POOL[1]), inPool = r < POOL[2] && b.y < 1.2; this.stuck += dt;
    if (this.lesson === 'run') { if (this.mv > 0.3) this.ran += dt; if (this.ran > 0.35 && !this.told) { this.told = true; this.hint(''); if (!g.input.touch) this.keys(); } if (this.ran > 0.35 && (r < POOL[2] + 2.2 || (this.met && this.ran > 1.5))) { this.lesson = 'jump'; this.stuck = 0; } else if (!this.told) this.hint(g.input.touch ? 'joy' : 'wasd'); }
    else if (this.lesson === 'jump') { if (inPool) { this.lesson = this.stars.length ? 'lamp' : ''; this.hint(''); if (this.stars[4]) this.stars[4].o.visible = true; if (!this.lesson) this.finish(); } else if (this.met && b.st === S.AIR && b.vy > 2) this.finish(); else this.hint(r < POOL[2] + 5 || this.met ? (g.input.touch ? 'jump' : 'space') : ''); }
    else if (this.lesson === 'lamp') { const [x, z] = STARS[4]; this.near = Math.hypot(b.x - x, b.z - z) < 1.1 ? (this.near || 0) + dt : 0; this.hint(this.near > 1.3 ? (g.input.touch ? 'jump' : 'space') : ''); } // 站在灯上水柱没来：教一下跳
    if (performance.now() - this.landed > (this.met ? 25000 : 120000)) this.finish(); // 自己跑去玩别的了，就不教了
  }
  keys() { const k = this.g.hud.q('.g-keys'); if (!k) return; k.style.opacity = 1; setTimeout(() => { k.style.opacity = 0; }, 14000); }
  finish() { this.lesson = ''; this.hint(''); for (const s of this.stars) if (!s.got) s.got = 0.01; }
  spin(dt) {
    const b = this.g.body; let left = 0; for (const s of this.stars) { const o = s.o; if (s.got) { s.got += dt; const k = s.got / 0.45; if (k >= 1) { o.visible = false; continue; } o.scale.setScalar(s.s * (1 + k * 0.9) * (1 - k * k)); o.position.y = s.y + k * 1.4; o.rotation.y += dt * 16; left++; continue; } left++; o.rotation.y = this.t * 1.8 + s.i * 0.7; o.position.y = s.y + Math.sin(this.t * 2.6 + s.i * 0.8) * 0.1; if (o.visible && !this.hold && s.i < 4 && Math.hypot(b.x - s.x, b.z - s.z) < 1.25 && b.y < 2) { s.got = 0.001; this.snd('得分', { rate: NOTE[s.i] }); this.g.hud.root.classList.add('k-ding'); setTimeout(() => this.g.hud.root.classList.remove('k-ding'), 300); } }
    if (!left) { this.stars = []; this.geo.dispose(); this.mat.dispose(); }
  }
  /** 正在飘的人头上都有一张图纸，家里人飘下来也看得见 */
  chutes(dt) {
    const see = new Set(), put = (id, x, y, z, yaw) => { see.add(id); let s = this.sheets.get(id); if (!s) { s = makeSheet((this.tex ||= sheetTexture())); s.out = 0; this.g.world.scene.add(s); this.sheets.set(id, s); } s.position.set(x, y + 2.0, z); s.rotation.set(Math.sin(this.t * 2.1) * 0.08, yaw, Math.sin(this.t * 1.7) * 0.16); };
    if (this.hold && this.f) { const b = this.g.body; put(-1, b.x, b.y, b.z, b.yaw); } for (const o of this.g.net.who?.values() || []) if (o.m.st === S.HELD && o.m.act === 'fall' && !this.g.toys?.bySlot?.get(o.slot)) put(o.slot, o.m.x, o.m.y, o.m.z, o.m.yaw);
    for (const [id, s] of this.sheets) if (!see.has(id)) { s.out += dt / 0.4; if (s.out >= 1) { s.kill(); this.sheets.delete(id); } else { s.scale.set(1 - s.out * 0.9, 1, 1); s.position.y -= dt * 2.4; } } // 落地就自己卷起来
  }
  /** 一次只教一样。钮在哪、多大都现量，底座改了大小这里不用跟 */
  hint(k) {
    const e = this.tip, root = this.g.root; if (k !== this.hk) { this.hk = k; root.classList.toggle('k-jump', k === 'jump'); e.className = `k-tip ${k}`; e.innerHTML = { joy: HAND, wasd: '<kbd>W</kbd><kbd>A</kbd><kbd>S</kbd><kbd>D</kbd>', space: '<kbd>空格</kbd><b>跳！</b>', jump: HAND }[k] || ''; e.classList.toggle('on', !!k); }
    if (k === 'joy' || k === 'jump') { const t = root.querySelector(k === 'joy' ? '.g-joy b' : '.g-btns .j')?.getBoundingClientRect(), o = root.getBoundingClientRect(); if (t?.width) { e.style.left = `${t.left - o.left + t.width / 2}px`; e.style.top = `${t.top - o.top + (k === 'joy' ? t.height / 2 : 0)}px`; } } else e.style.left = e.style.top = '';
  }
  dispose() { this.dead = true; cancelAnimationFrame(this.raf); removeEventListener('resize', this.relay); this.el.remove(); this.tip?.remove(); this.inv?.remove(); for (const s of this.sheets.values()) s.kill(); for (const s of this.stars) s.o.removeFromParent(); this.geo?.dispose(); this.mat?.dispose(); this.tex?.dispose(); this.g.root.classList.remove('k-on', 'k-jump'); this.took?.(); this.chose?.('solo'); }
}
