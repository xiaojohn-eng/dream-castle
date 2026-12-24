// 三维看房查看器主体：总览 / 分层（娃娃屋剖切）/ 漫游（碰撞 + 电梯）/ 坐过山车；白天黄昏夜晚；画质自动分级。
// 只读 scene.json（或占位版 _样例场景.json）和它指向的总图，不写死模型细节。
import * as THREE from 'three';
import CameraControls from 'camera-controls';
import { MeshBVH, acceleratedRaycast } from 'three-mesh-bvh';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { KTX2Loader } from 'three/addons/loaders/KTX2Loader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { P } from './coords.js';
import { makeMaterials, buildBlockout } from './blockout.js';
import { createAnimators } from './anim.js';
import { Walker } from './walk.js';
import { PackageSet } from './packages.js';
import { Anim2 } from './anim2.js';
import { Look } from './look.js';
import { Game, GAME, 画质档 } from './game.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

CameraControls.install({ THREE });

// 外围远景包（out_far）在场地外约 150 m 处直接切边（合装说明第八节），按「离场地多远」再加一层雾把边藏掉：
// 场地框外 50 m 开始变淡，135 m 全进雾。和相机距离的普通雾取大的那个。场地框按 scene.json 的 site.bounds 写进着色器。
let edgeFogDone = false;
function installEdgeFog(bounds) {
  if (edgeFogDone) return; edgeFogDone = true;
  const [x0, y0, x1, y1] = bounds || [-130, -112, 130, 140];
  const cx = ((x0 + x1) / 2).toFixed(2), cz = (-(y0 + y1) / 2).toFixed(2), hx = ((x1 - x0) / 2).toFixed(2), hz = ((y1 - y0) / 2).toFixed(2);
  const C = THREE.ShaderChunk;
  C.fog_pars_vertex = C.fog_pars_vertex.replace('varying float vFogDepth;', 'varying float vFogDepth;\n\tvarying vec3 vFogWorld;');
  C.fog_vertex = C.fog_vertex.replace('vFogDepth = - mvPosition.z;', 'vFogDepth = - mvPosition.z;\n\tvFogWorld = ( inverse( viewMatrix ) * mvPosition ).xyz;');
  C.fog_pars_fragment = C.fog_pars_fragment.replace('varying float vFogDepth;', 'varying float vFogDepth;\n\tvarying vec3 vFogWorld;');
  C.fog_fragment = C.fog_fragment.replace('gl_FragColor.rgb = mix( gl_FragColor.rgb, fogColor, fogFactor );',
    `vec2 fogOut = max( abs( vFogWorld.xz - vec2( ${cx}, ${cz} ) ) - vec2( ${hx}, ${hz} ), 0.0 );\n\tfogFactor = max( fogFactor, smoothstep( 50.0, 135.0, length( fogOut ) ) );\n\tgl_FragColor.rgb = mix( gl_FragColor.rgb, fogColor, fogFactor );`);
}

/** 点到多边形的平面距离（项目坐标，米）；在里面算 0 */
function distToPoly(x, y, poly) {
  let inside = false, d = Infinity;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [xi, yi] = poly[i], [xj, yj] = poly[j];
    if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) inside = !inside;
    const dx = xi - xj, dy = yi - yj, L = dx * dx + dy * dy;
    const t = L ? Math.max(0, Math.min(1, ((x - xj) * dx + (y - yj) * dy) / L)) : 0;
    d = Math.min(d, Math.hypot(x - (xj + t * dx), y - (yj + t * dy)));
  }
  return inside ? 0 : d;
}

const TIMES = {
  day: { top: 0x5d9fd6, hor: 0xdcebf3, bot: 0xb9c9a8, sun: 0xfff3df, sunI: 3.0, sunPos: [-60, 90, 50], hemiI: 1.1, env: 0.55, exp: 1.0, fog: 0xdcebf3, night: 0 },
  dusk: { top: 0x3a3f75, hor: 0xf2a477, bot: 0x7c6a62, sun: 0xffb36b, sunI: 1.8, sunPos: [-120, 18, 40], hemiI: 0.55, env: 0.3, exp: 1.05, fog: 0xf2a477, night: 0.6 },
  night: { top: 0x050a1c, hor: 0x1b2747, bot: 0x0b1020, sun: 0x9fb4ff, sunI: 0.35, sunPos: [60, 80, -40], hemiI: 0.18, env: 0.08, exp: 1.1, fog: 0x1b2747, night: 1 },
};

function detectTier(renderer) {
  const coarse = matchMedia('(pointer: coarse)').matches;
  const small = Math.min(screen.width, screen.height) < 820;
  let gpu = '';
  try { const gl = renderer.getContext(); const ext = gl.getExtension('WEBGL_debug_renderer_info'); gpu = ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : ''; } catch { /* 拿不到就算了 */ }
  const weak = /Mali|Adreno \(TM\) [3-6]|PowerVR|SwiftShader|llvmpipe|Intel\(R\) (HD|UHD) Graphics [2-6]/i.test(gpu);
  const mem = navigator.deviceMemory || 8;
  if (coarse && small && mem > 2) return { tier: 'mobile', gpu }; // 手机：新天空、草、水、影子都有（影子只在镜头挪远时重画），环境遮蔽不开
  if (weak || mem <= 4) return { tier: 'low', gpu };
  if (/Apple M|NVIDIA|GeForce|RTX|Radeon RX|Apple GPU/i.test(gpu) && !coarse) return { tier: 'high', gpu };
  return { tier: 'medium', gpu };
}
const TIER = {
  low: { pr: 1, shadows: false, trees: 0.3, ao: false, tex: 'low' },
  mobile: { pr: GAME.mobile.pr, shadows: true, trees: 0.3, ao: false, tex: 'low' },
  medium: { pr: 1.5, shadows: true, trees: 0.6, ao: false, tex: 'medium' },
  high: { pr: 2, shadows: true, trees: 1, ao: true, tex: 'high' },
  game: { pr: GAME.game.pr, shadows: true, trees: 1, ao: false, tex: 'high' }, // 跑着玩的一档，省法都在 game.js
  gamem: { pr: GAME.gamem.pr, shadows: true, trees: 0.3, ao: false, tex: 'low' },
};

function skyMaterial() {
  return new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false, fog: false,
    uniforms: { top: { value: new THREE.Color() }, hor: { value: new THREE.Color() }, bot: { value: new THREE.Color() }, sunDir: { value: new THREE.Vector3(0, 1, 0) }, sunCol: { value: new THREE.Color() }, stars: { value: 0 } },
    vertexShader: 'varying vec3 vP; void main(){ vP = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); gl_Position.z = gl_Position.w; }',
    fragmentShader: `uniform vec3 top; uniform vec3 hor; uniform vec3 bot; uniform vec3 sunDir; uniform vec3 sunCol; uniform float stars; varying vec3 vP;
      float h(vec3 p){ return fract(sin(dot(p, vec3(12.9898,78.233,45.164))) * 43758.5453); }
      void main(){ float y = vP.y; vec3 c = y > 0.0 ? mix(hor, top, pow(clamp(y,0.0,1.0), 0.55)) : hor; // 地平线以下和雾同色，外围地面的边藏得住
        float s = max(dot(normalize(vP), normalize(sunDir)), 0.0); c += sunCol * (pow(s, 600.0) * 2.0 + pow(s, 12.0) * 0.18);
        if (stars > 0.0 && y > 0.05) { vec3 q = floor(vP * 380.0); float st = step(0.9975, h(q)); c += vec3(st) * stars * smoothstep(0.05, 0.4, y); }
        gl_FragColor = vec4(c, 1.0); }`,
  });
}

export class Viewer {
  constructor(container, ui = {}) {
    this.el = container; this.ui = ui;
    this.canvas = container.querySelector('canvas');
    this.labelsEl = container.querySelector('.v-labels');
    this.mode = 'overview'; this.level = null; this.time = 'day'; this.qualityChoice = 'auto';
    this.clock = new THREE.Timer(); this.labels = []; this.clipMats = new Set(); this.caps = {};
    this.clipPlane = new THREE.Plane(new THREE.Vector3(0, -1, 0), 1000);
    this.disposed = false;
  }

  progress(f, text, bytes) { this.ui.onProgress?.(f, text, false, bytes); }

  async init(scene, plan) {
    this.sceneDef = scene; this.plan = plan;
    installEdgeFog(scene.site?.bounds);
    const r = (this.renderer = new THREE.WebGLRenderer({ canvas: this.canvas, antialias: true, powerPreference: 'high-performance' }));
    r.outputColorSpace = THREE.SRGBColorSpace; r.toneMapping = THREE.ACESFilmicToneMapping; r.localClippingEnabled = true;
    r.shadowMap.type = THREE.PCFShadowMap;
    const det = detectTier(r); this.autoTier = det.tier; this.gpu = det.gpu;
    this.tier = this.autoTier;
    const s = (this.scene = new THREE.Scene());
    this.camera = new THREE.PerspectiveCamera(50, 1, 0.1, 2500);
    const pm = new THREE.PMREMGenerator(r); s.environment = this.roomEnv = pm.fromScene(new RoomEnvironment(), 0.04).texture; pm.dispose();
    this.sky = new THREE.Mesh(new THREE.SphereGeometry(1500, 32, 16), skyMaterial()); this.sky.frustumCulled = false; s.add(this.sky);
    this.hemi = new THREE.HemisphereLight(0xdfefff, 0x6b7a50, 1); s.add(this.hemi);
    this.sun = new THREE.DirectionalLight(0xffffff, 3); this.sun.castShadow = true;
    this.sun.shadow.mapSize.set(2048, 2048); Object.assign(this.sun.shadow.camera, { left: -70, right: 70, top: 70, bottom: -70, near: 1, far: 400 }); this.sun.shadow.bias = -0.0004; this.sun.shadow.normalBias = 0.04;
    s.add(this.sun, this.sun.target);
    s.fog = new THREE.Fog(0xdcebf3, 180, 900);
    this.timesTable = TIMES; this.look = new Look(this); this.look.setOn(this.tier !== 'low');
    const lookReady = this.look.on ? this.look.start(this.time) : null; // 天空和草和首屏模型一起下
    // 夜灯池：固定几盏点光（省电档 3 盏，其余 6 盏），白天强度 0；灯数不变，切昼夜、下新包都不用重编着色器
    this.lampPool = Array.from({ length: this.tier === 'low' || this.tier === 'mobile' ? 3 : 6 }, () => { const l = new THREE.PointLight(0xffd9a0, 0, 10, 2); l.castShadow = false; s.add(l); return l; });
    this.progress(0.1, '搭庄园和城堡外观…');
    await new Promise((res) => requestAnimationFrame(res));
    if (this.disposed) return; // 等的时候页面已经切走

    this.root = new THREE.Group(); s.add(this.root);
    this.mats = makeMaterials();
    this.named = {};
    const models = (scene.models || []).filter((m) => m.load !== 'never');
    let collider = null;
    // 数据约定 v2：按包下（首屏 → 空闲时外立面和室外 → 进楼层房壳 → 进房间家具）
    this.v2 = !!(scene.packages?.length && String(scene.contract || '').includes('v2'));
    if (this.v2) {
      this.ensureLoader();
      this.pkTier = this.tier === 'low' || this.tier === 'mobile' || matchMedia('(pointer: coarse)').matches ? 'm' : 'd';
      this.pk = new PackageSet(this, scene, this.pkTier);
      const t0 = performance.now();
      await this.pk.load('first', (l, t) => this.progress(0.1 + 0.85 * (t ? Math.min(1, l / t) : 0), `首屏模型 ${(l / 1e6).toFixed(2)} / ${(t / 1e6).toFixed(2)} MB`, { loaded: l, total: t }));
      await lookReady;
      this.firstMs = performance.now() - t0;
      if (this.disposed) return; // 首屏模型下完前页面已经切走
    } else if (!scene.placeholder && models.length) {
      collider = await this.loadModels(models.filter((m) => m.load !== 'lazy'), 0.1, 0.8);
      this.lazyModels = models.filter((m) => m.load === 'lazy');
    } else {
      const maxTrees = 420;
      const bo = buildBlockout(plan, scene, this.mats, { maxTrees });
      this.root.add(bo.root); this.named = bo.named; this.extra = bo.extra; this.blockout = bo;
      this.mats.building.forEach((m) => this.clipMats.add(m));
      // 城堡和室内组里的所有材质（含屋顶泳池水面、电梯、楼梯花）都参与剖切
      for (const g of [bo.groups.ext, bo.groups.int]) g.traverse((o) => { if (o.material) [].concat(o.material).forEach((m) => this.clipMats.add(m)); });
      collider = bo.colliderGeo;
      this.progress(0.7, '城堡外观好了，准备室内…');
    }
    // 碰撞体
    if (collider) {
      collider.boundsTree = new MeshBVH(collider);
      this.collider = new THREE.Mesh(collider, new THREE.MeshBasicMaterial({ visible: false }));
      this.collider.raycast = acceleratedRaycast; this.collider.visible = false;
    }
    this.progress(0.82, '让喷泉、电梯、过山车和小动物动起来…');
    this.anims = this.v2
      ? new Anim2(this, scene.anim)
      : createAnimators({ anim: scene.anim || {}, find: (n) => (n ? this.find(n) : null), root: this.root, tier: this.tier, extra: this.extra || {}, getViewer: () => (this.mode === 'walk' ? this.walker.feet : this.camera.position) });
    if (this.v2) { this.anims.find = (n) => this.findInPackages(n); this.anims.bind(); }
    // 夜灯
    this.nightLights = (this.extra?.nightLights || []).slice(0, 6).map((l) => { const pl = new THREE.PointLight(l.color, 0, l.distance, 2); pl.position.copy(l.pos); s.add(pl); return { pl, I: l.intensity }; });
    const fp = plan?.building?.footprint;
    if (fp) { const cx = fp.reduce((a, p) => a + p[0], 0) / fp.length, cy = fp.reduce((a, p) => a + p[1], 0) / fp.length; const door = P(cx, -3, 2.5); const pl = new THREE.PointLight(0xffc98a, 0, 18, 2); pl.position.copy(door); s.add(pl); this.nightLights.push({ pl, I: 40 }); this.bCenter = [cx, cy]; }

    // 相机控制
    const cc = (this.controls = new CameraControls(this.camera, this.canvas));
    cc.minDistance = 3; cc.maxDistance = 420; cc.maxPolarAngle = Math.PI * 0.49; cc.dollyToCursor = true; cc.smoothTime = 0.35;
    cc.touches.two = CameraControls.ACTION.TOUCH_DOLLY_TRUCK; cc.touches.three = CameraControls.ACTION.TOUCH_TRUCK;
    const ov = scene.start?.overview || { pos: [90, -130, 70], target: [0, 0, 4] };
    // 开场像无人机航拍：机位放低一点，画面上头留出天空和远山（省电档照旧用清单里的机位）
    const tall = this.canvas.clientHeight > this.canvas.clientWidth; // 手机竖着拿，站远一点才装得下整座城堡
    const air = this.look.on && this.v2 ? (tall ? { pos: [32, -140, 36], target: [0, 0, 10] } : { pos: [22, -82, 21], target: [-5, 5, 7] }) : ov;
    const p0 = P(...air.pos), t0 = P(...air.target);
    cc.setLookAt(p0.x, p0.y, p0.z, t0.x, t0.y, t0.z, false);
    this.homeView = [p0, t0];

    this.walker = new Walker(this.camera, this.canvas, this.el.querySelector('.joy'));
    this.walker.setCollider(this.collider);
    this.walker.platform = (feet) => {
      const e = this.anims?.elevator?.center ? this.anims.elevator : (this.extra?.elevator || (scene.anim?.elevator?.center && { center: scene.anim.elevator.center, size: scene.anim.elevator.size }));
      const cab = this.anims.elevator?.cab; if (!e || !cab || !e.size) return null;
      const c = P(e.center[0], e.center[1], 0);
      return Math.abs(feet.x - c.x) < e.size[0] / 2 && Math.abs(feet.z - c.z) < e.size[1] / 2 ? cab.position.y : null;
    };

    this.buildLabels();
    this.setTime(this.time);
    if (/[?&]q=game\b/.test(location.href)) this.setQuality('game'); else this.applyTier(); // 网址带 ?q=game 直接进游戏档
    this.onResize = () => this.resize(); window.addEventListener('resize', this.onResize); this.resize();
    this.progress(1, '好了');
    this.renderer.setAnimationLoop(() => this.frame());
    if (this.v2) {
      this.bindClicks();
      setTimeout(() => this.loadIdle(), 400);
    }
  }

  // ---------- v2 分包 ----------
  ensureLoader() {
    if (this.gltf) return;
    this.ktx2 = new KTX2Loader().setTranscoderPath('libs/basis/').detectSupport(this.renderer);
    const draco = new DRACOLoader().setDecoderPath('libs/draco/gltf/');
    this.gltf = new GLTFLoader().setKTX2Loader(this.ktx2).setDRACOLoader(draco).setMeshoptDecoder(MeshoptDecoder);
  }
  findInPackages(name) {
    if (!name || !this.pk) return null;
    for (const [id, g] of Object.entries(this.pk.groups)) { if (id === 'first') continue; const o = g.getObjectByName(name); if (o) return o; }
    return null;
  }
  onPackageLoaded(id, p, g) {
    if (p.kind === 'col') { g.visible = false; return; }
    this.look.patch(g, id);
    if (p.kind === 'facade' || p.kind === 'out') this.pk.hideFirstFor(p);
    this.anims?.bind?.();
    this.applyClip();
    if (this.time === 'night') this.pickNightLights();
  }
  async loadIdle() {
    if (this.disposed) return;
    const t = this.mode === 'walk' ? this.walker.feet : this.controls.getTarget(new THREE.Vector3()); // 走路时按脚下算远近
    const ids = [...this.pk.idleOrder([t.x, -t.z]), ...(this.game?.o.表 ? [...this.pk.levelShells('F1'), ...this.pk.levelShells('F2')] : [])]; // 可见表要墙挡着才算数：一二楼的墙包也下好（没下齐就全画）
    await this.pk.loadMany(ids, (d, tot, id) => this.ui.onBg?.(d, tot, id));
    this.ui.onBg?.(1, 1, null);
  }
  /** 进楼层：这一层的房壳间片；漫游时再加这一层的碰撞版 */
  async enterLevel(level, withCollider) {
    if (!this.v2) return;
    const ids = this.pk.levelShells(level);
    if (this.mode === 'walk') { const d = Object.fromEntries(this.roomsByDist(level).map(([m, r]) => [`shell_${r.id}`, m])); ids.sort((x, y) => (d[x] ?? 1e9) - (d[y] ?? 1e9)); } // 近的先下
    if (withCollider && this.pk.byId[`col_${level}`]) ids.unshift(`col_${level}`);
    const n = await this.pk.loadMany(ids, (d, t) => this.ui.onBg?.(d, t, `shell_${level}`));
    if (withCollider) await this.refreshColliders();
    this.ui.onBg?.(1, 1, null);
    return n;
  }
  /** 进房间：这间的家具（和房壳） */
  async enterRoom(room) {
    if (!this.v2) return;
    const up = { // 站在这间就看得见、却装在别的包里的东西，一起下（看图查出）
      F1_HALL: ['shell_F2_GALLERY', 'furn_F2_GALLERY'], // 中庭是通高的：抬头看见二楼环廊的吊顶，不下会看到毛坯板（手机约 0.25 MB）
      F2_CORR_E: ['furn_F2_PASS_S', 'furn_F2_PASS_N', 'furn_F2_GUEST_BATH', 'furn_F2_GP2_BATH'], // 走廊墙上约三分之一的画分在隔壁四包里，不下就是空画框（手机约 0.68 MB）
    }[room] || [];
    await this.pk.loadMany([`shell_${room}`, `furn_${room}`, ...up].filter((id) => this.pk.byId[id]), (d, t) => this.ui.onBg?.(d, t, `furn_${room}`));
    this.ui.onBg?.(1, 1, null);
  }
  /** 碰撞版：把已下的 col_* 合成 BVH 给漫游用 */
  async refreshColliders() {
    const list = [];
    for (const [id, g] of Object.entries(this.pk.groups)) {
      if (!id.startsWith('col_') || this.colliderDone?.has(id)) continue;
      const geos = [];
      g.updateMatrixWorld(true);
      g.traverse((o) => {
        if (!o.isMesh || !o.geometry?.attributes?.position) return;
        const one = (m) => { let geo = o.geometry.index ? o.geometry.toNonIndexed() : o.geometry.clone(); const pos = geo.getAttribute('position'); const out = new THREE.BufferGeometry(); const arr = new Float32Array(pos.count * 3); for (let i = 0; i < pos.count; i++) { arr[i * 3] = pos.getX(i); arr[i * 3 + 1] = pos.getY(i); arr[i * 3 + 2] = pos.getZ(i); } out.setAttribute('position', new THREE.BufferAttribute(arr, 3)); out.applyMatrix4(m); geos.push(out); };
        if (o.isInstancedMesh) { const im = new THREE.Matrix4(); for (let i = 0; i < o.count; i++) { o.getMatrixAt(i, im); one(new THREE.Matrix4().multiplyMatrices(o.matrixWorld, im)); } } else one(o.matrixWorld);
      });
      if (!geos.length) continue;
      const geo = mergeGeometries(geos, false); geos.forEach((x) => x.dispose());
      geo.boundsTree = new MeshBVH(geo);
      const mesh = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ visible: false })); mesh.raycast = acceleratedRaycast; mesh.name = `碰撞_${id}`;
      list.push(mesh);
      (this.colliderDone ||= new Set()).add(id);
    }
    this.colliders = [...(this.colliders || []), ...list];
    this.walker.setCollider(this.colliders);
  }
  /** 这一层的房间，从脚下由近到远：[[几米, 房间], …] */
  roomsByDist(level) {
    const f = this.walker.feet;
    return (this.sceneDef.rooms || []).filter((r) => r.level === level && r.polygon).map((r) => [distToPoly(f.x, -f.z, r.polygon), r]).sort((a, b) => a[0] - b[0]);
  }
  /** 漫游时：按脚下位置下这一层的房壳、碰撞版，3 m 内的房间下家具；手上没东西在下了，再一间一间补同一层的，近的先，别的层不下 */
  walkStreaming() {
    const z = this.walker.feet.y;
    const level = z < 4.6 ? 'F1' : z < 10.1 ? 'F2' : 'RF';
    const all = this.roomsByDist(level), near = all.filter(([m]) => m < 3).map(([, r]) => r);
    if (!near.length) return;
    if (!this.levelsEntered?.has(level)) { (this.levelsEntered ||= new Set()).add(level); this.enterLevel(level, true); }
    for (const r of near) if (!this.pk.has(`furn_${r.id}`) && !this.pk.pending[`furn_${r.id}`]) this.enterRoom(r.id);
    if (this.game?.o.walk && !this.game.o.表) return; // 手机没开可见表时先不补：隔着墙也照画，整层都到了会从 10 毫秒涨到 40
    if (Object.keys(this.pk.pending).length) { this.quiet = 0; return; }
    if ((this.quiet = (this.quiet || 0) + 1) < 3) return; // 静了一秒半才算空闲
    const next = all.find(([, r]) => { const p = this.pk.byId[`furn_${r.id}`]; return p && !this.pk.has(p.id) && !(p.failAt > performance.now() - 15000); });
    if (next) this.enterRoom(next[1].id);
  }
  /** 点门：开关 */
  bindClicks() {
    let down = null;
    this.onDown = (e) => { down = [e.clientX, e.clientY]; };
    this.onUp = (e) => {
      if (!down || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 6) return;
      const rect = this.canvas.getBoundingClientRect();
      const ndc = new THREE.Vector2(((e.clientX - rect.left) / rect.width) * 2 - 1, -((e.clientY - rect.top) / rect.height) * 2 + 1);
      const ray = new THREE.Raycaster(); ray.setFromCamera(ndc, this.camera);
      const objs = Object.entries(this.pk.groups).filter(([id]) => id.startsWith('furn_') || id.startsWith('out_') || id === 'facade').map(([, g]) => g);
      const hit = ray.intersectObjects(objs, true).find((h) => h.object.visible || h.object.userData.inOne); // 并进去的件照样点得着
      if (!hit) return;
      const msg = this.anims.clickDoor?.(hit.object);
      if (msg) this.ui.onHint?.(msg);
    };
    this.canvas.addEventListener('pointerdown', this.onDown);
    this.canvas.addEventListener('pointerup', this.onUp);
  }
  /** 夜晚：只开离镜头最近的 12 盏包里的灯（多了手机吃不消），烘过的房间不开 */
  pickNightLights() {
    const pool = this.lampPool || [];
    pool.forEach((p) => { p.intensity = 0; });
    if (this.time !== 'night') return;
    const c = this.mode === 'walk' ? this.walker.feet : this.camera.position, w = new THREE.Vector3();
    const all = (this.pkgLights || []).filter((l) => !l.userData.bakedOff && l.parent).map((l) => ({ l, p: l.getWorldPosition(new THREE.Vector3()) }));
    all.sort((a, b) => a.p.distanceTo(c) - b.p.distanceTo(c));
    all.slice(0, pool.length).forEach(({ l, p }, i) => {
      const q = pool[i]; q.position.copy(p); q.color.copy(l.color);
      q.intensity = Math.min(l.intensity || 1, 60); q.distance = l.distance || 10; q.decay = 2;
    });
    void w;
  }
  /** 包里带的骨骼动画（动物走路、摆尾等）：每个包一个混合器，全部循环播放；同一段动作复制出来的几只要错开起点 */
  addClips(root, clips) {
    const mixer = new THREE.AnimationMixer(root);
    clips.forEach((c, i) => { const a = mixer.clipAction(c); a.play(); a.time = ((i * 0.618) % 1) * c.duration; });
    (this.mixers ||= []).push(mixer);
  }
  /** 一共要下多少：给按钮写大小 */
  bytesFor(ids) { return this.pk ? this.pk.sizeOf(ids) : 0; }

  find(name) {
    if (this.named[name]) return this.named[name];
    const o = this.root.getObjectByName(name); if (o) this.named[name] = o; return o || null;
  }

  // 真模型：按画质挑文件，meshopt / KTX2 / Draco 解码器都在本地 libs/。返回碰撞几何体（role=collider 的节点合并）。
  async loadModels(list, f0, f1) {
    if (!this.gltf) {
      const ktx2 = new KTX2Loader().setTranscoderPath('libs/basis/').detectSupport(this.renderer);
      const draco = new DRACOLoader().setDecoderPath('libs/draco/gltf/');
      this.gltf = new GLTFLoader().setKTX2Loader(ktx2).setDRACOLoader(draco).setMeshoptDecoder(MeshoptDecoder);
    }
    const tex = TIER[this.tier].tex;
    const total = list.reduce((a, m) => a + (m.bytes?.[tex] || m.bytes?.medium || 1), 0) || 1;
    let done = 0;
    const colGeos = [];
    for (const m of list) {
      const url = m.files?.[tex] || m.files?.medium || m.files?.high || m.url;
      const gl = await this.gltf.loadAsync(url, (e) => { if (e.total) this.progress(f0 + (f1 - f0) * ((done + e.loaded) / total), `加载 ${m.name_zh || m.id}…`); });
      done += m.bytes?.[tex] || m.bytes?.medium || 1;
      const g = gl.scene; g.name = m.id; g.userData.zone = m.zone;
      g.traverse((o) => {
        const ex = o.userData || {};
        if (ex.role === 'collider') { o.visible = false; o.updateWorldMatrix(true, false); const cg = o.geometry.clone().applyMatrix4(o.matrixWorld); for (const k of Object.keys(cg.attributes)) if (k !== 'position') cg.deleteAttribute(k); colGeos.push(cg.index ? cg.toNonIndexed() : cg); return; }
        if (o.isMesh) { o.castShadow = !o.material.transparent; o.receiveShadow = true; if (m.clip !== false && ['shell', 'interior', 'atrium', 'rooftop'].includes(m.zone)) [].concat(o.material).forEach((mt) => this.clipMats.add(mt)); }
      });
      this.root.add(g);
      if (gl.animations?.length) (this.clips ||= []).push(...gl.animations.map((a) => ({ model: m.id, clip: a, root: g })));
    }
    if (!colGeos.length) return null;
    const { mergeGeometries } = await import('three/addons/utils/BufferGeometryUtils.js');
    return mergeGeometries(colGeos, false);
  }
  async ensureLazy() {
    if (!this.lazyModels?.length) return;
    const list = this.lazyModels; this.lazyModels = [];
    this.ui.onProgress?.(0.5, '加载室内…', true);
    await this.loadModels(list, 0.5, 1);
    this.ui.onProgress?.(1, '', true);
    this.applyClip();
  }

  // ---------- 标签 ----------
  buildLabels() {
    this.labelsEl.innerHTML = '';
    this.labels = [];
    const add = (kind, item, pos3) => {
      const d = document.createElement('button'); d.className = `v-label ${kind}`; d.textContent = item.name_zh;
      d.addEventListener('click', (e) => { e.stopPropagation(); kind === 'room' ? this.flyToRoom(item) : this.flyToPoi(item); });
      this.labelsEl.appendChild(d);
      // 先后：大门、喷泉、过山车、动物园、泳池这些主角先放；房间按面积
      const MAIN = ['gate', 'fountain', 'coaster', 'zoo', 'pool', 'observatory', 'clock', 'playground'];
      const rank = kind === 'poi' ? (MAIN.includes(item.kind) ? 2 : 1) : Math.min(3, (item.area_m2 || 20) / 60);
      this.labels.push({ kind, item, el: d, pos: pos3, level: item.level, rank });
    };
    for (const r of this.sceneDef.rooms || []) if (r.label_pos) add('room', r, P(...r.label_pos));
    for (const p of this.sceneDef.pois || []) add('poi', p, P(...p.pos));
  }
  updateLabels() {
    const w = this.canvas.clientWidth, h = this.canvas.clientHeight, v = new THREE.Vector3();
    const cam = this.camera.position;
    // 先算哪些该显示、在屏幕哪里；再按「重要、离得近」排先后，压到前面已放的就藏起来（总览标签不互相压字）
    const cand = [];
    for (const l of this.labels) {
      let show = false;
      if (this.roomView) show = false;
      else if (this.mode === 'overview') show = l.kind === 'poi';
      else if (this.mode === 'level') show = l.kind === 'room' && l.level === this.level;
      if (show) {
        v.copy(l.pos).project(this.camera);
        const d = cam.distanceTo(l.pos);
        show = v.z < 1 && v.x > -1.05 && v.x < 1.05 && v.y > -1.05 && v.y < 1.05 && d < (this.mode === 'level' ? 220 : 320);
        if (show) cand.push({ l, x: (v.x + 1) / 2 * w, y: (1 - v.y) / 2 * h, score: l.rank * 1000 - d });
      }
      if (!show && l.shown) { l.el.style.display = 'none'; l.shown = false; }
    }
    cand.sort((a, b) => b.score - a.score);
    const placed = [];
    for (const c of cand) {
      const l = c.l;
      if (!l.w) { l.el.style.display = ''; l.w = l.el.offsetWidth || 60; l.h = l.el.offsetHeight || 22; if (!l.shown) l.el.style.display = 'none'; }
      const r = { x0: c.x - l.w / 2 - 3, x1: c.x + l.w / 2 + 3, y0: c.y - l.h - 2, y1: c.y + 2 };
      const hit = placed.some((q) => r.x0 < q.x1 && r.x1 > q.x0 && r.y0 < q.y1 && r.y1 > q.y0);
      if (hit) { if (l.shown) { l.el.style.display = 'none'; l.shown = false; } continue; }
      placed.push(r);
      if (!l.shown) { l.el.style.display = ''; l.shown = true; }
      l.el.style.transform = `translate(${c.x.toFixed(1)}px, ${c.y.toFixed(1)}px) translate(-50%, -100%)`;
    }
  }
  /** 出图镜头表里的室内镜头，按镜头站的位置归到房间（同一间有几个取编号最短的，C12 先于 C12B） */
  roomShots() {
    if (this._roomShots) return this._roomShots;
    const out = {};
    const levels = this.sceneDef.levels || [];
    const inPoly = (x, y, poly) => { let c = false; for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) { const [xi, yi] = poly[i], [xj, yj] = poly[j]; if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) c = !c; } return c; };
    for (const c of (this.sceneDef.cameras || []).filter((c) => c.kind === 'interior').sort((a, b) => a.id.length - b.id.length || a.id.localeCompare(b.id))) {
      const r = (this.sceneDef.rooms || []).find((r) => {
        const L = levels.find((l) => l.id === r.level);
        const top = L?.ceiling_z ?? (L ? L.floor_z + 5 : 99);
        return r.polygon && L && c.pos[2] >= L.floor_z - 0.3 && c.pos[2] <= top + 0.5 && inPoly(c.pos[0], c.pos[1], r.polygon);
      });
      if (r && !out[r.id]) out[r.id] = c;
    }
    return (this._roomShots = out);
  }
  /** 退出「站在房间里」的看法：视角、最近距离、剖切还原 */
  leaveRoomView() {
    if (!this.roomView) return;
    this.roomView = null;
    this.camera.fov = 50; this.camera.updateProjectionMatrix();
    this.controls.minDistance = 3;
    this.applyClip();
  }
  flyToRoom(r) {
    if (this.mode !== 'level') this.setMode('level', r.level);
    else if (this.level !== r.level) this.setLevel(r.level);
    this.leaveRoomView();
    const shot = this.roomShots()[r.id];
    if (shot) {
      // 用出图镜头：站在房间里看，剖切关掉（墙和顶都在），视角照镜头焦距
      this.roomView = r.id;
      this.controls.minDistance = 0.3;
      this.camera.fov = Math.min(80, (2 * Math.atan(12 / (shot.lens_mm || 24)) * 180) / Math.PI); this.camera.updateProjectionMatrix();
      this.applyClip();
      const p = P(...shot.pos), t = P(...shot.target);
      this.controls.setLookAt(p.x, p.y, p.z, t.x, t.y, t.z, true);
    } else {
      // 没有出图镜头：斜上方往下看这一间（剖开的娃娃屋）
      const poly = r.polygon || [[r.label_pos[0] - 3, r.label_pos[1] - 3], [r.label_pos[0] + 3, r.label_pos[1] + 3]];
      const xs = poly.map((q) => q[0]), ys = poly.map((q) => q[1]);
      const cx = (Math.min(...xs) + Math.max(...xs)) / 2, cy = (Math.min(...ys) + Math.max(...ys)) / 2;
      const diag = Math.hypot(Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys));
      const L = (this.sceneDef.levels || []).find((l) => l.id === r.level);
      const fz = L?.floor_z ?? 0, d = Math.max(9, Math.min(40, diag * 1.1 + 5));
      const t = P(cx, cy, fz + 0.6), p = P(cx + d * 0.35, cy - d * 0.6, fz + d * 0.8);
      this.controls.setLookAt(p.x, p.y, p.z, t.x, t.y, t.z, true);
    }
    const f = this.family?.rooms?.[r.id];
    this.ui.onInfo?.({ title: r.name_zh, area: r.area_m2, has: f ? f.has_zh : '', said: f?.said || [], added: f?.added || [], inside: !!shot });
    if (this.v2) this.enterRoom(r.id);
  }
  flyToPoi(p) {
    this.leaveRoomView();
    const t = P(...p.pos); t.y -= 2;
    const dir = new THREE.Vector3().subVectors(this.camera.position, t).setY(0).normalize();
    const d = p.kind === 'coaster' ? 38 : p.kind === 'zoo' ? 34 : 26;
    this.controls.setLookAt(t.x + dir.x * d, t.y + d * 0.55, t.z + dir.z * d, t.x, t.y, t.z, true);
    const f = this.family?.pois?.[p.id];
    this.ui.onInfo?.({ title: p.name_zh, has: f ? f.has_zh : '', action: p.kind === 'coaster' ? 'coaster' : null });
  }

  // ---------- 模式 ----------
  setMode(mode, arg) {
    const prev = this.mode;
    this.leaveRoomView();
    if (prev === 'walk') this.walker.stop();
    if (prev === 'coaster') { this.anims.coaster && (this.anims.coaster.riding = false); }
    this.mode = mode;
    this.controls.enabled = mode === 'overview' || mode === 'level';
    document.body.classList.toggle('walking', mode === 'walk');
    if (mode === 'overview') {
      this.level = null; this.applyClip();
      if (prev !== 'overview') { const [p, t] = this.homeView; this.controls.setLookAt(p.x, p.y, p.z, t.x, t.y, t.z, prev === 'level'); }
      this.ui.onHint?.('拖动转圈看，滚轮或双指缩放；点标签飞过去');
    } else if (mode === 'level') {
      this.ensureLazy();
      this.setLevel(arg || this.level || (this.sceneDef.levels?.[0]?.id ?? 'F1'));
      this.ui.onHint?.('点房间名字，飞过去看介绍');
    } else if (mode === 'walk') {
      this.ensureLazy();
      this.level = null; this.applyClip();
      // 从全景点进来（「在模型里看这里」）就站在那个点；否则站总图起点
      const w = this.walkAt || this.sceneDef.start?.walk || { pos: [0, -16, 0], heading_deg: 0 };
      const f = P(...w.pos); f.y = this.walkAt ? Math.max(0, w.pos[2] - 1.6) + 0.05 : Math.max(f.y, 0) + 0.05;
      this.walker.start(f, -(w.heading_deg || 0) * Math.PI / 180);
      this.walkAt = null;
      if (this.v2) {
        const lvl = w.level && w.level !== 'SITE' ? w.level : null;
        const ids = ['col_out', ...(lvl ? [`col_${lvl}`] : ['col_F1'])].filter((id) => this.pk.byId[id]);
        this.walker.frozen = true;
        const tw = performance.now();
        this.pk.loadMany(ids).then(() => this.refreshColliders()).then(() => { this.walker.frozen = false; this.collReadyMs = Math.round(performance.now() - tw); this.ui.onBg?.(1, 1, null); });
        if (lvl) { (this.levelsEntered ||= new Set()).add(lvl); this.enterLevel(lvl, false); if (w.room && w.room !== 'outdoor') this.enterRoom(w.room); }
      }
      this.ui.onHint?.(matchMedia('(pointer: coarse)').matches ? '左下摇杆走路，拖动屏幕看四周' : 'W A S D 走路，按住鼠标拖动看四周，Shift 快走');
    } else if (mode === 'coaster') {
      if (!this.anims.coaster) {
        this.setMode(prev === 'coaster' ? 'overview' : prev);
        if (!this.anims.coasterReady) { this.ui.onHint?.('这个模型里还没有过山车'); return; }
        // 直接打开 #/tour/coaster 时轨道还在路上：先留在原处，到了再坐上去；中途换了别的模式就算了
        const at = this.mode; this.ui.onHint?.('过山车马上就来');
        this.anims.coasterReady.then(() => { if (this.anims.coaster && this.mode === at && !this.disposed) this.setMode('coaster'); });
        return;
      }
      this.level = null; this.applyClip();
      this.anims.coaster.riding = true;
      this.ui.onHint?.('坐稳啦！拖动可以转头看');
      this.rideLook = { yaw: 0, pitch: 0 };
    }
    this.ui.onMode?.(mode, this.level);
  }
  setLevel(id) {
    this.leaveRoomView();
    this.level = id; this.applyClip();
    const L = (this.sceneDef.levels || []).find((l) => l.id === id);
    const [cx, cy] = this.bCenter || [0, 15];
    const fz = L?.floor_z ?? 0;
    const t = P(cx, cy, fz), p = P(cx + 8, cy - 46, fz + 44);
    this.controls.setLookAt(p.x, p.y, p.z, t.x, t.y, t.z, true);
    this.ui.onMode?.(this.mode, id);
    this.ui.onInfo?.(null);
    if (this.v2) this.enterLevel(id, false);
  }
  applyClip() {
    const L = this.level && (this.sceneDef.levels || []).find((l) => l.id === this.level);
    const on = this.mode === 'level' && L && !this.roomView; // 站在房间里看时不剖
    this.clipPlane.constant = on ? (L.cut_z ?? (L.floor_z + 1.6)) : 1e5;
    for (const m of this.clipMats) { const want = on ? [this.clipPlane] : null; if ((m.clippingPlanes || null) !== want) { m.clippingPlanes = want; m.needsUpdate = true; } }
    for (const [k, g] of Object.entries(this.caps)) g.visible = on && k === this.level;
    if (on && !this.caps[this.level]) { try { this.caps[this.level] = this.buildCaps(L); } catch (e) { console.warn('剖切口画不出来，先不画', e); this.caps[this.level] = new THREE.Group(); } }
  }
  // 剖切口压一道深色，像建筑剖面图
  buildCaps(L) {
    const g = new THREE.Group(); const B = this.plan?.building || {}; const cz = L.cut_z ?? L.floor_z + 1.6;
    const box = new THREE.BoxGeometry(1, 0.05, 1);
    for (const w of B.walls || []) {
      if (!w.p0 || !w.p1 || !w.z || !(w.z[0] < cz && w.z[1] > cz)) continue;
      const dx = w.p1[0] - w.p0[0], dy = w.p1[1] - w.p0[1], len = Math.hypot(dx, dy);
      const m = new THREE.Mesh(box, w.kind === 'glass' ? this.mats.glass : this.mats.cut);
      m.position.copy(P((w.p0[0] + w.p1[0]) / 2, (w.p0[1] + w.p1[1]) / 2, cz)); m.rotation.y = Math.atan2(dy, dx); m.scale.set(len, 1, w.thickness + 0.02);
      g.add(m);
    }
    for (const t of B.towers || []) if (t.center && t.radius && (t.base_z || 0) < cz && t.wall_top_z > cz) { const ring = new THREE.Mesh(new THREE.RingGeometry(t.radius - 0.45, t.radius + 0.01, 40).rotateX(-Math.PI / 2), this.mats.cut); ring.position.copy(P(t.center[0], t.center[1], cz)); g.add(ring); }
    this.scene.add(g); return g;
  }

  // 电梯：漫游时坐电梯换层
  async rideElevator(levelId) {
    const cabPkg = this.sceneDef.anim?.elevator?.cab?.package;
    if (this.v2 && !this.anims.elevator && cabPkg && this.pk.byId[cabPkg]) {
      this.ui.onHint?.(`电梯在下载（${(this.pk.size(cabPkg) / 1e6).toFixed(1)} MB），稍等一下`);
      await this.pk.loadMany([cabPkg], (d, t) => this.ui.onBg?.(d, t, cabPkg)).catch(() => {});
      this.ui.onBg?.(1, 1, null);
    }
    const el = this.anims.elevator, e = el?.center ? el : (this.extra?.elevator || this.sceneDef.anim?.elevator);
    if (!el || !e || el.busy) { if (!el) this.ui.onHint?.('电梯没下下来，请稍后再试'); return; }
    if (this.mode !== 'walk') this.setMode('walk');
    const c = P(e.center[0], e.center[1], 0);
    const inCab = Math.abs(this.walker.feet.x - c.x) < e.size[0] / 2 && Math.abs(this.walker.feet.z - c.z) < e.size[1] / 2;
    const ang = this.sceneDef.anim?.elevator?.cab?.x_door_angle_deg ?? e.door_angle_deg ?? -90;
    const dir = e.dir || [Math.cos(ang * Math.PI / 180), Math.sin(ang * Math.PI / 180)];
    if (this.v2) { (this.levelsEntered ||= new Set()).add(levelId); this.enterLevel(levelId, true); }
    if (!inCab) {
      await this.ui.fade?.(true);
      this.walker.feet.set(c.x, el.y, c.z);
      this.walker.yaw = Math.atan2(-dir[0], dir[1]);
      this.walker.pitch = 0; this.walker.applyCamera();
      await this.ui.fade?.(false);
    }
    this.walker.frozen = true; this.riding = true;
    this.ui.onHint?.('电梯运行中…');
    await el.goTo(levelId);
    this.riding = false; this.walker.frozen = false;
    const L = (this.sceneDef.levels || []).find((l) => l.id === levelId);
    this.ui.onHint?.(`到了：${L?.name_zh || levelId}。往前走出电梯`);
    this.ui.onElevator?.(levelId);
  }

  // ---------- 时间、画质 ----------
  setTime(t) {
    this.time = t; const T = TIMES[t];
    const u = this.sky.material.uniforms;
    u.top.value.setHex(T.top); u.hor.value.setHex(T.hor); u.bot.value.setHex(T.bot); u.sunCol.value.setHex(T.sun).multiplyScalar(t === 'night' ? 0.4 : 1); u.stars.value = T.night;
    this.sun.color.setHex(T.sun); this.sun.intensity = T.sunI; this.sun.position.set(...T.sunPos); u.sunDir.value.set(...T.sunPos).normalize();
    this.hemi.intensity = T.hemiI; this.hemi.color.setHex(t === 'night' ? 0x4a5a8a : 0xdfefff);
    this.scene.environmentIntensity = T.env; this.renderer.toneMappingExposure = T.exp;
    this.scene.fog.color.setHex(T.fog);
    this.look.setTime(t); // 省电档以外：换成真实天空和那片天空的光
    this.mats.lamp.emissiveIntensity = T.night * 3; this.mats.window.emissiveIntensity = T.night * 1.4;
    this.nightLights.forEach(({ pl, I }) => { pl.intensity = I * T.night; });
    // 真模型里标了 web_role=lamp 的灯具：夜晚自发光
    this.root.traverse((o) => {
      if (o.userData?.web_role === 'lamp' && o.material?.emissive) o.material.emissiveIntensity = T.night * 2;
      if (o.isLight && !o.userData?.pkgLight && o.userData?.web_role === 'night_light') o.visible = T.night > 0.3; // 包里的灯不在这里开（见 pickNightLights）
      if (o.isMesh && o.material) [].concat(o.material).forEach((m) => { if (m.lightMap) m.lightMapIntensity = (m.userData.lmI ?? 12.566) * (t === 'night' ? 0.15 : t === 'dusk' ? 0.6 : 1); });
    });
    if (this.v2) this.pickNightLights();
    this.ui.onTime?.(t);
  }
  setQuality(choice) { this.qualityChoice = choice; this.tier = choice === 'auto' ? this.autoTier : choice === 'game' && (this.autoTier === 'low' || this.autoTier === 'mobile') ? 'gamem' : choice; this.applyTier(); }
  画质档(名, 改) { return 画质档(this, 名, 改); }
  applyTier() {
    const q = TIER[this.tier];
    if (this.look.on !== (this.tier !== 'low')) { this.look.setOn(this.tier !== 'low'); this.setTime(this.time); if (this.look.on && !this.look.U.uGrass.value) this.look.start(this.time); }
    this.renderer.setPixelRatio(Math.min(devicePixelRatio, q.pr));
    if (this.renderer.shadowMap.enabled !== q.shadows) { this.renderer.shadowMap.enabled = q.shadows; this.scene.traverse((o) => { if (o.material) [].concat(o.material).forEach((m) => { m.needsUpdate = true; }); }); }
    this.sun.castShadow = q.shadows;
    for (const im of this.extra?.trees || []) im.count = Math.max(1, Math.round(im.instanceMatrix.count * q.trees));
    const g = GAME[this.tier]; if (!g) { this.game?.off(); this.game = null; } else if (this.game) this.game.use(g); else this.game = new Game(this, g); // 并件各档都用（省电档照旧）；其余省法只有游戏档开
    this.look.shadowSize(g ? g.shadow : 2048); this.look.U.uGlassK.value = g?.still ? 0.93 : 0; (this.lampPool || []).forEach((l, i) => { l.visible = !g || i < g.lamps; });
    this.setAO(q.ao);
    this.resize();
    this.ui.onQuality?.(this.qualityChoice, this.tier);
  }
  async setAO(on) {
    if (!on) { this.composer = null; return; }
    if (this.composer) return;
    try {
      const [{ EffectComposer }, { OutputPass }, { N8AOPass }] = await Promise.all([import('three/addons/postprocessing/EffectComposer.js'), import('three/addons/postprocessing/OutputPass.js'), import('n8ao')]);
      if (TIER[this.tier].ao !== true || this.disposed) return;
      const w = this.canvas.clientWidth, h = this.canvas.clientHeight;
      const comp = new EffectComposer(this.renderer);
      const ao = new N8AOPass(this.scene, this.camera, w, h);
      ao.autoDetectTransparency = false; ao.configuration.transparencyAware = false; // 不为半透明件多画两遍
      ao.beautyRenderTarget.samples = 4; // 精细档以前没有抗锯齿，瓦缝、栏杆才会一条条闪
      ao.configuration.aoRadius = 2.5; ao.configuration.distanceFalloff = 1.0; ao.configuration.intensity = 2.2; ao.configuration.gammaCorrection = false;
      ao.setQualityMode?.('Medium'); ao.configuration.halfRes = true; ao.configuration.depthAwareUpsampling = true; // 贴地暗影本来就柔，半分辨率算，省一半多
      comp.addPass(ao); comp.addPass(new OutputPass());
      comp.setSize(w, h);
      this.composer = comp;
    } catch (e) { console.warn('环境光遮蔽开不了，先关掉', e); this.composer = null; }
  }
  resize() {
    if (!this.renderer) return;
    const w = this.el.clientWidth, h = this.el.clientHeight;
    this.renderer.setSize(w, h, false); this.camera.aspect = w / h; this.camera.updateProjectionMatrix();
    this.composer?.setSize(w, h);
  }

  // ---------- 每帧 ----------
  frame() {
    this.clock.update(); const dt = Math.min(this.clock.getDelta(), 0.1), t = this.clock.getElapsed();
    this.anims.update(dt, t);
    if (this.mixers) for (const m of this.mixers) m.update(dt);
    if (this.mode === 'overview' || this.mode === 'level') this.controls.update(dt);
    else if (this.mode === 'walk') {
      if (this.riding && this.anims.elevator) { this.walker.feet.y = this.anims.elevator.y; this.walker.applyCamera(); }
      this.walker.update(dt);
      if (this.v2 && (this.streamT = (this.streamT || 0) + dt) > 0.5) { this.streamT = 0; this.walkStreaming(); }
    } else if (this.mode === 'coaster' && this.anims.coaster) {
      const p = new THREE.Vector3(), tg = new THREE.Vector3();
      this.anims.coaster.camPose(p, tg);
      this.camera.position.copy(p); this.camera.lookAt(tg);
      if (this.rideLook) { this.camera.rotateY(this.rideLook.yaw); this.camera.rotateX(this.rideLook.pitch); }
    }
    this.sky.position.copy(this.camera.position);
    if (this.v2 && this.time === 'night' && (this.lightT = (this.lightT || 0) + dt) > 2) { this.lightT = 0; this.pickNightLights(); }
    const c = this.mode === 'walk' ? this.walker.feet : this.controls.getTarget(new THREE.Vector3());
    if (!this.look.on) { this.sun.target.position.set(c.x, 0, c.z); this.sun.position.set(c.x + TIMES[this.time].sunPos[0], TIMES[this.time].sunPos[1], c.z + TIMES[this.time].sunPos[2]); }
    this.game?.update(dt);
    this.look.update(dt);
    // 近裁剪面跟着远近走：总览时推到 1 米外，远处叠得很近的瓦片、路面才分得清前后，不再闪
    const near = this.look.on && (this.mode === 'overview' || this.mode === 'level') ? Math.max(0.1, Math.min(1.5, (this.camera.position.distanceTo(c) - 2) * 0.012)) : 0.1;
    if (Math.abs(near - this.camera.near) > 0.02 * near) { this.camera.near = near; this.camera.updateProjectionMatrix(); }
    if (this.composer) this.composer.render(dt); else this.renderer.render(this.scene, this.camera);
    this.updateLabels();
  }

  dispose() {
    if (this.disposed) return;
    this.disposed = true;
    this.renderer?.setAnimationLoop(null);
    window.removeEventListener('resize', this.onResize);
    this.walker?.dispose(); this.controls?.dispose(); this.anims?.dispose();
    if (this.onDown) { this.canvas.removeEventListener('pointerdown', this.onDown); this.canvas.removeEventListener('pointerup', this.onUp); }
    (this.colliders || []).forEach((m) => m.geometry.dispose());
    this.ktx2?.dispose?.(); this.look?.dispose();
    this.scene?.traverse((o) => { o.geometry?.dispose?.(); if (o.material) [].concat(o.material).forEach((m) => { m.map?.dispose?.(); m.dispose?.(); }); });
    this.collider?.geometry.dispose();
    this.renderer?.dispose();
  }
}
