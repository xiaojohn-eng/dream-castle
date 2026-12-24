// 网慢也开得快：谁先下、谁后下，断了接着下。这里不带三维库，开门页一到就能用。
// 用法（快进.js 里）：const 搬 = new 先后(params); 搬.装(); 搬.头一批(); …… g.先后 = 搬;
// 装上以后，页面里所有对自家模型、图、数据的 fetch 都从这里走：排队、分段、断了重来。别家的代码一行不用改；卸() 就还回去。
import 片表 from './数据/先后/片表.json';
import COL_JSON from './数据/world-col.json?url';
const 天 = new URL('../viewer/env/sky-day.m.webp', import.meta.url).href, 草 = new URL('../viewer/env/grass.m.webp', import.meta.url).href, 天大 = new URL('../viewer/env/sky-day.d.webp', import.meta.url).href, 草大 = new URL('../viewer/env/grass.d.webp', import.meta.url).href; // 别写成 import：会被并进看房那包，开门页就得先等三维库
import 图纸 from './数据/图纸.json?url';
const 片 = import.meta.glob('./数据/先后/片-*.bin', { query: '?url', import: 'default', eager: true }), 小件 = import.meta.glob('./数据/先后/*.glb', { query: '?url', import: 'default', eager: true });
const 身材 = import.meta.glob('./数据/先后/身材-*.json', { query: '?url', import: 'default', eager: true });
const 名 = (u) => { const s = String(u).split(/[?#]/)[0]; try { return decodeURIComponent(s.slice(s.lastIndexOf('/') + 1)); } catch { return s; } }, now = () => performance.now();
const 归我 = /\.(glb|bin|json|ktx2|webp|jpg|png|mp3|wasm|seg)$|\/libs\/.*\.js$/i; // 解图、解包的小工具（libs 里的 .js）也归我：断在半路没人重来的话，后头的图全解不开
export const 规矩 = {
  在路: [192000, 512000], // 路上（已经要了、还没到）最少、最多放这么多字节。一趟来回 0.4 秒：放少了，线空等；放多了，急的来了插不进
  路秒: 1.2, 跑时: 0.7, //          路上放够几秒的量（照这会儿真的网速算）
  条: 40, 小件: 60000, // 一次最多要这么多件。小图一张一两千字节，八件八件地要，全耗在来回上
  僵: 30000, //          所有下载全都这么久没来一个字节，才算断了，重来。有一条还在来，别的再慢也等着：慢不是断
  独: 60000, //          只有它自己这么久没来一个字节，别的都在走：这一条冻死了，断了接着下
  睡: [2000, 5000], //   钟晚响了 2 秒多，是手机睡过一觉（切到后台、锁屏），不是线断：醒来先等 5 秒，还没一个字节才算断
  歇: [400, 8000], //    断了隔多久再试：从 0.4 秒慢慢加到 8 秒；网一通、切回来，马上试
  回来: 2, 找人: 2, //  三十分钟内回来、去找家里人：1＝地、墙、家具都到了才落脚，一点不蓝；2＝地和墙到了就落脚，家具先画成蓝图纸，早几秒
  坏: 5, //              服务器自己出错（5 开头），最多再试几次
};
const 并 = (L) => { let n = 0; for (const p of L) n += p.length; const u = new Uint8Array(n); n = 0; for (const p of L) { u.set(p, n); n += p.length; } return u; };
/** 解开 gzip。老手机没有自带的，就用三维库里带的那份 */
export async function 解(u) { if (typeof DecompressionStream === 'function') return new Response(new Blob([u]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer(); const m = await import('three/addons/libs/fflate.module.js'), b = m.gunzipSync(u); return b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength); }

/** 排队搬东西。一件大的切成几段，断了只补缺的那几段 */
export class 搬运 {
  constructor(o = {}) { this.取 = o.取 || globalThis.fetch.bind(globalThis); this.级 = o.级 || (() => 9); this.排 = []; this.忙 = 0; this.跑着 = new Set(); this.拿过 = new Set(); this.有 = new Map(); this.段表 = null; this.账 = { 来: 0, 件: 0, 重来: 0, 没有: [] }; this.号 = 0; this.速 = 0; this.点 = [[now(), 0]]; this.醒 = () => { if (globalThis.document?.hidden) return; for (const j of this.排) j.等到 = 0; this.转(); }; }
  听() { addEventListener('online', this.醒); addEventListener('pageshow', this.醒); document.addEventListener('visibilitychange', this.醒); }
  不听() { removeEventListener('online', this.醒); removeEventListener('pageshow', this.醒); document.removeEventListener('visibilitychange', this.醒); }
  /** 要一件东西 → ArrayBuffer。同一件不会下两遍；级越小越先，不给就现问 this.级(url) */
  要(url, 级) {
    let q = this.有.get(url); if (q) { if (级 !== undefined) q.级 = Math.min(q.级 ?? 99, 级); return q.p; } q = { url, 级, 到: 0 }; this.有.set(url, q); const d = this.段(url);
    q.p = d ? Promise.all(Array.from({ length: d[2] }, (_, i) => this.一段(q, `${String(url).split(/[?#]/)[0]}.${i}.seg`))).then((L) => 解(并(L))).then((b) => { if (b.byteLength !== d[0]) throw new Error(`拼出来不对 ${名(url)}`); return b; }).catch((e) => { if (e.状 === 404 || /拼出来/.test(e.message)) return this.一段(q, url).then((u) => u.buffer); throw e; }) /* 段没了就下整个的 */ : this.一段(q, url).then((u) => u.buffer);
    q.p.then(() => { this.账.件++; q.完 = true; }, (e) => { this.有.delete(url); this.账.没有.push(名(url)); void e; }); return q.p;
  }
  段(url) { const s = String(url), k = this.段表 && Object.keys(this.段表.件).find((n) => s.split(/[?#]/)[0].endsWith(n)); return k ? this.段表.件[k] : null; }
  一段(q, url) { return new Promise((ok, no) => { this.排.push({ q, url, ok, no, n: 0, 等到: 0, 号: this.号++ }); this.转(); }); }
  转() {
    for (;;) {
      const t = now(), L = []; this.排.forEach((j, i) => { if (j.等到 <= t && !this.挡(j)) L.push({ k: (this.分道 ? Math.min(j.q.级 ?? 99, this.级(j.q.url)) : j.q.级 ?? this.级(j.q.url)) + j.号 * 1e-6, i, j }); }); if (!L.length) return; let a = L[0]; for (const x of L) if (x.k < a.k) a = x;
      this.转时 = now(); a = this.挑(L, a); if (!a) return;
      const j = this.排.splice(a.i, 1)[0]; j.k = a.k; this.忙++; this.跑着.add(j); this.跑(j).finally(() => { this.忙--; this.跑着.delete(j); if (j.回) { j.回 = false; this.排.push(j); } this.转(); });
    }
  }
  /** 线上还有多少字节没到 */
  在途() { let n = 0; for (const j of this.跑着) n += Math.max((j.大 || this.估(j)) - j.来, 0); return n; }
  估(j) { return (j.字 ||= this.多大(j.url) || 64000); }
  多大() { return 0; }
  /** 这会儿的网一秒几个字节（看最近两秒），路上就放一秒多的量 */
  够() { const t = now(), P = this.点; if (t - P[P.length - 1][0] > 200) { P.push([t, this.账.来]); while (P.length > 2 && t - P[0][0] > 2000) P.shift(); const d = t - P[0][0]; if (d > 600) { const v = ((this.账.来 - P[0][1]) / d) * 1000; this.速 = v > this.速 ? v : this.速 * 0.9 + v * 0.1; } } return Math.min(规矩.在路[1], Math.max(this.速 ? 规矩.在路[0] : 256000, this.速 * 规矩.路秒)); }
  /** 三维库那件到了，剩下的代码不到一趟来回的量：这时去要数据，正好接上，线不空 */
  码快到() { return (this.三到 ||= !!globalThis.performance?.getEntriesByType?.('resource').some((e) => /play-three/.test(e.name) && e.responseEnd > 0)); }
  /** 脚下的地剩的不到一趟来回的量：现在去要墙，等墙来时地已经到了 */
  脚快到(L) { if (L.some((x) => x.k < 1.5 && this.道(x.j) === '地')) return false; let 剩 = 0; for (const j of this.跑着) if (this.道(j) === '地' && Math.min(j.q.级 ?? 99, this.级(j.q.url)) < 1.5) { if (!j.来) return false; 剩 += Math.max((j.大 || this.估(j)) - j.来, 0); } return 剩 < this.速 * 0.45; }
  /** 谁急谁先，线一直满着。急的在路上时，不急的只许补空：线没满才起。脚下没地：除了那片地，一件都不起 */
  挑(L, a) {
    if (this.跑着.size >= 规矩.条 || (this.等玩 && a.k >= 2.75)) return null; if (this.等码 && (a.k >= 2.75 || this.跑着.size >= (this.码快到() ? 14 : 5))) return null; /* 代码还在下：它最要紧，数据只跟两件 */
    let 急 = 0, 等脚 = false, 等地 = false, 等墙 = false, 等房 = false, 远地 = 0; const 数 = (k, d) => { if (k < 5) 急++; if (d === '地') { if (k < 1.5) 等脚 = true; if (k < 4) 等地 = true; } else if (k >= 3.05 && k < 4.8) { 等房 = true; if (k < 4.1) 等墙 = true; } }; for (const x of L) 数(x.k, this.道(x.j)); for (const j of this.跑着) { const d = this.道(j); const k = d === '地' ? Math.min(j.q.级 ?? 99, this.级(j.q.url)) : j.k; 数(k, d); if (d === '地' && k >= 4) 远地++; } /* 人在动，下到一半的地也要重看急不急 */
    if (急 && a.k >= (this.好了 ? 9 : 5)) return null; if ((!this.好了 && 急 && a.k >= 5) || (this.自己好 === false && this.跑着.size && a.k >= 3)) return null; /* 还没能跑：外景、解图小工具一件都不抢；自己的小人没到，近处的地也先等等 */ const k = a.k, 满 = this.够() * (this.前 ? 规矩.跑时 : 1), 路 = this.在途(); if (this.等着 && ((k >= 5 && 急) || (k >= 4.2 && 等墙))) return null; /* 正等着落脚：用不上的一件都不起，墙没到先不下家具 */ if (等脚 && k >= 1.5 && !this.脚快到(L)) return null; if (等房 && 远地 && k >= 4 && this.道(a.j) === '地') { let c = null; for (const x of L) if (x.k < 5 && this.道(x.j) !== '地' && (!c || x.k < c.k)) c = x; return c && 路 < 满 ? c : null; } /* 屋子正缺着：远一点的地一次只下一件，别的让给屋子 */
    return 路 < 满 * (k >= 5 && 急 ? 0.5 : (等地 && k >= 3.2) || (等墙 && k >= 4.1) ? 0.6 : 1) ? a : null;
  }
  /** 忽然进了新屋、忽然换了地方：远处的大件和远处的地才下了一小半的，先停下让路；快下完的让它下完。全：脚下没地了，除了那片地全让 */
  缺地() { return this.片.some((q) => !q.buf && !q.放行 && this.排级(q.url) < 4); }
  让路(全) { const 脚 = 全 && [...this.排, ...this.跑着].some((j) => this.级(j.q.url) < 1.5); for (const j of this.跑着) { const k = this.级(j.q.url); if (this.道(j) !== '小' && (k >= 5 || (脚 && k > 1.5) || (this.道(j) === '地' && k > 4)) && (j.q.级 ?? 9) > 1 && (j.大 || 64000) - j.来 > 25000 && j.停) j.停(); } }
  /** 眼前这间没全齐，别的房的东西先排着，不起 */
  挡(j) { if (!this.走开 && this.g && this.道(j) === '地') { const k = this.级(j.q.url); if (k >= 15.8 && k < 16 && !(j.q.级 < 5)) return true; } /* 站着没动：远处的地先不下，也别挡着后面的 */ return !!this.眼?.拦 && !(j.q.级 < 5) && this.眼.该拦(名(j.url)); }
  道(j) { return (j.道 ||= this.哪道(j.url)); }
  哪道() { return '大'; }
  async 跑(j) {
    const c = new AbortController(); let t = 0; j.停 = () => { j.让 = true; c.abort(); }; let L = j.存 || [], 能续 = L.length > 0; const 起 = now(), 续 = 能续 ? j.来 : 0; j.存 = null; if (!续) j.来 = j.大 = 0; let 自末 = 起, 该 = 0; const 看 = () => { const 刻 = now(); if (该 && 刻 - 该 > 规矩.睡[0]) { this.末 = Math.max(this.末 || 0, 刻 - 规矩.僵 + 规矩.睡[1]); 自末 = Math.max(自末, 刻 - 规矩.独 + 规矩.睡[1]); } const 等 = Math.min(规矩.僵 - (now() - Math.max(起, this.末 || 0)), 规矩.独 - (now() - 自末)); if (等 <= 0) c.abort(); else { 该 = 刻 + 等 + 20; t = setTimeout(看, 等 + 20); } };
    try {
      看(); const r = await this.取(j.url, { signal: c.signal, priority: j.k < 5 ? 'high' : 'low', ...(续 ? { headers: { Range: `bytes=${续}-`, 'If-Range': j.标 } } : {}) }), 头 = (k) => r.headers?.get?.(k) || ''; if (续 && (r.ok || r.status === 416) && !(r.status === 206 && 头('content-range').startsWith(`bytes ${续}-`))) { L = []; 能续 = false; j.来 = 0; if (r.status !== 200) throw new Error('没接上，从头来'); } /* 服务器给了整件，就从头收 */ if (!r.ok) throw Object.assign(new Error(`${r.status} ${名(j.url)}`), { 状: r.status }); this.末 = 自末 = now(); const 长 = +头('content-length'), 裸 = !头('content-encoding'); j.大 = 长 ? 长 + j.来 : 0; j.标 = 头('etag'); 能续 = 裸 && 长 > 0 && !!j.标 && (r.status === 206 || 头('accept-ranges') === 'bytes'); if (r.status === 206) this.账.续 = (this.账.续 || 0) + 续; if (this.断过) { this.断过 = false; for (const q of this.排) q.等到 = 0; this.转(); } /* 网通了：都别等了，马上接着下 */ const rd = r.body?.getReader?.();
      if (rd) for (;;) { const { done, value } = await rd.read(); if (done) break; this.末 = 自末 = now(); L.push(value); j.来 += value.length; j.q.到 += value.length; this.账.来 += value.length; if (this.排.length && now() - (this.转时 || 0) > 40) this.转(); } if (rd && 能续 && j.来 < j.大) throw new Error('只来了半截'); if (!rd) { const b = new Uint8Array(await r.arrayBuffer()); L.push(b); this.账.来 += b.length; } j.ok(L.length === 1 && L[0].byteLength === L[0].buffer.byteLength ? L[0] : 并(L));
    } catch (e) {
      if (能续 && L.length) j.存 = L; /* 到了的留着，下回只要后头的 */
      if (j.让) { j.让 = false; j.等到 = 0; this.账.让 = (this.账.让 || 0) + 1; j.回 = true; return; } // 给急的让了路，回去接着排，不算断
      if (e.状 && e.状 < 500) return j.no(e); if (e.状 && j.n >= 规矩.坏) return j.no(e); if (!e.状) this.断过 = true; j.n++; this.账.重来++; const w = Math.min(规矩.歇[1], 规矩.歇[0] * 1.7 ** (j.n - 1)); j.等到 = now() + w; this.排.push(j); setTimeout(() => this.转(), w + 5);
    } finally { clearTimeout(t); }
  }
}

const 离 = (b, x, z) => Math.hypot(Math.max(b[0] - x, 0, x - b[1]), Math.max(b[2] - z, 0, z - b[3]));
/** 游戏的先后：什么算急、脚下是哪几片、整套怎么接 */
export class 先后 extends 搬运 {
  constructor(params = {}, o = {}) {
    super(o); this.规 = 规矩; this.级 = (u) => { const k = this.眼?.级(名(u)) ?? this.排级(u); return k > 5.5 && k < 9 && this.外头等(u) ? 5.5 : k; }; this.p = params; this.在 = { x: 0, y: 0, z: 66 }; this.片 = 片表.片.map((q) => ({ ...q, url: ((u) => (u.startsWith('data:') ? u : new URL(u, location.href).href))(片[`./数据/先后/片-${q.id}.bin`]), buf: null, 地: null })); this.g = null; this.t0 = now(); this.记 = {}; const r = this.记着(); if (r) this.在 = { x: r[0], y: r[1], z: r[2] }; const at = (params.at || '').split(',').map(Number); if (at.length >= 2 && at.every(Number.isFinite)) this.在 = { x: at[0], y: at[2] || 0, z: -at[1] };
  }
  /** 三十分钟内来过，记着站在哪（联网/记性.js 存的）：那儿的地面也算脚下 */
  记着() { try { const s = JSON.parse((this.p.at || this.p.solo === '1' ? sessionStorage : localStorage).getItem('castle-房') || 'null'), d = Date.now() - s.at; return Array.isArray(s.p) && d > -6e4 && d < 18e5 && (!this.p.room || this.p.room.toUpperCase() === s.code) ? s.p : null; } catch { return null; } }
  /** 把 fetch 接过来。只管自家的模型、图、数据；别的照旧 */
  装() {
    const old = (this.旧 = globalThis.fetch), me = this; this.取 = old.bind(globalThis); this.听();
    this.新 = globalThis.fetch = function (r, o) { const u = typeof r === 'string' ? r : r?.url || String(r), m = (o?.method || r?.method || 'GET').toUpperCase(); let U; try { U = new URL(u, location.href); } catch { return old.apply(globalThis, arguments); } if (m !== 'GET' || U.origin !== location.origin || !归我.test(U.pathname) || (o?.headers && new Headers(o.headers).has('range')) || r?.headers?.has?.('range') || o?.cache === 'no-store') return old.apply(globalThis, arguments); return me.给(U.href, o?.signal || r?.signal); }; return this;
  }
  卸() { this.不听(); if (globalThis.fetch === this.新) globalThis.fetch = this.旧; }
  async 给(url, signal) { if (/\/data\/scene\.json$/.test(url.split('?')[0]) && this.表好) { await this.表好; url = this.总址(); } const 库 = /\/libs\/basis\/(basis_transcoder\.(?:js|wasm))$/.exec(url.split('?')[0]); if (库) { if (this.表好) await this.表好; url = new URL(this.库(库[1]), location.href).href; } const 假 = this.眼?.假图(名(url)); if (假) return new Response(假, { status: 200, headers: { 'Content-Length': String(假.length), 'Content-Type': 'application/octet-stream' } }); if (/\.glb$/.test(url.split('?')[0]) && this.表好) await this.表好; const w = signal && new Promise((_, no) => { const f = () => no(new DOMException('不要了', 'AbortError')); if (signal.aborted) f(); else signal.addEventListener('abort', f, { once: true }); }), p = this.要(url); w?.catch(() => {}); let b; try { b = await (w ? Promise.race([p, w]) : p); } catch (e) { if (e.状) { const u = e.状 === 404 && (await this.新版(url)); if (u) return this.给(u, signal); return new Response(null, { status: e.状 }); } throw e; } if (!/\.json$/.test(url)) this.有.delete(url); /* 小表有两家要（过山车），留着不再下 */ if (/\.glb$/.test(url)) this.拿过.add(名(url)); return new Response(b, { status: 200, headers: { 'Content-Length': String(b.byteLength), 'Content-Type': /json$/.test(url) ? 'application/json' : /wasm$/.test(url) ? 'application/wasm' : /\.js$/.test(url) ? 'text/javascript' : /webp$/.test(url) ? 'image/webp' : 'application/octet-stream' } }); }
  /** 网站换了新版，这一页还是旧的：老文件没了。重新读一次总表，找到同一个包的新文件名，接着用 */
  /** 解图小工具：有带号的那份就用（浏览器存一年），没有就用老的 */
  库(n) { return this.段表?.库?.[n] || `libs/basis/${n}`; }
  async 新版(url) { const m = /^(.+?)\.[0-9a-f]{8}\.(glb|ktx2)$/.exec(名(url)); if (!m) return null; try { this.新表 ||= this.取(new URL('data/scene.json', location.href).href, { cache: 'no-cache' }).then((r) => r.text()); const s = (await this.新表).match(new RegExp(`data/[a-z]+/${m[1].replace(/[.]/g, '\\.')}\\.[0-9a-f]{8}\\.${m[2]}`)); const u = s && new URL(s[0], location.href).href; if (u) this.换过 = (this.换过 || 0) + 1; return u && u !== url ? u : null; } catch { return null; } }
  多大(u) { const n = 名(u), q = this.片.find((p) => p.url === u); return q ? q.压 : this.眼?.多大(n) || (/\.seg$/.test(n) ? 64000 : 0); }
  /** 总表：上线时另出了一份只留游戏用得着的（段表里记着名字），没有就用整份 */
  总址() { return new URL(this.段表?.总?.[this.手机 ? 'm' : 'd'] || 'data/scene.json', location.href).href; }
  /** 天空、草是页面自己当图要的：先跟浏览器打个招呼，到时候直接用，不下两遍 */
  先图(u) { if (u.startsWith('data:')) return; const l = document.createElement('link'); Object.assign(l, { rel: 'preload', as: 'image', href: new URL(u, location.href).href, crossOrigin: 'anonymous' }); l.setAttribute('fetchpriority', 'low'); document.head?.append(l); }
  /** 代码到了：别的可以放开下了 */
  图们() { if (this.图要了) return; this.图要了 = true; for (const u of [天, 草]) this.先图(u); }
  码到() { if (!this.等码) return; this.等码 = false; this.图们(); if (!this.手机) this.先小天(); if (this.小天) this.要大天(8.95); this.转(); }
  /** 大天空、大草地两张一起开口。开门前排在急件后头，趁线闲着下（不等它们，小图先开门）；能跑以后排到脚下的地、人站的那间后面，院子、外墙前面 */
  要大天(级) { for (const u of [天大, 草大]) this.要(new URL(u, location.href).href, 级).catch(() => {}); }
  /** 电脑的天空、草是大图（0.39 MB），开门前要等它们。先用手机那两张开门，进来以后换成大的：还是 look.js 自己的挂法，换完和从前一模一样 */
  先小天() { if (this.p.env === '0' || (this.p.time && this.p.time !== 'day')) return; const 换 = new Map([[名(天大), 天], [名(草大), 草]]); this.小天 = import('three').then((T) => { T.DefaultLoadingManager.setURLModifier((u) => 换.get(名(u)) || u); return () => T.DefaultLoadingManager.setURLModifier(undefined); }).catch(() => null); }
  async 换大天(g) {
    const 停 = await this.小天, L = g.world?.外景?.look; if (!停) return; 停(); if (!L) return; this.要大天(4.9); const 拿 = async (u, 色) => { for (let i = 0; i < 5 && !g.dead; i++) { try { const b = URL.createObjectURL(new Blob([await this.要(new URL(u, location.href).href, 4.9)], { type: 'image/webp' })), t = await L.tex(b, 色); URL.revokeObjectURL(b); this.有.delete(new URL(u, location.href).href); if (t) return t; } catch { /* 再来 */ } await new Promise((r) => setTimeout(r, 4000)); } return null; };
    const 天图 = await 拿(天大, false); if (天图 && !g.dead) { const 旧 = await L.sky.day; if (L.U.uSky.value === 旧) L.U.uSky.value = 天图; L.sky.day = Promise.resolve(天图); 旧?.dispose(); }
    const 草图 = await 拿(草大, true); if (草图 && !g.dead) { const 旧 = L.U.uGrass.value, c = document.createElement('canvas'); c.width = c.height = 16; const x = c.getContext('2d', { willReadFrequently: true }); x.drawImage(草图.image, 0, 0, 16, 16); const d = x.getImageData(0, 0, 16, 16).data, s = [0, 0, 0]; for (let i = 0; i < d.length; i += 4) for (let k = 0; k < 3; k++) s[k] += (d[i + k] / 255) ** 2 / 256; L.U.uGrass.value = 草图; L.U.uGrassAvg.value.set(...s); 旧?.dispose(); this.大天 = true; } /* 草的平均色跟着新图重算，算法和 look.js 的 start 一样 */
  }
  哪道(u) { return this.片.some((q) => q.url === u) ? '地' : this.眼?.多大(名(u)) < 规矩.小件 ? '小' : '大'; }
  /** 越小越先。只看名字和离人多远；屋里的东西先问 眼前.js */
  /** 屋里和外景合用的图：正在下的那片外景等着它，就跟着外景走，不排到别间后头 */
  外头等(u) { const L = this.外序() && this.眼.图?.get(名(u).replace(/\.[01]\.seg$/, ''))?.外, k = this.g?.world?.pk?.pending; return !!(L && k && L.some((id) => k[id])); }
  /** 能跑了、哪间表也到了、人在外头：外景就提到别间前头。人在屋里照老次序，隔壁屋子先（大厅抬头看得见二楼廊） */
  外序() { return !!(this.好了 && this.眼 && !this.眼.房); }
  排级(u) {
    const n = 名(u); if (/^scene\.json|^段表|^world-col/.test(n)) return 0; if (/^first/.test(n)) return 2; const c = this.片.find((q) => q.url === u); if (c) { const 远 = (p) => 离(c.box, p.x, p.z) + (p.y < c.y[0] - 1 ? (c.y[0] - p.y) * 2 : p.y > c.y[1] ? (p.y - c.y[1]) * 2 : 0), 要 = this.等着 && this.等 ? this.等.要片(this.等着) : null, d = 要 ? (要.includes(c) ? 远(this.等着) : 500 + Math.min(远(this.等着), 远(this.在))) : Math.min(远(this.在), this.去 ? 远(this.去) : 99, this.等着 ? 远(this.等着) : 99, this.前 ? 远(this.前) : 99); /* 坐电梯、上下楼时，要去的那层的地也算脚下 */ if (d >= 500) return 5.2 + d / 1e5; /* 正等着落脚：用不上的地先让开，屋子先到 */ if (this.眼 && d >= 18) for (const o of this.g?.net?.who?.values?.() || []) if (o.m && 远(o.m) < 1) return 4.02; /* 家里人站着的地方：点了「去找家里人」就落在那儿 */ if (this.眼 && c.id === '落地' && d >= 18) return 4.05; /* 大门口：掉下去、卡住了都送回那儿，一直排在前头 */ if (this.眼 && !this.去 && !this.等着 && d >= 1 && d < 34 && c.y[0] > this.在.y + 2) return 4.85 + d / 1000; /* 头顶那层：真要上去，会提前知道 */ return d < 1 ? (!this.眼 || [this.在, this.等着, this.去, this.前].some((p) => p && this.同层(c, p) && 离(c.box, p.x, p.z) < 1) ? 1 : this.眼.房 && !this.前 && !this.等着 ? 4.1 : 1.6) : d < (this.眼 ? 18 : 14) ? (this.眼?.房 && !this.前 && d > 5 ? 1.32 : 0) + 3 + d / 100 + (c.压 < 1e5 ? 0 : 0.1) + (this.在.y <= c.y[1] ? 0 : 0.1) /* 差不多近的，自己这层的先，小片先，不被大片挡着 */ : this.眼 ? (d < 34 ? 4.45 + d / 1000 : 15.8 + d / 1e4) : d < 34 ? 6 + d / 100 : 11 + d / 40; }
    if (/-小|动作-先|身材-/.test(n)) return 2.5; if (/^shell_/.test(n)) return 4; if (/transcoder|draco/.test(n)) return 5; if (/\.ktx2$/.test(n)) return /^lm_/.test(n) ? (this.外序() ? 5.505 : 8) : 5.5; /* 屋里的光另有排法（眼前.js），到这儿的都是外景的 */ if (/^furn_/.test(n)) return 7; if (/^先下\.bin/.test(n)) return 17; if (/^out_s/.test(n)) return this.外序() ? 5.51 : this.好了 && this.眼 ? 8.4 : 9; if (/^facade/.test(n)) return this.外序() ? 5.52 : this.好了 && this.眼 ? 8.45 : 10; if (/动作-后/.test(n)) return this.外序() ? 5.53 : 12; /* 自己的细样和动作一直看得见：南院、外墙后面就轮到它们 */ if (/^motions/.test(n) || (this.自己名 && n.startsWith(this.自己名))) return this.外序() ? 5.53 : 13; if (/^(designer|dad|mom|sister|yeye|nainai|waigong|waipo)-/.test(n)) return 15.6; /* 别人小人的细样：眼前的屋、前院都到了再说 */ if (/^图纸|^coaster|^trees/.test(n)) return 3.5; /* 这几样不到，游戏开不了 */ if (/^out_/.test(n)) return this.外序() ? 5.55 : 16; if (/\.mp3$/.test(n)) return 18; return 14;
  }
  /** 一开门就要的：分段表、总表、脚下的地、小人小份、走跑跳。等着用它们的代码到了，直接拿 */
  头一批() {
    this.等件 = import('./等一等.js').catch((e) => { console.warn('等一等没下来', e); return null; });
    this.等码 = true; const 先要 = (u, k) => this.要(new URL(u, location.href).href, k).catch(() => null); let 好; this.总 = new Promise((r) => { 好 = r; });
    { const e = globalThis.document?.getElementById?.('k-段表'); if (e) try { this.段表 = JSON.parse(e.textContent); } catch { /* 坏了就照老办法去要 */ } } /* 段表写在网页里了：第二回来不用再问 */
    this.表好 = this.段表 ? Promise.resolve() : Promise.race([this.要(new URL('data/段表.json', location.href).href, 0).then((b) => { this.段表 = JSON.parse(new TextDecoder().decode(b)); const f = this.段表.先?.[this.手机 ? 'm' : 'd']; if (f && this.段(f)) this.要(new URL(f, location.href).href, 2).catch(() => {}); }).catch(() => {}), new Promise((r) => setTimeout(r, 4000))]);
    this.表好.then(() => 好(先要(this.总址(), 1.9))); 先要(COL_JSON, 1.8); this.脚下 = this.片.filter((q) => this.挨着(q, this.在, 8)); this.脚下.forEach((q) => this.下片(q, 1));
    for (const [k, u] of Object.entries(小件)) if (/动作-先/.test(k)) 先要(u, 2.5); 先要(图纸, 2.7);
    this.总.then((b) => { if (!b) return; const s = JSON.parse(new TextDecoder().decode(b)), p = (s.packages || []).find((x) => x.id === 'first'), f = p?.files?.[this.手机 ? 'm' : 'd'] || p?.files?.m || p?.files?.d, c = s.anim?.coaster?.file; if (f && !this.g?.world?.pk) 先要(f, 2); if (c) 先要(c, 2.7); for (const n of ['basis_transcoder.js', 'basis_transcoder.wasm']) 先要(this.库(n), 5); const y = (s.packages || []).find((x) => x.id === 'out_s')?.files; if (y) this.表好.then(() => 先要(y[this.手机 ? 'm' : 'd'] || y.d || y.m, 9)); /* 开门前手机忙着拼样子、编着色，线闲着：眼前的南院先下起来 */ });
    this.总.then(() => setTimeout(() => { const 钟 = setInterval(() => { if (!this.等码) return clearInterval(钟); if (!this.排.some((j) => (j.q.级 ?? 9) < 2.75)) { clearInterval(钟); this.图们(); } }, 60); }, 200)); /* 天空和草：开门要等它们。代码快到齐、别的急件都起了，就先要，不等代码到了再跑一趟来回 */
  }
  /** 选了谁，就先下谁的小份和身材。他还没做好就借小设计师的；还没选（en 空着），只有一份小份时先下，多了就等他选 */
  小人(en) { if (en) this.自己名 = `${en}-`; const S = Object.keys(小件).filter((k) => /-小\.glb$/.test(k)), k = `./数据/先后/${en}-小.glb`, own = S.includes(k), u = own ? 小件[k] : en || S.length === 1 ? 小件['./数据/先后/designer-小.glb'] : null, b = own && 身材[`./数据/先后/身材-${en}.json`]; for (const x of [u, b]) if (x && !x.startsWith('data:')) { const p = this.要(new URL(x, location.href).href, x === u ? 2.05 : 2.4).catch(() => {}); if (x === u) { this.自己好 = false; const 号 = (this.自己号 = (this.自己号 || 0) + 1), 完 = () => { if (号 === this.自己号) this.自己好 = true; }; p.then(() => setTimeout(完, 150)); } } }
  get 手机() { const t = this.p.tier; return t ? t === 'low' : matchMedia('(pointer: coarse)').matches || /Android|iPhone|iPad|Mobile/i.test(navigator.userAgent) || (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1); }
  /** 离开门还差多少：0…1，给进度条 */
  get 进度() { const L = [['地', this.脚下?.every((q) => q.buf), 0.2], ['总', this.段表 !== null || this.g, 0.05], ['码', !!this.g, 0.3], ['样', !!this.g?.world?.pk?.groups?.first, 0.35], ['完', !!this.好了, 0.1]]; let s = 0; for (const [, ok, w] of L) if (ok) s += w; const e = 1 - Math.exp(-this.账.来 / 7e5); return Math.min(1, this.好了 ? 1 : Math.max(s, e * 0.9)); }
  /** 代码也可能下到一半断：等网通了再来，三回不行就刷新一次（下好的都存着，不会重下） */
  /** 晚到的那件玩法在路上：不急的先不起，八秒还没到就不等了。让 ＝ 别的给它让路（自己从天上飘下来的才要） */
  玩法来(f, 让 = true) { this.玩过 = true; if (让) this.等玩 = now(); const p = this.代码(f), 完 = () => { if (this.等玩) { this.等玩 = 0; this.转(); } }; p.then(完, 完); setTimeout(完, 8000); return p; }
  /** 重开以前，先把招呼过的几包重新取一遍：苹果那家会记住「这件没拿到」，不补，重开、刷新都没用。只补代码和样式，不补图：天空、草地那两张大图会把它拖住。服务器有回话就算到了，说没有这件（404）也算：那是换了新版，重开就拿到新网页。断了的隔一秒再取；20 秒还不齐回 false，就不重开 */
  async 补包() {
    let 停 = false, 动 = Date.now(); const 歇 = (t) => new Promise((r) => setTimeout(r, t)), 件 = new Set([...document.querySelectorAll('link[rel=modulepreload],link[as=style],link[rel=stylesheet],script[src]')].map((e) => e.href || e.src));
    const 取 = async (u) => { while (!停) { const 码 = await fetch(u).then(async (r) => { if (r.status < 500) for (const d = r.body.getReader(); 动 = Date.now(), !(await d.read()).done; ); return r.status; }).catch(() => 0); if (码 && 码 < 500) return; await 歇(1000); } };
    const 齐 = await Promise.race([Promise.all([...件].map(取)).then(() => true), (async () => { while (Date.now() - 动 < 20000) await 歇(500); return false; })()]); 停 = true; return 齐;
  }
  async 代码(f) { for (let i = 0; ; i++) { try { return await f(); } catch (e) { if (i >= 3) { const k = 'castle-重开', n = +(sessionStorage.getItem(k) || 0); if (n < 3 && (await this.补包())) { sessionStorage.setItem(k, n + 1); location.reload(); await new Promise(() => {}); } throw e; } if (navigator.onLine === false) await new Promise((r) => addEventListener('online', r, { once: true })); else await new Promise((r) => setTimeout(r, 800 * 2 ** i)); } } }

  // ---------- 地面：一片一片到 ----------
  /** 站在 p，踩的是这一片所在的那一层吗。人在二楼，一楼那片可以晚点 */
  同层(q, p) { return p.y > q.y[0] - 0.3 && p.y <= q.y[1]; }
  挨着(q, p, r) { return 离(q.box, p.x, p.z) <= r && p.y >= q.y[0] - 2 && p.y <= q.y[1] + 2; }
  下片(q, 级) { return (q.p ||= this.要(q.url, 级).then((b) => 解(new Uint8Array(b))).then((b) => { q.buf = b; this.有.delete(q.url); this.地?.添(q); return q; }).catch((e) => { q.p = null; q.坏 = (q.坏 || 0) + 1; console.warn('这一片地没下来', q.id, e); if (q.坏 < 3) setTimeout(() => this.下片(q, 级), 3000 * q.坏); else { q.放行 = true; this.地?.看(); } return null; })); }
  /** 开门要的都下完了，手机正忙着拼样子，这会儿线是闲的：近处的地、大门口、哪间表，先下。只往下看，不要头顶那层的 */
  近地() { if (this.近过) return; this.近过 = true; const p = this.在; for (const q of this.片) if (!q.buf && q.y[0] <= p.y + 2 && (this.排级(q.url) < 4 || (q.y[1] >= p.y && 离(q.box, p.x, p.z) < 18))) this.下片(q); for (const q of this.片) if (!q.buf && q.id === '落地') this.下片(q, 4); }
  /** 每间屋用哪些图。没有这张表就照老办法 */
  /** 外景各片的中心（three 的 x、z，和 packages.js 的 OUT_CENTER 是同一处） */
  心远(id) { const c = { out_s: [0, 60], out_w: [-75, 60], out_n: [0, -85], out_nw: [-108, -115], out_fs: [0, 46], out_fn: [20, -80] }[id]; return c ? Math.hypot(c[0] - this.在.x, c[1] - this.在.z) : 1e4; }
  /** 这片外景在城堡背后吗：人在屋里，或者人和那片中间隔着城堡 */
  背后(id) { const c = { out_s: [0, 60], out_w: [-75, 60], out_n: [0, -85], out_nw: [-108, -115], out_fs: [0, 46], out_fn: [20, -80] }[id], p = this.在; if (!c || this.眼?.房) return true; for (let i = 0; i <= 40; i++) { const x = p.x + ((c[0] - p.x) * i) / 40, z = p.z + ((c[1] - p.z) * i) / 40; if (x > -20 && x < 20 && z > -25 && z < 0) return true; } return false; }
  /** 外景排在哪：这间屋、脚下、眼前的后面，没走进去的别间前面。段、图、光都跟着这个级 */
  急的() { const 线 = this.外序() ? 5.59 : 15.7, L = [], k = (j) => Math.min(j.q.级 ?? 99, this.级(j.q.url)); for (const j of [...this.排, ...this.跑着]) if (k(j) < 线) L.push([k(j), j]); return L; }
  /** 手上这包的段都要出去了、路上剩的不到一趟来回的量：现在开口要下一包，线不空。别间的不算 */
  async 快完() { for (let 稳 = 0; ; ) { await new Promise((r) => setTimeout(r, 200)); if (this.g?.dead) return; let n = 0, 排着 = false; for (const [, j] of this.急的()) { if (this.跑着.has(j)) n += Math.max((j.大 || this.估(j)) - j.来, 0); else 排着 = true; } 稳 = !排着 && n < Math.max(this.速 * 0.7, 6e4) ? 稳 + 1 : 0; if (稳 > 2) return; } } /* 连着三回才算：模型刚到、图还没开口要的那一下不算完 */
  /** 能下一片外景了吗：脚下的、这间屋的、眼前的都要过了就行。不等人走动，不等时候：城堡左右两边，站着也看得见后头的树 */
  async 线空() { while (!this.g?.dead && this.急的().some(([k]) => k < (this.外序() ? 5.5 : 9))) await new Promise((r) => setTimeout(r, 200)); }
  要表() { return Promise.all([import('./眼前.js'), this.要(new URL(this.段表?.间?.[this.手机 ? 'm' : 'd'] || `data/哪间.${this.手机 ? 'm' : 'd'}.json`, location.href).href, 2.8)]).catch(() => null); }
  /** 给 游戏.js：脚下的地一到就回 [地, 表]，别的后面自己添 */
  async 地面() { const { 分片地 } = await import('./分片地.js'); const [m] = await Promise.all([fetch(COL_JSON).then((r) => r.json()), ...(this.脚下 ||= this.片.filter((q) => this.挨着(q, this.在, 8))).map((q) => this.下片(q, 1))]); while (!this.脚下.some((q) => q.buf)) await new Promise((r) => setTimeout(r, 300)); this.地 = new 分片地(this); return [this.地, m]; }
  /** 等这个地方的地面到了再落脚（去找家里人、站回原处） */
  async 备好(p, 最多 = 15000) { if (!p) return true; if (this.等) return this.等.备好(p, 规矩.找人); /* 地和屋子都到了才落脚；等满 15 秒脚下还没地，回 false */ const L = this.片.filter((q) => !q.buf && !q.放行 && this.挨着(q, p, 6)); this.在 = this.等着 = { x: p.x, y: p.y, z: p.z }; const 走 = L.map((q) => { const e = this.有.get(q.url); if (e) e.级 = 1; return this.下片(q, 1); }); if (this.眼 && L.length) this.让路(true); this.转(); await Promise.race([Promise.all(走), new Promise((r) => setTimeout(r, 最多))]); this.等着 = null; return L.every((q) => q.buf || q.放行); }

  // ---------- 接进游戏：一个玩法（mod），排在最后 ----------
  接(g) {
    const me = this; this.g = g;  const 条 = setInterval(() => { if (g.dead || this.好了) clearInterval(条); else { if (g.world?.pk?.groups?.first && ![...this.跑着, ...this.排].some((j) => (j.k ?? j.q.级 ?? this.级(j.q.url)) < 4)) { this.近地(); this.间 ||= this.要表(); } g.hud.load(Math.min(0.93, this.进度), '正在画城堡…'); } }, 100);
    g.mods.push({
      async init() { me.近地(); const 间 = (me.间 ||= me.要表()); const w = g.world, old = w.pk.idleOrder.bind(w.pk); w.pk.idleOrder = (xy) => { const L = old(xy), k = (id) => { const i = ['out_s', 'facade'].indexOf(id); return i < 0 ? 9 : me.在.z > 20 || i ? i : 2; }; return L.map((id, i) => [k(id), i, id]).sort((a, b) => a[0] - b[0] || a[1] - b[1]).map((x) => x[2]); };
        /* 外景：近的两样（南院、外墙）马上要；别的等脚下、这间屋、眼前的到齐，线一空就一样接一样下，看得见的先、城堡背后的后，都排在没走进去的别间前面 */
const 老外 = w.loadOutdoor?.bind(w); if (老外) w.loadOutdoor = async (x, z, onP) => { const 有 = (id) => !!w.pk.groups[id] || w.装着?.has(id), L = [...new Set([...w.pk.idleOrder([x, -z]), 'out_far'])].filter((id) => !/^(shell|furn)_/.test(id) && w.pk.byId[id] && !有(id)), 走 = [], 要 = (id) => { const p = w.pk.load(id).catch(() => {}); 走.push(p); return p; }; let 头 = null; for (const id of L.splice(0, 2)) 头 = 要(id); for (let i = L.length; i--; ) if (w.pk.size(L[i]) <= 3e5) 要(L.splice(i, 1)[0]); if (头) await Promise.race([头, me.快完()]); while (L.length) { let i = 0; await me.线空(); if (g.dead) return; { let d = 1e9; L.forEach((id, k) => { const e = (me.背后(id) ? 1e6 : 0) + me.心远(id); if (e < d) { d = e; i = k; } }); } await Promise.race([要(L.splice(i, 1)[0]), me.快完()]); } await Promise.all(走); return 老外(x, z, onP); }; /* 站在南院就先搬南院，再搬外墙 */ const 眼好 = 间.then((a) => { if (a && !g.dead) { const [k, b] = a; me.眼 = new k.眼前(me, g, JSON.parse(new TextDecoder().decode(b))); me.分道 = true; for (const q of me.片) { const e = me.有.get(q.url); if (e?.级 === 4) e.级 = undefined; } /* 大门口那片：往后按新规矩排 */ } }).catch((e) => console.warn('哪间表没用上', e)); /* 不等它，开门不慢 */ const [{ 正在盖 }, 等件] = await Promise.all([import('./正在盖.js'), me.等件]); me.盖 = new 正在盖(g, me); if (等件) { me.等 = new 等件.等一等(me, g); me.盖.说过 = { has: () => true, add() {} }; } /* 撞上没下好的地，转铅笔，不出字了 */ me.地?.听.push((q) => { if (g.drive) import('./开车.js').then((k) => k.cvClear({ trees: [q.地.hard, q.地.soft] })); }); /* 能开的车停在哪片地里，那片晚到时，也要把车自己的那块拿掉 */ const 老 = !me.p.at && me.记着(); if (老 && me.等) { await Promise.race([眼好, new Promise((r) => setTimeout(r, 1500))]); await me.等.备好({ x: 老[0], y: 老[1], z: 老[2] }, 规矩.回来); } /* 三十分钟内回来：老地方的地和墙到了才开门 */ me.好了 = true; me.身 = { x: g.body.x, y: g.body.y, z: g.body.z }; me.记.好 = now() - me.t0; Promise.race([眼好, new Promise((r) => setTimeout(r, 1500))]).then(() => { for (const q of me.片) if (!q.buf) me.下片(q); }); /* 近的刚才要过了；远的等排队的新规矩来了再要，免得一开门就占住道 */ },
      frame(dt) { const b = g.body, 跳 = me.眼 && Math.hypot(b.x - me.身.x, b.y - me.身.y, b.z - me.身.z) > 5, 带 = me.眼 && !跳 && dt > 0 && Math.hypot(b.vx, b.vz) < 0.5, vx = 带 ? (b.x - me.身.x) / dt : b.vx, vz = 带 ? (b.z - me.身.z) / dt : b.vz; /* 被人拉着、坐着车走，自己的速度是零：照真挪了多少算 */ if (!跳) me.路程 = (me.路程 || 0) + Math.hypot(b.x - me.身.x, b.z - me.身.z); if (!me.走开 && (me.路程 > 15 || (me.开了 = (me.开了 || 0) + dt) > 120)) { me.走开 = true; me.转(); } me.身 = { x: b.x, y: b.y, z: b.z }; me.在 = { x: b.x + vx * 1.2, y: b.y, z: b.z + vz * 1.2 }; /* 往前看一秒多 */ me.前 = me.眼 && Math.hypot(vx, vz) > 1 ? { x: b.x + vx * 3, y: b.y, z: b.z + vz * 3 } : null; /* 跑起来了，三秒后会到的地方，地也先要 */ if (跳 && me.缺地()) { me.让路(true); me.转(); } /* 被送回、找家里人、下车：一下子换了地方，那儿的地马上排第一 */ if (me.小天 && !me.换着) { me.换着 = true; me.换大天(g).catch((e) => console.warn('大天空没换上', e)); } me.等?.frame(dt); me.盖?.frame(dt); me.眼?.看(dt); if (!me.齐 && me.地 && !me.地.缺.length) { me.齐 = true; me.记.齐 = now() - me.t0; for (const m of g.mods) if (typeof m.homes === 'function' && m.items) try { m.homes(); } catch (e) { console.warn('重排没成', e); } } /* 开头探不到地的那几堆东西（抱扔.js 里模型还没出的），地到齐了重排一次，大家排得一样 */ },
      dispose() { me.等?.dispose(); me.盖?.dispose(); me.卸(); },
    });
  }
}
