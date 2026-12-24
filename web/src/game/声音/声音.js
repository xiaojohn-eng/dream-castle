// 游戏声音。一行就能用：
//   import { snd } from './声音/声音.js';
//   snd.init();                                  // 开始时叫一次（先下 0.6 MB 以内；第一次点屏幕自动开声）
//   snd.play('抱起');                            // 自己身上的声：不写位置
//   snd.play('枕头打中', { at: obj.position });   // 世界里的声：有远近、有左右。at 是 {x,y,z}（three 的坐标）
//   snd.listen(camera, body);                    // 每帧叫一次：耳朵在小人身上，左右跟镜头
//   snd.body(k, v);                              // 把身体.js 的事件原样丢进来（jump、land、dive、roll、bonk、splash…）；别的小人加 { at }
//   snd.play('笑', { who: '爸爸', at });        // 嗓音：嘿 哇 笑 哭 惊 哎哟 累 赢 咦 耶呼。who：小孩 妈妈 外婆 奶奶 爸爸 外公 爷爷；不写就用 snd.me
//   snd.me = '妈妈';                             // 自己是谁（默认小孩）。snd.body 也认 { who }
//   snd.feet(id, pos, speed, mat, dt);           // 每帧叫一次，自己数步子放脚步；不在地上时 speed 传 0。自己的 id 用 'me'
//   snd.step('草');                              // 或者自己放一步。材质：石板 草 木 地毯 水 玻璃 碎石（地面.js 的 matAt(x,y,z) 会告诉你脚下是哪种）
//   const h = snd.loop('喷泉', { at });          // 一直响；走远自动停、走近自动响。h.stop() 停，h.move(p)、h.vol(0.5)、h.rate(1.2) 随时改
//   snd.music('花园白天');                       // 换曲，慢慢淡入淡出；曲：花园白天 城堡里 小游戏 夜晚；snd.music(null) 停
//   snd.note('钢琴', 60, { vel: 0.8, at });      // 弹一个音。60 = 中央 C，也可写 'C4'、'F#3'。乐器：钢琴 竖琴 大提琴 木琴 八音盒
//   const n = snd.note('大提琴', 48); n.stop();  // 按住不放的，松手时 stop()；或者写 dur: 秒数
//   snd.play('军鼓');                            // 鼓：大鼓 军鼓 高桶 低桶 闭镲 开镲 吊镲
//   snd.floor(3, { at });                        // 地板钢琴第 3 个键（第 1 个 = 中央 C），和钢琴同一套音，带踩下去的「嗒」
//   snd.emote('clap', { at });                   // 表情的声：wave laugh clap heart cry dance1…
//   snd.car('红车', true, speed, pos);           // 车：每帧叫，自己发动、怠速、跑快就高。熄火传 false。喇叭：snd.play('喇叭', { at })
//   snd.lift('电梯', moving, pos);               // 电梯：每帧叫，自己起步、嗡嗡、停稳、叮、开门
//   道具互动表里的声音名（「门_吱呀」「叮铃」…）也都认，见 别名.js。snd.isLoop('壁炉') 告诉你它该用 loop 还是 play
//   snd.volume({ music: 0.5, sfx: 0.8 }); snd.mute(true);
//   snd.load('钢琴');                            // 走近琴房时先下好，第一下就不迟。snd.names() 看全部名字
// 名字后面带数字的（跳1、跳2、跳3）写「跳」就行，会轮着换，不重样。
// opts：at 位置，vol 大小（1 = 平常），rate 快慢（1 = 平常），delay 等几秒，pan 左右（没写 at 时用）。
// 同时最多 24 声，多了先丢最远的。页面切到后台就停，回来接着放。iPhone 拨到静音时没有声音，这是手机的规矩。
import DIR from './目录.js';
import ALIAS, { ECHO } from './别名.js';

const env = import.meta.env, BASE = new URL('media/game/声音/', new URL((env && env.BASE_URL) || './', document.baseURI)).href;
const MAX = 24, NOTE = { C: 0, D: 2, E: 4, F: 5, G: 7, A: 9, B: 11 }, clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const KEEP = 24e6; // 解开的声音最多占这么多字节，再多就放掉最久没用的
export const midi = (n) => { if (typeof n === 'number') return n; const m = /^([A-G])([#b]?)(-?\d)$/.exec(n); return m ? 12 * (+m[3] + 1) + NOTE[m[1]] + (m[2] === '#' ? 1 : m[2] === 'b' ? -1 : 0) : 60; };

const GROUPS = {}; for (const n in DIR.音) { const s = n.replace(/\d+$/, ''); (GROUPS[s] || (GROUPS[s] = [])).push(n); if (s !== n) GROUPS[n] = [n]; }
for (const a in ALIAS) if (!GROUPS[a]) { const g = [].concat(ALIAS[a]).flatMap((n) => GROUPS[n] || []); if (g.length) GROUPS[a] = g; }

const WHO = { 小孩: '小孩', 哥哥: '小孩', 姐姐: '小孩', 弟弟: '小孩', 妹妹: '小孩', 妈妈: '妈妈', 外婆: '妈妈', 奶奶: '妈妈', 爸爸: '爸爸', 外公: '爷爷', 爷爷: '爷爷', 小设计师: '小孩', designer: '小孩', sister: '小孩', mom: '妈妈', waipo: '妈妈', nainai: '妈妈', dad: '爸爸', waigong: '爷爷', yeye: '爷爷' };
export class Snd {
  constructor({ get } = {}) {
    this.get = get || ((f, h) => fetch(BASE + encodeURIComponent(f) + '?v=' + h).then((r) => { if (!r.ok) throw new Error(r.status); return r.arrayBuffer(); }));
    this.me = '小孩'; this.ctx = null; this.vols = { music: 0.6, sfx: 1 }; this.muted = false; this.voices = new Set(); this.loops = new Set(); this.packs = {}; this.bufs = new Map(); this.bytes = 0; this.last = {}; this.legs = new Map();
    this.ear = { x: 0, y: 0, z: 0, rx: 1, ry: 0, rz: 0 }; this.tT = 0; this.cur = null; this.want = null; this.wake = this.wake.bind(this); this.vis = this.vis.bind(this);
  }
  get on() { return !!this.ctx && this.ctx.state === 'running'; }
  names() { return Object.keys(GROUPS).filter((n) => !/\d$/.test(n)); }
  has(n) { return !!(GROUPS[n] || GROUPS['小孩_' + n] || ECHO[n] || DIR.琴[n]); }
  isLoop(n) { const g = GROUPS[n]; return !!g && DIR.音[g[0]].length > 6; }

  /** 开始：建好声音的路，先下常用的。能多叫几次 */
  init() {
    if (this.ctx) return this; const C = globalThis.AudioContext || globalThis.webkitAudioContext; if (!C) return this;
    const c = (this.ctx = new C({ latencyHint: 'interactive' })); const lim = c.createDynamicsCompressor(); lim.threshold.value = -5; lim.knee.value = 4; lim.ratio.value = 14; lim.attack.value = 0.002; lim.release.value = 0.12;
    this.out = c.createGain(); this.bus = { sfx: c.createGain(), music: c.createGain() }; this.bus.sfx.connect(this.out); this.bus.music.connect(this.out); this.out.connect(lim); lim.connect(c.destination); this.volume({});
    for (const e of ['pointerdown', 'pointerup', 'touchend', 'keydown', 'click']) addEventListener(e, this.wake, { capture: true, passive: true });
    document.addEventListener('visibilitychange', this.vis); addEventListener('pagehide', this.vis); addEventListener('pageshow', this.vis); c.onstatechange = () => { if (this.on) this.tick(true); };
    this.timer = setInterval(() => { if (this.on) this.tick(); }, 250); // 没人叫 listen 时，循环声也照样管
    this.load('先下', true).then(() => { this.load('大人嗓音', true); this.idle = setTimeout(() => this.quiet(), 6000); }); if (this.want) this.music(this.want.name, this.want.fade); return this;
  }
  /** 第一次点屏幕：开声。iPhone 接完电话也会停，再点一下就好 */
  wake() { const c = this.ctx; if (c?.state === 'running') this.woke = true; /* 没点屏幕就已经开着声的：切走再回来也要能自己接上 */ if (!c || c.state === 'running' || c.state === 'closed' || document.hidden) return; c.resume().catch(() => {}); if (!this.woke) { this.woke = true; const s = c.createBufferSource(); s.buffer = c.createBuffer(1, 1, 22050); s.connect(c.destination); s.start(); } }
  vis(e) { const c = this.ctx; if (!c || c.state === 'closed') return; if (document.hidden || e?.type === 'pagehide') c.suspend().catch(() => {}); else if (this.woke) c.resume().catch(() => {}); }
  dispose() { clearInterval(this.timer); clearTimeout(this.idle); for (const e of ['pointerdown', 'pointerup', 'touchend', 'keydown', 'click']) removeEventListener(e, this.wake, { capture: true }); document.removeEventListener('visibilitychange', this.vis); removeEventListener('pagehide', this.vis); removeEventListener('pageshow', this.vis); this.ctx?.close().catch(() => {}); this.ctx = null; this.voices.clear(); this.loops.clear(); this.legs.clear(); this.bufs.clear(); this.bytes = 0; this.cur = this.want = null; this.woke = false; }

  // ---------- 下载、解开 ----------
  /** 先下一包：先下 道具 水 游乐场 动物 钢琴 竖琴 大提琴 木琴 八音盒 鼓。open = 顺手全部解开 */
  async load(k, open = false) {
    const p = DIR.包[k]; if (!p) return; const r = this.packs[k] || (this.packs[k] = this.get(p[0], p[2]).catch((e) => { delete this.packs[k]; console.warn('声音没下到：' + k, e.message); return null; })); await r;
    if (open) for (const n in DIR.音) if (DIR.音[n][0] === k) await this.buf(n);
  }
  async quiet() { for (const k in DIR.包) if (this.ctx && !k.startsWith('曲_') && !DIR.琴[k]) await this.load(k); } // 闲下来把道具、水、动物这些悄悄下好；乐器用到再下
  async buf(n) {
    const hit = this.bufs.get(n); if (hit) { this.bufs.delete(n); this.bufs.set(n, hit); return hit.b || hit.p; }
    const e = DIR.音[n]; if (!e || !this.ctx) return null; const rec = {}; rec.p = (async () => { await this.load(e[0]); const raw = await this.packs[e[0]]; if (!raw || !this.ctx) return null; return this.decode(raw.slice(e[1], e[1] + e[2])); })().catch((x) => { console.warn('声音打不开：' + n, x?.message); return null; });
    this.bufs.set(n, rec); const b = await rec.p; if (!b) { this.bufs.delete(n); return null; } rec.b = b; b.head = e.length > 6 ? 0 : this.head(b); b.name = n; rec.z = b.length * b.numberOfChannels * 4; this.bytes += rec.z; this.trim(); return b;
  }
  /** 按 32000 解开，省内存；老手机不认就用本来的 */
  decode(ab) { const O = globalThis.OfflineAudioContext || globalThis.webkitOfflineAudioContext; const go = (c, d) => new Promise((ok, no) => { const p = c.decodeAudioData(d, ok, no); p?.catch?.(no); }); try { this.off = this.off || new O(1, 1, 32000); } catch { this.off = this.ctx; } return go(this.off, ab); }
  head(b) { const d = b.getChannelData(0), n = Math.min(d.length, b.sampleRate * 0.08); for (let i = 0; i < n; i++) if (d[i] > 0.003 || d[i] < -0.003) return Math.max(0, i / b.sampleRate - 0.001); return 0; }
  trim() { if (this.bytes < KEEP) return; const live = new Set([...this.voices].map((v) => v.n)); if (this.cur) live.add(this.cur.name); for (const [n, r] of this.bufs) { if (this.bytes < KEEP * 0.8) break; if (!r.b || live.has(n) || DIR.音[n][0] === '先下') continue; this.bufs.delete(n); this.bytes -= r.z; } }
  pick(name) { const g = GROUPS[name]; if (!g) { if (!this.last['?' + name]) { this.last['?' + name] = 1; console.warn('没有这个声音：' + name); } return null; } if (g.length === 1) return g[0]; let i = Math.floor(Math.random() * (g.length - 1)); if (i >= (this.last[name] ?? g.length - 1)) i++; i %= g.length; this.last[name] = i; return g[i]; }

  // ---------- 远近、左右 ----------
  dist(p) { return p ? Math.hypot(p.x - this.ear.x, p.y - this.ear.y, p.z - this.ear.z) : 0; }
  hear(p, far) { if (!p) return [1, 0]; const e = this.ear, d = this.dist(p), k = clamp(1 - d / far, 0, 1), g = (k * k * (3 - 2 * k)) * (3 / (3 + Math.max(0, d - 1.5) * 0.55)); const s = d > 0.05 ? ((p.x - e.x) * e.rx + (p.y - e.y) * e.ry + (p.z - e.z) * e.rz) / d : 0; return [g, clamp(s * 0.85 * Math.min(1, d / 2.5), -1, 1)]; }
  /** 每帧：cam 是 three 的相机，who 是小人（没有就用相机的位置） */
  listen(cam, who) { const m = cam.matrixWorld.elements, e = this.ear, p = who || { x: m[12], y: m[13], z: m[14] }, l = Math.hypot(m[0], m[1], m[2]) || 1; e.x = p.x; e.y = p.y + (who ? 0.8 : 0); e.z = p.z; e.rx = m[0] / l; e.ry = m[1] / l; e.rz = m[2] / l; const t = performance.now(); if (t - this.tT > 45) { this.tT = t; if (this.on) this.tick(); } }
  tick() { for (const v of this.voices) if (v.at) this.place(v); for (const l of this.loops) { const d = this.dist(l.at), far = l.far; if (!l.v && !l.busy && (!l.at || d < far)) this.begin(l); else if (l.v && l.at && d > far * 1.12) { this.kill(l.v, 0.3); l.v = null; } } }
  place(v, now) { const [g, s] = this.hear(v.at, v.far), t = this.ctx.currentTime, q = g * v.vol; if (now) { v.g.gain.value = v.lg = q; if (v.p) v.p.pan.value = v.ls = s; return; } if (Math.abs(q - v.lg) > 0.004) { v.g.gain.setTargetAtTime(q, t, 0.05); v.lg = q; } if (v.p && Math.abs(s - v.ls) > 0.01) { v.p.pan.setTargetAtTime(s, t, 0.05); v.ls = s; } }
  /** 满 24 声：丢最远的；一样远丢最老的。新来的最远就不放它 */
  room(d) { if (this.voices.size < MAX) return true; let w = null, wd = -1; for (const v of this.voices) { const q = this.dist(v.at) - (v.loop && !v.at ? 1 : 0); if (q > wd) { wd = q; w = v; } } if (d > wd && d > 0) return false; this.kill(w, 0.02); return true; }
  kill(v, fade = 0.05) { if (!v || v.dead) return; v.dead = true; this.voices.delete(v); const t = this.ctx.currentTime, k = Math.max(0.008, fade); v.g.gain.cancelScheduledValues(t); v.g.gain.setTargetAtTime(0, t, k / 4); try { v.s.stop(t + k * 1.6 + 0.01); } catch { /* 已经停了 */ } }

  fire(n, b, o) {
    const c = this.ctx, e = DIR.音[n], s = c.createBufferSource(), g = c.createGain(), v = { n, s, g, at: o.at || null, far: o.far || e[4], vol: (o.vol ?? 1) * (o.raw ?? e[3]), loop: !!o.loop, lg: 0, ls: 0 }; if (!this.room(this.dist(v.at))) return null;
    s.buffer = b; s.playbackRate.value = o.rate || 1; let tail = s; if (o.cut) { const f = c.createBiquadFilter(); f.type = 'lowpass'; f.frequency.value = o.cut; f.Q.value = 0.3; s.connect(f); tail = f; } tail.connect(g); if ((v.at || o.pan) && c.createStereoPanner) { v.p = c.createStereoPanner(); v.p.pan.value = o.pan || 0; g.connect(v.p); v.p.connect(this.bus.sfx); } else g.connect(this.bus.sfx);
    this.place(v, true); if (!v.at && v.p) v.p.pan.value = o.pan || 0; const t = c.currentTime + (o.delay || 0); this.voices.add(v); s.onended = () => { v.dead = true; this.voices.delete(v); g.disconnect(); v.p?.disconnect(); };
    if (o.hold) { s.loop = true; s.loopStart = o.hold[0]; s.loopEnd = o.hold[0] + o.hold[1]; s.start(t, b.head); } else if (o.loop) { const a = e[6] * 0.6; s.loop = true; s.loopStart = a; s.loopEnd = a + e[5]; g.gain.value = 0; g.gain.setTargetAtTime(v.lg, t, 0.06); s.start(t, a + Math.random() * e[5]); } else s.start(t, b.head); return v;
  }
  /** 放一声 */
  play(name, o = {}) {
    if (!this.on) return null; if (DIR.琴[name] && !GROUPS[name]) return this.note(name, 60 + [0, 2, 4, 7, 9, 12][Math.floor(Math.random() * 6)] - (name === '大提琴' ? 12 : 0), { dur: 1.2, ...o }); if (ECHO[name]) { const h = [0, 0.26, 0.52].map((t, i) => this.play(ECHO[name], { ...o, delay: (o.delay || 0) + t, vol: (o.vol ?? 1) * 0.45 ** i })); return { stop: (f) => h.forEach((x) => x?.stop(f)), move: (p) => h.forEach((x) => x?.move(p)) }; } if (!GROUPS[name]) { const q = (WHO[o.who || this.me] || '小孩') + '_' + name; if (GROUPS[q]) name = q; } const n = this.pick(name); if (!n) return null; const e = DIR.音[n]; if (o.at && this.dist(o.at) > (o.far || e[4])) return null; if (o.at) o = { ...o, at: { x: o.at.x, y: o.at.y, z: o.at.z } };
    const q = { rate: 1, ...o }; if (GROUPS[name].length > 1 || o.jitter) q.rate *= 1 + (Math.random() - 0.5) * (o.jitter ?? 0.07); const h = { v: null, stop: (f) => { h.off = true; if (h.v) this.kill(h.v, f); }, move: (p) => { if (q.at) Object.assign(q.at, { x: p.x, y: p.y, z: p.z }); } };
    const r = this.bufs.get(n); if (r?.b) h.v = this.fire(n, r.b, q); else { const t = performance.now(); this.buf(n).then((b) => { if (b && this.on && !h.off && performance.now() - t < 350) h.v = this.fire(n, b, q); }); } return h; // 来晚了就不放，免得声画对不上
  }
  /** 一直响 */
  loop(name, o = {}) {
    const n = this.pick(name), e = n && DIR.音[n], l = { n, o, at: o.at ? { x: o.at.x, y: o.at.y, z: o.at.z } : null, far: o.far || (e ? e[4] : 1), vl: o.vol ?? 1, rt: o.rate || 1, v: null, busy: false }; const h = { get playing() { return !!l.v && !l.v.dead; }, stop: (f = 0.25) => { this.loops.delete(l); l.off = true; if (l.v) this.kill(l.v, f); l.v = null; }, move: (p) => { l.at = { x: p.x, y: p.y, z: p.z }; if (l.v) l.v.at = l.at; }, vol: (x) => { l.vl = x; if (l.v) { l.v.vol = x * e[3]; if (!l.v.at) { l.v.g.gain.setTargetAtTime(l.v.vol, this.ctx.currentTime, 0.05); l.v.lg = l.v.vol; } else this.place(l.v); } }, rate: (x) => { l.rt = x; l.v?.s.playbackRate.setTargetAtTime(x, this.ctx.currentTime, 0.06); } };
    if (e) { if (e.length < 7) console.warn('这个不是循环声：' + name); this.loops.add(l); if (this.on) this.tick(); } return h;
  }
  async begin(l) { l.busy = true; const b = await this.buf(l.n); l.busy = false; if (!b || l.off || !this.on || l.v) return; const v = this.fire(l.n, b, { at: l.at, vol: l.vl, rate: l.rt, far: l.far, pan: l.o.pan, loop: DIR.音[l.n].length > 6 }); if (!v) return; l.v = v; const end = v.s.onended; v.s.onended = () => { end(); if (l.v === v) l.v = null; }; }

  // ---------- 乐器 ----------
  /** 弹一个音 */
  note(inst, key, o = {}) {
    const S = DIR.琴[inst]; if (!this.on || !S) return { stop() {} }; const m = midi(key); if (o.at && this.dist(o.at) > (o.far || 32)) return { stop() {} }; let s = S[0]; for (const q of S) if (Math.abs(q[0] - m) < Math.abs(s[0] - m)) s = q;
    const vel = clamp(o.vel ?? 0.8, 0.05, 1), n = s[1], H = DIR.托[inst] || {}, rel = H.rel ?? 0.25, hold = H.loop?.[n], q = { at: o.at && { x: o.at.x, y: o.at.y, z: o.at.z }, pan: o.pan, far: o.far, delay: o.delay, rate: 2 ** ((m - s[0]) / 12), vol: (o.vol ?? 1) * vel ** 1.4, cut: vel < 0.75 && H.soft ? 900 + 9000 * vel * vel : 0, hold };
    const h = { v: null, stop: (f = rel) => { if (h.off) return; h.off = true; if (h.v) this.kill(h.v, f); } }, go = (b) => { if (!b || !this.on || h.off) return; h.v = this.fire(n, b, q); if (o.dur) setTimeout(() => h.stop(), (o.dur + (o.delay || 0)) * 1000); };
    const r = this.bufs.get(n); if (r?.b) go(r.b); else { const t = performance.now(); this.buf(n).then((b) => { if (performance.now() - t < 700) go(b); }); this.load(inst, true); } return h;
  }

  // ---------- 音乐 ----------
  async music(name, fade = 2) {
    if (name && !DIR.音[name]) { console.warn('没有这首曲：' + name); return; } this.want = name ? { name, fade } : null; const c = this.ctx; if (!c) return; if (this.cur?.name === name) return; const old = this.cur; this.cur = null;
    if (old) { const t = c.currentTime; old.g.gain.cancelScheduledValues(t); old.g.gain.setTargetAtTime(0, t, fade / 4); old.s.stop(t + fade * 1.6); const r = this.bufs.get(old.name); if (r?.b) { this.bytes -= r.z; this.bufs.delete(old.name); delete this.packs['曲_' + old.name]; } } if (!name) return;
    const b = await this.buf(name); if (!b || this.want?.name !== name || this.cur || !this.ctx) return; const e = DIR.音[name], s = c.createBufferSource(), g = c.createGain(), a = e[6] * 0.6; s.buffer = b; s.loop = true; s.loopStart = a; s.loopEnd = a + e[5]; g.gain.value = 0; g.gain.setTargetAtTime(e[3], c.currentTime, fade / 4); s.connect(g); g.connect(this.bus.music); s.start(0, a); this.cur = { name, s, g };
  }
  volume({ music, sfx }) { if (music != null) this.vols.music = clamp(music, 0, 1); if (sfx != null) this.vols.sfx = clamp(sfx, 0, 1); if (!this.ctx) return; const t = this.ctx.currentTime; this.bus.music.gain.setTargetAtTime(this.vols.music, t, 0.03); this.bus.sfx.gain.setTargetAtTime(this.vols.sfx, t, 0.03); this.out.gain.setTargetAtTime(this.muted ? 0 : 1, t, 0.02); }
  mute(on = !this.muted) { this.muted = !!on; this.volume({}); return this.muted; }

  // ---------- 小人 ----------
  /** 放一步。o.run：跑着（0–1） */
  step(mat, o = {}) { const n = '步_' + mat; return this.play(GROUPS[n] ? n : '步_石板', { ...o, vol: (o.vol ?? 1) * (0.65 + 0.35 * (o.run ?? 1)), jitter: 0.12 }); }
  /** 自己数步子：走快步子大一点。别的小人离得远就不放 */
  feet(id, p, speed, mat, dt, o = {}) { let l = this.legs.get(id); if (!l) this.legs.set(id, (l = { d: 0 })); if (speed < 0.4) { l.d = 0.25; return; } l.d += speed * dt; const len = (speed * Math.PI) / (5 + speed * 1.75); /* 和小人.js 迈脚的快慢一样 */ if (l.d < len) return; l.d %= len; const w = { ...(id === 'me' ? {} : { at: p, vol: 0.8 }), ...o }; this.step(mat, { run: clamp(speed / 6, 0, 1), ...w }); if ((l.n = (l.n || 0) + 1) % 2 && speed > 1.6) this.play('斗篷', { ...w, vol: (w.vol ?? 1) * clamp(speed / 6, 0.4, 1) }); }
  gone(id) { this.legs.delete(id); const r = this.legs.get('滚' + id); r?.h?.stop(); this.legs.delete('滚' + id); }
  /** 滚着的时候每帧叫：on = 在滚，speed = 多快 */
  rolling(id, on, speed, p) { const k = '滚' + id; let l = this.legs.get(k); if (on && !l) { l = { h: this.loop('滚', { ...(id === 'me' ? {} : { at: p }), vol: 0.9 }) }; this.legs.set(k, l); } if (!l) return; if (!on) { l.h.stop(0.12); this.legs.delete(k); return; } l.h.rate(clamp(0.6 + speed / 14, 0.6, 1.5)); if (p && id !== 'me') l.h.move(p); }
  /** 车：on 发动着没有，speed 米每秒 */
  car(id, on, speed = 0, at = null) {
    const k = '车' + id; let l = this.legs.get(k); if (!on) { if (l) { l.a.stop(0.4); l.b.stop(0.3); this.legs.delete(k); } return; } const o = at ? { at } : {}, s = Math.abs(speed), q = clamp(s / 2.5, 0, 1);
    if (!l) { this.play('汽车发动', o); l = { a: this.loop('汽车怠速', { ...o, vol: 0 }), b: this.loop('汽车开', { ...o, vol: 0 }), t: performance.now() }; this.legs.set(k, l); } if (at) { l.a.move(at); l.b.move(at); } const on2 = clamp((performance.now() - l.t - 900) / 500, 0, 1); l.a.vol((1 - q) * on2); l.b.vol(q * on2 * clamp(0.6 + s / 16, 0.6, 1)); l.a.rate(1.15 + q * 0.5); l.b.rate(clamp(0.75 + s / 9, 0.75, 1.9));
  }
  /** 电梯：moving 在不在动 */
  lift(id, moving, at = null) { const k = '梯' + id, l = this.legs.get(k), o = at ? { at } : {}; if (moving && !l) { this.play('电梯起步', o); this.legs.set(k, { h: this.loop('电梯走', o) }); } else if (moving) { if (at) l.h.move(at); } else if (l) { l.h.stop(0.35); this.legs.delete(k); this.play('电梯停稳', o); this.play('电梯到', { ...o, delay: 0.25 }); this.play('电梯门', { ...o, delay: 0.7 }); } }
  /** 地板钢琴第 i 个键（从 1 数） */
  floor(i, o = {}) { this.play('地板琴踩下', { at: o.at, vol: 0.6 }); return this.note('钢琴', 59 + i, { vel: 0.8, dur: 1.6, ...o }); }
  /** 表情 */
  emote(act, o = {}) { const v = o.vol ?? 1; if (act === 'laugh') this.play('笑', o); else if (act === 'cry') this.play('哭', o); else if (act === 'wave') this.play('嘿', o); else if (act === 'heart') this.play('牵手', o); else if (act === 'clap') for (let i = 0; i < 9; i++) this.play('拍手', { ...o, vol: v * (0.6 + 0.3 * Math.random()), delay: i * 0.27 }); else if (/^dance/.test(act)) { this.play('耶呼', { ...o, vol: v * 0.7 }); } }
  /** 身体.js 的事件 → 声音 */
  body(k, v, o = {}) {
    const P = (n, vol = 1, x) => this.play(n, { ...o, ...x, vol: vol * (o.vol ?? 1) }), some = (p) => Math.random() < p;
    switch (k) {
      case 'jump': P('跳'); P('斗篷'); if (some(0.15)) P('嘿', 0.7); break;
      case 'land': if (v > 9) P('重落地', clamp(v / 14, 0.5, 1)); else P('落地', clamp(v / 9, 0.3, 1)); break;
      case 'dive': P('扑'); P('斗篷', 1.5); if (some(0.45)) P('嘿'); break;
      case 'roll': P('扑', 0.5, { rate: 0.8 }); P('窸窣', 2); break;
      case 'bonk': P('撞翻', clamp(typeof v === 'number' ? v : 1, 0.5, 1)); if (some(0.7)) P('哎哟', 1, { delay: 0.05 }); break;
      case 'wall': P('撞墙', clamp((typeof v === 'number' ? v : 4) / 7, 0.4, 1)); break;
      case 'hit': P('撞人', clamp(v?.p ?? 0.5, 0.35, 1)); break;
      case 'boing': P(GROUPS.弹跳床 ? '弹跳床' : '跳'); break;
      case 'splash': P(GROUPS.入水 ? '入水' : '步_水', clamp((typeof v === 'number' ? v : 4) / 8, 0.35, 1)); break;
      case 'getup': P('爬起来'); P('窸窣', 1.6); break;
      case 'rescue': P('回来'); break;
      case 'laugh': P('笑'); break;
    }
  }
}
export const snd = new Snd();
