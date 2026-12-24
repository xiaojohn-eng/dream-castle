// 游戏主体：物理固定 60 次一秒，画面能画多快画多快（掉帧时小人不发飘）。
import * as THREE from 'three';
import './游戏.css';
import { FEEL } from './手感.js';
import { ColWorld } from './碰撞.js';
import { Body, S, STEP, inPoly } from './身体.js';
import { World, TIERS } from './世界.js';
import { ChaseCam } from './镜头.js';
import { under, Person, PEOPLE } from './人物.js';
import { Input } from './操作.js';
import { Hud } from './界面.js';
import { Together } from './一起玩.js';
import { Toys } from './玩具.js';
import { soundMod } from './声音/接好.js';
import { directMod } from './联网/直连.js';
import COL_BIN from './数据/world-col.bin?url';
import COL_JSON from './数据/world-col.json?url';
import SPOTS from './数据/出生点.json';
import { openMod } from './开场.js';
import { splashMod } from './水花.js';
import { waterPlayMod } from './玩水.js';
import { mapMod } from './图纸.js';
import { handsMod } from './手上.js';
import { 屋里亮 } from './屋里亮.js';
import { ringMod } from './会响.js';
import { tapMod } from './拍一下.js';
import { animalMod } from './动物.js';
import { playMod } from './玩法.js';
import { wakeMod } from './玩法-叫醒.js';
import { carryMod } from './抱扔.js';
import { driveMod } from './开车.js';
import { rideMod } from './骑车.js';
import { eatMod } from './吃喝.js';
import { climbHideMod } from './爬和躲.js';
import { 补漏 } from './补漏.js';
import HIDE from './数据/爬和躲.json';
import { pillowMod } from './玩法-枕头.js';
import { hideSeekMod } from './玩法-捉迷藏.js';
import { 闯关Mod } from './玩法-闯关.js';
import { 数数 } from './数数.js';
import { 设置 } from './设置.js';
import { 带路 } from './带路.js';
import { 换装, Wear } from './换装.js';
import { 收集 } from './收集.js';
import { 画画 } from './画画.js';
import { 省力 } from './省力.js';
import { StairZones } from './转梯.js';
import MAP from './数据/图纸.json';
import TOYS from './数据/toys.json';
import { made, onlyMade, grey, FIRST, ORDER } from './有谁.js';
import { Guard } from './挡错.js';
const 新模型 = true; // 骑车、闯关：要新一版的模型。退回旧模型时改回 false

const lerp = (a, b, t) => a + (b - a) * t, la = (a, b, t) => a + Math.atan2(Math.sin(b - a), Math.cos(b - a)) * t;
/** 手机用手机包，电脑用电脑包 */
export function pickTier(q) { if (TIERS[q]) return q; return matchMedia('(pointer: coarse)').matches || /Android|iPhone|iPad|Mobile/i.test(navigator.userAgent) || (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1) ? 'low' : 'mid'; } // iPad 接了键盘、触控板会自称是 Mac

/** 外景的着色一张皮只穿一遍：好几包东西共用一张皮，动物把它连着色抄走一份，后来外景又当新皮再穿一遍，着色器编不过，那件就画不出来。抄来的已经穿着了，只登记、不再穿 */
function oneCoat(o) {
  const KEEP = new WeakMap(); let look; const worn = (m) => Object.hasOwn(m, 'customProgramCacheKey') && /外景/.test(m.customProgramCacheKey());
  Object.defineProperty(o, 'look', { configurable: true, enumerable: true, get: () => look, set(L) { look = L; const take = L.take; L.again = 0; L.take = function (m, ...a) { if (worn(m)) { const { transparent, opacity, depthWrite, side, envMap, envMapIntensity } = m; this.again++; this.mats.set(m, KEEP.get(m.userData) || { kind: m.userData.look || 'out', was: { transparent, opacity, depthWrite, side, envMap, envMapIntensity } }); return; } take.call(this, m, ...a); KEEP.set(m.userData, this.mats.get(m)); }; } });
  return o;
}

/** 人物还没做好的几位，先借小设计师的身子：披肩用自己的颜色（跟换装板上那一格一样），自己挑过颜色的照挑的来。人物文件一到，这里自己就不管了 */
{ const set = Wear.prototype.set; Wear.prototype.set = function (v, pop) { const i = this.av?.color, n = PEOPLE[i]?.[0]; return set.call(this, n && Math.floor((v || 0) / 28) === 0 && !made(n) ? (v || 0) + 28 * (i + 1) : v, pop); }; }

if (PEOPLE.some((p, i) => p[0] !== ORDER[i])) console.error('有谁.js 里的次序和 人物.js 不一样了');
/** 门和能钻的洞都在哪：两个人在这些地方挤住半秒就互相穿过去 */
export const narrows = (doors = []) => [...doors.map((d) => [d.poly.reduce((s, p) => s + p[0], 0) / d.poly.length, d.y0, d.poly.reduce((s, p) => s + p[1], 0) / d.poly.length]), ...HIDE.items.filter((i) => i.type === 'hide').flatMap((i) => [i.pos, ...(i.spots || []).map((q) => q.p)])];
export class Game {
  constructor(host, params = {}) { this.host = host; this.params = params; this.root = document.createElement('div'); this.root.className = 'g-root'; host.append(this.root); this.hud = new Hud(this.root); this.canvas = this.hud.q('.g-c'); this.dead = false; this.acc = 0; this.last = 0; this.frames = []; this.debug = params.debug === '1'; this.scale = 1; this.net = new Together(); const 新 = 新模型 || params.new === '1'; this.mods = [new Toys(), this.net, directMod()]; if (params.mute !== '1') this.mods.push((this.sound = soundMod())); this.mods.push(splashMod()); this.mods.push(waterPlayMod()); /* 玩水：水珠和水声借水花的 */ this.mods.push(handsMod()); /* 手上拿东西：g.hands，后来的玩法都靠它，要排在它们前面 */ this.mods.push(mapMod()); this.mods.push(ringMod()); /* 踩的、弹的 */ this.mods.push(tapMod()); /* 拍一下：要排在 Toys、一起玩 后面 */ this.mods.push(animalMod()); /* 动物：手上、拍一下 后面 */ this.mods.push(playMod(), wakeMod()); /* 小游戏「把花园叫醒」：前面是架子，后面是玩法，次序不能反 */ this.mods.push(carryMod()); /* 抱、扔、递 */ this.mods.push(driveMod()); /* 开车：抱扔后面 */ if (新) this.mods.push(rideMod()); /* 骑车：紧跟开车后面、吃喝前面 */ this.mods.push(eatMod()); /* 吃喝：手里拿东西的都在它前面 */ this.mods.push(pillowMod()); /* 枕头大战：架子、手上、抱扔、吃喝后面 */ this.mods.push(hideSeekMod()); /* 变家具捉迷藏：枕头大战后面，爬和躲前面 */ if (新) this.mods.push(闯关Mod()); /* 游乐场闯关：玩法后面、爬和躲前面 */ this.mods.push(数数()); /* 数数的人对着墙、捂眼睛：紧跟捉迷藏 */ this.mods.push(climbHideMod()); /* 爬和躲：一定排最后 */ onlyMade(params); this.mods.unshift(openMod(this)); /* 开场排第一个 */ this.who8(); if (this.mods[0].who >= 0 && !made(this.mods[0].who)) this.mods[0].pick?.(PEOPLE[FIRST][0], true); const D = this.mods.find((m) => m.constructor?.name === 'Drive' || typeof m.peek === 'function'), old = D?.peek; if (old) D.peek = function (o, dt) { const t = o?.track, k = t && t.ey !== undefined && t.e?.length === 3; if (k) t.e[3] = t.ey; const m = old.call(this, o, dt); if (k) t.e.length = 3; return m; }; /* 平滑过的轨迹把转向放在 ey，开车那边找的是 e 的第四格：垫一下，不然坐副驾的人看不见车。它改好了这段也不碍事 */ }
  async start() {
    const { hud } = this; hud.load(0.05, '正在开门…');
    const w = (this.world = new World(this.canvas, pickTier(this.params.tier), this.params.look === undefined ? undefined : this.params.look === '1'));
    this.onSize = () => { w.resize(this.root.clientWidth, this.root.clientHeight); }; addEventListener('resize', this.onSize); this.onSize();
    const col = this.先后 ? this.先后.地面() : Promise.all([fetch(COL_BIN).then((r) => r.arrayBuffer()), fetch(COL_JSON).then((r) => r.json())]);
    await w.init((f) => hud.load(0.05 + f * 0.7, '搬来花园…')); if (this.dead) return; const [bin, meta] = await col; hud.load(0.85, '铺好地面…'); this.col = bin instanceof ArrayBuffer ? new ColWorld(bin) : bin; this.meta = meta; this.col.floorUnder(meta.waters, inPoly); under.down = (x, y, z, len) => this.col.down(x, y, z, len); /* 坡上、台阶上两只脚各踩各的 */
    const sp = this.spawnAt(); const b = (this.body = new Body(this.col, sp)); b.waters = meta.waters; b.bounds = [-128.4, -138.4, 128.4, 110.2]; const Z = (this.stairs = new StairZones(meta, MAP.stairs)); b.thru = (p) => Z.on(p); b.narrow = narrows(meta.doors); /* 楼梯上两个人可以互相穿过 */ b.keep = TOYS.noenter || []; /* 不许进的地方：轻轻弹回来 */
    this.cam = new ChaseCam(w.camera, this.col); this.cam.snap(b, sp.yaw); this.input = new Input(this.canvas, hud.hud, (dx, dy, k) => this.cam.look(dx, dy, k)); this.me = new Person(w.scene, { color: +(this.params.color ?? 0) });
    if (w.T.look) await import('../viewer/for-game.js').then((k) => { const o = oneCoat(k.外景({ ...this.params, env: '1' })); o.边等 = true; this.mods.push(o); }).catch((e) => console.warn('外景没接上，用简单的', e)); // 天空、草地、树、水：画质那边做的
    this.mods.push(屋里亮(this.params)); // 屋里和看房页一样亮，要排在外景后面
    this.mods.push(设置(), 带路()); // 喇叭、齿轮、三个开关；地上自己冒的虚线。都要在图纸后面
    this.mods.push(换装()); // 镜子和衣柜前：拍一下后面
    this.mods.push({ init: (g) => { const m = g.mods.find((q) => q.core?.tap && q.items), d = g.dressup; if (!m || !d) return; const tap = m.core.tap; m.core.tap = (it, i) => { const ok = tap.call(m.core, it, i); if (ok && it.id === 'F2RA.mirror') d.set(true); return ok; }; } }); // 试衣镜「拍一下」和「换装」都写「换装」：不管哪边接着，板都要开
    this.mods.push(收集(), 画画()); // 设置、带路后面，次序别反
    this.mods.push(省力(this.params)); // 慢手机自己少画一点，好了再升回来。?save=0 关
    this.mods.push(补漏()); // 必须最后一个：脸正对着谁先给谁，要包在所有人外面
    if (import.meta.env.DEV && this.params['加']) await import('./工具/加玩法.js').then((k) => k.default(this, this.params['加'])); /* 开发页试新玩法：?加=文件名,文件名。正式包里没有 */
    const G = (this.guard = new Guard()); this.mods.slice(0, 4).forEach((m) => G.core.add(m)); G.tips(hud); // 前四个是底子：开场、玩具、一起玩、直连
    const 坏 = (m, e) => { if (G.core.has(m)) throw e; G.note(m, 'init', e); const i = this.mods.indexOf(m); if (i >= 0) this.mods.splice(i, 1); }, 边 = []; for (const m of [...this.mods]) { try { const p = m.init?.(this); if (m.边等) 边.push(Promise.resolve(p).catch((e) => 坏(m, e))); else await p; } catch (e) { 坏(m, e); } } await Promise.all(边); if (this.dead) return; // 哪个玩法装不上就先不要它，别的照玩
    await w.先编(500); if (this.dead) return; // 画法在后台编好了再揭幕
    this.who8(); { const L = this.net.look; if (L && !made(L[0])) { L[0] = FIRST; this.me.setColor(FIRST); } } hud.load(1, '好了'); hud.ready(); this.last = performance.now(); w.renderer.setAnimationLoop((t) => { if (document.hidden) return; G.base('画面外', () => this.frame(t)); }); /* 切到后台、锁屏，一张不画 */ w.stream(b, w.camera.position); w.loadOutdoor(b.x, b.z).then(() => { this.outdoorDone = true; }); globalThis.__game = this;
  }
  /** 选人页、「一起玩」窗口里：没模型的灰掉，点不动 */
  who8() { grey(this.root); }
  spawnAt() { const p = (this.params.at || '').split(',').map(Number); if (p.length >= 2 && p.every(Number.isFinite)) return { x: p[0], y: (p[2] ?? 0) + 0.1, z: -p[1], yaw: ((p[3] ?? 180) * Math.PI) / 180 }; const [x, z] = this.landing(Math.floor(Math.random() * 8)); return { x, y: 0.2, z, yaw: Math.PI }; }
  /** 第几号人刚进来站哪：喷泉前路中间八个位置，脚下都是平路，离花坛 0.84 米以上，人和人隔 0.78 米。自己那个被人站着就用下一个空的（还飘在天上的不算）。回 [x, z] */
  landing(slot = 0) { const L = SPOTS.at, W = this.net?.who ? [...this.net.who.values()].filter((o) => o.m && !o.off && o.m.y < 3) : []; for (let i = 0; i < 8; i++) { const p = L[(slot + i) % 8]; if (!W.some((o) => Math.hypot(o.m.x - p[0], o.m.z - p[1]) < 1.3)) return p; } return L[slot % 8]; }
  /** 一帧。里面哪儿抛错都不许停画面：玩法各包一层，身体、镜头、世界、画面也各包一层（挡错.js） */
  frame(now) {
    if (this.dead) return; const t0 = performance.now(), G = this.guard; G.tick(now); this.n = 0; this.raw = 0; G.base('一帧', () => this.think(now, G)); const t1 = performance.now(); G.paint(this.world); const t2 = performance.now(); G.base('搬运', () => { const w = this.world; w.忙(Math.max(3, Math.min(8, 13 - (t2 - t0)))); const 钟 = this.saver?.钟, 列 = w.活?.列; if (钟 && 列?.length) { if (列.some((j) => !/^[存取]/.test(j.名))) 钟.缓(0.8); else if (w.冷?.写着 || 列.some((j) => j.名[0] === '取')) 钟.停 = Math.max(钟.停, 钟.t + 0.24); } }); /* 还在搬东西时的慢帧，不算进「该不该降清晰度」。排着等人站住的「存」不算搬；真在写盘、从盘里取的那几帧跳过不数，前面记下的不清零 */ G.base('记数', () => this.stat(this.raw * 1000, t1 - t0, t2 - t1, this.n));
  }
  think(now, G) {
    const raw = (this.raw = Math.min(0.25, Math.max(0, (now - this.last) / 1000))); this.last = now; const b = this.body, I = this.input; this.acc = Math.min(this.acc + raw, 0.2);
    const [mx, my] = I.axis(), [dx, dz] = this.cam.dir(mx, my); const inp = { x: dx, z: dz, jump: I.take('jump'), dive: I.take('dive'), jumpHeld: I.k.has('jump'), roll: I.take('roll') || I.k.has('roll'), mx, my }; if (this.auto) Object.assign(inp, this.auto(b, this));
    const z = I.take('zoom'); if (z) this.cam.zoom = Math.max(0.55, Math.min(1.7, this.cam.zoom * (z > 0 ? 1.12 : 0.89)));
    for (const m of this.mods) G.run(m, 'input', I, inp);
    let n = 0; while (this.acc >= STEP) { this.acc -= STEP; for (const m of this.mods) G.run(m, 'step', STEP, inp); if (!G.base('身体', () => b.step(inp))) this.alone(b, inp, G); inp.jump = inp.dive = false; this.n = ++n; } if (!n) { if (inp.jump) I.edge.jump = true; if (inp.dive) I.edge.dive = true; }
    const a = this.acc / STEP, held = b.st === S.HELD, m = this.view || (this.view = {}); m.x = lerp(b.px, b.x, a); m.y = lerp(b.py, b.y, a) + b.stepOff; m.z = lerp(b.pz, b.z, a); m.yaw = la(b.pyaw, b.yaw, a); m.vx = b.vx; m.vy = b.vy; m.vz = b.vz; m.st = b.st; m.t = b.t; m.act = null; m.face = null;
    for (const x of this.mods) G.run(x, 'view', m, raw);
    this.sane(b, m);
    try { for (const [k, v] of b.events) { G.base('小人', () => this.me.kick(k, typeof v === 'number' ? v : 1)); if (k === 'bonk') this.cam.shake = 0.12; if (k === 'rescue') { this.hud.toast('回到安全的地方啦'); this.cam.snap(b); } for (const x of this.mods) G.run(x, 'event', k, v); } } finally { b.events.length = 0; }
    G.base('小人', () => this.me.update(raw, m)); if (!G.base('镜头', () => { this.cam.eye = this.me.eye; this.cam.tight = this.stairs.tower(b); this.cam.car = this.toys?.sit?.kind === 'car'; this.cam.update(raw, b, m, !!this.world.inside, b.st === S.ROLL || b.st === S.DIVE); })) this.cam.snap(this.good); G.base('世界', () => { this.me.fade(this.cam.near); this.world.whoAt(m.x, m.y, m.z, (held && !(this.cam.car && !this.ride?.by?.has(this.toys.sit.cc)) && !this.cam.ride?.open ? 0.4 : 1) * (1 - this.cam.tk)); /* 坐汽车、摩天轮：挡在中间的整个让开（自行车、滑板车、推车不算，不然车自己也没了）。只让四成，树叶就变成满屏绿点 */ const g = held ? null : this.col.down(m.x, m.y + 0.5, m.z, 6); this.me.ground(g ? g.y : m.y, g ? Math.max(0, 1 - (m.y - g.y) / 4) : 0); }); G.base('世界', () => {
    this.world.update(raw, m); if ((this.sT = (this.sT || 0) + raw) > 0.4) { this.sT = 0; const q = this.先后, 去 = q?.去 || q?.等着; this.world.要去 = 去 ? this.world.哪间(去) : null; /* 坐电梯、去找家里人：那边的屋子先取回来 */ this.world.直取 = q?.取; this.world.stream(b, this.world.camera.position); } });
    for (const x of this.mods) G.run(x, 'frame', raw, now);
  }
  /** 身体算不动了，多半是旁人的坏数：这一步先当旁边没人再走一次；还不行就站回上一次好的地方 */
  alone(b, inp, G) { const O = b.others; b.others = []; b.plat = null; if (!G.base('身体', () => b.step(inp)) && this.good) b.place(this.good.x, this.good.y + 0.1, this.good.z, this.good.yaw); b.others = O; }
  /** 保险：哪个玩法算出的位置不是数，就先用上一次好的，画面不会整屏变黑；也记一句，好查 */
  sane(b, m) {
    const ok = (o) => Number.isFinite(o.x + o.y + o.z + o.yaw), g = (this.good ||= { x: 0, y: 0.2, z: 64, yaw: Math.PI });
    if (ok(m) && ok(b)) { g.x = m.x; g.y = m.y; g.z = m.z; g.yaw = m.yaw; } else { if (!ok(m)) Object.assign(m, g, { vx: 0, vy: 0, vz: 0 }); if (!ok(b)) { b.x = b.px = g.x; b.y = b.py = g.y; b.z = b.pz = g.z; b.yaw = b.pyaw = g.yaw; b.vx = b.vy = b.vz = 0; } if (!this.badT || performance.now() - this.badT > 5000) { this.badT = performance.now(); console.warn('位置坏了，先用上一次好的', this.toys?.sit?.id ?? '', b.st); } }
    const c = this.cam; if (!Number.isFinite(c.p.x + c.p.y + c.p.z + c.y + c.yaw + c.pitch + c.dist + c.want + c.fov + c.lift)) { c.pitch = c.F.camPitch; c.dist = c.want = c.F.camDist; c.fov = c.F.camFov; c.lift = 0; if (c.ride && !Number.isFinite(c.ride.yaw + c.ride.slope)) { c.ride.yaw = g.yaw; c.ride.slope = 0; } c.snap(g); } else if (c.ride && !Number.isFinite(c.ride.yaw + c.ride.slope)) { c.ride.yaw = g.yaw; c.ride.slope = 0; }
  }
  stat(gap, cpu, draw, n) {
    const f = this.frames; f.push([gap, cpu, draw]); if (f.length > 120) f.shift(); if (!this.debug || (this.dT = (this.dT || 0) + gap) < 400) return; this.dT = 0; const md = (k) => f.map((q) => q[k]).sort((a, c) => a - c)[f.length >> 1], p95 = f.map((q) => q[0]).sort((a, c) => a - c)[Math.floor(f.length * 0.95)], r = this.world.renderer.info, b = this.body;
    this.hud.debug(`${(1000 / md(0)).toFixed(0)} 帧/秒  一帧 ${md(0).toFixed(1)}（慢的 ${p95.toFixed(1)}）毫秒\n算 ${md(1).toFixed(1)}  画 ${md(2).toFixed(1)} 毫秒\n画 ${r.render.calls} 次  ${(r.render.triangles / 1000).toFixed(0)} 千三角\n贴图 ${r.memory.textures}  着色器 ${r.programs.length}\n档 ${this.world.tierName} ×${this.world.renderer.getPixelRatio().toFixed(2)}\n站 ${b.x.toFixed(1)},${(-b.z).toFixed(1)},${b.y.toFixed(2)}  ${b.speed.toFixed(1)} 米/秒\n状态 ${Object.keys(S)[b.st]}  ${this.world.inside?.id || '屋外'}\n待下 ${this.world.wanting ?? 0}  ${this.netInfo || ''}`); void n;
  }
  /** 量一段：秒数内的帧时间、画次数、三角 */
  measure(sec = 4) { return new Promise((res) => { this.frames.length = 0; const r = this.world.renderer.info, A = []; const t0 = performance.now(), id = setInterval(() => { A.push([r.render.calls, r.render.triangles]); if (performance.now() - t0 > sec * 1000) { clearInterval(id); const f = this.frames.slice(), s = (k) => f.map((q) => q[k]).sort((a, b) => a - b), q = (l, p) => +l[Math.min(l.length - 1, Math.floor(l.length * p))].toFixed(2); res({ 帧数: f.length, 间隔中位: q(s(0), 0.5), 间隔95: q(s(0), 0.95), 算中位: q(s(1), 0.5), 画中位: q(s(2), 0.5), 画次: Math.max(...A.map((x) => x[0])), 三角: Math.max(...A.map((x) => x[1])) }); } }, 200); }); }
  /** 量整帧花多少：连画 n 遍，每遍等显卡画完，取最快和中位（浏览器在后台会限帧，看间隔不准） */
  bench(n = 30) { const gl = this.world.renderer.getContext(), px = new Uint8Array(4), a = []; for (let i = 0; i < n; i++) { const t = performance.now(); this.world.render(); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); a.push(performance.now() - t); } a.sort((x, y) => x - y); const r = this.world.renderer.info.render; return { 最快: +a[0].toFixed(2), 中位: +a[n >> 1].toFixed(2), 画次: r.calls, 三角: r.triangles, 宽高: `${this.canvas.width}x${this.canvas.height}` }; }
  dispose() { this.dead = true; for (const m of this.mods) { try { m.dispose?.(); } catch (e) { console.warn('收不干净', e); } } this.world?.renderer.setAnimationLoop(null); removeEventListener('resize', this.onSize); this.input?.dispose(); this.world?.dispose(); this.root.remove(); if (globalThis.__game === this) delete globalThis.__game; }
}
