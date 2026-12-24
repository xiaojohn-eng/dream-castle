// 城堡插画（纯函数，返回 SVG 字符串）。首页大图占位和效果图占位共用；构建脚本（Node）也会调用它。
// 真效果图出来后，首页大图改读 scene.json 的 hero.image，这里只做兜底。

const SKY = {
  day: ['#9fc8e8', '#dfeef5', '#f8f1e3'],
  dusk: ['#3d3a6b', '#c9737a', '#f6c48a'],
  night: ['#0b1430', '#1c2a55', '#33406b'],
};

function esc(s) {
  return String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
}

export function castleSVG({ time = 'day', title = '', subtitle = '', width = 1600, height = 1000, uid = 'a' } = {}) {
  const sky = SKY[time] || SKY.day;
  const night = time === 'night';
  const dusk = time === 'dusk';
  const win = night ? '#ffd98a' : dusk ? '#ffcf8f' : '#7f9db3';
  const wall = night ? '#a9a3b8' : dusk ? '#efd3c0' : '#f4efe6';
  const wallShade = night ? '#7d7892' : dusk ? '#d8b4a4' : '#e2d8c8';
  const roof = night ? '#2c3a5c' : dusk ? '#5b4a7a' : '#4f6e8f';
  const lawn = night ? '#1e3328' : dusk ? '#5e6b45' : '#8fb26b';
  const lawn2 = night ? '#18291f' : dusk ? '#4c5a38' : '#7aa05a';
  const hills = night ? '#1a2642' : dusk ? '#7b6a8a' : '#b7cfd9';
  const tree = night ? '#16261d' : dusk ? '#3f5333' : '#5f8a4a';
  const H = 700; // 地平线
  const s = [];
  s.push(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1600 1000" width="${width}" height="${height}" preserveAspectRatio="xMidYMid slice" role="img" aria-label="${esc(title || '梦想城堡插画')}">`);
  s.push(`<defs><linearGradient id="sky${uid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${sky[0]}"/><stop offset="0.6" stop-color="${sky[1]}"/><stop offset="1" stop-color="${sky[2]}"/></linearGradient>`);
  s.push(`<radialGradient id="glow${uid}" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="${night ? '#fff6d8' : '#fff7de'}" stop-opacity="0.95"/><stop offset="1" stop-color="#fff7de" stop-opacity="0"/></radialGradient>`);
  s.push(`<linearGradient id="water${uid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${night ? '#2b4f7a' : '#8fd0e6'}"/><stop offset="1" stop-color="${night ? '#16304f' : '#4ea3c7'}"/></linearGradient></defs>`);
  s.push(`<rect width="1600" height="1000" fill="url(#sky${uid})"/>`);
  // 太阳/月亮
  if (night) {
    s.push(`<circle cx="1260" cy="170" r="120" fill="url(#glow${uid})"/><circle cx="1260" cy="170" r="42" fill="#fdf3cf"/>`);
    for (let i = 0; i < 70; i++) {
      const x = (i * 337) % 1600, y = (i * 151) % 520, r = (i % 3) * 0.6 + 0.8;
      s.push(`<circle cx="${x}" cy="${y}" r="${r}" fill="#fff" opacity="${0.4 + (i % 5) * 0.12}"/>`);
    }
  } else {
    s.push(`<circle cx="${dusk ? 1180 : 1250}" cy="${dusk ? 560 : 190}" r="200" fill="url(#glow${uid})"/><circle cx="${dusk ? 1180 : 1250}" cy="${dusk ? 560 : 190}" r="${dusk ? 70 : 56}" fill="${dusk ? '#ffd08a' : '#fffbe8'}"/>`);
    // 云
    for (const [cx, cy, k] of [[260, 200, 1], [620, 130, 0.7], [980, 250, 0.85]]) {
      s.push(`<g fill="#fff" opacity="${dusk ? 0.35 : 0.8}" transform="translate(${cx} ${cy}) scale(${k})"><ellipse cx="0" cy="0" rx="90" ry="30"/><ellipse cx="60" cy="-18" rx="60" ry="34"/><ellipse cx="-50" cy="-10" rx="50" ry="26"/></g>`);
    }
  }
  // 远山
  s.push(`<path d="M0 ${H - 40} Q 200 ${H - 140} 420 ${H - 70} T 860 ${H - 90} T 1280 ${H - 60} T 1600 ${H - 110} L1600 ${H} L0 ${H} Z" fill="${hills}" opacity="0.8"/>`);
  // 草地
  s.push(`<rect y="${H}" width="1600" height="${1000 - H}" fill="${lawn}"/>`);
  s.push(`<path d="M0 ${H + 60} Q 800 ${H + 10} 1600 ${H + 60} L1600 1000 L0 1000 Z" fill="${lawn2}" opacity="0.5"/>`);
  // 树
  const treeAt = (x, y, r) => s.push(`<g><rect x="${x - 6}" y="${y}" width="12" height="${r * 0.9}" fill="#5b4632"/><circle cx="${x}" cy="${y - r * 0.2}" r="${r}" fill="${tree}"/><circle cx="${x - r * 0.45}" cy="${y + r * 0.15}" r="${r * 0.7}" fill="${tree}"/><circle cx="${x + r * 0.5}" cy="${y + r * 0.1}" r="${r * 0.72}" fill="${tree}"/></g>`);
  for (const [x, y, r] of [[90, H - 20, 70], [220, H + 10, 52], [1380, H - 10, 64], [1510, H + 20, 74], [330, H + 30, 40], [1270, H + 30, 44]]) treeAt(x, y, r);

  // 城堡主体
  const cx = 800, top = 430, bot = H + 20, half = 330;
  const towerRoof = (x, y, w, h) => s.push(`<path d="M${x - w / 2 - 12} ${y} L${x} ${y - h} L${x + w / 2 + 12} ${y} Z" fill="${roof}"/><line x1="${x}" y1="${y - h}" x2="${x}" y2="${y - h - 46}" stroke="#6b5a48" stroke-width="3"/><path d="M${x} ${y - h - 46} l34 10 l-34 10 Z" fill="#d9645a"/>`);
  const merlons = (x0, x1, y, step = 26) => { for (let x = x0; x < x1 - 4; x += step) s.push(`<rect x="${x}" y="${y - 16}" width="${step * 0.55}" height="16" fill="${wall}"/>`); };
  // 后塔
  for (const tx of [cx - half + 70, cx + half - 70]) {
    s.push(`<rect x="${tx - 48}" y="${top - 120}" width="96" height="${bot - top + 120}" fill="${wallShade}"/>`);
    towerRoof(tx, top - 120, 96, 150);
  }
  // 主楼
  s.push(`<rect x="${cx - half}" y="${top}" width="${half * 2}" height="${bot - top}" fill="${wall}"/>`);
  merlons(cx - half, cx + half, top);
  // 中庭穹顶
  s.push(`<path d="M${cx - 90} ${top} Q ${cx} ${top - 120} ${cx + 90} ${top} Z" fill="${night ? '#8fb7d8' : '#cfe6f1'}" opacity="0.85" stroke="#9fb3c4" stroke-width="3"/>`);
  // 屋顶泳池边缘（无边泳池的一抹蓝）
  s.push(`<rect x="${cx - 200}" y="${top - 6}" width="400" height="8" fill="url(#water${uid})"/>`);
  // 窗
  for (let row = 0; row < 2; row++) {
    for (let i = -5; i <= 5; i++) {
      if (i === 0 && row === 0) continue;
      const x = cx + i * 56 - 13, y = top + 46 + row * 120;
      s.push(`<path d="M${x} ${y + 60} L${x} ${y + 14} Q ${x + 13} ${y} ${x + 26} ${y + 14} L${x + 26} ${y + 60} Z" fill="${win}" ${night ? 'opacity="0.95"' : ''}/>`);
    }
  }
  // 大门
  s.push(`<path d="M${cx - 42} ${bot} L${cx - 42} ${bot - 110} Q ${cx} ${bot - 165} ${cx + 42} ${bot - 110} L${cx + 42} ${bot} Z" fill="${night ? '#ffcf7a' : '#6e4b32'}"/>`);
  // 门旁小塔
  for (const tx of [cx - 92, cx + 92]) {
    s.push(`<rect x="${tx - 20}" y="${top - 70}" width="40" height="${bot - top + 70}" fill="${wallShade}"/>`);
    towerRoof(tx, top - 70, 40, 80);
  }
  // 前塔（大）
  for (const tx of [cx - half, cx + half]) {
    s.push(`<rect x="${tx - 62}" y="${top - 60}" width="124" height="${bot - top + 60}" fill="${wall}"/><rect x="${tx - 62}" y="${top - 60}" width="20" height="${bot - top + 60}" fill="${wallShade}" opacity="0.6"/>`);
    merlons(tx - 62, tx + 62, top - 60, 22);
    for (let k = 0; k < 3; k++) s.push(`<path d="M${tx - 11} ${top - 10 + k * 95 + 40} L${tx - 11} ${top - 10 + k * 95 + 8} Q ${tx} ${top - 10 + k * 95 - 4} ${tx + 11} ${top - 10 + k * 95 + 8} L${tx + 11} ${top - 10 + k * 95 + 40} Z" fill="${win}"/>`);
    towerRoof(tx, top - 76, 124, 190);
  }
  // 台阶与前庭
  s.push(`<path d="M${cx - 70} ${bot} L${cx + 70} ${bot} L${cx + 110} ${bot + 30} L${cx - 110} ${bot + 30} Z" fill="${wallShade}"/>`);
  s.push(`<path d="M${cx - 110} ${bot + 30} L${cx + 110} ${bot + 30} L${cx + 520} 1000 L${cx - 520} 1000 Z" fill="${night ? '#57536a' : '#e9dfcf'}"/>`);
  // 喷泉
  const fy = 900;
  s.push(`<ellipse cx="${cx}" cy="${fy}" rx="190" ry="40" fill="${night ? '#8e8aa0' : '#e6ddd0'}"/><ellipse cx="${cx}" cy="${fy - 6}" rx="170" ry="30" fill="url(#water${uid})"/>`);
  s.push(`<rect x="${cx - 12}" y="${fy - 110}" width="24" height="100" fill="${night ? '#a9a3b8' : '#efe8dc'}"/><ellipse cx="${cx}" cy="${fy - 70}" rx="70" ry="14" fill="${night ? '#a9a3b8' : '#efe8dc'}"/><ellipse cx="${cx}" cy="${fy - 112}" rx="38" ry="8" fill="${night ? '#a9a3b8' : '#efe8dc'}"/>`);
  s.push(`<path d="M${cx} ${fy - 130} q -60 0 -80 60 M${cx} ${fy - 130} q 60 0 80 60 M${cx} ${fy - 130} q -30 -40 0 -60 q 30 20 0 60" stroke="#bfe7f5" stroke-width="5" fill="none" opacity="0.9"/>`);
  // 花坛
  for (const dx of [-330, -250, 250, 330]) s.push(`<ellipse cx="${cx + dx}" cy="${fy + 10}" rx="60" ry="16" fill="${tree}"/><g fill="${['#e98aa0', '#f4c95d', '#c590d8', '#f08a6c'][Math.abs(dx) % 4]}">${[0, 1, 2, 3, 4].map((k) => `<circle cx="${cx + dx - 40 + k * 20}" cy="${fy + 4 + (k % 2) * 6}" r="6"/>`).join('')}</g>`);
  if (title) {
    s.push(`<rect x="0" y="0" width="1600" height="1000" fill="#000" opacity="${night ? 0 : 0.04}"/>`);
    s.push(`<g font-family="'Songti SC','STSong','Noto Serif SC','Source Han Serif SC',serif" text-anchor="middle"><text x="800" y="120" font-size="64" fill="${night || dusk ? '#fff8ec' : '#2c3a33'}">${esc(title)}</text>`);
    if (subtitle) s.push(`<text x="800" y="180" font-size="30" fill="${night || dusk ? '#f3e6d2' : '#5b665f'}">${esc(subtitle)}</text>`);
    s.push('</g>');
  }
  s.push('</svg>');
  return s.join('');
}
