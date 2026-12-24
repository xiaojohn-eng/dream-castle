# -*- coding: utf-8 -*-
"""SITE_A 第 5 版：把真花瓣几何拍成网页贴图（正面花丛图集 + 俯视可平铺花地 + 墙面爬藤 + 白砖）。
跑法：python3 blender/run_blender.py blender/modules/SITE_A_贴图.py -- [--only 卡,地,藤,砖]"""
import os
import sys
import math
import random
import time
sys.stdout.reconfigure(line_buffering=True)
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get("CASTLE_ROOT") or os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector, Matrix  # noqa: E402
import SITE_A_flora as F  # noqa: E402

TEX = os.path.join(ROOT, "blender", "out", "SITE_A_tex")
TMP = os.path.join(TEX, "_拍")
os.makedirs(TMP, exist_ok=True)
ONLY = None
if "--" in sys.argv:
    a = sys.argv[sys.argv.index("--") + 1:]
    if "--only" in a:
        ONLY = a[a.index("--only") + 1].split(",")

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
MATS = F.materials()
sc.render.engine = "BLENDER_EEVEE"
sc.render.film_transparent = True
sc.view_settings.view_transform = "Standard"
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_mode = "RGBA"
try:
    sc.eevee.taa_render_samples = 24
except Exception:
    pass
w = bpy.data.worlds.new("w")
w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.9, 0.93, 1.0, 1.0)
w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.62
sc.world = w
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = 2.6
sun.data.angle = 0.3
sc.collection.objects.link(sun)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
cam.data.type = "ORTHO"
sc.collection.objects.link(cam)
sc.camera = cam

_PL = {}


def pm(kind, s):
    k = (kind, s)
    if k not in _PL:
        _PL[k] = F.plant(kind, s, MATS)
    return _PL[k]


def obj(me, loc, rz=0.0, s=1.0):
    o = bpy.data.objects.new("p", me)
    sc.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (0, 0, rz)
    o.scale = (s, s, s)
    return o


def clear(objs):
    for o in objs:
        bpy.data.objects.remove(o, do_unlink=True)


def render(path, rx, ry):
    sc.render.resolution_x, sc.render.resolution_y = rx, ry
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def load(path):
    im = bpy.data.images.load(path, check_existing=False)
    W, H = im.size
    a = np.empty(W * H * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    return a.reshape(H, W, 4)


def dilate(a, n=10, wrap=False):
    """把颜色往透明处扩几圈（alpha 不动），免得缩小后边缘发黑。"""
    rgb = a[..., :3].copy()
    has = a[..., 3] > 0.4
    for _ in range(n):
        acc = np.zeros_like(rgb)
        cnt = np.zeros(has.shape, np.float32)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            h2 = np.roll(has, (dy, dx), (0, 1))
            r2 = np.roll(rgb, (dy, dx), (0, 1))
            if not wrap:
                if dy == 1: h2[0, :] = False
                if dy == -1: h2[-1, :] = False
                if dx == 1: h2[:, 0] = False
                if dx == -1: h2[:, -1] = False
            acc += r2 * h2[..., None]
            cnt += h2
        new = (~has) & (cnt > 0)
        rgb[new] = acc[new] / cnt[new][..., None]
        has = has | new
    out = a.copy()
    out[..., :3] = rgb
    if (~has).any() and has.any():
        out[..., :3][~has] = rgb[has].mean(0)
    return out


def save(a, path):
    H, W = a.shape[:2]
    im = bpy.data.images.new("t", W, H, alpha=True)
    im.pixels.foreach_set(np.ascontiguousarray(a, np.float32).ravel())
    im.filepath_raw = path
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)


# ---------------------------------------------------------------- 正面花丛图集 4x4
CARDS = [("rose:red", .46), ("rose:pink", .46), ("rose:white", .46), ("rose:apricot", .46),
         ("tulip:red", .48), ("tulip:yellow", .48), ("tulip:pink", .48), ("lavender", .52),
         ("pansy:violet", .24), ("pansy:yellow", .24), ("daisy", .28), ("forget", .28),
         ("foliage", .22), ("rose:crimson", .46), ("tulip:white", .48), ("pansy:white", .24)]
CARD_W = 0.62


def cards():
    atlas = np.zeros((2048, 2048, 4), np.float32)
    sun.rotation_euler = (math.radians(48), math.radians(12), math.radians(-18))
    for i, (kind, h) in enumerate(CARDS):
        rng = random.Random(i + 3)
        os_ = []
        for k, (x, y) in enumerate(((-.14, .03), (.14, .06), (0.0, -.04), (-.05, .12), (.07, .13))):
            os_.append(obj(pm(kind, k % 3), (x, y, 0), rng.uniform(0, 6.28), rng.uniform(.9, 1.06)))
        cam.data.ortho_scale = CARD_W
        cam.location = (0, -3, h / 2 - .004)
        cam.rotation_euler = (math.radians(90), 0, 0)
        ry = int(round(512 * h / CARD_W))
        p = os.path.join(TMP, "card%02d.png" % i)
        render(p, 512, ry)
        a = load(p)
        cx, cy = (i % 4) * 512, (i // 4) * 512     # cy 从图下沿算起
        atlas[cy:cy + a.shape[0], cx:cx + 512] = a
        clear(os_)
    for j in range(4):
        for i in range(4):
            atlas[j * 512:(j + 1) * 512, i * 512:(i + 1) * 512] = dilate(atlas[j * 512:(j + 1) * 512,
                                                                                i * 512:(i + 1) * 512], 8)
    save(atlas, os.path.join(TEX, "SITE_A_花丛图集.png"))
    print("花丛图集好了")


# ---------------------------------------------------------------- 俯视花地（2 m 可平铺）
TILES = {"红": [("rose:red", 6), ("rose:crimson", 2), ("tulip:red", 1)],
         "粉": [("rose:pink", 5), ("rose:blush", 2), ("tulip:pink", 2)],
         "白": [("rose:white", 4), ("daisy", 4), ("tulip:white", 1)],
         "黄": [("rose:apricot", 3), ("tulip:yellow", 3), ("pansy:yellow", 3)],
         "紫": [("lavender", 1)],
         "堇": [("pansy:violet", 6), ("pansy:white", 2), ("pansy:blue", 2)],
         "蓝": [("forget", 6), ("daisy", 1), ("pansy:white", 1)],
         "叶": [("foliage", 1)]}


def tiles():
    sun.rotation_euler = (math.radians(28), math.radians(-20), 0)
    for ti, (nm, mixl) in enumerate(TILES.items()):
        rng = random.Random(ti + 11)
        pool = [k for k, n in mixl for _ in range(n)]
        pts = []
        step = .2
        n = int(2.0 / step)
        for i in range(n):
            for j in range(n):
                pts.append(((i + .5) * step - 1 + rng.uniform(-.06, .06), (j + .5 * (i % 2)) * step - 1 +
                            rng.uniform(-.06, .06), rng.choice(pool), rng.randrange(3), rng.uniform(0, 6.28),
                            rng.uniform(.88, 1.12)))
        os_ = []
        for x, y, kind, s, rz, k in pts:
            for dx in (-2, 0, 2):
                for dy in (-2, 0, 2):
                    if abs(x + dx) < 1.3 and abs(y + dy) < 1.3:
                        os_.append(obj(pm(kind, s), (x + dx, y + dy, 0), rz, k))
        if nm != "叶":
            for i in range(90):
                x, y = rng.uniform(-1, 1), rng.uniform(-1, 1)
                rz, s = rng.uniform(0, 6.28), rng.uniform(.8, 1.0)
                for dx in (-2, 0, 2):
                    for dy in (-2, 0, 2):
                        if abs(x + dx) < 1.3 and abs(y + dy) < 1.3:
                            os_.append(obj(pm("foliage", i % 3), (x + dx, y + dy, -.03), rz, s))
        cam.data.ortho_scale = 2.0
        cam.location = (0, 0, 5)
        cam.rotation_euler = (0, 0, 0)
        p = os.path.join(TMP, "tile_%s.png" % nm)
        render(p, 512, 512)
        a = load(p)
        cover = float((a[..., 3] > .5).mean())
        save(dilate(a, 6, True), os.path.join(TEX, "SITE_A_花地_%s.png" % nm))
        print("花地 %s 覆盖 %.0f%%" % (nm, cover * 100))
        clear(os_)


# ---------------------------------------------------------------- 墙上爬藤（正面，1.6 宽 x 1.6 高）
def vine():
    sun.rotation_euler = (math.radians(48), math.radians(12), math.radians(-18))
    for vi, col in enumerate(("pink", "white")):
        o = obj(F.vine(vi, col, MATS), (0, 0, 0))
        cam.data.ortho_scale = 1.6
        cam.location = (0, -3, .8)
        cam.rotation_euler = (math.radians(90), 0, 0)
        p = os.path.join(TMP, "vine%d.png" % vi)
        render(p, 1024, 1024)
        save(dilate(load(p), 6), os.path.join(TEX, "SITE_A_爬藤_%d.png" % vi))
        clear([o])
    print("爬藤好了")


# ---------------------------------------------------------------- 白砖（0.9 x 0.9 m：4 块长 x 12 皮）
def brick():
    N = 1024
    rng = np.random.default_rng(12)
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32) / N * 0.9
    course = (yy / 0.075).astype(int) % 12
    off = (course % 2) * 0.1125
    col = ((xx + off) / 0.225).astype(int) % 4
    fx = np.mod(xx + off, 0.225)
    fy = np.mod(yy, 0.075)

    def noise(scale, seed):
        r = np.random.default_rng(seed).random((scale, scale)).astype(np.float32)
        t = np.arange(N) / N * scale
        i0 = t.astype(int) % scale
        i1 = (i0 + 1) % scale
        f = (t - np.floor(t)).astype(np.float32)
        f = f * f * (3 - 2 * f)
        a = r[i0][:, i0] * (1 - f) + r[i0][:, i1] * f
        b = r[i1][:, i0] * (1 - f) + r[i1][:, i1] * f
        return a * (1 - f[:, None]) + b * f[:, None]
    edge = np.minimum(np.minimum(fx, 0.225 - fx), np.minimum(fy, 0.075 - fy))
    wob = (noise(96, 3) - .5) * .0035
    face = np.clip((edge + wob - 0.0052) / 0.0035, 0, 1)
    per = rng.random((12, 4)).astype(np.float32)[course, col]
    warm = rng.random((12, 4)).astype(np.float32)[course, col]
    base = np.stack([0.875 + (per - .5) * .16, 0.855 + (per - .5) * .16, 0.815 + (per - .5) * .16], -1)
    base += (warm - .5)[..., None] * np.array([.025, .0, -.03], np.float32)
    speck = (noise(256, 5) - .5) * .09 + (noise(40, 6) - .5) * .07
    base += speck[..., None]
    mortar = np.stack([0.52 * np.ones_like(xx), 0.49 * np.ones_like(xx), 0.44 * np.ones_like(xx)], -1)
    mortar += ((noise(320, 8) - .5) * .12)[..., None]
    rgb = mortar * (1 - face[..., None]) + base * face[..., None]
    rgb = np.clip(rgb, 0, 1)
    a = np.ones((N, N, 4), np.float32)
    a[..., :3] = rgb
    save(a, os.path.join(TEX, "SITE_A_白砖.png"))
    h = face * (1 + (noise(128, 9) - .5) * .35) + (noise(24, 10) - .5) * .2
    px = 0.9 / N
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.004 / (2 * px)
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.004 / (2 * px)
    nz = np.ones_like(h)
    nl = np.sqrt(dx * dx + dy * dy + nz * nz)
    nm = np.ones((N, N, 4), np.float32)
    nm[..., 0] = -dx / nl * .5 + .5
    nm[..., 1] = -dy / nl * .5 + .5
    nm[..., 2] = nz / nl * .5 + .5
    im = bpy.data.images.new("n", N, N, alpha=True)
    im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(nm.ravel())
    im.filepath_raw = os.path.join(TEX, "SITE_A_白砖_法线.png")
    im.file_format = "PNG"
    im.save()
    print("白砖好了")


# ---------------------------------------------------------------- 叶片图集 2x2：下两格椴树枝叶，上两格黄杨小枝
def leaves():
    sun.rotation_euler = (math.radians(46), math.radians(14), math.radians(-24))
    atlas = np.zeros((1024, 1024, 4), np.float32)
    lime = ["#4F8A2A", "#6A9E34", "#3F7A24", "#82B03E", "#5B9430"]
    box = ["#2F6420", "#417A28", "#5A9234", "#70A83E"]
    for i in range(4):
        rng = random.Random(i + 40)
        B = F.Builder()
        base = Matrix.Rotation(math.radians(90), 4, "X")
        if i < 2:
            for b in range(7):
                a = b * 6.283 / 7 + rng.uniform(-.3, .3)
                F.tube(B, [(0, .02, 0), (.2 * math.cos(a), .02, .2 * math.sin(a)),
                           (.36 * math.cos(a), 0, .36 * math.sin(a))], .005, F.lin("#4A3A22"))
            for k in range(150):
                a, r = rng.uniform(0, 6.28), .42 * math.sqrt(rng.random())
                Mx = (Matrix.Translation((r * math.cos(a), rng.uniform(-.08, .08), r * math.sin(a))) @
                      Matrix.Rotation(math.radians(rng.uniform(-38, 38)), 4, "X") @
                      Matrix.Rotation(math.radians(rng.uniform(-38, 38)), 4, "Z") @ base)
                col = F.lin(rng.choice(lime))
                F.petal(B, Mx, a + rng.uniform(-1.0, 1.0), rng.uniform(.085, .12), rng.uniform(.07, .095), 0,
                        rng.uniform(-12, 12), 0, .18, 0.0, 0.0, tuple(c * .65 for c in col), col, nu=5, nv=3,
                        prof=F.POINT, mi=1, fold=.25)
            cz = 0.0
        else:
            for b in range(9):
                x1, z1 = rng.uniform(-.3, .3), rng.uniform(.45, .9)
                F.tube(B, [(0, .01, 0), (x1 * .4, .01, z1 * .55), (x1, 0, z1)], .006, F.lin("#4F6A24"))
                for k in range(34):
                    t = .18 + .82 * k / 34
                    q = (x1 * t + rng.uniform(-.03, .03), rng.uniform(-.05, .05), z1 * t + rng.uniform(-.03, .03))
                    Mx = (Matrix.Translation(q) @ Matrix.Rotation(math.radians(rng.uniform(-45, 45)), 4, "X") @
                          Matrix.Rotation(math.radians(rng.uniform(-45, 45)), 4, "Z") @ base)
                    col = F.lin(box[min(3, int(t * 3 + rng.random() * 1.2))])
                    F.petal(B, Mx, rng.uniform(0, 6.28), rng.uniform(.045, .062), rng.uniform(.032, .042), 0, 0, 0,
                            .25, 0.0, 0.0, tuple(c * .65 for c in col), col, nu=4, nv=2, prof=F.ROUND, mi=1, fold=.2)
            cz = .48
        o = obj(B.mesh("叶枝%d" % i, MATS), (0, 0, 0))
        cam.data.ortho_scale = 1.0
        cam.location = (0, -3, cz)
        cam.rotation_euler = (math.radians(90), 0, 0)
        p = os.path.join(TMP, "leaf%d.png" % i)
        render(p, 512, 512)
        cx, cy = (i % 2) * 512, (i // 2) * 512
        atlas[cy:cy + 512, cx:cx + 512] = dilate(load(p), 8)
        clear([o])
    save(atlas, os.path.join(TEX, "SITE_A_叶片图集.png"))
    print("叶片图集好了")


T0 = time.time()
for key, fn in (("砖", brick), ("卡", cards), ("地", tiles), ("藤", vine), ("叶", leaves)):
    if ONLY is None or key in ONLY:
        fn()
        print("%s 用时累计 %.1f s" % (key, time.time() - T0))
import resource
print("峰值内存 %.2f GB" % (resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e9))
