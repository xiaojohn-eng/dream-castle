// 怎么玩：给老人和家长看的一页，字大、话短、配真的截图。按钮上的字和游戏里一样。
import pick from './how-pick.jpg';
import play from './how-play.jpg';
import lock from './how-lock.jpg';
import { esc, toast } from '../ui/toast.js';

const CSS = `
.how { font-size: 21px; line-height: 1.65; }
.how h1 { margin-bottom: 0; }
.how .lead { font-size: 21px; }
.how-step { display: grid; grid-template-columns: minmax(0, 1fr) 270px; gap: 8px 36px; align-items: center; background: var(--paper); border: 1px solid var(--line); border-radius: 24px; padding: 26px 28px; margin: 0 0 20px; }
.how-step h2 { display: flex; align-items: center; gap: 14px; font-size: 30px; line-height: 1.3; margin: 0 0 10px; }
.how-step h2 i { flex: none; width: 48px; height: 48px; border-radius: 50%; background: #ffc93c; color: #3a2410; font-style: normal; font-weight: 800; display: grid; place-items: center; }
.how-step ul { list-style: none; margin: 0; padding: 0; }
.how-step li { padding: 7px 0; }
.how-step li b { background: #ffe9ae; border-radius: 8px; padding: 1px 6px; white-space: nowrap; }
.how-step small { display: block; font-size: 18px; color: var(--ink2); }
.how-dot { display: inline-grid; place-items: center; width: 32px; height: 32px; border-radius: 50%; background: #e5533d; color: #fff; font-size: 19px; font-weight: 800; line-height: 1; vertical-align: 2px; margin-right: 8px; }
.how-pic { position: relative; margin: 0; }
.how-pic img { display: block; width: 100%; height: auto; border-radius: 20px; border: 1px solid var(--line); }
.how-pic .how-dot { position: absolute; margin: -16px 0 0 -16px; border: 2px solid #fff; box-shadow: 0 2px 8px rgba(0, 0, 0, .4); }
.how-pic.top { aspect-ratio: 390 / 205; overflow: hidden; border-radius: 20px; }
.how-pic + .how-pic { margin-top: 12px; }
.how-url { display: block; font-size: 22px; font-weight: 700; overflow-wrap: anywhere; user-select: all; -webkit-user-select: all; }
.how button, .how-go { font: inherit; font-weight: 700; min-height: 56px; padding: 8px 26px; border: 0; border-radius: 28px; background: #ffc93c; color: #3a2410; cursor: pointer; text-decoration: none; display: inline-flex; align-items: center; justify-content: center; }
.how-step.wide { grid-template-columns: minmax(0, 1fr); }
.how-step.wide .how-pic { max-width: 420px; }
.how-end { text-align: center; margin: 30px 0 0; }
.how-go { font-size: 30px; min-height: 76px; width: min(440px, 100%); }
@media (max-width: 700px) { .how-step { grid-template-columns: minmax(0, 1fr); padding: 20px 18px; } .how-step h2 { font-size: 27px; } .how-pic { width: 100%; max-width: 300px; margin: 10px auto 0; } .how-step.wide .how-pic { max-width: 100%; } .how-pic + .how-pic { margin-top: 12px; } }`;

const dot = (n, at) => `<span class="how-dot"${at ? ` style="left:${at[0]}%;top:${at[1]}%"` : ''}>${n}</span>`;
const step = (n, t, li, pic = '', cls = '') => `<section class="how-step ${cls}"><div><h2><i>${n}</i>${t}</h2><ul>${li.map((x) => `<li>${x}</li>`).join('')}</ul></div>${pic}</section>`;
const shot = (src, alt, w, h, marks = '', cls = '') => `<figure class="how-pic ${cls}"><img src="${src}" alt="${alt}" width="${w}" height="${h}" loading="lazy" decoding="async">${marks}</figure>`;

export async function mount(el) {
  const url = location.origin + location.pathname.replace(/index\.html$/, '');
  el.innerHTML = `<style>${CSS}</style><section class="page narrow how">
    <h1>怎么玩</h1>
    <p class="lead">五步就会。</p>
    ${step(1, '打开网址', [`<span class="how-url">${esc(url)}</span>`, '<button type="button">复制网址</button>', '微信里打不开，点右上角「···」，选「在浏览器打开」。', '第一次要下不少东西，请连家里的无线网。'], '', 'wide')}
    ${step(2, '挑一个小人', ['点首页的黄色大钮<b>进城堡玩</b>。', '喜欢哪个小人，就点哪个。', '点下面的铅笔<b>就选我</b>。', '自己玩，点<b>我先自己玩</b>。'], shot(pick, '挑小人的画面：八个小人，下面是一支写着「就选我」的铅笔', 390, 664))}
    ${step(3, '走路和跳', [`${dot(1)}左手拇指按住圆圈。往哪推，就往哪走。`, `${dot(2)}右手点<b>跳</b>。`, '右手在画面上滑，看四周。', '走近能玩的东西，点<b>互动</b>。', '<small>用电脑：按 W A S D 走，空格跳，E 互动。</small>'], shot(play, '在城堡里的画面：左下是走路的圆圈，右下是「跳」', 390, 664, dot(1, [33, 80]) + dot(2, [66, 80])))}
    ${step(4, '叫家里人来', [`${dot(1)}点左上角<b>叫家里人来</b>。`, '手机会跳出分享，发给一位家人。', '家人点开链接，挑好小人，点<b>去找家里人</b>，就见面了。', '一间房最多 8 个人。'], shot(play, '城堡里的画面上边：左上角是「叫家里人来」', 390, 664, dot(1, [40, 17.5]), 'top'))}
    ${step(5, '锁门', [`${dot(1)}点右上角的小齿轮。`, `${dot(2)}点<b>锁门</b>这一行。`, '锁上以后，只有现在房里的人进得来。', '想请谁出去，点<b>请人出去</b>，再选是谁。', '只有开房的那位点得动。', '链接只发给家里人。谁有链接，谁就进得来。'], `<div>${shot(play, '城堡里的画面上边：右上角的蓝色小齿轮', 390, 664, dot(1, [76, 85]), 'top')}${shot(lock, '小齿轮里「锁门」那一行，右边是开关', 340, 56, dot(2, [70, 50]))}</div>`)}
    <p class="how-end"><a class="how-go" href="play.html">进城堡玩</a></p>
  </section>`;
  el.querySelector('button').addEventListener('click', async () => {
    try { await navigator.clipboard.writeText(url); toast('网址复制好了，去聊天里粘贴'); }
    catch { const r = document.createRange(); r.selectNodeContents(el.querySelector('.how-url')); const s = getSelection(); s.removeAllRanges(); s.addRange(r); toast('网址选好了，长按它就能复制'); }
  });
  return { destroy() {} };
}
