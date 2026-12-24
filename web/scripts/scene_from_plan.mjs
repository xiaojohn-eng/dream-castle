// 由总图（master_plan.json 或样例总图）生成"占位版 scene.json"（_样例场景.json）。
// 合装时 Blender 端会生成正式的 web/public/data/scene.json，字段与这里一致，只是 placeholder=false 并且有 models 列表。
// 字段定义见 web/数据约定.md。

const r2 = (v) => Math.round(v * 100) / 100;

function centroid(poly) {
  let a = 0, cx = 0, cy = 0;
  for (let i = 0; i < poly.length; i++) {
    const [x0, y0] = poly[i];
    const [x1, y1] = poly[(i + 1) % poly.length];
    const f = x0 * y1 - x1 * y0;
    a += f; cx += (x0 + x1) * f; cy += (y0 + y1) * f;
  }
  if (Math.abs(a) < 1e-9) {
    const n = poly.length || 1;
    return [poly.reduce((s, p) => s + p[0], 0) / n, poly.reduce((s, p) => s + p[1], 0) / n];
  }
  a *= 0.5;
  return [cx / (6 * a), cy / (6 * a)];
}
function bbox(poly) {
  const xs = poly.map((p) => p[0]), ys = poly.map((p) => p[1]);
  return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
}

const PANO_PLACEHOLDER = {
  outdoor: 'data/panos/_ph_borghese_gardens.jpg',
  hall: 'data/panos/_ph_entrance_hall.jpg',
  room: 'data/panos/_ph_art_studio.jpg',
  roof: 'data/panos/_ph_castel_st_angelo_roof.jpg',
};
// 总图里池深可能写成 [浅, 深] 区间，取深的
const num = (v, d) => (Array.isArray(v) ? Math.max(...v) : (v ?? d));
// 圈舍没写 species 时按中文名猜
function guessSpecies(pd) {
  if (pd.species) return pd.species;
  const s = `${pd.animal_zh || ''}${pd.id || ''}`;
  if (/羊驼|ALPACA/i.test(s)) return 'alpaca';
  if (/鹿|DEER/i.test(s)) return 'deer';
  if (/兔|RABBIT/i.test(s)) return 'rabbit';
  if (/猫|狗|CAT|DOG|PET/i.test(s)) return 'pets';
  if (/孔雀|PEACOCK/i.test(s)) return 'peacock';
  return 'animal';
}
const SPECIES_SPEED ={ alpaca: 0.7, rabbit: 0.9, deer: 1.1, pets: 1.0, peacock: 0.5, cat: 0.9, dog: 1.2 };

export function sceneFromPlan(plan, { planUrl }) {
  const levels = (plan.levels || []).map((l) => ({
    id: l.id, name_zh: l.name_zh, floor_z: l.floor_z,
    ceiling_z: l.ceiling_z ?? null,
    cut_z: r2((l.floor_z ?? 0) + 1.6),
  }));
  const lvZ = Object.fromEntries(levels.map((l) => [l.id, l.floor_z]));

  const rooms = (plan.rooms || []).filter((r) => Array.isArray(r.polygon) && r.polygon.length >= 3).map((r) => {
    const c = centroid(r.polygon);
    const [x0, y0, x1, y1] = bbox(r.polygon);
    const fz = lvZ[r.level] ?? 0;
    const span = Math.max(x1 - x0, y1 - y0);
    return {
      id: r.id, level: r.level, name_zh: r.name_zh || r.id, side: r.side || '',
      polygon: r.polygon, area_m2: r.area_m2 ?? null,
      label_pos: [r2(c[0]), r2(c[1]), r2(fz + 1.4)],
      intro_zh: r.notes_zh || '', style_zh: r.style_zh || '', floor_finish: r.floor_finish || '',
      wish_ids: r.wish_ids || [],
      camera: { pos: [r2(c[0] - span * 0.15), r2(c[1] - span * 0.9 - 3), r2(fz + Math.max(7, span * 0.9))], target: [r2(c[0]), r2(c[1]), r2(fz)] },
    };
  });

  const o = plan.outdoor || {};
  const pois = [];
  const poi = (id, name_zh, xy, z, kind, intro_zh = '') => { if (xy) pois.push({ id, name_zh, pos: [r2(xy[0]), r2(xy[1]), r2(z)], kind, intro_zh }); };
  if (o.gate) poi('POI_GATE', '欧式大铁门', o.gate.center, (o.gate.height || 4) + 1, 'gate', o.gate.style_zh || '');
  if (o.fountain) poi('POI_FOUNTAIN', '西式大喷泉', o.fountain.center, (o.fountain.top_z || 5) + 1.5, 'fountain', o.fountain.style_zh || '');
  if (o.parking?.polygon) poi('POI_PARKING', o.parking.name_zh || '停车场', centroid(o.parking.polygon), 3, 'parking');
  if (o.playground?.polygon) poi('POI_PLAY', o.playground.name_zh || '游乐场', centroid(o.playground.polygon), 3, 'playground');
  if (o.coaster?.track?.length) {
    const top = o.coaster.track.reduce((m, p) => (p[2] > m[2] ? p : m), o.coaster.track[0]);
    poi('POI_COASTER', o.coaster.name_zh || '小小过山车', top, top[2] + 2.5, 'coaster', `最高约 ${o.coaster.max_height ?? r2(top[2])} 米，全长约 ${o.coaster.length_m ?? '?'} 米。`);
  }
  for (const pd of o.zoo?.paddocks || []) poi(`POI_${pd.id}`, pd.animal_zh || pd.id, centroid(pd.polygon), 3, 'zoo', pd.notes_zh || `${pd.animal_zh || ''} ${pd.count ?? ''} 只`);
  if (o.fish_pool?.polygon) poi('POI_FISH', o.fish_pool.name_zh || '观赏大鱼池', centroid(o.fish_pool.polygon), 2.5, 'water');
  if (o.koi_pond?.polygon) poi('POI_KOI', o.koi_pond.name_zh || '锦鲤池', centroid(o.koi_pond.polygon), 2.5, 'water');
  for (const z of o.garden?.zones || []) if (['maze', 'parterre', 'orchard'].includes(z.kind) || z.designer_added) poi(`POI_${z.id}`, z.name_zh || z.id, centroid(z.polygon), 2.5, 'garden');
  for (const e of o.extras || []) poi(`POI_${e.id}`, e.name_zh || e.id, e.location, 4, e.kind || 'extra', e.designer_added ? '设计师补充的点子' : '');
  const rt = plan.rooftop || {};
  if (rt.infinity_pool?.polygon) {
    const c = centroid(rt.infinity_pool.polygon);
    poi('POI_POOL', rt.infinity_pool.name_zh || '屋顶无边泳池', c, (rt.infinity_pool.water_z ?? 10) + 2, 'pool');
  }

  const b = plan.building || {};
  const anim = {};
  if (b.elevator) {
    anim.elevator = {
      node: 'ELEV_CAB', doors: { left: 'ELEV_DOOR_L', right: 'ELEV_DOOR_R', open_dist: r2((b.elevator.size?.[0] || 1.8) * 0.24) },
      center: b.elevator.center, size: b.elevator.size || [1.8, 1.8],
      stops: (b.elevator.stops || []).map((id) => ({ level: id, z: lvZ[id] ?? 0 })),
      door_angle_deg: b.elevator.door_angle_deg ?? -90, speed_mps: 1.2,
    };
  }
  if (o.coaster?.track?.length) {
    anim.coaster = {
      cars: Array.from({ length: o.coaster.cars || 3 }, (_, i) => `COASTER_CAR_${i + 1}`),
      car_spacing_m: 2.3, track: o.coaster.track, closed: o.coaster.closed !== false,
      station: o.coaster.station || null, lift_speed_mps: 2.6, min_speed_mps: 3.0,
    };
  }
  anim.fountains = o.fountain ? [{ node: 'FOUNTAIN_WATER', center: [o.fountain.center[0], o.fountain.center[1], o.fountain.top_z ?? 5], basin_radius: o.fountain.basin_radius ?? 6, tiers: o.fountain.tiers ?? 3, kind: 'tiered' }] : [];
  anim.waters = [];
  if (rt.infinity_pool) anim.waters.push({ node: 'POOL_WATER', kind: 'pool' });
  if (o.fish_pool) anim.waters.push({ node: 'FISHPOOL_WATER', kind: 'pond' });
  if (o.koi_pond) anim.waters.push({ node: 'KOI_WATER', kind: 'pond' });
  if (o.fountain) anim.waters.push({ node: 'FOUNTAIN_BASIN_WATER', kind: 'fountain' });
  anim.animals = [];
  for (const pd of o.zoo?.paddocks || []) {
    const n = Math.min(pd.count ?? 2, 8);
    for (let i = 0; i < n; i++) {
      let sp = guessSpecies(pd);
      if (sp === 'pets') sp = i % 2 ? 'cat' : 'dog';
      anim.animals.push({ node: `ANIM_${pd.id}_${i + 1}`, species: sp, paddock: pd.id, range: pd.polygon, speed_mps: SPECIES_SPEED[sp] ?? 0.8, clip_walk: 'walk', clip_idle: 'idle' });
    }
  }
  anim.fish = [];
  // 鱼：有观赏鱼缸就放鱼缸里（大泳池是人游的，鱼在玻璃墙另一边），没有就放池里
  const fishHome = o.fish_pool?.aquarium?.polygon ? { polygon: o.fish_pool.aquarium.polygon, water_z: o.fish_pool.aquarium.water_z ?? o.fish_pool.water_z ?? -0.15, depth: num(o.fish_pool.aquarium.water_depth ?? o.fish_pool.depth, 2) } : o.fish_pool?.polygon ? { polygon: o.fish_pool.polygon, water_z: o.fish_pool.water_z ?? -0.15, depth: num(o.fish_pool.depth, 2) } : null;
  if (fishHome) anim.fish.push({ proto: 'FISH_PROTO', count: 26, species: 'koi', range: fishHome.polygon, z: [r2(fishHome.water_z - fishHome.depth + 0.3), r2(fishHome.water_z - 0.25)] });
  if (o.koi_pond?.polygon) anim.fish.push({ proto: 'FISH_PROTO', count: 14, species: 'koi', range: o.koi_pond.polygon, z: [r2((o.koi_pond.water_z ?? -0.1) - Math.min(0.7, num(o.koi_pond.depth, 0.9) - 0.1)), r2((o.koi_pond.water_z ?? -0.1) - 0.15)] });
  const sb = plan.site?.bounds || [-100, -100, 100, 100];
  anim.birds = [{ count: 9, center: [r2((sb[0] + sb[2]) / 2), r2((sb[1] + sb[3]) / 2 + 20)], radius: r2((sb[2] - sb[0]) * 0.3), z: [20, 34] }];
  const bfRanges = [...(o.flowerbeds || []).map((f) => f.polygon), ...(o.garden?.zones || []).filter((z) => z.kind === 'flower' || z.kind === 'parterre').map((z) => z.polygon)];
  anim.butterflies = bfRanges.length ? [{ count: 24, ranges: bfRanges, z: [0.4, 2.2] }] : [];
  if (o.gate) anim.gate = { nodes: ['GATE_LEAF_L', 'GATE_LEAF_R'], open_deg: 78, auto_open_distance_m: 22 };

  const cameras = (plan.cameras || []).map((c) => ({ ...c }));
  const front = o.fountain?.center || [0, -30];
  const start = {
    overview: { pos: [r2(sb[2] * 0.75), r2(sb[1] * 1.25), 70], target: [0, r2(front[1] / 2), 4] },
    walk: { pos: [0, r2(front[1] + 14), 0], heading_deg: 0, level: 'SITE' },
  };

  const panoramas = (plan.panoramas || []).map((p) => {
    let ph = PANO_PLACEHOLDER.room;
    if (p.room === 'outdoor') ph = PANO_PLACEHOLDER.outdoor;
    else if (/HALL|GALLERY/.test(p.room)) ph = PANO_PLACEHOLDER.hall;
    else if (/^RF/.test(p.room)) ph = PANO_PLACEHOLDER.roof;
    return {
      id: p.id, name_zh: p.name_zh, pos: p.pos, room: p.room, links: p.links || [],
      image: p.image || ph, image_low: p.image_low || ph, thumb: p.thumb || ph.replace('.jpg', '_thumb.jpg'),
      heading_deg: p.heading_deg ?? 0, placeholder: !p.image,
    };
  });

  const gallery = (plan.cameras || []).map((c) => ({
    id: c.id, title_zh: c.name_zh, desc_zh: `${c.kind === 'interior' ? '室内' : '室外'} · ${({ day: '白天', dusk: '黄昏', night: '夜晚' })[c.time] || ''} · 镜头 ${c.lens_mm ?? ''} mm（效果图渲染中，先放占位图）`,
    image: `data/gallery/_ph_${c.id}.svg`, thumb: `data/gallery/_ph_${c.id}.svg`, camera_id: c.id, time: c.time, placeholder: true,
  }));

  return {
    version: new Date().toISOString(),
    generator: 'web 占位（scripts/scene_from_plan.mjs）',
    placeholder: true,
    plan: planUrl,
    units: 'm',
    coords: 'project-zup',
    site: plan.site || { bounds: sb, ground_z: 0 },
    levels,
    quality_tiers: ['low', 'medium', 'high'],
    models: [],
    collider: null,
    rooms,
    pois,
    anim,
    cameras,
    start,
    panoramas,
    gallery,
    hero: { image: null, title_zh: '梦想城堡 · 小设计师的别墅' },
  };
}
