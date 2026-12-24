// 房间服务端：只转发、只管「位子是谁的、门开没开」。东西全在内存里，人走光半小时后整间房忘掉；空房最多留 50 间，多了先清最老的，有人的房不清。
// 不写文件、不记日志里的地址、不收名字文字。开法见 README。
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path'; import crypto from 'node:crypto';
import { WebSocketServer } from 'ws';
import { VER, MAXP, ABC, CODE_LEN, MOVE_LEN, OBJ_LEN, C, SV, ERR, EV, OP, putObj, cleanCode } from '../../../web/src/game/网规.js';
import { LOCK as DOOR_LOCK, OUT as DOOR_OUT, DOOR, SHUT, ASKED, NOHOST } from '../../../web/src/game/联网/锁门.js';

const E = process.env, PORT = +(E.PORT || 4407), HOST = E.HOST || '127.0.0.1', MAX_ROOMS = +(E.MAX_ROOMS || 200), MAX_CONN = +(E.MAX_CONN || 900), PER_IP = +(E.PER_IP || 24), KEEP = +(E.KEEP_MS || 30000), EMPTY = +(E.EMPTY_MS || 1800000), MAX_EMPTY = +(E.MAX_EMPTY || 50), TICK = +(E.TICK_MS || 33), PROXY = E.TRUST_PROXY === '1', ORIGINS = (E.ORIGINS || '').split(',').map((x) => x.trim()).filter(Boolean), BAD = +(E.BAD_PER_MIN || 15), MADE = +(E.MADE_PER_MIN || 12), STATIC = (E.STATIC || '').split(path.delimiter).filter(Boolean).map((p) => path.resolve(p));
const HOMES = new Set((E.HOME_CODES || '').split(',').map((x) => cleanCode(x)).filter(Boolean)), IDLE = +(E.IDLE_MS || 60000); // 家里的固定房号：只从设置里来，不写在这里。不占名额、不会被挤、服务重开了也还在
const KEPT = new Map(), FORGET = 30 * 86400000; // 家里的固定房空了，也记着谁先来的，不然外人先到就成了开房那位。三十天没来过的才忘；服务重开会全忘
const GOT = Buffer.from([1]), LOCK = 60000, LOOK_RATE = 0.001, LOOK_KEEP = 3, OWN = 8, OBJS = 4096, BRIEF = 30000, BRIEF_KEEP = Math.min(KEEP, 10000), LINE_RATE = +(E.LINE_RATE || 20) / 1000, LINE_KEEP = +(E.LINE_KEEP || 60); // 一样东西最多占一分钟；换样子每人每秒一条，能攒三条；每人最多占 8 样；待不到半分钟就断的，位子只留 10 秒；报房号进门的，全服每秒 20 个，能攒 60 个
const okLook = (l) => l[0] < 8 && l[1] < 16 && l[2] < 16; let born = 0;
/** 不带凭证、报房号进门的，全服一起排：每秒 20 个，能攒 60 个。号对不对都一样算，猜房号就慢了。带凭证的老朋友不用排，外人猛猜也挡不住他回来。同一处最多用掉四分之三（每秒 15 个，能攒 45 个），留点给别处第一次来的家里人。只有认得出地址时（TRUST_PROXY=1）才分 */
let line = LINE_KEEP, lineT = performance.now(); const turn = (ip) => { const t = performance.now(); line = Math.min(LINE_KEEP, line + (t - lineT) * LINE_RATE); lineT = t; ip.line = Math.min(LINE_KEEP * SHARE, ip.line + (t - ip.lineT) * LINE_RATE * SHARE); ip.lineT = t; if (line < 1 || ip.line < 1) return false; line--; ip.line--; return true; }; // 样子 8 种，名字两张词表各 16 个
const VERSION = '1.3.1', t0 = performance.now(), now = () => (performance.now() - t0 + 1000) >>> 0;
// 牵线：直连用的小纸条，[16, 给几号, 内容…] → [144, 几号给的, 内容…]。只转给同房的那一个人，不看、不存、不记
const SIG = 16, SIG_OUT = 144, SIG_MAX = 4096, SIG_PER_MIN = 40, SMALL = 64;
// 位置：每人每秒最多收 10 回（GAP），每回只有最新的。HOLD 回没收到回信就先不发，等通了直接发最新的，不排长队
// 事件：1 到 40 号都转（号码见 道具互动表 wire.ev）。每人每秒 12 件，能攒 16 件，弹琴够用；多的丢掉，不断线、不欠账
const EV_MAX = 40, EV_RATE = 0.012, EV_KEEP = 16;
const GAP = +(E.GAP_MS || 90), HOLD = +(E.HOLD || 12);
const rooms = new Map(), ips = new Map(); let conns = 0, extra = 0; const SPARE = 16, SPARE_IP = PROXY ? 12 : SPARE, SHARE = PROXY ? 0.75 : 1, st = { in: 0, out: 0, drop: 0, kick: 0, peak: 0 };
// 只收自家网址和本机来的。写了 ORIGINS（如 https://example.com，多个用逗号分开）就只认那几个；没写就只认本机网页、和自己同一个主机名的网页、本机脚本（脚本没有来源头）
const okFrom = (q) => { const o = q.headers.origin; if (ORIGINS.length) return ORIGINS.includes(o); if (!o) return /^(::1|127\.|::ffff:127\.)/.test(q.socket.remoteAddress || '') && !q.headers['x-forwarded-for'] && !q.headers['x-real-ip']; try { const u = new URL(o); return ['localhost', '127.0.0.1', '[::1]'].includes(u.hostname) || u.host === q.headers.host; } catch { return false; } };
const salt = crypto.randomBytes(16); // 地址只留打散后的样子，用来限次数，一分钟就忘
const ipKey = (q) => crypto.createHash('sha256').update(salt).update(String((PROXY && String(q.headers['x-real-ip'] || q.headers['x-forwarded-for'] || '').split(',').pop().trim()) || q.socket.remoteAddress)).digest('base64').slice(0, 12);
const ipOf = (k) => { let r = ips.get(k); if (!r) ips.set(k, (r = { n: 0, x: 0, xs: 0, bad: 0, made: 0, line: LINE_KEEP * SHARE, lineT: performance.now(), at: Date.now() })); return r; };
setInterval(() => { for (const [k, r] of ips) { r.bad = 0; r.made = 0; r.xs = 0; if (!r.n) ips.delete(k); } }, 60000).unref();
const newCode = () => { for (;;) { let s = ''; for (let i = 0; i < CODE_LEN; i++) s += ABC[crypto.randomInt(ABC.length)]; if (!rooms.has(s)) return s; } };
/** 空着的房，最老的在前 */
const empties = () => [...rooms.values()].filter((r) => r.emptyAt && !r.live && !r.two && !HOMES.has(r.code)).sort((a, b) => a.emptyAt - b.emptyAt);

class Room {
  constructor(code) { this.code = code; this.s = new Array(MAXP).fill(null); this.objs = new Map(); this.emptyAt = 0; this.lock = false; this.pals = null; this.by = 0; this.old = (HOMES.has(code) && KEPT.get(code)) || new Map(); /* 凭证 → { b 第几个来的, t 几时走的（0 是在）, ok 他真收到过凭证 }：回来了还照原来的算 */ if (HOMES.has(code)) { KEPT.set(code, this.old); this.tidy(); } }
  /** 三十天没来过的，忘掉 */
  tidy() { for (const [x, v] of this.old) if (v.t && Date.now() - v.t > FORGET) this.old.delete(x); }
  /** 开房那位是第几个来的：记得的凭证里最早的那个，他这会儿在不在都算 */
  get first() { let b = Infinity; for (const v of this.old.values()) if (v.b < b && (v.ok || !v.t)) b = v.b; return b; } // 头一回来、回信就丢了的：他没有凭证，走了就不算，不然谁也管不了门
  /** 管门的：只有开房那位。断了线、位子还留着也是他；位子没了就空着，谁也接不过去，等他带凭证回来 */
  get host() { const b = this.first; return this.s.find((p) => p?.born === b) || null; }
  door() { this.cast(Buffer.from([DOOR, this.host?.slot ?? NOHOST, this.lock ? 1 : 0])); }
  /** 锁上：只认这会儿有位子的人，和比锁门的人来得早的人。锁一直在，房里一个人都没了才开 */
  shut(v) { this.lock = v; this.by = v ? this.first : 0; this.pals = v ? new Set(this.s.filter(Boolean).map((p) => p.token.toString('hex'))) : null; this.door(); }
  get live() { let n = 0; for (const p of this.s) if (p?.ws) n++; return n; }
  cast(b, but = -1) { for (const p of this.s) if (p?.ws && p.slot !== but) tx(p.ws, b); }
  obj(id) { let q = this.objs.get(id); if (!q) { if (this.objs.size >= OBJS) return null; this.objs.set(id, (q = { id, owner: 255, val: 0, near: 0, t: now(), pos: null })); } return q; }
  tell(q) { const b = Buffer.alloc(1 + OBJ_LEN), v = new DataView(b.buffer, b.byteOffset, b.length); b[0] = SV.OBJ; putObj(v, 1, q); this.cast(b); }
  /** 他又占一样。多过 8 样，最早占的那样放开 */
  own(p, q) { const L = (p.own ||= new Set()); L.delete(q.id); L.add(q.id); if (L.size <= OWN) return; const id = L.values().next().value, o = this.objs.get(id); L.delete(id); if (o?.owner === p.slot) { o.owner = 255; o.t = now(); this.tell(o); } }
  gone(p) { this.s[p.slot] = null; for (const q of this.objs.values()) { let ch = false; if (q.owner === p.slot) { q.owner = 255; q.t = now(); ch = true; } if (q.near & (1 << p.slot)) { q.near &= ~(1 << p.slot); ch ||= !q.near; if (!q.near) q.t = now(); } if (ch) this.tell(q); } const o = this.old.get(p.token.toString('hex')); if (o) o.t = Date.now(); if (this.lock && !this.s.some(Boolean)) { this.lock = false; this.pals = null; } this.cast(Buffer.from([SV.LEAVE, p.slot, 1])); this.door(); }
}
function tx(ws, b) { if (ws.readyState !== 1) return; if (ws.bufferedAmount > 1 << 20) { ws.terminate(); return; } st.out += b.length; ws.send(b, { binary: true }); }
const err = (ws, c) => { tx(ws, Buffer.from([SV.ERR, c])); ws.close(4000 + c); setTimeout(() => ws.terminate(), 2000).unref(); }; // 说完两秒还不走，直接断，不让他占着线

// 房间号对的一律放行；猜错当场断开，再按次数限
function onHello(ws, b) {
  if (b.length !== 2 + CODE_LEN + 16 + 3) return strike(ws, 9); if (b[1] !== VER) return err(ws, ERR.VERSION); const ip = ipOf(ws.ip), look = Buffer.from(b.subarray(2 + CODE_LEN + 16)), tok = Buffer.from(b.subarray(2 + CODE_LEN, 2 + CODE_LEN + 16)), mk = b[2] === 0; if (!okLook(look)) return strike(ws, 9); let r, back = 0;
  if (mk) { if (ws.x) return err(ws, ERR.BUSY); if (ip.made >= MADE) return err(ws, ERR.SLOW); if ([...rooms.keys()].filter((c) => !HOMES.has(c)).length >= MAX_ROOMS) { const e = empties()[0]; if (!e) return err(ws, ERR.BUSY); rooms.delete(e.code); } /* 满了：先让最老的空房腾地方 */ ip.made++; r = new Room(newCode()); rooms.set(r.code, r); }
  else { const code = cleanCode(b.toString('latin1', 2, 2 + CODE_LEN)); r = code && rooms.get(code); const kn = tok.toString('hex'); r?.tidy(); if (!(r?.old ?? KEPT.get(code))?.has(kn) && !turn(ip)) { st.drop++; return ws.terminate(); } if (ws.x && !HOMES.has(code)) { ip.bad++; return err(ws, ERR.BUSY); } /* 多留的线只给家里的固定房号；先排队再说，不能拿来快快猜号 */ if (!r && HOMES.has(code)) rooms.set(code, (r = new Room(code))); if (!r) { ip.bad++; return err(ws, ip.bad > BAD ? ERR.SLOW : ERR.NOROOM); } }
  let p = tok.some((x) => x) ? r.s.find((q) => q && crypto.timingSafeEqual(q.token, tok)) : null;
  if (p) { back = 1; if (p.ws) { const o = p.ws; p.ws = null; o.p = null; err(o, ERR.REPLACED); } p.look = look; }
  else {
    const k = tok.toString('hex'), was = r.old.get(k); if (r.lock && !r.pals.has(k) && !(was?.b < r.by)) return err(ws, SHUT); let i = r.s.indexOf(null); if (i < 0) { if (!was || was.b !== r.first) return err(ws, ERR.FULL); /* 开房那位回来，位子却坐满了：最晚来的那个让给他 */ const q = r.s.reduce((x, y) => (y.born > x.born ? y : x)), o = q.ws; if (o) { q.ws = null; o.p = null; err(o, ERR.FULL); } i = q.slot; r.gone(q); } p = r.s[i] = { slot: i, token: was ? tok : crypto.randomBytes(16), look, last: null, ws: null, offAt: 0, born: was?.b ?? ++born, at: Date.now() }; // 老朋友沿用原来的凭证：回信丢了，他手里那张照样能用
    const n = p.token.toString('hex'); r.old.delete(k); r.old.set(n, { b: p.born, t: 0, ok: !!was }); if (r.old.size > 64) { let z = n; for (const [x, v] of r.old) if (v.b > r.old.get(z).b) z = x; r.old.delete(z); } /* 记不下了忘最晚来的：外人进进出出，挤不掉家里人 */ if (r.lock) { r.pals.delete(k); r.pals.add(n); }
  }
  p.ws = ws; p.offAt = 0; ws.p = p; ws.r = r; r.emptyAt = 0; r.two ||= r.s.filter(Boolean).length > 1;
  const L = r.s.filter(Boolean), O = [...r.objs.values()], w = Buffer.alloc(1 + 1 + 16 + CODE_LEN + 4 + 2 + L.length * 5 + 2 + O.length * OBJ_LEN), v = new DataView(w.buffer, w.byteOffset, w.length); let o = 0;
  w[o++] = SV.WELCOME; w[o++] = p.slot; p.token.copy(w, o); o += 16; w.write(r.code, o, 'latin1'); o += CODE_LEN; v.setUint32(o, now(), true); o += 4; w[o++] = back; w[o++] = L.length; for (const q of L) { w[o++] = q.slot; w[o++] = q.ws ? 1 : 0; q.look.copy(w, o); o += 3; } v.setUint16(o, O.length, true); o += 2; for (const q of O) { putObj(v, o, q); o += OBJ_LEN; }
  tx(ws, w); r.cast(Buffer.from([SV.JOIN, p.slot, 1, ...p.look]), p.slot); const m = L.filter((q) => q.last && q !== p); if (m.length) tx(ws, Buffer.concat([Buffer.from([SV.MOVES]), ...m.flatMap((q) => [Buffer.from([q.slot]), q.last])])); r.door(); ws.ping(GOT); // 他回了这一声，就是真收到凭证了
}
function onObj(p, r, b) {
  if (b.length !== 5 && b.length !== 13) return false; const id = b.readUInt16LE(1), op = b[3], val = b[4], me = 1 << p.slot; if (id >= OBJS || op < OP.CLAIM || op > OP.START) return false; if (!r.objs.has(id) && (op === OP.FREE || (op === OP.NEAR && !val))) return true; /* 没动过的东西，放开、走开都不用记 */ const q = r.obj(id); if (!q) return true; const data = b.length === 13 ? [5, 7, 9, 11].map((k) => b.readInt16LE(k)) : null;
  if (op === OP.CLAIM) { if (q.owner === 255 || q.owner === p.slot) { q.owner = p.slot; q.val = val; q.t = now(); r.tell(q); r.own(p, q); } else { const w = Buffer.alloc(1 + OBJ_LEN); w[0] = SV.OBJ; putObj(new DataView(w.buffer, w.byteOffset, w.length), 1, q); tx(p.ws, w); } }
  else if (op === OP.FREE) { if (q.owner !== p.slot) return true; p.own?.delete(q.id); q.owner = 255; q.val = val; q.t = now(); if (data) q.pos = data; r.tell(q); }
  else if (op === OP.SET) { if (q.owner !== 255 && q.owner !== p.slot) return true; q.val = val; q.t = now(); if (data) q.pos = data; r.tell(q); }
  else if (op === OP.START) { if (q.val && ((now() - q.t) | 0) < Math.min(q.val * 1000, LOCK)) return true; q.val = val; q.t = now(); r.tell(q); } // 开动一样东西：正转着就不理
  else if (op === OP.NEAR) { const was = q.near; q.near = val ? was | me : was & ~me; if (!was !== !q.near) { q.t = now(); r.tell(q); } } else return false;
  return true;
}
function onSig(p, r, b, t) {
  const q = b.length > 2 && b.length <= SIG_MAX && r.s[b[1]]; if (!q || q === p) return b.length > 2 && b.length <= SIG_MAX; // 那人刚走：不算坏招
  p.sig = (p.sig || []).filter((x) => t - x < 60000); if (p.sig.length >= SIG_PER_MIN) { st.drop++; return true; } p.sig.push(t);
  if (q.ws) { const o = Buffer.from(b); o[0] = SIG_OUT; o[1] = p.slot; tx(q.ws, o); } return true;
}
/** 换样子：太快的先记着，轮到了只发最后那个 */
function onLook(p, r, t) { p.lk = Math.min(LOOK_KEEP, (p.lk ?? LOOK_KEEP) + (t - (p.lt ?? t)) * LOOK_RATE); p.lt = t; if (p.lk < 1) { p.due = true; return; } p.lk--; p.due = false; r.cast(Buffer.from([SV.JOIN, p.slot, 1, ...p.look]), p.slot); }
const strike = (ws, n = 1) => { ws.bad += n; st.drop++; if (ws.bad > 24 || n >= 9) { st.kick++; ws.terminate(); } };
function onMsg(ws, b, bin) {
  st.in += b.length; ws.miss = 0; const t = performance.now(); ws.tok = Math.min(160, ws.tok + (t - ws.tt) * 0.07); ws.tt = t; if (--ws.tok < 0) { ws.over++; st.drop++; if (ws.over > 600) { st.kick++; ws.terminate(); } return; } // 每秒 70 条，能攒 160 条
  if (b.length > SMALL && !(bin && b[0] === SIG)) return ws.close(1009); if (!bin || !b.length) return strike(ws, 3); const p = ws.p, r = ws.r;
  switch (b[0]) {
    case C.HELLO: if (p || ws.hi) return strike(ws, 3); ws.hi = true; onHello(ws, b); return;
    case C.PING: { if (b.length !== 5) return strike(ws); const o = Buffer.alloc(9); o[0] = SV.PONG; b.copy(o, 1, 1, 5); o.writeUInt32LE(now(), 5); tx(ws, o); return; }
    default: if (!p) return strike(ws, 3);
  }
  switch (b[0]) {
    case C.MOVE: { if (b.length !== 1 + MOVE_LEN) return strike(ws); const d = (b.readUInt32LE(1) - now()) | 0; if (d > 3000 || d < -8000) return strike(ws, 0); if (b[16] > 12 || b[17] > 80) return strike(ws); if (!p.last || p.last.compare(b, 5, 11, 4, 10)) ws.mv = t; p.last = Buffer.from(b.subarray(1)); for (const q of r.s) if (q?.ws && q !== p) q.ws.fresh |= 1 << p.slot; return; }
    case C.EVT: { const k = b[1]; if (b.length < 3 || b.length > 8 || k < 1 || k > EV_MAX) return strike(ws); if (k !== EV.KICK) { ws.ev = Math.min(EV_KEEP, ws.ev + (t - ws.et) * EV_RATE); ws.et = t; if (ws.ev < 1) { st.drop++; return; } ws.ev--; } const o = Buffer.concat([Buffer.from([SV.EVT, p.slot, k]), b.subarray(2)]); if (k === EV.HIT) { const q = r.s[b[2] & 7]; if (b.length === 6 && q?.ws && q !== p) tx(q.ws, o); } else r.cast(o, p.slot); return; }
    case C.OBJ: if (!onObj(p, r, b)) strike(ws); return;
    case SIG: if (!onSig(p, r, b, t)) strike(ws, 3); return;
    case DOOR_LOCK: if (b.length !== 2 || b[1] > 1) return strike(ws); if (r.host === p && t - (r.lockT ?? -1e9) > 400) { r.lockT = t; r.shut(!!b[1]); } return;
    case DOOR_OUT: { if (b.length !== 2) return strike(ws); const q = r.s[b[1]]; if (!q || q === p || r.host !== p) return; r.old.delete(q.token.toString('hex')); const o = q.ws; if (o) { q.ws = null; o.p = null; err(o, ASKED); } r.gone(q); r.shut(true); return; } // 请出去，顺手锁门：他的凭证也不认了
    case C.LOOK: if (b.length !== 4 || !okLook(b.subarray(1))) return strike(ws); p.look = Buffer.from(b.subarray(1)); onLook(p, r, t); return;
    default: strike(ws, 3);
  }
}
// ---------- 开门 ----------
const MIME = { '.html': 'text/html; charset=utf-8', '.txt': 'text/plain; charset=utf-8', '.md': 'text/plain; charset=utf-8', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.wasm': 'application/wasm', '.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg', '.svg': 'image/svg+xml', '.glb': 'model/gltf-binary', '.bin': 'application/octet-stream', '.mp3': 'audio/mpeg' };
const count = () => { let n = 0; for (const r of rooms.values()) n += r.live; return n; };
const srv = http.createServer((q, s) => {
  const u = (() => { try { return decodeURIComponent(q.url.split('?')[0]); } catch { return '/'; } })();
  if (u.endsWith('/health')) { s.writeHead(200, { 'content-type': 'text/plain; charset=utf-8', 'cache-control': 'no-store' }); s.end('ok'); return; }
  if (STATIC.length && (q.method === 'GET' || q.method === 'HEAD')) for (const d of STATIC) { const f = path.join(d, u.endsWith('/') ? u + 'index.html' : u); if (!f.startsWith(d + path.sep)) continue; let a; try { a = fs.statSync(f); } catch { continue; } if (!a.isFile()) continue; s.writeHead(200, { 'content-type': MIME[path.extname(f)] || 'application/octet-stream', 'content-length': a.size, 'cache-control': 'no-cache' }); if (q.method === 'HEAD') s.end(); else fs.createReadStream(f).pipe(s); return; }
  s.writeHead(404, { 'content-type': 'text/plain' }); s.end('404');
});
srv.headersTimeout = 10000; srv.requestTimeout = 60000;
const wss = new WebSocketServer({ noServer: true, maxPayload: SIG_MAX, perMessageDeflate: false, clientTracking: true });
/** 线满了：请走最闲的那条。还没说话的先走，再是一个人待着、一分钟没动的；家里的房和两人以上的房不动。是他那一处开太多，就只请走他那一处的 */
const lazy = (ip) => { const t = performance.now(); let z = null, k = 0; for (const w of wss.clients) { if (w.x || w.cut || (ip && w.ip !== ip)) continue; const q = t - (w.mv || w.at || t), a = !w.p ? (q > 2000 ? 1e9 : 0) : w.r.live === 1 && !HOMES.has(w.r.code) && q > IDLE ? q : 0; if (a > k) { k = a; z = w; } } return z; };
/** 多留的 16 条，只给家里的固定房号。同一处最多 12 条（一家八个人，断线重连时新旧各算一条；认不出地址时不分，都算 16 条里的）；要腾地方，先请走还没报家庭号的：谁那一处这一分钟连得最猛先请谁，一样就请最早的 */
const spare = (ip) => { const L = [...wss.clients].filter((w) => w.x && !w.cut), M = L.filter((w) => w.ip === ip), n = (w) => ips.get(w.ip)?.xs || 0; ipOf(ip).xs++; if (M.length < SPARE_IP && L.length < SPARE) return true; const W = (M.length >= SPARE_IP ? M : L).filter((w) => !w.p); if (!W.length) return false; W.sort((a, b) => n(b) - n(a) || a.at - b.at); W[0].cut = true; W[0].terminate(); return true; };
srv.on('upgrade', (q, sock, head) => {
  sock.on('error', () => {}); const no = (c) => { sock.end(`HTTP/1.1 ${c}\r\nConnection: close\r\n\r\n`); }; if (!/\/ws$/.test(q.url.split('?')[0])) return no('404 Not Found'); if (!okFrom(q)) return no('403 Forbidden'); const k = ipKey(q), r = ipOf(k); const mine = r.n - r.x >= PER_IP; let x = false; if (mine || conns - extra >= MAX_CONN) { const z = lazy(mine && k); if (z) { z.cut = true; z.terminate(); } else if (spare(k)) x = true; else return no('429 Too Many Requests'); }
  wss.handleUpgrade(q, sock, head, (ws) => {
    conns++; r.n++; if (x) { extra++; r.x++; } st.peak = Math.max(st.peak, conns); Object.assign(ws, { ip: k, x, cut: false, p: null, r: null, bad: 0, over: 0, tok: 160, tt: performance.now(), ev: EV_KEEP, et: performance.now(), miss: 0, at: performance.now(), hi: false, fresh: 0, moveAt: 0, seq: 0, ack: 0 }); const late = setTimeout(() => { if (!ws.p) ws.terminate(); }, x ? 4000 : 8000);
    ws.on('message', (b, bin) => { try { onMsg(ws, b, bin); } catch { strike(ws, 3); } }); ws.on('pong', (d) => { ws.miss = 0; if (d.length === 2) ws.ack = d.readUInt16LE(0); else if (d.length === 1 && ws.p) { const o = ws.r.old.get(ws.p.token.toString('hex')); if (o) o.ok = true; } }); ws.on('error', () => {});
    ws.on('close', () => { clearTimeout(late); conns--; r.n--; if (x) { extra--; r.x--; } const p = ws.p; if (p && p.ws === ws) { p.ws = null; p.offAt = Date.now(); const R = ws.r; for (const q of R.objs.values()) if (q.near & (1 << p.slot)) { q.near &= ~(1 << p.slot); if (!q.near) { q.t = now(); R.tell(q); } } R.cast(Buffer.from([SV.LEAVE, p.slot, 0])); } });
  });
});
setInterval(() => {
  const t = performance.now();
  for (const r of rooms.values()) for (const p of r.s) {
    if (p?.due && p.ws) onLook(p, r, t); // 换太快攒着的那一个，轮到了马上发
    const ws = p?.ws; if (!ws?.fresh || t - ws.moveAt < GAP) continue; if ((((ws.seq - ws.ack) & 0xffff) >= HOLD || ws.bufferedAmount > 4096) && t - ws.moveAt < 1000) continue;
    const L = []; for (const q of r.s) if (q?.last && ws.fresh & (1 << q.slot)) L.push(Buffer.from([q.slot]), q.last); ws.fresh = 0; if (!L.length) continue; ws.moveAt = t; tx(ws, Buffer.concat([Buffer.from([SV.MOVES]), ...L]));
    ws.seq = (ws.seq + 1) & 0xffff; const k = Buffer.alloc(2); k.writeUInt16LE(ws.seq); ws.ping(k); // 浏览器会自己回信，用来知道对面收到哪一回了
  }
}, TICK);
setInterval(() => { const t = Date.now(); for (const [k, r] of rooms) { for (const p of r.s) if (p && !p.ws && t - p.offAt > (p.offAt - p.at < BRIEF ? BRIEF_KEEP : KEEP)) r.gone(p); if (r.live) r.emptyAt = 0; else if (!r.emptyAt) r.emptyAt = t; else if (t - r.emptyAt > EMPTY) rooms.delete(k); } const L = empties(); for (let i = 0; i < L.length - MAX_EMPTY; i++) rooms.delete(L[i].code); }, 1000);
setInterval(() => { for (const ws of wss.clients) { if (ws.miss >= 3) { ws.terminate(); continue; } ws.miss++; ws.ping(); } }, 12000);
srv.on('error', (e) => { console.error('开不了：' + e.code); process.exit(1); });
srv.listen(PORT, HOST, () => console.log(`房间服务端开了：${HOST}:${PORT}  最多 ${MAX_ROOMS} 间，每间 ${MAXP} 人${STATIC.length ? '  也发网页' : ''}`));
const bye = () => { for (const ws of wss.clients) ws.close(1001); srv.close(() => process.exit(0)); setTimeout(() => process.exit(0), 1500).unref(); }; process.on('SIGTERM', bye); process.on('SIGINT', bye);
