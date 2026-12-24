// 开门页：三维库还没到，先让人看见城堡、选小人、点「叫家里人来」。样子用 开场.css，和 开场.js 一样；真的开场到了，就把选好的交给它，自己收起来。
// 只有固定的话，没有打字。这里不带三维库，压后十来 KB。
import './开场.css';
import './开门.css';
import 料 from './数据/先后/开门.json';
import { NAME_A, NAME_B, nameOf } from './网规.js';
import { 认, 小图, 摆, 摆全 } from './小图.js';
const rnd = (n) => Math.floor(Math.random() * n);
const read = (k) => { try { return JSON.parse(localStorage.getItem(k) || 'null'); } catch { return null; } }, btn = (c, t) => `<button type="button" class="k-btn ${c}"><i></i><span>${t}</span></button>`;

export class 开门 {
  constructor(host, params, 搬) {
    this.搬 = 搬; this.t0 = performance.now(); this.选 = -1; this.色 = params.color; this.定 = false; this.要 = ''; const me = read('castle-我') || {}, P = 料.人; this.跳 = params.open === '0' || params.at || params.solo === '1' || params.room === 'new' || !!params.play; this.回 = !this.跳 && !!搬.记着(); this.名 = [me.a ?? rnd(NAME_A.length), me.b ?? rnd(NAME_B.length)]; this.号 = String(params.room || '').trim().length > 0;
    const el = (this.el = document.createElement('div')); el.className = 'k-open k-先'; el.dataset.page = 'paint'; const kid = (en) => { const q = P.find((x) => x.en === en); return `<button type="button" class="k-kid" data-who="${en}" style="--h:${q.高 / 1.5}" aria-label="${q.zh}"><img data-小="${en}" alt="" draggable="false"><b>${q.zh}</b></button>`; }, need = !this.跳 && !this.回;
    el.innerHTML = `<div class="k-stage">${料.线}<img class="k-full" alt="" draggable="false"></div><div class="k-veil"></div><div class="k-head"><h1>梦想城堡</h1><p class="k-say">正在画城堡…</p></div><div class="k-bar"><i></i><b>0%</b></div>${need ? `<section class="k-pick"><h2>你想当谁？</h2><div class="k-hero"><div class="k-spot"></div><img alt="" draggable="false"><em>嗨！</em></div><div class="k-card"><b></b><button type="button" class="k-dice"><span></span><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 9a8 8 0 0 1 14-1M19 3v5h-5M19 15a8 8 0 0 1-14 1M5 21v-5h5" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/></svg></button></div><div class="k-rows">${料.排.map((r) => `<div>${r.map(kid).join('')}</div>`).join('')}${料.手}</div>${btn('k-go', this.号 ? '去找家里人' : '就选我')}</section>
<section class="k-call"><button type="button" class="k-big k-fam"><div></div><b>叫家里人来</b><small></small></button><button type="button" class="k-big k-solo"><div></div><b>我先自己玩</b></button></section>` : ''}`;
    this.q = (s) => el.querySelector(s); host.append(el); const kids = [...el.querySelectorAll('.k-kid img')], 摆好 = 摆全(el);
    for (const b of el.querySelectorAll('.k-kid')) b.onclick = () => this.挑(b.dataset.who); if (need) { this.q('.k-dice').onclick = () => { this.名 = [rnd(NAME_A.length), rnd(NAME_B.length)]; this.写名(); }; this.q('.k-go').onclick = () => this.就他(); this.q('.k-solo').onclick = () => this.点('solo'); this.q('.k-fam').onclick = () => this.点('fam'); if (P[me.c]) this.挑(P[me.c].en); }
    /** 小人的图都到了（最多等 2.6 秒）：可以选了。这时候才开始下别的大件，免得抢线 */
    this.图好 = need ? Promise.race([摆好.then(() => Promise.all(kids.map((i) => (i.decode ? i.decode() : Promise.resolve()).catch(() => {})))), new Promise((r) => setTimeout(r, 2600))]).then(() => { if (this.el.dataset.page === 'paint' && !this.完) { this.页('pick'); this.能点 = performance.now() - this.t0; } }) : Promise.resolve();
    this.图好.then(() => 认).then(() => { const f = this.q('.k-full'), 底 = 小图('castle'); this.搬.要(new URL(底, location.href).href, 2.95).then((b) => { if (this.完) return; const u = URL.createObjectURL(new Blob([b], { type: /\.avif/.test(底) ? 'image/avif' : 'image/webp' })); f.src = u; return f.decode?.().then(() => el.classList.add('有图')).finally(() => URL.revokeObjectURL(u)); }).catch(() => {}); /* 城堡底图 81 KB：排在非有不可的后面 */ }); this.钟 = setInterval(() => this.走(), 100);
  }
  页(p) { this.el.dataset.page = p; }
  写名() { this.q('.k-dice span').textContent = nameOf(...this.名); this.记(); }
  记() { if (this.选 < 0) return; try { localStorage.setItem('castle-我', JSON.stringify({ ...(read('castle-我') || {}), c: this.选, a: this.名[0], b: this.名[1] })); } catch { /* 存不了就算了 */ } }
  挑(en) {
    const i = 料.人.findIndex((x) => x.en === en), q = 料.人[i], s = this.el.style; if (i < 0) return; this.选 = i; s.setProperty('--c', q.色); s.setProperty('--hh', q.高 / 1.5); 摆(this.q('.k-hero img'), en); for (const k of this.el.querySelectorAll('.k-kid')) k.classList.toggle('on', k.dataset.who === en);
    const h = this.q('.k-hero'); h.classList.remove('hop'); void h.offsetWidth; h.classList.add('hop'); this.el.classList.add('picked'); this.q('.k-card b').innerHTML = `${q.zh}<small>${q.拿}</small>`; this.写名();
  }
  /** 知道是谁了没有；知道就先下他的小份 */
  小人() { const c = this.选 >= 0 ? this.选 : this.q('.k-pick') ? -1 : +(this.色 ?? read('castle-我')?.c ?? 0) || 0; this.搬.小人(c < 0 ? null : 料.人[c % 料.人.length].en); }
  就他() { if (this.选 < 0) return; this.定 = true; this.记(); this.小人(); if (this.号) { this.页('wait'); this.说('去找家里人'); return; } const h = 料.人[this.选].en, im = (x) => `<img data-小="${x}" style="--h:${料.人.find((q) => q.en === x).高 / 1.5}" alt="">`; this.q('.k-fam div').innerHTML = 料.排.flat().filter((x) => x !== h).map(im).join(''); this.q('.k-solo div').innerHTML = im(h); 摆全(this.el); this.页('call'); }
  点(k) { if (this.要) return; this.要 = k; if (k === 'fam') { this.q('.k-fam').classList.add('wait'); this.q('.k-fam small').textContent = '正在开门…'; } else { this.页('wait'); this.说('城堡快画好了'); } }
  说(t) { this.q('.k-say').textContent = t; }
  /** 真的开场来了：g.mods[0] 就是它。按人点过的，一步步替他点 */
  交给(g) { this.g = g; const o = g.mods[0]; this.o = o?.flow ? o : null; if (!this.o) return; g.root.classList.add('k-等'); const f = this.q('.k-pick') && g.root.querySelector('.k-open .k-full'); if (f && f.getAttribute('src')) { this.欠 = [f, f.getAttribute('src')]; f.removeAttribute('src'); } /* 真开场盖在这一页底下，看不见：它那张城堡大图先不下，正是最挤的时候。用得着时（收 里）再还它 */ }
  走() {
    const p = this.g?.dead ? 1 : Math.min(1, this.搬.进度), s = (this.亮 = Math.max(this.亮 || 0, (this.亮 || 0) + (p - (this.亮 || 0)) * 0.12)); this.el.style.setProperty('--p', s.toFixed(3)); this.q('.k-bar b').textContent = `${Math.round(s * 100)}%`; if (!this.g) return; const o = this.o; if (!this.定 && o?.tags && (this.牌 = (this.牌 || 0) + 1) % 5 === 1) o.tags(this.el); /* 半秒看一回：谁已经有人选了 */
    if (this.g.dead || this.搬.出错) return this.收(); if (!o) { if (this.搬.好了) this.收(); return; } if (this.回 || !this.q('.k-pick')) { if (o.page !== 'paint' || this.搬.好了) this.收(); return; } if (!this.定) { if (o.page === 'err' || o.page === 'gone') this.收(); return; }
    if (!this.交) { if (o.page === 'pick' && o.took) { this.交 = true; this.等好 = this.号; o.name = [...this.名]; o.pick(料.人[this.选].en, true); o.paintName(); o.took(); } else if (o.page === 'err' || o.page === 'call') this.交 = true; return; }
    if (this.要 && o.page === 'call' && o.chose) { const k = this.要; this.要 = ''; if (k === 'solo') { o.chose('solo'); this.等好 = true; } else { o.invite(); this.收(); } return; } if (this.等好) { if (o.ready) this.画好 ||= performance.now(); if ((o.ready && (this.搬.自己好 !== false || performance.now() - this.画好 > 3000)) || /^(err|gone)$/.test(o.page)) this.收(); return; } /* 自己玩：城堡画好了再揭开 */ if (!this.要 && o.page !== 'pick') this.收(); else if (o.page === 'err' || o.page === 'gone' || o.page === 'wait') this.收();
  }
  收() { if (this.完) return; this.完 = true; if (this.欠 && !(this.等好 && this.o?.ready)) { this.欠[0].src = this.欠[1]; } /* 自己玩的，城堡已经在眼前了，不用再下 */ clearInterval(this.钟); this.g?.root.classList.remove('k-等'); this.el.classList.add('走'); setTimeout(() => this.el.remove(), 450); }
}
