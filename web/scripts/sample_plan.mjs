// 生成"样例总图"（_样例总图.json）：正式 master_plan.json 还没出来时，网页用它跑通所有功能。
// 坐标按全项目约定：米、Z 朝上、原点 = 城堡正门门槛中心；+Y = 进门朝屋里（北），+X = 进门右手边（东）。
// 这只是网页自测用的体块数据，不是设计定稿；正式总图出来后，构建脚本会自动改用正式总图。

const r2 = (v) => Math.round(v * 100) / 100;

function rect(x0, y0, x1, y1) {
  return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]];
}
function circlePoly(cx, cy, r, n = 24, a0 = 0) {
  const out = [];
  for (let i = 0; i < n; i++) {
    const a = a0 + (i / n) * Math.PI * 2;
    out.push([r2(cx + Math.cos(a) * r), r2(cy + Math.sin(a) * r)]);
  }
  return out;
}
function area(poly) {
  let s = 0;
  for (let i = 0; i < poly.length; i++) {
    const [x0, y0] = poly[i];
    const [x1, y1] = poly[(i + 1) % poly.length];
    s += x0 * y1 - x1 * y0;
  }
  return Math.abs(s) / 2;
}
function pointInPoly(p, poly) {
  let inside = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [xi, yi] = poly[i];
    const [xj, yj] = poly[j];
    if ((yi > p[1]) !== (yj > p[1]) && p[0] < ((xj - xi) * (p[1] - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

export function buildSamplePlan() {
  const F1 = 0.45, F2 = 5.4, RF = 9.9;
  const levels = [
    { id: 'F1', name_zh: '一层', floor_z: F1, ceiling_z: 4.95 },
    { id: 'F2', name_zh: '二层', floor_z: F2, ceiling_z: 9.2 },
    { id: 'RF', name_zh: '屋顶层', floor_z: RF },
  ];
  const X0 = -26, X1 = 26, Y0 = 0, Y1 = 34;
  const footprint = rect(X0, Y0, X1, Y1);

  // ---------------- 房间 ----------------
  const R = (id, level, name_zh, side, poly, extra = {}) => ({
    id, level, name_zh, side, polygon: poly, area_m2: r2(area(poly)), module: level,
    wish_ids: [], style_zh: '', floor_finish: 'oak_herringbone', notes_zh: '', ...extra,
  });
  const rooms = [
    // 一层
    R('F1_HALL', 'F1', '门厅与旋转楼梯大厅', '中', rect(-8, 0, 8, 25), { wish_ids: ['W08', 'W09', 'W10'], style_zh: '白色大理石、拱顶、通高中庭', floor_finish: 'marble_white', notes_zh: '一进门就是三层通高的中庭，中间是玻璃旋转楼梯，楼梯芯里种满鲜花；右边是透明观光电梯，直通屋顶泳池。' }),
    R('F1_DINING', 'F1', '餐厅', '右', rect(8, 0, 26, 15), { wish_ids: ['W06'], style_zh: '法式古典、水晶吊灯', floor_finish: 'oak_herringbone', notes_zh: '一家十几口人能围坐的大长桌，落地窗对着喷泉前庭。' }),
    R('F1_KITCHEN', 'F1', '厨房', '右', rect(8, 15, 26, 26), { wish_ids: ['W06'], style_zh: '开放式西厨 + 中厨', floor_finish: 'terrazzo', notes_zh: '西厨岛台和封闭中厨分开，油烟不进大厅；有后门直通菜园。' }),
    R('F1_PANTRY', 'F1', '储藏间与洗衣房', '右', rect(15, 26, 26, 34), { wish_ids: ['W14'], floor_finish: 'tile_porcelain', notes_zh: '设计师补充：大家庭需要放食材、洗衣晾衣的地方。' }),
    R('F1_WC_R', 'F1', '一层卫生间（东）', '右', rect(8, 26, 15, 34), { wish_ids: ['W15'], floor_finish: 'tile_mosaic' }),
    R('F1_PLAY', 'F1', '儿童游戏厅', '左', rect(-26, 0, -8, 22), { wish_ids: ['W07'], style_zh: '软包地面、攀爬墙、滑梯', floor_finish: 'rubber_soft', notes_zh: '小朋友打闹的地方：软软的地面、攀爬网、小滑梯，有门直通户外游乐场。' }),
    R('F1_STORE', 'F1', '杂物间', '左', rect(-26, 22, -16, 34), { wish_ids: ['W14'], floor_finish: 'concrete_polished', notes_zh: '空房间，用来堆杂物；整面墙做成储物架。' }),
    R('F1_WC_L', 'F1', '一层卫生间（西）', '左', rect(-16, 22, -8, 34), { wish_ids: ['W15'], floor_finish: 'tile_mosaic' }),
    R('F1_ORANGERY', 'F1', '室内花房与萌宠角', '后', rect(-8, 25, 8, 34), { wish_ids: ['W22'], style_zh: '玻璃花房', floor_finish: 'stone_travertine', notes_zh: '孩子说"房子里要有一个……"，设计师理解为屋里也要有一处绿色、能和小动物玩的地方。' }),
    // 二层
    R('F2_GALLERY', 'F2', '二层回廊', '中', rect(-8, 0, 8, 26), { wish_ids: ['W08'], floor_finish: 'marble_white', notes_zh: '围着中庭一圈的回廊，扶着玻璃栏杆能看到一层大厅和楼梯里的花。' }),
    R('F2_FAMILY', 'F2', '家庭起居室', '中', rect(-8, 26, 8, 34), { wish_ids: ['W24'], floor_finish: 'walnut', notes_zh: '设计师补充：二楼一家人一起看电影、聊天的地方。' }),
    R('F2_CORR_R', 'F2', '东侧走廊', '右', rect(16, 0, 18.5, 34), { floor_finish: 'carpet_wool' }),
    R('F2_CORR_R2', 'F2', '东侧连廊', '右', rect(8, 21, 16, 24), { floor_finish: 'carpet_wool' }),
    R('F2_BED_KID', 'F2', '小设计师的卧室', '右', rect(18.5, 0, 26, 11), { wish_ids: ['W12', 'W13'], style_zh: '圆明园风格：汉白玉栏杆、雕花木格、琉璃色彩', floor_finish: 'walnut', notes_zh: '一进门是超大的上下层床：下面学习、上面睡觉；旁边是毛绒玩偶堆成的沙发。风格像圆明园。' }),
    R('F2_BED_MASTER', 'F2', '爸爸妈妈的主卧', '右', rect(18.5, 11, 26, 23), { wish_ids: ['W11'], floor_finish: 'oak_herringbone', notes_zh: '带独立卫生间和衣帽间。' }),
    R('F2_BED_GP_M', 'F2', '外公外婆的卧室', '右', rect(18.5, 23, 26, 34), { wish_ids: ['W11'], floor_finish: 'oak_herringbone', notes_zh: '靠近电梯，老人上下楼方便；带卫生间，地面防滑。' }),
    R('F2_BED_SISTER', 'F2', '妹妹的卧室', '右', rect(8, 0, 16, 11), { wish_ids: ['W11'], floor_finish: 'oak_herringbone' }),
    R('F2_BED_GP_P', 'F2', '爷爷奶奶的卧室', '右', rect(8, 11, 16, 21), { wish_ids: ['W11'], floor_finish: 'oak_herringbone', notes_zh: '带卫生间，地面防滑。' }),
    R('F2_WC_R', 'F2', '二层卫生间（东）', '右', rect(8, 24, 16, 28), { wish_ids: ['W15'], floor_finish: 'tile_mosaic' }),
    R('F2_BED_GUEST', 'F2', '客房', '右', rect(8, 28, 16, 34), { wish_ids: ['W11'], floor_finish: 'oak_herringbone', notes_zh: '至少六个房间：第六间给来玩的亲戚朋友。' }),
    R('F2_CORR_L', 'F2', '西侧走廊', '左', rect(-18.5, 0, -16, 34), { floor_finish: 'carpet_wool' }),
    R('F2_CORR_L2', 'F2', '西侧连廊', '左', rect(-16, 17, -8, 20), { floor_finish: 'carpet_wool' }),
    R('F2_PIANO', 'F2', '琴房', '左', rect(-26, 0, -18.5, 12), { wish_ids: ['W16'], floor_finish: 'walnut', notes_zh: '做了隔音墙，弹琴不吵到卧室。' }),
    R('F2_ART', 'F2', '画室', '左', rect(-26, 12, -18.5, 24), { wish_ids: ['W16'], floor_finish: 'oak_herringbone', notes_zh: '朝北的大窗，光线柔和不晃眼，最适合画画。' }),
    R('F2_STORE', 'F2', '二层储物间', '左', rect(-26, 24, -18.5, 34), { wish_ids: ['W14'], floor_finish: 'concrete_polished' }),
    R('F2_RAINFOREST', 'F2', '雨林玻璃房', '左', rect(-16, 0, -8, 17), { wish_ids: ['W17'], style_zh: '亚马逊雨林', floor_finish: 'glass_walkon', notes_zh: '地板是能踩的厚夹胶玻璃，下面是一整片雨林小花园；设计师改成真植物 + 少量仿真花，配雾森和灯光。' }),
    R('F2_WC_L', 'F2', '二层卫生间（西）', '左', rect(-16, 20, -8, 25), { wish_ids: ['W15'], floor_finish: 'tile_mosaic' }),
    R('F2_READING', 'F2', '小图书馆', '左', rect(-16, 25, -8, 34), { wish_ids: ['W24'], floor_finish: 'carpet_wool', notes_zh: '设计师补充：琴房画室旁边的安静角落。' }),
    // 屋顶层
    R('RF_TERRACE', 'RF', '屋顶露台', '中', rect(-26, 0, 26, 34), { wish_ids: ['W18'], floor_finish: 'teak_deck', notes_zh: '整层屋顶是大露台，前面是无边泳池，后面是镂空花架。' }),
    R('RF_POOLHOUSE', 'RF', '泳池更衣室与卫生间', '左', rect(-22, 27, -10, 33), { wish_ids: ['W15', 'W18'], floor_finish: 'tile_porcelain' }),
  ];

  // ---------------- 墙与洞口 ----------------
  const walls = [];
  const openings = [];
  let wn = 0, on = 0;
  const W = (level, p0, p1, kind, thickness, z) => {
    const id = `W_${level}_${String(++wn).padStart(3, '0')}`;
    walls.push({ id, level, p0, p1, thickness, kind, z });
    return id;
  };
  const roomsOf = (level) => rooms.filter((r) => r.level === level);
  const roomAt = (level, p) => {
    const r = roomsOf(level).find((rm) => pointInPoly(p, rm.polygon));
    return r ? r.id : 'outdoor';
  };
  const O = (wallId, kind, offset, width, height, sill, name_zh) => {
    const w = walls.find((x) => x.id === wallId);
    const dx = w.p1[0] - w.p0[0], dy = w.p1[1] - w.p0[1];
    const L = Math.hypot(dx, dy);
    const ux = dx / L, uy = dy / L;
    const c = [w.p0[0] + ux * offset, w.p0[1] + uy * offset];
    const nA = [c[0] - uy * 0.6, c[1] + ux * 0.6];
    const nB = [c[0] + uy * 0.6, c[1] - ux * 0.6];
    openings.push({
      id: `O_${String(++on).padStart(3, '0')}`, wall: wallId, kind, center_offset: r2(offset), width, height, sill,
      rooms: [roomAt(w.level, nA), roomAt(w.level, nB)], name_zh: name_zh || '',
    });
  };
  const autoWindows = (wallId, levelFloor, sill, h, w = 1.6, spacing = 4.2, margin = 5.2) => {
    const wall = walls.find((x) => x.id === wallId);
    const L = Math.hypot(wall.p1[0] - wall.p0[0], wall.p1[1] - wall.p0[1]);
    const taken = openings.filter((o) => o.wall === wallId);
    const n = Math.floor((L - 2 * margin) / spacing) + 1;
    const start = (L - (n - 1) * spacing) / 2;
    for (let i = 0; i < n; i++) {
      const off = start + i * spacing;
      if (taken.some((o) => Math.abs(o.center_offset - off) < o.width / 2 + w / 2 + 0.6)) continue;
      O(wallId, 'window', off, w, h, sill, '窗');
    }
  };

  const ET = 0.5, IT = 0.2;
  // 一层外墙（逆时针）
  const f1S = W('F1', [X0, Y0], [X1, Y0], 'exterior', ET, [0, F2]);
  const f1E = W('F1', [X1, Y0], [X1, Y1], 'exterior', ET, [0, F2]);
  const f1Na = W('F1', [X1, Y1], [8, Y1], 'exterior', ET, [0, F2]);
  const f1Ng = W('F1', [8, Y1], [-8, Y1], 'glass', 0.15, [F1, 4.95]);
  const f1Nb = W('F1', [-8, Y1], [X0, Y1], 'exterior', ET, [0, F2]);
  const f1Wx = W('F1', [X0, Y1], [X0, Y0], 'exterior', ET, [0, F2]);
  O(f1S, 'door', 26, 3.2, 4.0, 0, '城堡正门');
  O(f1E, 'door', 22, 1.2, 2.4, 0, '厨房后门');
  O(f1Ng, 'french_door', 8, 3.0, 2.8, 0, '花房通后花园');
  O(f1Wx, 'french_door', 23, 2.4, 2.8, 0, '游戏厅通游乐场');
  // 一层内墙
  const f1a = W('F1', [-8, 0], [-8, 34], 'interior', IT, [F1, 4.95]);
  const f1b = W('F1', [8, 0], [8, 34], 'interior', IT, [F1, 4.95]);
  const f1c = W('F1', [-26, 22], [-8, 22], 'interior', IT, [F1, 4.95]);
  const f1d = W('F1', [-16, 22], [-16, 34], 'interior', IT, [F1, 4.95]);
  const f1e = W('F1', [8, 15], [26, 15], 'interior', IT, [F1, 4.95]);
  const f1f = W('F1', [8, 26], [26, 26], 'interior', IT, [F1, 4.95]);
  const f1g = W('F1', [15, 26], [15, 34], 'interior', IT, [F1, 4.95]);
  const f1h = W('F1', [-8, 25], [8, 25], 'glass', 0.12, [F1, 4.95]);
  O(f1a, 'arch', 11, 4.0, 3.4, 0, '大厅—游戏厅拱门');
  O(f1a, 'door', 28, 1.0, 2.2, 0, '卫生间门');
  O(f1b, 'arch', 7.5, 4.0, 3.4, 0, '大厅—餐厅拱门');
  O(f1b, 'door', 20.5, 1.6, 2.4, 0, '大厅—厨房');
  O(f1b, 'door', 30, 1.0, 2.2, 0, '卫生间门');
  O(f1c, 'door', 5, 1.2, 2.2, 0, '杂物间门');
  O(f1e, 'arch', 9, 2.4, 2.8, 0, '餐厅—厨房');
  O(f1f, 'door', 12, 1.2, 2.2, 0, '储藏间门');
  O(f1h, 'french_door', 8, 3.0, 2.8, 0, '大厅—花房');
  // 二层外墙
  const f2S = W('F2', [X0, Y0], [X1, Y0], 'exterior', ET, [F2, RF]);
  const f2E = W('F2', [X1, Y0], [X1, Y1], 'exterior', ET, [F2, RF]);
  const f2N = W('F2', [X1, Y1], [X0, Y1], 'exterior', ET, [F2, RF]);
  const f2Wx = W('F2', [X0, Y1], [X0, Y0], 'exterior', ET, [F2, RF]);
  O(f2S, 'french_door', 26, 3.0, 2.8, 0, '二层前阳台门');
  // 二层内墙
  const g = (p0, p1, k = 'interior', t = IT) => W('F2', p0, p1, k, t, [F2, 9.2]);
  const f2a = g([8, 0], [8, 34]);
  const f2b = g([16, 0], [16, 34]);
  const f2c = g([18.5, 0], [18.5, 34]);
  g([8, 11], [16, 11]); g([8, 21], [16, 21]); g([8, 24], [16, 24]); g([8, 28], [16, 28]);
  g([18.5, 11], [26, 11]); g([18.5, 23], [26, 23]);
  const f2d = g([-8, 0], [-8, 34]);
  const f2e = g([-16, 0], [-16, 34]);
  const f2f = g([-18.5, 0], [-18.5, 34]);
  g([-16, 17], [-8, 17]); g([-16, 20], [-8, 20]); g([-16, 25], [-8, 25]);
  g([-26, 12], [-18.5, 12]); g([-26, 24], [-18.5, 24]);
  const f2g = g([-8, 26], [8, 26]);
  O(f2a, 'arch', 22.5, 3.0, 2.8, 0, '回廊—东侧连廊');
  O(f2b, 'door', 5.5, 1.0, 2.3, 0, '妹妹房门');
  O(f2b, 'door', 16, 1.0, 2.3, 0, '爷爷奶奶房门');
  O(f2b, 'arch', 22.5, 2.4, 2.6, 0, '连廊—走廊');
  O(f2b, 'door', 26, 0.9, 2.2, 0, '卫生间门');
  O(f2b, 'door', 31, 1.0, 2.3, 0, '客房门');
  O(f2c, 'door', 5.5, 1.2, 2.4, 0, '小设计师房门');
  O(f2c, 'door', 17, 1.2, 2.4, 0, '主卧门');
  O(f2c, 'door', 28.5, 1.0, 2.3, 0, '外公外婆房门');
  O(f2d, 'arch', 18.5, 3.0, 2.8, 0, '回廊—西侧连廊');
  O(f2d, 'glass_wall', 8.5, 6.0, 2.4, 0.6, '回廊看雨林的玻璃窗');
  O(f2e, 'door', 8.5, 1.4, 2.4, 0, '雨林房门');
  O(f2e, 'arch', 18.5, 2.4, 2.6, 0, '连廊—走廊');
  O(f2e, 'door', 22.5, 0.9, 2.2, 0, '卫生间门');
  O(f2e, 'door', 29.5, 1.0, 2.3, 0, '小图书馆门');
  O(f2f, 'door', 6, 1.2, 2.4, 0, '琴房门');
  O(f2f, 'door', 18, 1.2, 2.4, 0, '画室门');
  O(f2f, 'door', 29, 1.0, 2.3, 0, '储物间门');
  O(f2g, 'arch', 8, 4.0, 2.8, 0, '回廊—起居室');
  // 自动排窗
  for (const id of [f1S, f1E, f1Na, f1Nb, f1Wx]) autoWindows(id, F1, 0.9, 2.8);
  for (const id of [f2S, f2E, f2N, f2Wx]) autoWindows(id, F2, 0.8, 2.4);
  // 屋顶女儿墙（城堡垛口）
  for (const [p0, p1] of [[[X0, Y0], [X1, Y0]], [[X1, Y0], [X1, Y1]], [[X1, Y1], [X0, Y1]], [[X0, Y1], [X0, Y0]]]) {
    W('RF', p0, p1, 'parapet', 0.5, [RF, RF + 1.15]);
  }

  const towers = [
    { id: 'T_SW', name_zh: '西南塔楼', center: [X0, Y0], radius: 4.2, base_z: 0, wall_top_z: 15.5, roof: 'cone', roof_top_z: 23.5 },
    { id: 'T_SE', name_zh: '东南塔楼（小设计师的塔）', center: [X1, Y0], radius: 4.2, base_z: 0, wall_top_z: 15.5, roof: 'cone', roof_top_z: 23.5 },
    { id: 'T_NW', name_zh: '西北塔楼', center: [X0, Y1], radius: 4.2, base_z: 0, wall_top_z: 15.5, roof: 'cone', roof_top_z: 23.5 },
    { id: 'T_NE', name_zh: '东北塔楼', center: [X1, Y1], radius: 4.2, base_z: 0, wall_top_z: 15.5, roof: 'cone', roof_top_z: 23.5 },
    { id: 'T_GATE_W', name_zh: '正门左小塔', center: [-5.2, -0.6], radius: 1.6, base_z: 0, wall_top_z: 12.4, roof: 'cone', roof_top_z: 16.5 },
    { id: 'T_GATE_E', name_zh: '正门右小塔', center: [5.2, -0.6], radius: 1.6, base_z: 0, wall_top_z: 12.4, roof: 'cone', roof_top_z: 16.5 },
  ];

  const building = {
    footprint,
    towers,
    exterior_wall_thickness: ET,
    walls,
    openings,
    atrium: { center: [0, 12.5], radius: 6.5, z: [F1, RF + 3.6] },
    stair: { kind: 'spiral', center: [0, 12.5], r_inner: 1.5, r_outer: 3.5, from: 'F1', to: 'RF', clockwise: true, start_angle_deg: -90, material_zh: '玻璃踏步 + 不锈钢扶手，楼梯芯是三层高的花柱' },
    elevator: { center: [5.0, 12.5], size: [1.8, 1.8], stops: ['F1', 'F2', 'RF'], door_angle_deg: -90, material_zh: '全透明玻璃井道与轿厢' },
    entrance_steps: { polygon: rect(-4, -3.2, 4, 0), z: [0, F1], steps: 3 },
    roof: {
      pitched: [{ id: 'R_POOLHOUSE', polygon: rect(-22.5, 26.5, -9.5, 33.5), eave_z: RF + 3.0, ridge_z: RF + 4.6, ridge_dir: 'x' }],
      flat_terrace: { polygon: footprint, z: RF },
      skylight: { kind: 'dome', center: [0, 12.5], radius: 7.0, z: [RF, RF + 3.6], name_zh: '中庭玻璃穹顶（楼梯和电梯出屋顶）' },
    },
  };

  // ---------------- 室外 ----------------
  const coasterTrack = [
    [-40, -62, 1.2], [-40, -52, 1.2], [-40, -42, 3.4], [-41, -32, 7.2], [-44, -23, 9.0], [-51, -19, 8.4],
    [-59, -20, 4.0], [-67, -26, 1.6], [-73, -35, 4.2], [-74, -45, 5.8], [-71, -55, 3.2], [-65, -65, 1.6],
    [-56, -71, 2.6], [-47, -70, 1.6],
  ];
  const outdoor = {
    perimeter: { path: [[-105, -95], [105, -95], [105, 115], [-105, 115]], closed: true, height: 2.6, thickness: 0.45, pier_spacing: 6, style_zh: '白色砖砌围墙，顶部白石压檐，每隔约 6 m 一根方柱，柱头石灯' },
    gate: { center: [0, -95], width: 8, height: 5, facing_deg: -90, style_zh: '欧式锻铁双开大门，铸铁卷草花饰，两侧石柱顶上是狮子' },
    driveway: {
      centerline: [[0, -95], [0, -52]], width: 6.5, surface: 'cobble_granite',
      loop: { center: [0, -30], radius: 20 },
      branches: [{ centerline: [[0, -82], [30, -82]], width: 6 }, { centerline: [[0, -10], [0, -3.2]], width: 8 }],
    },
    parking: { polygon: rect(30, -90, 70, -72), spaces: 12, surface: 'paver_grass', name_zh: '访客停车场（光伏车棚）' },
    garage: { polygon: rect(74, -90, 96, -72), height: 5.5, doors: 3, name_zh: '车库' },
    forecourt: { polygon: circlePoly(0, -30, 26, 32) },
    fountain: { center: [0, -30], basin_radius: 7, tiers: 3, top_z: 5.6, style_zh: '三层西式石雕喷泉，最上面是小天使' },
    flowerbeds: [],
    paths: [
      { id: 'PT_N', centerline: [[0, -39], [0, -21]], width: 2.0, surface: 'gravel_white' },
      { id: 'PT_E', centerline: [[9, -30], [16, -30]], width: 2.0, surface: 'gravel_white' },
      { id: 'PT_W', centerline: [[-9, -30], [-16, -30]], width: 2.0, surface: 'gravel_white' },
      { id: 'PT_PLAY', centerline: [[-24, -36], [-32, -40], [-36, -44]], width: 2.4, surface: 'paver_red' },
      { id: 'PT_ZOO', centerline: [[24, -24], [34, -18], [42, -12]], width: 2.4, surface: 'paver_red' },
      { id: 'PT_FISH', centerline: [[-26, 6], [-34, 6], [-44, 8]], width: 2.4, surface: 'paver_red' },
      { id: 'PT_GARDEN', centerline: [[0, 34], [0, 60], [0, 76]], width: 3.0, surface: 'gravel_white' },
      { id: 'PT_RING_E', centerline: [[26, 8], [36, 30], [40, 60], [40, 92]], width: 2.0, surface: 'gravel_white' },
      { id: 'PT_RING_W', centerline: [[-26, 30], [-36, 45], [-40, 70], [-40, 100]], width: 2.0, surface: 'gravel_white' },
    ],
    playground: { polygon: rect(-80, -76, -32, -14), surface: 'rubber_soft', name_zh: '游乐场' },
    coaster: {
      track: coasterTrack, closed: true, gauge: 1.0,
      station: { center: [-40, -57], length: 10, width: 4, heading_deg: 0, z: 1.2 },
      max_height: 9.0, length_m: 0, cars: 3, name_zh: '小小过山车',
    },
    zoo: {
      paddocks: [
        { id: 'PD_ALPACA', animal_zh: '羊驼', species: 'alpaca', polygon: rect(45, -48, 76, -27), count: 3, shelter: { center: [70, -32], size: [6, 4], height: 3 } },
        { id: 'PD_RABBIT', animal_zh: '小兔子', species: 'rabbit', polygon: rect(80, -48, 98, -30), count: 6, shelter: { center: [94, -34], size: [3, 2], height: 1.4 } },
        { id: 'PD_DEER', animal_zh: '梅花鹿', species: 'deer', polygon: rect(45, -10, 98, 24), count: 4, shelter: { center: [92, 18], size: [7, 4], height: 3.2 } },
        { id: 'PD_PETS', animal_zh: '小猫小狗乐园', species: 'pets', polygon: rect(45, 30, 74, 54), count: 4, shelter: { center: [68, 50], size: [5, 3], height: 2.6 }, notes_zh: '猫狗平时和家人住在屋里，这里是它们白天玩耍的院子。' },
        { id: 'PD_PEACOCK', animal_zh: '孔雀', species: 'peacock', polygon: rect(78, 30, 98, 54), count: 2, shelter: { center: [94, 50], size: [4, 3], height: 2.6 }, designer_added: true },
      ],
      barn: { polygon: rect(79, -25, 97, -14), height: 7, name_zh: '动物小屋与饲料仓' },
    },
    fish_pool: {
      polygon: rect(-86, -4, -46, 26), water_z: -0.15, depth: 2.4, name_zh: '观赏大鱼池',
      aquarium: { polygon: rect(-72, -8.5, -52, -4), glass_edge: [[-72, -4], [-52, -4]], floor_z: -2.6, name_zh: '水下观鱼长廊' },
    },
    koi_pond: { polygon: [[-15, 82], [0, 78], [15, 82], [18, 92], [5, 100], [-12, 98], [-18, 90]], water_z: -0.1, name_zh: '锦鲤池' },
    garden: {
      zones: [
        { id: 'G_PARTERRE', kind: 'parterre', name_zh: '法式刺绣花坛', polygon: rect(-26, 40, 26, 58) },
        { id: 'G_LAWN', kind: 'lawn', name_zh: '大草坪', polygon: rect(-28, 62, 28, 112) },
        { id: 'G_ROSE', kind: 'flower', name_zh: '玫瑰园', polygon: rect(-58, 40, -30, 60) },
        { id: 'G_GROVE_W', kind: 'grove', name_zh: '西侧小树林', polygon: rect(-100, 36, -60, 78) },
        { id: 'G_MAZE', kind: 'maze', name_zh: '树篱迷宫', polygon: rect(-100, 82, -60, 112), designer_added: true },
        { id: 'G_GROVE_N', kind: 'grove', name_zh: '北侧树林', polygon: rect(-58, 64, -32, 112) },
        { id: 'G_ORCHARD', kind: 'orchard', name_zh: '果园和小菜园', polygon: rect(30, 62, 58, 92), designer_added: true },
        { id: 'G_MEADOW', kind: 'flower', name_zh: '蝴蝶花田', polygon: rect(30, 95, 58, 112), designer_added: true },
        { id: 'G_GROVE_E', kind: 'grove', name_zh: '东侧树林', polygon: rect(62, 60, 102, 112) },
        { id: 'G_HEDGE_S', kind: 'hedge', name_zh: '前庭绿篱', polygon: rect(-30, -64, -10, -60) },
        { id: 'G_HEDGE_S2', kind: 'hedge', name_zh: '前庭绿篱', polygon: rect(10, -64, 30, -60) },
        { id: 'G_LAWN_SE', kind: 'lawn', name_zh: '东侧草坪', polygon: rect(30, -66, 102, -54) },
        { id: 'G_LAWN_SW', kind: 'lawn', name_zh: '西侧草坪', polygon: rect(-102, -90, -84, 30) },
      ],
    },
    extras: [
      { id: 'E_TREEHOUSE', name_zh: '树屋', kind: 'treehouse', location: [-80, 56], designer_added: true },
      { id: 'E_GREENHOUSE', name_zh: '玻璃温室', kind: 'greenhouse', location: [44, 104], designer_added: true },
      { id: 'E_BBQ', name_zh: '户外餐厅与烧烤亭', kind: 'pavilion', location: [-44, 30], designer_added: true },
      { id: 'E_STAGE', name_zh: '草坪小舞台', kind: 'stage', location: [0, 106], designer_added: true },
      { id: 'E_GEOTHERMAL', name_zh: '地源热泵井（夏天凉、冬天暖）', kind: 'utility', location: [22, -14], designer_added: true },
      { id: 'E_GUARD', name_zh: '门卫室', kind: 'kiosk', location: [12, -91], designer_added: true },
      { id: 'E_RAIN', name_zh: '雨水花园', kind: 'rain_garden', location: [-30, -12], designer_added: true },
    ],
  };

  // 喷泉周围 8 块花坛（环形分块，留出十字小路）
  const fc = outdoor.fountain.center;
  for (let q = 0; q < 8; q++) {
    const a0 = (q * Math.PI) / 4 + 0.12;
    const a1 = ((q + 1) * Math.PI) / 4 - 0.12;
    const poly = [];
    const n = 6;
    for (let i = 0; i <= n; i++) {
      const a = a0 + ((a1 - a0) * i) / n;
      poly.push([r2(fc[0] + Math.cos(a) * 9.5), r2(fc[1] + Math.sin(a) * 9.5)]);
    }
    for (let i = n; i >= 0; i--) {
      const a = a0 + ((a1 - a0) * i) / n;
      poly.push([r2(fc[0] + Math.cos(a) * 15.5), r2(fc[1] + Math.sin(a) * 15.5)]);
    }
    outdoor.flowerbeds.push({ id: `FB_${q + 1}`, polygon: poly, plants_zh: q % 2 ? '月季与薰衣草' : '郁金香与黄杨' });
  }
  // 过山车轨道长度（控制点折线近似）
  let L = 0;
  for (let i = 0; i < coasterTrack.length; i++) {
    const a = coasterTrack[i], b = coasterTrack[(i + 1) % coasterTrack.length];
    L += Math.hypot(b[0] - a[0], b[1] - a[1], b[2] - a[2]);
  }
  outdoor.coaster.length_m = Math.round(L);

  const rooftop = {
    infinity_pool: { polygon: rect(-14, 1.6, 14, 9.2), water_z: RF + 0.45, infinity_edges: [[[-14, 1.6], [14, 1.6]]], depth: 1.4, name_zh: '屋顶无边泳池' },
    pergola: { polygon: rect(-22, 10.2, 22, 25.5), height: 3.2, pattern_zh: '镂空花格廊架，爬满紫藤', skip_circle: { center: [0, 12.5], radius: 7.4 } },
    pool_house: { polygon: rect(-22, 27, -10, 33), height: 3.0, name_zh: '泳池更衣室 + 卫生间 + 淋浴' },
    pavilion: { center: [0, 12.5], radius: 7.0, height: 3.6, name_zh: '楼梯与电梯的玻璃穹顶厅' },
    lounge: { polygon: rect(10, 27, 22, 33), name_zh: '日光躺椅区' },
  };

  const wishes = [
    { id: 'W01', child_zh: '想要一个三维的别墅', design_zh: '用 Blender 按真实尺寸建模，网页里能转着看、走进去看、坐过山车看。', change: '保留', why_zh: '这是整个项目的目标。', modules: ['ALL'], rooms: [] },
    { id: 'W02', child_zh: '一进去是一个西式的大喷泉', design_zh: '前庭正中三层石雕喷泉，汽车绕着喷泉转一圈停到大门口。', change: '保留', why_zh: '欧洲庄园的经典入口方式，也方便车辆回转。', modules: ['SITE'], rooms: [] },
    { id: 'W03', child_zh: '喷泉旁边围着很多花坛，花坛旁边有小路可以走进去', design_zh: '喷泉外圈 8 块花坛，十字白石子小路能走到喷泉边。', change: '保留', why_zh: '', modules: ['SITE'], rooms: [] },
    { id: 'W04', child_zh: '白色砖头砌的大围栏围着整个别墅；欧洲那种大铁门', design_zh: '白砖围墙加方柱石灯；正门是锻铁双开大门，旁边加了门卫室。', change: '保留', why_zh: '', modules: ['SITE'], rooms: [] },
    { id: 'W05', child_zh: '进去有停车场，车可以开进去', design_zh: '大门内右手边是访客停车场和车库，车棚顶上铺太阳能板。', change: '保留', why_zh: '停车场放在大门附近，车不会开进花园。', modules: ['SITE'], rooms: [] },
    { id: 'W06', child_zh: '刚进去右手边是餐厅和厨房', design_zh: '一层右边：前面是餐厅，后面是厨房，再后面是储藏洗衣间。', change: '保留', why_zh: '', modules: ['F1'], rooms: ['F1_DINING', 'F1_KITCHEN'] },
    { id: 'W07', child_zh: '左手边是小朋友打闹的地方', design_zh: '一层左边是儿童游戏厅，软地面、攀爬墙、小滑梯，有门直通游乐场。', change: '保留', why_zh: '', modules: ['F1'], rooms: ['F1_PLAY'] },
    { id: 'W08', child_zh: '中间有一个大的旋转楼梯', design_zh: '门厅中间是三层通高中庭，玻璃旋转楼梯一直通到屋顶。', change: '保留', why_zh: '', modules: ['F1', 'F2', 'RF'], rooms: ['F1_HALL', 'F2_GALLERY'] },
    { id: 'W09', child_zh: '楼梯是玻璃做的，里头还有很多花', design_zh: '踏步用厚夹胶玻璃（防滑处理），楼梯芯做成三层高的花柱，配自动浇水。', change: '调整', why_zh: '玻璃踏步要做防滑和夹胶，才安全。', modules: ['F1'], rooms: ['F1_HALL'] },
    { id: 'W10', child_zh: '楼梯旁边有透明电梯，直通最顶层的无边泳池', design_zh: '中庭里一部全玻璃观光电梯，停一层、二层、屋顶三站。', change: '保留', why_zh: '老人上下楼也方便。', modules: ['F1', 'F2', 'RF'], rooms: ['F1_HALL'] },
    { id: 'W11', child_zh: '二楼右手边是卧室，至少六个：爸爸妈妈、妹妹、外公外婆、爷爷奶奶……', design_zh: '二层右边 6 间卧室：小设计师、爸爸妈妈、妹妹、外公外婆、爷爷奶奶、客房。老人房离电梯近、带卫生间。', change: '保留', why_zh: '', modules: ['F2'], rooms: ['F2_BED_MASTER', 'F2_BED_SISTER', 'F2_BED_GP_M', 'F2_BED_GP_P', 'F2_BED_GUEST', 'F2_BED_KID'] },
    { id: 'W12', child_zh: '我的房间一进去有一个非常大的双层床：下面学习，上面睡觉；旁边玩偶堆成可以坐的沙发', design_zh: '定制上下层床：下层是书桌和书架，上层是睡床，带护栏和小楼梯；旁边做一个"玩偶沙发"。', change: '保留', why_zh: '', modules: ['F2'], rooms: ['F2_BED_KID'] },
    { id: 'W13', child_zh: '我的房间不要绿色系了，要像圆明园一样的感觉', design_zh: '小设计师的房间用圆明园风格：汉白玉栏杆、雕花木格窗、琉璃色彩，配一点西洋楼的石雕。', change: '调整', why_zh: '孩子最后改的主意，以最后一次为准。', modules: ['F2'], rooms: ['F2_BED_KID'] },
    { id: 'W14', child_zh: '要一个空房间用来堆杂物', design_zh: '一层和二层各有一间杂物/储物间。', change: '保留', why_zh: '', modules: ['F1', 'F2'], rooms: ['F1_STORE', 'F2_STORE'] },
    { id: 'W15', child_zh: '每层都要有厕所', design_zh: '一层两个、二层两个公共卫生间（卧室另带），屋顶泳池更衣室里也有。', change: '保留', why_zh: '', modules: ['F1', 'F2', 'RF'], rooms: ['F1_WC_L', 'F1_WC_R', 'F2_WC_L', 'F2_WC_R', 'RF_POOLHOUSE'] },
    { id: 'W16', child_zh: '楼上左手边是琴房、画室', design_zh: '二层左边是琴房（隔音）和画室（朝北大窗）。', change: '保留', why_zh: '', modules: ['F2'], rooms: ['F2_PIANO', 'F2_ART'] },
    { id: 'W17', child_zh: '二楼左手边一个房间，底下像亚马逊雨林，上面铺满玻璃，踩着很神奇', design_zh: '雨林玻璃房：能踩的厚玻璃地板，下面是一整片小雨林，改用真植物 + 少量仿真花，加雾森和灯光。', change: '调整', why_zh: '全是塑料花会显得假，真植物配仿真花更像雨林；玻璃要用三层夹胶，能承重。', modules: ['F2'], rooms: ['F2_RAINFOREST'] },
    { id: 'W18', child_zh: '最顶层是一个很大的无边泳池，上面是镂空的', design_zh: '屋顶前面是无边泳池（朝着喷泉和大门），后面是镂空花架和更衣室。', change: '保留', why_zh: '', modules: ['RF'], rooms: ['RF_TERRACE'] },
    { id: 'W19', child_zh: '一层喷泉旁边建一个游乐场，有小小的过山车', design_zh: '喷泉左边（西南）是游乐场，有一条最高约 9 米的家庭过山车。', change: '保留', why_zh: '过山车高度按家庭款控制，小朋友也能坐。', modules: ['SITE'], rooms: [] },
    { id: 'W20', child_zh: '外面有很大很大的花园', design_zh: '城堡后面是法式花坛、大草坪、锦鲤池、玫瑰园、树林、树篱迷宫和果园。', change: '保留', why_zh: '', modules: ['SITE'], rooms: [] },
    { id: 'W21', child_zh: '像动物园一样：养羊驼、小兔子、梅花鹿、小猫小狗', design_zh: '城堡东边是小动物园：羊驼、兔子、梅花鹿各有圈舍，猫狗有自己的游戏院子，设计师还加了孔雀。', change: '保留', why_zh: '不同动物要分开养，各有遮雨小屋。', modules: ['ZOO'], rooms: [] },
    { id: 'W22', child_zh: '房子里也要有一个（绿色的、有小动物的地方）', design_zh: '一层后面做一个玻璃花房，里面有植物和萌宠角。', change: '新增', why_zh: '孩子这句话没说完，设计师按上下文补全。', modules: ['F1'], rooms: ['F1_ORANGERY'] },
    { id: 'W23', child_zh: '做个大泳池，里头装着鱼', design_zh: '分成两个：屋顶无边泳池给人游，花园里的观赏大鱼池给鱼住，还有一条水下观鱼长廊。', change: '调整', why_zh: '游泳池的水要消毒，鱼住不了；分开后人和鱼都开心。', modules: ['SITE', 'RF'], rooms: [] },
    { id: 'W24', child_zh: '设计师也把想象中的梦幻点子加进来', design_zh: '加了：树屋、树篱迷宫、果园菜园、蝴蝶花田、草坪小舞台、小图书馆、家庭起居室。', change: '新增', why_zh: '孩子邀请设计师一起想。', modules: ['SITE', 'F2'], rooms: ['F2_READING', 'F2_FAMILY'] },
    { id: 'W25', child_zh: '夏天很凉快，冬天很暖和', design_zh: '厚墙保温、双层中空玻璃、地源热泵地暖地冷、屋顶泳池和花架遮阳。', change: '新增', why_zh: '这些看不见，但住着最舒服。', modules: ['ALL'], rooms: [] },
  ];

  const cameras = [
    { id: 'C01', name_zh: '大门外看城堡', kind: 'exterior', pos: [0, -112, 4.5], target: [0, 0, 8], lens_mm: 35, time: 'day' },
    { id: 'C02', name_zh: '喷泉前庭鸟瞰', kind: 'exterior', pos: [-60, -95, 55], target: [0, -10, 0], lens_mm: 28, time: 'day' },
    { id: 'C03', name_zh: '城堡正立面', kind: 'exterior', pos: [0, -44, 3.0], target: [0, 0, 9], lens_mm: 28, time: 'dusk' },
    { id: 'C04', name_zh: '门厅与玻璃旋转楼梯', kind: 'interior', pos: [-4.5, 2.5, 2.1], target: [0, 12.5, 4.5], lens_mm: 18, time: 'day' },
    { id: 'C05', name_zh: '餐厅', kind: 'interior', pos: [10, 2, 2.0], target: [20, 9, 1.5], lens_mm: 20, time: 'day' },
    { id: 'C06', name_zh: '小设计师的卧室', kind: 'interior', pos: [19.5, 10, 7.0], target: [23, 3, 6.4], lens_mm: 18, time: 'day' },
    { id: 'C07', name_zh: '雨林玻璃房', kind: 'interior', pos: [-9, 15, 7.2], target: [-13, 4, 5.4], lens_mm: 18, time: 'day' },
    { id: 'C08', name_zh: '屋顶无边泳池', kind: 'exterior', pos: [0, 22, 11.6], target: [0, -40, 6], lens_mm: 24, time: 'dusk' },
    { id: 'C09', name_zh: '游乐场与过山车', kind: 'exterior', pos: [-20, -78, 12], target: [-55, -45, 3], lens_mm: 28, time: 'day' },
    { id: 'C10', name_zh: '小动物园', kind: 'exterior', pos: [38, -60, 14], target: [70, -15, 1], lens_mm: 28, time: 'day' },
    { id: 'C11', name_zh: '夜色中的城堡', kind: 'exterior', pos: [55, -105, 30], target: [0, 0, 6], lens_mm: 35, time: 'night' },
  ];
  const panoramas = [
    { id: 'P01', name_zh: '大门内', pos: [0, -86, 1.6], room: 'outdoor', links: ['P02', 'P06'] },
    { id: 'P02', name_zh: '喷泉前庭', pos: [0, -14, 1.6], room: 'outdoor', links: ['P01', 'P03', 'P06', 'P08'] },
    { id: 'P03', name_zh: '门厅中庭', pos: [0, 4, 2.05], room: 'F1_HALL', links: ['P02', 'P04', 'P05', 'P07'] },
    { id: 'P04', name_zh: '小设计师的卧室', pos: [22, 6, 7.0], room: 'F2_BED_KID', links: ['P03', 'P05'] },
    { id: 'P05', name_zh: '雨林玻璃房', pos: [-12, 8, 7.0], room: 'F2_RAINFOREST', links: ['P03', 'P04', 'P07'] },
    { id: 'P06', name_zh: '小动物园', pos: [60, -20, 1.6], room: 'outdoor', links: ['P01', 'P02'] },
    { id: 'P07', name_zh: '屋顶无边泳池', pos: [0, 18, 11.5], room: 'RF_TERRACE', links: ['P03', 'P05'] },
    { id: 'P08', name_zh: '游乐场', pos: [-30, -45, 1.6], room: 'outdoor', links: ['P02', 'P01'] },
  ];

  const modules = [
    { code: 'SITE', name_zh: '庄园室外', zones: [{ polygon: [[-110, -100], [110, -100], [110, 120], [-110, 120]], z: [-3, 25] }], rooms: [], tri_budget: 600000 },
    { code: 'SHELL', name_zh: '城堡外壳与塔楼', zones: [{ polygon: footprint, z: [0, 24] }], rooms: [], tri_budget: 500000 },
    { code: 'F1', name_zh: '一层室内', zones: [{ polygon: footprint, z: [F1, F2] }], rooms: rooms.filter((r) => r.level === 'F1').map((r) => r.id), tri_budget: 600000 },
    { code: 'F2', name_zh: '二层室内', zones: [{ polygon: footprint, z: [F2, RF] }], rooms: rooms.filter((r) => r.level === 'F2').map((r) => r.id), tri_budget: 700000 },
    { code: 'RF', name_zh: '屋顶层', zones: [{ polygon: footprint, z: [RF, RF + 5] }], rooms: rooms.filter((r) => r.level === 'RF').map((r) => r.id), tri_budget: 250000 },
    { code: 'ZOO', name_zh: '小动物园', zones: [{ polygon: rect(44, -50, 100, 56), z: [0, 8] }], rooms: [], tri_budget: 300000 },
    { code: 'PLAY', name_zh: '游乐场与过山车', zones: [{ polygon: outdoor.playground.polygon, z: [0, 10] }], rooms: [], tri_budget: 200000 },
  ];

  return {
    version: 'v0-网页样例',
    _note_zh: '网页自测用的样例总图（体块占位），不是设计定稿；正式总图在 00-设计/master_plan.json。',
    units: 'm',
    axes: '米；Blender Z 朝上；原点=城堡正门门槛中心，室外地坪 z=0；+Y=进门朝屋里(北)，+X=进门右手边(东)。',
    site: { bounds: [-110, -100, 110, 120], ground_z: 0 },
    levels,
    modules,
    building,
    rooms,
    outdoor,
    rooftop,
    wishes,
    cameras,
    panoramas,
  };
}
