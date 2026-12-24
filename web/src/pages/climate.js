// 冬暖夏凉：夏天、冬天两张剖面小图。只说「设计上这样做」，不是量出来的数。依据 00-设计/设计说明书.md 第六节。
import { esc } from '../ui/toast.js';
import { loadMedia } from '../data.js';

const SEASON = {
  summer: {
    title: '夏天：热进不来，热气从顶上跑掉', sky: '#bfe3f7', sun: true, ground: '把热存回地下', arrowCol: '#e0663a',
    notes: ['外遮阳放下来挡太阳', '三层玻璃挡太阳的热', '厚墙：热不往里进', '圆厅顶上的窗打开，热气像烟囱一样跑掉', '地面微凉（配除湿）', '屋顶泳池下有 1.2 m 架空隔热层', '地源热泵把屋里的热放回地下', '新风先被预冷'],
  },
  winter: {
    title: '冬天：热跑不出去，从地下取热', sky: '#dfe7f2', sun: false, ground: '从地下取热', arrowCol: '#e0663a',
    notes: ['外遮阳收起来，让太阳照进来', '三层玻璃：窗边不冷', '厚墙（像一件厚棉袄）：热不往外跑', '圆厅顶上的窗关上', '地暖：脚下暖', '地源热泵从地下取热', '新风先被预热', '车库屋顶太阳能帮热泵供电'],
  },
};

function svg(kind) {
  const S = SEASON[kind], su = kind === 'summer';
  const arrow = (x1, y1, x2, y2, col, w = 3) => `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="${col}" stroke-width="${w}" marker-end="url(#ah-${kind}-${col.slice(1)})"/>`;
  const mk = (col) => `<marker id="ah-${kind}-${col.slice(1)}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="${col}"/></marker>`;
  const hot = '#e0663a', cold = '#3a86c8', warm = '#f0a23a';
  return `<svg viewBox="0 0 640 400" role="img" aria-label="${esc(S.title)}剖面示意">
    <defs>${[hot, cold, warm].map(mk).join('')}</defs>
    <rect width="640" height="260" fill="${S.sky}"/>
    ${S.sun ? '<circle cx="80" cy="54" r="26" fill="#ffd34d"/><g stroke="#ffd34d" stroke-width="3">' + [0, 45, 90, 135, 180, 225, 270, 315].map((a) => { const r = Math.PI * a / 180; return `<line x1="${80 + Math.cos(r) * 32}" y1="${54 + Math.sin(r) * 32}" x2="${80 + Math.cos(r) * 42}" y2="${54 + Math.sin(r) * 42}"/>`; }).join('') + '</g>'
      : '<g fill="#fff">' + [[60, 40], [120, 70], [520, 50], [580, 90], [450, 30]].map(([x, y]) => `<circle cx="${x}" cy="${y}" r="3"/>`).join('') + '</g><circle cx="80" cy="60" r="18" fill="#f6e7a8" opacity=".8"/>'}
    <rect y="260" width="640" height="140" fill="#b99a74"/>
    <rect y="252" width="640" height="10" fill="#7fae5b"/>
    ${[200, 250, 300, 350, 400, 450].map((x) => `<line x1="${x}" y1="262" x2="${x}" y2="392" stroke="#8a6d4d" stroke-width="2" stroke-dasharray="4 4"/>`).join('')}
    <text x="320" y="388" text-anchor="middle" font-size="13" fill="#4a3a28">地下的「温度银行」：草坪下的地埋管（地源热泵）· ${esc(S.ground)}</text>
    ${su ? arrow(330, 300, 330, 370, hot) : arrow(330, 370, 330, 300, warm)}
    <!-- 城堡剖面 -->
    <rect x="170" y="130" width="300" height="122" fill="#fbf6ee" stroke="#8a7350" stroke-width="10"/>
    <line x1="175" y1="192" x2="465" y2="192" stroke="#8a7350" stroke-width="5"/>
    <path d="M270,130 Q320,70 370,130 Z" fill="#e9f3f9" stroke="#8a7350" stroke-width="4"/>
    <rect x="306" y="78" width="28" height="12" fill="${su ? '#fff' : '#8a7350'}" stroke="#8a7350" stroke-width="2"/>
    ${su ? arrow(320, 170, 320, 60, hot) + arrow(300, 230, 312, 140, hot, 2) + arrow(340, 230, 328, 140, hot, 2) : ''}
    <rect x="390" y="112" width="70" height="14" fill="#7cc6e6" stroke="#8a7350" stroke-width="2"/><text x="425" y="108" text-anchor="middle" font-size="11" fill="#334">屋顶泳池</text>
    <rect x="388" y="126" width="74" height="4" fill="#d8c9a8"/>
    <rect x="164" y="150" width="12" height="30" fill="#bfe3f7" stroke="#557" stroke-width="1.5"/>
    <rect x="464" y="150" width="12" height="30" fill="#bfe3f7" stroke="#557" stroke-width="1.5"/>
    ${su ? '<rect x="148" y="146" width="12" height="38" fill="#9a8b6a"/><rect x="480" y="146" width="12" height="38" fill="#9a8b6a"/>' : '<rect x="148" y="146" width="12" height="6" fill="#9a8b6a"/><rect x="480" y="146" width="12" height="6" fill="#9a8b6a"/>'}
    ${S.sun ? arrow(110, 80, 150, 150, hot) : arrow(110, 90, 175, 175, warm, 2)}
    ${su ? '' : [200, 240, 400, 440].map((x) => arrow(x, 246, x, 222, warm, 2)).join('') + [200, 440].map((x) => arrow(x, 186, x, 162, warm, 2)).join('')}
    ${su ? [210, 430].map((x) => `<text x="${x}" y="244" text-anchor="middle" font-size="16">❄️</text>`).join('') : ''}
    <!-- 车库 -->
    <rect x="530" y="200" width="90" height="52" fill="#efe4d2" stroke="#8a7350" stroke-width="3"/>
    <path d="M524,200 L575,170 L626,200 Z" fill="#6b7686"/><path d="M532,196 L575,172 L590,181 L547,205 Z" fill="#2f4b7c"/>
    <text x="575" y="232" text-anchor="middle" font-size="11" fill="#4a3a28">设备房</text>
    <path d="M575,252 L575,280 L470,280" fill="none" stroke="#c86a3a" stroke-width="3" stroke-dasharray="6 3"/>
    <text x="320" y="24" text-anchor="middle" font-size="17" font-weight="700" fill="#2b2b2b">${esc(S.title)}</text>
  </svg>`;
}

export async function mount(el) {
  el.innerHTML = `<section class="page narrow climate">
    <h1>冬暖夏凉</h1>
    <p class="lead">小设计师说：「整个房子是夏天很凉快，冬天很暖和的。」下面两张是<b>设计上这样做</b>的示意图，不是量出来的结果；真住进去以后的温度，要看施工和设备调试。</p>
    ${['summer', 'winter'].map((k) => `<figure class="climate-fig">${svg(k)}<figcaption><ul>${SEASON[k].notes.map((n) => `<li>${esc(n)}</li>`).join('')}</ul></figcaption></figure>`).join('')}
    <p>讲给小设计师：城堡穿了一件厚棉袄（厚墙和三层玻璃），地下藏着一个「温度银行」（地源热泵），冬天从地下取热，夏天把热存回去；天热的时候，圆厅顶上的窗打开，热气像烟囱一样从顶上跑掉。</p>
    <p class="muted small">设备（热泵主机、新风、净水、配电、储能）都在车库旁的设备房里，客厅旁边没有机器声。全景里「停车场」那个点有个热点指向这里。详细做法见 <a href="#/doc">设计说明</a> 第六节。</p>
    <p><a class="btn to-p41" href="#/pano/P41">🧭 去停车场的全景看设备房</a> <a class="btn" href="#/words">💬 你说的每句话在哪里</a></p>
  </section>`;
  // 停车场全景还没出图时不放这个按钮
  loadMedia().then((m) => { if (!m.panos.some((p) => p.id === 'P41' && p.files?.m)) el.querySelector('.to-p41')?.remove(); }).catch(() => el.querySelector('.to-p41')?.remove());
  return { destroy() {} };
}
