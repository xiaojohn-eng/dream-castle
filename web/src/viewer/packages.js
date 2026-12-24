// 分包加载（数据约定 v2 第二节）：首屏 → 空闲时外立面和室外 4 片 → 进楼层下房壳 → 进房间下家具；碰撞版漫游时下。
// 每个包一个 glb，路径和大小都从 scene.json 的 packages 读，不写死。
import * as THREE from 'three';
import { sampleTexture, isMagenta, baseColorMaps } from './texcheck.js';

const FIXED_PREFIX = { ANIM_: 'ZOO', GATE_: 'SITE_A', COASTER_: 'PLAY', ELEV_: 'ATR' };
// 室外 4 片按远近下：片的大致中心（项目坐标），只用来排先后
const OUT_CENTER = { out_fs: [0, -46], out_fn: [20, 80], out_s: [0, -60], out_w: [-75, -60], out_n: [0, 85], out_nw: [-108, 115], out_far: [0, 0] };

// 花杆花叶的材质 plant 本来靠顶点颜色上绿，导出时顶点颜色丢成全白，屏幕上就是白杆白叶。
// 顶点颜色全白时补回素材原来的平均绿（线性值）；以后重导出来颜色在了，这里自动不管。
const STEM_GREEN = [0.105, 0.306, 0.05];
function fixStemColor(o) {
  const c = o.geometry?.attributes?.color;
  for (const m of [].concat(o.material)) {
    if (m?.name !== 'plant' || m.map || m.color.r < 0.99 || m.color.g < 0.99 || m.color.b < 0.99) continue;
    let white = true;
    if (c) for (let i = 0; i < c.count && white; i++) white = c.getX(i) > 0.99 && c.getY(i) > 0.99 && c.getZ(i) > 0.99;
    if (white) m.color.setRGB(...STEM_GREEN);
  }
}

export function blockOf(name) {
  for (const [p, b] of Object.entries(FIXED_PREFIX)) if (name.startsWith(p)) return b;
  const m = name.match(/^(SHELL_[AB]|SITE_[ABC]|F1[ABC]|F2RA|F2RB|F2L|FTN|PLAY|ZOO|ATR|KID|RAIN|ROOF)_/);
  return m ? m[1] : null;
}

// 首屏简化包去掉了贴图：镂空的网和花坛花纹把透明处的黑色也算进了底色，头几秒会是整块黑板。
// 这里只改首屏包：网改成半透明的木色、铁灰色，花坛花纹先不显示（露出下面的泥土），木屑地给木屑色。完整包下好后首屏的件会整块换掉。
const FIRST_NET = { ZOO_焊接网50: [0.30, 0.22, 0.14, 0.22], ZOO_顶网: [0.35, 0.35, 0.33, 0.08], SITE_C_铁丝网: [0.35, 0.28, 0.18, 0.25], SITE_C_绳网: [0.47, 0.34, 0.17, 0.35] };
const FIRST_COLOR = { 树皮覆盖土: [0.24, 0.15, 0.08], 泥土: [0.20, 0.13, 0.07] };
function fixFirstLook(o) {
  for (const m of [].concat(o.material)) {
    if (!m || m.map) continue;
    if (m.name.startsWith('SITE_A_花纹层')) { o.visible = false; continue; }
    const net = FIRST_NET[m.name], c = FIRST_COLOR[m.name];
    if (net) { m.color.setRGB(net[0], net[1], net[2]); m.opacity = net[3]; m.transparent = true; m.alphaTest = 0; m.depthWrite = false; m.metalness = 0; o.castShadow = false; }
    else if (c) m.color.setRGB(...c);
  }
}

const _box = new THREE.Box3();
export class PackageSet {
  constructor(viewer, scene, tier) {
    this.v = viewer; this.scene = scene; this.tier = tier;
    this.byId = Object.fromEntries((scene.packages || []).map((p) => [p.id, p]));
    this.groups = {}; this.pending = {}; this.lightmapTex = {}; this.lmMats = {}; this.checkedTex = new Set();
    this.bytesDone = 0;
    // 手机远粗近细：离得远看粗包，走到跟前才下细包、换上。表里有 near 的就是细包
    this.near = (scene.packages || []).filter((p) => p.near && p.only === tier);
    if (this.near.length) this.nearT = setInterval(() => { if (this.v.disposed) clearInterval(this.nearT); else this.swapNear(); }, 300);
  }
  /** 离这个细包的几个盒子有多远（平面上，米） */
  nearDist(p) { const c = this.v.camera?.position; if (!c) return Infinity; return Math.min(...p.near.box.map((b) => Math.hypot(Math.max(b[0] - c.x, 0, c.x - b[2]), Math.max(b[1] + c.z, 0, -c.z - b[3])))); }
  /** 这片水是不是整个被城堡主楼挡住：眼睛到它八个角（各放宽 2 米）的线都穿过主楼那个方块，就一点也看不见。主楼取得比真的小一圈，宁可多画 */
  behindHouse(p, far) {
    const c = this.v.camera?.position; if (!c) return false; const H = [-20.3, 0, -24.8, 20.3, 9, 0], i2 = [c.x, c.y, c.z]; // three 坐标：x0 y0 z0 x1 y1 z1
    if (c.x > H[0] - 3 && c.x < H[3] + 3 && c.z > H[2] - 3 && c.z < H[5] + 3) return false; // 人在屋里、贴着墙和门口，窗户看得穿，照画
    const top = (p.top ??= _box.setFromObject(far).max.y) + 1;
    return p.near.box.every((b) => [b[0] - 2, b[2] + 2].every((x) => [-b[1] + 2, -b[3] - 2].every((z) => [-1, top].every((y) => {
      let a = 0, e = 1; for (const [k, q] of [x, y, z].entries()) { const d = q - i2[k]; if (Math.abs(d) < 1e-6) { if (i2[k] < H[k] || i2[k] > H[k + 3]) return false; continue; } const u = (H[k] - i2[k]) / d, w = (H[k + 3] - i2[k]) / d; a = Math.max(a, Math.min(u, w)); e = Math.min(e, Math.max(u, w)); } return a < e;
    }))));
  }
  /** 粗细换一换：粗的先到才开始管；不看的那份从场景里摘下来（只藏的话，水面那几句会把它又点亮） */
  swapNear() {
    for (const p of this.near) {
      const far = this.groups[p.near.far], g = this.groups[p.id]; if (!far) continue;
      p.on = this.nearDist(p) < p.near.r * (p.on ? 1.15 : 1);
      if (p.on && !g && !this.pending[p.id] && !(p.failAt > performance.now() - 15000)) this.load(p.id).catch(() => { p.failAt = performance.now(); });
      const put = (q, yes) => { if (yes && !q.parent) this.v.root.add(q); else if (!yes && q.parent) q.removeFromParent(); };
      put(far, !(p.on && g) && !this.behindHouse(p, far)); if (g) put(g, p.on);
    }
  }
  url(p) { return p.files?.[this.tier] || p.files?.d || p.files?.m || null; }
  /** 这个包要下多少字节（gzip 后，按钮上写大小用） */
  size(id) { const p = this.byId[id]; return p ? (p.gz_bytes?.[this.tier] ?? p.bytes?.[this.tier] ?? 0) : 0; }
  /** 一批包还要下多少：没下的包，加上它们挂的、还没下的光照图（几包共用一张只算一次） */
  sizeOf(ids) {
    const todo = ids.filter((id) => !this.groups[id]);
    const lmIds = new Set(todo.flatMap((id) => this.byId[id]?.lightmaps || []));
    const lmBytes = (this.scene.lightmaps || []).filter((l) => lmIds.has(l.id) && !this.lightmapTex[l.files?.[this.tier] || l.files?.m || l.files?.d])
      .reduce((s, l) => s + (l.gz_bytes?.[this.tier] ?? l.bytes?.[this.tier] ?? l.bytes?.m ?? 0), 0);
    return todo.reduce((s, id) => s + this.size(id), 0) + lmBytes;
  }
  ids(filter) { return (this.scene.packages || []).filter(filter).map((p) => p.id); }
  levelShells(level) { return this.ids((p) => p.kind === 'shell' && p.level === level); }
  levelFurn(level) { return this.ids((p) => p.kind === 'furn' && p.level === level); }
  has(id) { return !!this.groups[id]; }

  /** 下一个包；onProgress(已下字节, 总字节) */
  load(id, onProgress) {
    if (this.groups[id]) return Promise.resolve(this.groups[id]);
    if (this.pending[id]) { if (onProgress) (this.watch ||= {})[id] = onProgress; return this.pending[id]; } // 上一包快完时已经先要了：接着报它的进度
    const p = this.byId[id];
    const url = p && this.url(p);
    if (!url) return Promise.resolve(null);
    const total = this.size(id);
    // 浏览器报的已下字节是解压后的，总数是压缩后的：先换成「下了几成」，再乘压缩后的大小，两边才是同一口径
    const raw = p.bytes?.[this.tier] || 0;
    const part = (e) => Math.min(1, e.loaded / (raw || e.total || total || e.loaded || 1));
    this.pending[id] = this.v.gltf.loadAsync(url, (e) => { onProgress?.(part(e) * total, total); this.watch?.[id]?.(part(e) * total, total); }).then((gl) => {
      if (this.v.disposed) { delete this.pending[id]; return null; } // 页面已经切走，不再往里装
      const g = gl.scene; g.name = `PKG_${id}`; g.userData.pkg = id;
      const building = ['shell', 'furn', 'facade'].includes(p.kind);
      // 碰撞代理件（extras role=collider，洋红材质）只该在 col_* 包里；混进显示包的一律藏起来，免得地面、柱子上盖一层洋红
      let hidCol = 0;
      if (p.kind !== 'col') g.traverse((o) => { if (o.userData?.role === 'collider' && o.visible) { o.visible = false; hidCol++; } });
      if (hidCol) { (this.v.hiddenColliders ||= {})[id] = hidCol; console.warn(`包 ${id} 里混着 ${hidCol} 个碰撞代理件，已藏起来`); }
      g.traverse((o) => {
        if (o.isMesh) {
          o.castShadow = !o.material?.transparent; o.receiveShadow = true;
          fixStemColor(o);
          if (id === 'first') fixFirstLook(o);
          if (building) [].concat(o.material).forEach((m) => this.v.clipMats.add(m));
          // 半透明双面（纱幔、玻璃）不写深度，免得前后排序错把后面的东西挡掉
          [].concat(o.material).forEach((m) => { if (m?.transparent && m.side === THREE.DoubleSide) m.depthWrite = false; });
        }
        // 包里的灯一律不点亮（灯数一变，所有材质都要重编着色器，手机会卡死）；夜晚由查看器的固定灯池挪到最近的几盏灯位上
        if (o.isLight) { o.userData.pkgLight = true; o.visible = false; o.castShadow = false; (this.v.pkgLights ||= []).push(o); }
      });
      this.v.root.add(g);
      this.groups[id] = g; delete this.pending[id];
      this.bytesDone += total;
      if (gl.animations?.length) this.v.addClips?.(g, gl.animations);
      this.applyLightmaps(p, g);
      this.v.onPackageLoaded?.(id, p, g);
      this.checkMaps(id, g);
      if (this.near.length) this.swapNear();
      return g;
    }).catch((e) => { delete this.pending[id]; p.failAt = performance.now(); if (!this.v.disposed) console.warn(`包 ${id} 没下下来`, e); throw e; });
    return this.pending[id];
  }

  /** 读回检查：包下完后，空闲时抽查它的底色贴图，整张接近洋红（导出时丢了图源的占位图）就报错 */
  checkMaps(id, g) {
    // 底色本身是洋红、又没贴图的可见材质，也算坏（导出时的占位色）
    g.traverse((o) => {
      if (!o.isMesh || !o.visible) return;
      for (let q = o.parent; q && q !== g; q = q.parent) if (!q.visible) return;
      for (const m of [].concat(o.material)) if (!m.map && m.color && m.color.r > 0.8 && m.color.g < 0.3 && m.color.b > 0.8) {
        (this.v.magenta ||= []).push({ pkg: id, mats: [m.name], meshes: [o.name], frac: 1 });
        console.error(`包 ${id} 的材质 ${m.name} 底色就是洋红（网格 ${o.name}）`);
      }
    });
    const list = baseColorMaps(g).filter((e) => !this.checkedTex.has(e.tex.uuid));
    list.forEach((e) => this.checkedTex.add(e.tex.uuid));
    let i = 0;
    const step = () => {
      if (this.v.disposed || !this.v.renderer) return;
      const t0 = performance.now();
      while (i < list.length && performance.now() - t0 < 6) {
        const e = list[i++];
        try {
          const s = sampleTexture(this.v.renderer, e.tex);
          if (isMagenta(s)) {
            (this.v.magenta ||= []).push({ pkg: id, mats: e.mats, meshes: e.meshes, frac: s.frac });
            console.error(`包 ${id} 的底色贴图接近洋红（${Math.round(s.frac * 100)}%，多半是导出时丢了图）：材质 ${e.mats.join('、')}`);
          }
        } catch { /* 读不回就跳过这一张 */ }
      }
      if (i < list.length) setTimeout(step, 50);
    };
    if (list.length) setTimeout(step, 300);
  }

  /** 依次下一批，合并进度。手上这包剩的不到一秒半的量时，就开口要下一包：远处的服务器头一个字节要等一秒多，不然每包都空等一次。只提前一包，不和眼前的抢线 */
  async loadMany(ids, onProgress) {
    const todo = ids.filter((id) => !this.groups[id] && this.url(this.byId[id] || {}));
    const total = todo.reduce((s, id) => s + this.size(id), 0) || 1;
    let done = 0;
    for (const [i, id] of todo.entries()) {
      if (this.v.disposed) break; // 页面已经切走，后面的包不下了
      const sz = this.size(id), next = todo[i + 1]; let t0 = 0, l0 = 0, asked = !next;
      const ahead = (l, t) => { const now = performance.now(); if (!t0) { t0 = now; l0 = l; } if (asked || !t || (l < t && (now - t0 < 300 || t - l > ((l - l0) / (now - t0)) * 1500))) return; asked = true; if (!this.v.disposed) this.load(next).catch(() => {}); };
      try { await this.load(id, (l, t) => { onProgress?.(done + Math.min(sz, t ? (l / t) * sz : 0), total, id); ahead(l, t); }); } catch { /* 单包失败不挡后面的 */ }
      if (this.watch) delete this.watch[id];
      done += sz; onProgress?.(done, total, id);
    }
    return todo.length;
  }

  /** 空闲时：外立面、室外 4 片（近的先）、屋顶层（外面看得见） */
  idleOrder(fromXY) {
    const outs = this.ids((p) => p.kind === 'out' && !p.near && (!p.only || p.only === this.tier)).sort((a, b) => {
      const ca = OUT_CENTER[a] || [0, 0], cb = OUT_CENTER[b] || [0, 0];
      return Math.hypot(ca[0] - fromXY[0], ca[1] - fromXY[1]) - Math.hypot(cb[0] - fromXY[0], cb[1] - fromXY[1]);
    });
    return ['facade', ...outs, ...this.levelShells('RF'), ...this.levelFurn('RF')].filter((id) => this.byId[id]);
  }

  /** 光照图（数据约定 v2 第三节）：只贴给有第二套 UV 的网格；按 x_lm 选第几张；烘了的房间关这间的实时灯 */
  applyLightmaps(p, g) {
    const ids = p.lightmaps || [];
    if (!ids.length) return;
    const lms = (this.scene.lightmaps || []).filter((l) => ids.includes(l.id));
    if (!lms.length || !this.v.ktx2) return;
    lms.forEach((lm) => {
      const url = lm.files?.[this.tier] || lm.files?.m || lm.files?.d;
      if (!url) return;
      const key = url;
      const tp = this.lightmapTex[key] || (this.lightmapTex[key] = new Promise((res) => this.v.ktx2.load(url, res, undefined, () => res(null))));
      tp.then((tex) => {
        if (!tex) return;
        const dress = (t) => { t.name = lm.id; t.channel = lm.uv_channel ?? 1; t.colorSpace = THREE.SRGBColorSpace; t.flipY = !!lm.flip_y; return t; };
        dress(tex);
        // 分两层的（日光一张、灯光一张）：灯光层随后到，到了自己换上；没有 lamp 的老房间只有一层
        const lurl = lm.lamp && (lm.lamp.files?.[this.tier] || lm.lamp.files?.m || lm.lamp.files?.d);
        const lamp = lurl ? (this.lightmapTex[lurl] ||= new Promise((res) => this.v.ktx2.load(lurl, res, undefined, () => res(null)))).then((t) => t && dress(t)) : null;
        const bake = this.v.look?.bake(lm, tex, lamp, this.tier);
        let n = 0;
        g.traverse((o) => {
          if (!o.isMesh || !o.geometry?.attributes?.uv1) return;
          // x_lm 写在 glTF 节点上；节点有几个图元时，three 把它拆成一个组加几个子网格，extras 留在组上，所以往上找
          let idx; for (let q = o; q && q !== g; q = q.parent) if (q.userData?.x_lm !== undefined) { idx = q.userData.x_lm; break; }
          if (idx === undefined || +idx !== (lm.index ?? 0)) return; // 约定 v2：没写 x_lm 的网格不贴光照图
          // 光照图挂在材质上，而同一个材质常被几间、几张图的网格共用：按「材质 + 哪张图」各复制一份，免得后挂的盖掉先挂的
          const mats = [].concat(o.material).map((m) => {
            const k = `${m.uuid}|${lm.id}`;
            let c = this.lmMats[k];
            if (!c) {
              c = m.clone(); c.lightMap = tex; c.lightMapIntensity = (lm.intensity ?? 12.566) * (this.v.time === 'night' ? 0.15 : 1);
              c.clippingPlanes = m.clippingPlanes; c.userData.lmI = lm.intensity; this.v.look?.adopt(c, m, bake); c.needsUpdate = true;
              if (this.v.clipMats.has(m)) this.v.clipMats.add(c);
              this.lmMats[k] = c;
            }
            return c;
          });
          o.material = Array.isArray(o.material) ? mats : mats[0];
          n++;
        });
        if (!n) (this.v.lmNoUV ||= new Set()).add(p.id); // 包里还没有第二套 UV（烘焙网格版没换进压缩包），贴不上
        if (n) {
          const off = (this.tier === 'm' && lm.lights_off_m) || lm.lights_off || [];
          off.forEach((name) => { const l = this.v.root.getObjectByName(name); if (l) { l.userData.bakedOff = true; l.visible = false; } });
          if (this.v.time === 'night') this.v.pickNightLights?.();
          this.v.lightmapped = (this.v.lightmapped || 0) + n;
        }
      });
    });
  }

  /** 全量包到了，藏掉首屏简化版里同一块的件 */
  hideFirstFor(p) {
    const first = this.groups.first;
    if (!first || !p.blocks?.length) return;
    const blocks = new Set(p.blocks);
    const v = new THREE.Vector3();
    first.traverse((o) => {
      if (!o.name || o === first) return;
      const b = blockOf(o.name);
      if (!b || !blocks.has(b)) return;
      if (b === 'FTN') { // FTN 分在两片：y<0 归 out_s（three 里 z>0）
        if (o.children.some((c) => blockOf(c.name) === 'FTN')) return; // 只是个筐，里头的件各判各的
        _box.setFromObject(o).getCenter(v); // 压缩会挪原点，南北看件本身的位置
        const south = v.z > 0, own = this.near.length ? /^out_[fk]([sn])$/.exec(p.id)?.[1] : p.id === 'out_s' ? 's' : 'n'; // 手机上喷泉单独成包，花园那包到了先不藏
        if (own !== (south ? 's' : 'n')) return;
      }
      o.visible = false;
    });
  }
}
