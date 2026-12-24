// 直连：同一个家里的几台设备，位置不绕服务器，自己传。连不上、断了，就走服务器，人不闪。
// 只认家里的网：.local 名字和内网地址。公网地址不发也不收；不用 STUN、TURN，不碰外面的服务。
// 接法：game.mods.push(directMod())。只有位置走这里，击掌、牵手、背人、拍一下、扔中、泼水、弹琴也抄一份；房间、位子、门、车、表情仍归服务器（见 联网接口.md）。
import { Smooth } from './平滑.js';

const SIG = 16, SIG_IN = 144, MOVE = 2, EVT = 3, FIVE = 6, HAND = 8, PIGGY = 9, ASK = 17, ANS = 18, MOVE_N = 19;
const ONCE = new Set([5, 10, 11, 12, 14]), DIRECT = new Set([FIVE, HAND, PIGGY, ...ONCE]); // 能抄近路的事：5 拍一下、10 扔中、11 泼水、12 弹琴敲鼓、14 吃喝（喂、碰杯）（这五样由这里认重）；击掌、牵手、背人自己会认
export const RULE = {
  OPEN: 5000, //     这么久没通，就算连不上
  WARM: 1000, //     通了以后，两条路一起送这么久，再只走直连
  PROBE: 250, //     多久问一声「在吗」
  BOTH: 2, DEAD: 8, // 连着几声没回：两条路都送；算断了
  FAR: 95, IDLE: 500, SOON: 40, // 走服务器：平常多久一回；全是直连时留底；换了动作时
  RETRY: [2000, 15000, 45000, 120000, 300000], SIG_MIN: 36, MAX_CAND: 8, GATHER: 500,
};

// ---------- 「只走服务器」的开关：默认关着（同一个家里就直连）。记在这台设备上 ----------
const KEY = 'castle-只走服务器';
export const relay = { on: false, get() { return this.on; }, set(v) { this.on = !!v; try { if (v) localStorage.setItem(KEY, '1'); else localStorage.removeItem(KEY); } catch { /* 存不了，这次有效 */ } return this.on; } };
try { relay.on = globalThis.localStorage?.getItem(KEY) === '1'; } catch { /* */ }

// ---------- 只认家里的地址 ----------
const v4 = (a) => { const m = /^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$/.exec(a); if (!m) return null; const n = m.slice(1).map(Number); return n.every((x) => x < 256) ? n : null; };
/** 家里的地址吗：.local 名字、10.x、172.16-31.x、192.168.x、fd 开头。别的一律不是 */
export function homeAddr(a) {
  if (typeof a !== 'string' || a.length > 80) return false; if (/^[0-9a-z-]{1,63}\.local$/i.test(a)) return true; const n = v4(a);
  if (n) return n[0] === 10 || (n[0] === 172 && n[1] >= 16 && n[1] <= 31) || (n[0] === 192 && n[1] === 168); return /^fd[0-9a-f]{2}:[0-9a-f:]{2,}$/i.test(a);
}
/** 一条候选 → [代号, 先后, 地址, 端口]；不是家里的、不是 host、不是 udp 的，回 null。别的字一个不留 */
export function homeCand(line) {
  const m = /^(?:a=)?candidate:([A-Za-z0-9+/]{1,32}) 1 (udp) (\d{1,10}) (\S+) (\d{1,5}) typ (\w+)/i.exec(String(line || '').trim()); if (!m || m[6] !== 'host') return null; return okCand([m[1], +m[3], m[4], +m[5]]);
}
function okCand(c) { return Array.isArray(c) && c.length === 4 && /^[A-Za-z0-9+/]{1,32}$/.test(c[0]) && Number.isInteger(c[1]) && c[1] > 0 && c[1] < 2 ** 32 && homeAddr(c[2]) && Number.isInteger(c[3]) && c[3] >= 1024 && c[3] < 65536 ? c : null; }

// ---------- 小纸条：只写几样，不传整张 SDP，所以地址混不进去 ----------
const one = (sdp, k) => (new RegExp(`^a=${k}:(.+?)\\s*$`, 'm').exec(sdp) || [])[1];
export function slim(k, n, sdp, cands) { return { k, n, u: one(sdp, 'ice-ufrag'), p: one(sdp, 'ice-pwd'), f: one(sdp, 'fingerprint'), s: one(sdp, 'setup'), c: cands }; }
export function checkNote(d) {
  if (!d || typeof d !== 'object' || !Number.isInteger(d.n)) return null; if (d.k === 'r') return { k: 'r', n: d.n }; if (d.k !== 'o' && d.k !== 'a') return null;
  const s = (x, re) => typeof x === 'string' && re.test(x); if (!s(d.u, /^[A-Za-z0-9+/_-]{4,256}$/) || !s(d.p, /^[A-Za-z0-9+/_-]{22,256}$/) || !s(d.f, /^sha-(256|384|512) [0-9A-Fa-f]{2}(:[0-9A-Fa-f]{2}){31,63}$/) || !s(d.s, /^(actpass|active|passive)$/) || !Array.isArray(d.c)) return null;
  return { k: d.k, n: d.n, u: d.u, p: d.p, f: d.f, s: d.s, c: d.c.slice(0, 24).filter(okCand).slice(0, RULE.MAX_CAND) };
}
export const fullSdp = (d) => ['v=0', `o=- ${(d.n >>> 0) + 1} 2 IN IP6 ::`, 's=-', 't=0 0', 'a=group:BUNDLE 0', 'm=application 9 UDP/DTLS/SCTP webrtc-datachannel', 'c=IN IP6 ::', `a=ice-ufrag:${d.u}`, `a=ice-pwd:${d.p}`, `a=fingerprint:${d.f}`, `a=setup:${d.s}`, 'a=mid:0', 'a=sctp-port:5000', 'a=max-message-size:65536', ''].join('\r\n');
const line = (c) => `candidate:${c[0]} 1 udp ${c[1]} ${c[2]} ${c[3]} typ host`;

// ---------- 和一个人的直连 ----------
class Link {
  constructor(hub, slot, who, n, first) {
    this.hub = hub; this.slot = slot; this.who = who; this.n = n; this.first = first; this.t0 = performance.now(); this.dead = false; this.openAt = 0; this.goodAt = 0; this.miss = 0; this.seq = 0; this.wait = new Map(); this.rtts = []; this.askAt = 0; this.stat = { ask: 0, ans: 0, in: 0, out: 0, bad: 0 }; this.tok = 40; this.tokAt = this.t0; this.mine = [];
    const pc = (this.pc = new RTCPeerConnection({ iceServers: [] })); pc.onicecandidate = (e) => { if (!e.candidate) return this.gathered?.(); this.hub.saw(e.candidate.candidate); const c = homeCand(e.candidate.candidate); if (c && this.mine.length < RULE.MAX_CAND) this.mine.push(c); };
    pc.onconnectionstatechange = () => { const s = pc.connectionState; if (s === 'failed' || s === 'closed') this.close('断了'); else if (s === 'disconnected') this.miss = Math.max(this.miss, RULE.BOTH); };
    const dc = (this.dc = pc.createDataChannel('p', { negotiated: true, id: 0, ordered: false, maxRetransmits: 0 })); dc.binaryType = 'arraybuffer'; dc.onopen = () => { this.openAt = performance.now(); this.ask(this.openAt); }; dc.onclose = () => this.close('断了'); dc.onerror = () => {}; dc.onmessage = (e) => this.read(e.data);
  }
  /** 号小的先递纸条，号大的回一张 */
  async start(note) {
    try {
      const pc = this.pc; if (note) await pc.setRemoteDescription({ type: 'offer', sdp: fullSdp(note) }); if (this.dead) return;
      const all = new Promise((ok) => { this.gathered = ok; }), d = note ? await pc.createAnswer() : await pc.createOffer(); await pc.setLocalDescription(d); const t = performance.now();
      await Promise.race([all, nap(RULE.GATHER)]); while (!this.mine.length && !this.dead && pc.iceGatheringState !== 'complete' && performance.now() - t < 1500) await nap(50); if (this.dead) return;
      this.hub.post(this.slot, slim(note ? 'a' : 'o', this.n, pc.localDescription.sdp, this.hub.o.noCand ? [] : this.mine)); if (note) await this.add(note.c);
    } catch (e) { this.why = String(e?.message || e); this.close('开不了'); }
  }
  async answer(note) { if (this.got || this.dead) return; this.got = true; try { await this.pc.setRemoteDescription({ type: 'answer', sdp: fullSdp(note) }); await this.add(note.c); } catch (e) { this.why = String(e?.message || e); this.close('开不了'); } }
  async add(L) { for (const c of L) { if (this.dead) return; try { await this.pc.addIceCandidate({ candidate: line(c), sdpMid: '0', sdpMLineIndex: 0 }); } catch { /* 这条认不得，试下一条 */ } } }
  ask(t) { if (this.dc.readyState !== 'open') return; this.askAt = t; const b = new DataView(new ArrayBuffer(5)); b.setUint8(0, ASK); b.setUint32(1, ++this.seq, true); this.wait.set(this.seq, t); if (this.wait.size > 40) this.wait.delete(this.wait.keys().next().value); this.miss++; this.stat.ask++; try { this.dc.send(b); } catch { /* */ } }
  read(d) {
    if (this.dead || !(d instanceof ArrayBuffer)) return; const t = performance.now(); this.tok = Math.min(120, this.tok + (t - this.tokAt) * 0.12); this.tokAt = t; if (--this.tok < 0) return; // 每秒最多 120 条，多的不看
    const v = new DataView(d), n = d.byteLength, k = n ? v.getUint8(0) : 0;
    if (k === ASK && n === 5) { const u = new Uint8Array(d.slice(0)); u[0] = ANS; try { this.dc.send(u); } catch { /* */ } }
    else if (k === ANS && n === 5) { const s = v.getUint32(1, true), a = this.wait.get(s); if (a === undefined) return; this.wait.delete(s); this.miss = 0; this.stat.ans++; this.rtts.push(t - a); if (this.rtts.length > 1200) this.rtts.shift(); if (!this.goodAt && this.stat.ans >= 3) { this.goodAt = t; this.hub.did('通了', this.slot, t - this.t0); } }
    else if (k === MOVE && n === MOVE_N) { const net = this.hub.net, late = (v.getUint32(1, true) - net.now()) | 0; if (late > 3000 || late < -8000 || v.getUint8(16) > 12 || v.getUint8(17) > 80) { this.stat.bad++; return; } this.stat.in++; net.gotMove(this.slot, v, 1); } // 和服务器一样的规矩；只能说自己这个号的事
    else if (k === EVT && n >= 4 && n <= 8 && DIRECT.has(v.getUint8(1))) this.hub.event(true, this.slot, v.getUint8(1), new Int8Array(d, 2), new Uint8Array(d, 2)); // 名单上的抄近路；别的事件一律走服务器
    else this.stat.bad++;
  }
  /** 现在能送吗 */ get up() { return !this.dead && this.goodAt > 0 && this.dc.readyState === 'open' && this.miss < RULE.DEAD; }
  /** 稳到只走它就够吗 */ sure(t) { return this.up && this.miss <= RULE.BOTH && t - this.goodAt > RULE.WARM; }
  frame(t) {
    if (this.dead) return; if (this.openAt && t - this.askAt >= (this.goodAt ? this.hub.probe : 60)) this.ask(t);
    if (!this.goodAt && t - this.t0 > RULE.OPEN) this.close('没连上'); else if (this.goodAt && this.miss >= RULE.DEAD) this.close('断了');
  }
  close(why) { if (this.dead) return; this.dead = true; this.end = why; this.gathered?.(); const { pc, dc } = this; dc.onopen = dc.onclose = dc.onmessage = pc.onicecandidate = pc.onconnectionstatechange = null; try { dc.close(); } catch { /* */ } try { pc.close(); } catch { /* */ } this.hub.lost(this, why); }
}
const nap = (ms) => new Promise((r) => setTimeout(r, ms));

// ---------- 一间房里的所有直连 ----------
export class Direct {
  /** o: { noCand（试验：不给候选）, off（不开直连，只要平滑）, probe（多久问一声）, log(事, 几号, 毫秒) } */
  constructor(net, who, o = {}) {
    this.net = net; this.who = who; this.o = o; this.probe = o.probe || RULE.PROBE; this.links = new Map(); this.tryAt = new Map(); this.sent = []; this.raw = []; this.notes = []; this.pend = null; this.srvAt = 0; this.last = null; this.srv = 0; this.calm = 0; this.prev = 0; this.able = !o.off && typeof RTCPeerConnection === 'function';
    net.outMove = (u) => this.out(u); net.near = (u) => { for (const l of this.links.values()) if (l.up) try { l.dc.send(u); } catch { /* 服务器那份会到 */ } }; net.on.other = (u) => this.got(u); this.ev = []; this.tell = net.on.evt; net.on.evt = (...x) => this.event(false, ...x);
  }
  /** 同一件事，直连和服务器各来一份：先到的算，后到的那份丢掉。直连丢了包，服务器那份照样算；连着做两回一样的，就算两回 */
  event(near, s, k, a, u) { if (ONCE.has(k)) { const t = performance.now(), id = `${s},${k},${u.join()}`; this.ev = this.ev.filter((x) => t - x.t < 5000); const i = this.ev.findIndex((x) => x.id === id && x.near !== near); if (i >= 0) { this.ev.splice(i, 1); return; } this.ev.push({ id, near, t }); } this.tell?.(s, k, a, u); }
  did(a, slot, ms) { this.o.log?.(a, slot, Math.round(ms)); }
  saw(c) { if (this.raw.length < 200) this.raw.push(c); } //                    浏览器给的原样（只留在自己这儿，试验时对照用）
  post(slot, d) { const t = performance.now(); this.notes = this.notes.filter((x) => t - x < 60000); if (this.notes.length >= RULE.SIG_MIN || !this.net.ok) return false; const s = new TextEncoder().encode(JSON.stringify(d)); if (s.length > 4000) return false; this.old(this.net.ws); this.notes.push(t); if (d.c && this.sent.length < 400) this.sent.push(...d.c.map(line)); const u = new Uint8Array(s.length + 2); u[0] = SIG; u[1] = slot; u.set(s, 2); this.net.send(u); return true; }
  /** 服务器还是旧版（1.0.2，不认小纸条）：它会嫌长断开一次。认出来就不再递，底座自己接回来，照旧走服务器 */
  old(ws) { if (!ws || this.heard === ws) return; this.heard = ws; ws.addEventListener?.('close', (e) => { if (e.code !== 1009) return; this.able = false; this.oldSrv = true; this.did('服务器是旧版，不直连', -1, 0); for (const l of [...this.links.values()]) l.close('收了'); }); }
  /** 开、关直连。关了马上收线，位置改走服务器，人不断开 */
  turn(v) { v = !!v && !this.oldSrv && typeof RTCPeerConnection === 'function'; if (v === this.able) return; this.able = v; for (const l of [...this.links.values()]) l.close('收了'); this.tryAt.clear(); this.calm = 0; }
  got(u) {
    if (!this.able || u[0] !== SIG_IN || u.length < 4 || u.length > 4096) return; const slot = u[1], o = this.who.get(slot); if (!o || slot === this.net.slot) return; let d; try { d = checkNote(JSON.parse(new TextDecoder().decode(u.subarray(2)))); } catch { return; } if (!d) return; const l = this.links.get(slot), low = this.net.slot < slot;
    if (d.k === 'a') { if (low && l && l.n === d.n) l.answer(d); }
    else if (d.k === 'r') { const t = performance.now(); if (low && !l?.up && !(l && t - l.t0 < 1500)) { l?.close('换新的'); const r = this.tryAt.get(slot) || { at: 0 }; r.n = 0; r.at = t; this.tryAt.set(slot, r); } }
    else if (!low) { l?.close('换新的'); const k = new Link(this, slot, o, d.n, false); this.links.set(slot, k); k.start(d); }
  }
  again(slot, ms) { const r = this.tryAt.get(slot) || { n: 0, at: 0 }; r.at = Math.min(r.at || Infinity, performance.now() + ms); this.tryAt.set(slot, r); }
  lost(l, why) {
    if (this.links.get(l.slot) !== l) return; this.links.delete(l.slot); const t = performance.now(); this.did(why, l.slot, t - (l.goodAt || l.t0)); this.srvAt = 0; const r = this.tryAt.get(l.slot) || { n: 0 }; if (l.goodAt && t - l.goodAt > 10000) r.n = 0; r.at = t + RULE.RETRY[Math.min(r.n, RULE.RETRY.length - 1)]; r.n++; this.tryAt.set(l.slot, r); this.flush(t);
  }
  /** 自己的位置：能直连的直接给；还有人要靠服务器，就也给服务器（只留最新的一条） */
  out(u) {
    const t = performance.now(); let need = false; for (const [s, o] of this.who) { const l = this.links.get(s); if (l?.up && l.dc.bufferedAmount < 400) { try { l.dc.send(u); l.stat.out++; } catch { /* */ } } if (!o.off && !l?.sure(t)) need = true; }
    this.need = need; const k = `${u[16]},${u[17]},${u[18] >> 5},${!(u[13] || u[14] || u[15])}`; if (k !== this.last) { this.last = k; this.soon = true; } this.pend = u; this.flush(t); return true;
  }
  flush(t) { const ws = this.net.ws; if (!this.pend || !this.net.ok || ws?.bufferedAmount > 0) return; if (t - this.srvAt < (this.soon ? RULE.SOON : this.need ? RULE.FAR : RULE.IDLE)) return; this.srvAt = t; this.soon = false; this.srv++; this.net.raw(this.pend); this.pend = null; }
  frame(t = performance.now()) {
    this.calm = t - this.prev < 120 ? this.calm + 1 : 0; this.prev = t;
    for (const [s, l] of this.links) { if (this.who.get(s) !== l.who) { l.close('走了'); this.tryAt.delete(s); } else l.frame(t); }
    for (const s of this.tryAt.keys()) if (!this.who.has(s)) this.tryAt.delete(s);
    for (const [s, o] of this.who) {
      if (!(o.track instanceof Smooth)) o.track = new Smooth(o.track); const l = this.links.get(s); o.track.near = !!l?.up && l.miss <= RULE.BOTH; if (!this.able || !this.net.ok) continue; const r = this.tryAt.get(s);
      if (o.off) { if (r) r.back = true; continue; } if (!r) { this.again(s, 300); continue; } if (r.back) { r.back = false; r.n = 0; if (!l) r.at = t + 300; } if (this.net.slot > s) { this.nudge(s, l, r, t); continue; } if (l || t < r.at) continue;
      const k = new Link(this, s, o, Math.floor(Math.random() * 2 ** 31), true); this.links.set(s, k); r.at = 0; k.start();
    }
    this.flush(t);
  }
  /** 号大的只等着应门。可刚进来装东西时会卡住，错过敲门：等画面稳了还没通，就说一声「再来」。最多说 4 次 */
  nudge(s, l, r, t) { r.born ||= t; if (l?.up || this.calm < 20 || t - Math.max(r.born, l?.t0 || 0, r.ask || 0) < (r.ask ? 20000 : 2500) || (r.asks || 0) >= 4) return; r.ask = t; r.asks = (r.asks || 0) + 1; this.post(s, { k: 'r', n: 0 }); }
  /** 换了网：马上再试 */
  wake() { for (const [s] of this.who) { const l = this.links.get(s); if (l?.up && l.miss < RULE.BOTH) continue; if (this.net.slot < s) { const r = this.tryAt.get(s); if (r) { r.n = 0; r.at = 0; } } else this.post(s, { k: 'r', n: 0 }); } }
  count() { let a = 0, b = 0; for (const [s, o] of this.who) { if (o.off) continue; if (this.links.get(s)?.up) a++; else b++; } return [a, b]; }
  close() { if (this.net.outMove) this.net.outMove = null; this.net.near = null; this.net.on.other = null; this.net.on.evt = this.tell; this.able = false; for (const l of [...this.links.values()]) l.close('收了'); this.links.clear(); }
}

// ---------- 接进游戏 ----------
const CSS = '.g-lk{display:flex;width:max-content;margin:14px auto 0;align-items:center;gap:6px;padding:4px 10px;border-radius:999px;background:rgba(30,24,40,.55);color:#fff;font-size:13px;line-height:1.4;white-space:nowrap}.g-lk[hidden]{display:none}.g-lk i{width:9px;height:9px;border-radius:50%;background:#ffb84d;flex:none}.g-lk.on i{background:#5fe08a}.g-lk.mix i{background:linear-gradient(90deg,#5fe08a 50%,#ffb84d 50%)}';
export const lampText = (a, b) => (a + b === 0 ? '' : !b ? '直连' : !a ? '走服务器' : `${a} 个直连，${b} 个走服务器`);
/** 直连加平滑。用法：game.mods.push(directMod()) */
export function directMod(o = {}) {
  let g = null, hub = null, lamp = null, was = null; const wake = () => hub?.wake(), bye = () => { for (const l of hub ? [...hub.links.values()] : []) l.close('收了'); };
  const light = () => { const top = g.net?.el; if (!top) return; /* 平时看不见，只在「一起玩」窗口最底下 */ if (!lamp) { const s = document.createElement('style'); s.textContent = CSS; document.head.append(s); lamp = document.createElement('span'); lamp.className = 'g-lk'; lamp.hidden = true; lamp.append(document.createElement('i'), document.createElement('b')); lamp.lastChild.style.fontWeight = '500'; lamp.setAttribute('role', 'status'); } if (lamp.parentNode !== top) top.append(lamp); const [a, b] = hub && g.net.on !== false ? hub.count() : [0, 0], t = lampText(a, b); if (t === was) return; was = t; lamp.hidden = !t; lamp.lastChild.textContent = t; lamp.className = `g-lk${a && !b ? ' on' : a ? ' mix' : ''}`; lamp.title = !t ? '' : a && !b ? '几台设备在同一个家里，位置直接传，最快' : '位置经过服务器传，会慢一点'; };
  const off = () => !!(o.off || g.params?.direct === '0' || relay.on);
  return {
    get hub() { return hub; },
    init(game) { g = game; addEventListener('online', wake); addEventListener('pagehide', bye); navigator.connection?.addEventListener?.('change', wake); },
    frame() { if (!g?.net) return; const net = g.net.net; if (net !== hub?.net) { hub?.close(); hub = net ? new Direct(net, g.net.who, { ...o, off: off() }) : null; } hub?.turn(!off()); hub?.frame(); light(); },
    dispose() { hub?.close(); hub = null; lamp?.remove(); removeEventListener('online', wake); removeEventListener('pagehide', bye); navigator.connection?.removeEventListener?.('change', wake); },
  };
}
