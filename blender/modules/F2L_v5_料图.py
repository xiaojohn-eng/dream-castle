# F2L 第 5 版：网页版用的可换色贴图（颜色=浅色花纹，乘料自己的颜色；法线；粗糙度装在 G 通道）。
# 来源：项目里现成的 CC0 素材（PolyHaven / ambientCG）缩小去色；漆、瓷砖、纸、纸箱、胶粒、拉丝、叶是自己算的。
import json
import os
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TEX = os.path.join(ROOT, "assets", "textures")
OUT = os.path.join(ROOT, "blender", "out", "F2L_tex", "v5", "pbr")
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(5)


def to_lin(a):
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


def to_srgb(a):
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * np.power(np.maximum(a, 0), 1 / 2.4) - 0.055)


def noise(n, scale, sx=1.0, sy=1.0):
    """可无缝平铺的噪声，均值 0 方差 1；scale=颗粒大小（像素）。"""
    w = np.fft.rfft2(rng.standard_normal((n, n)))
    fy = np.fft.fftfreq(n)[:, None] * n
    fx = np.fft.rfftfreq(n)[None, :] * n
    f = np.sqrt((fx * sx) ** 2 + (fy * sy) ** 2)
    w *= np.exp(-(f * scale / n) ** 2 * 6.0)
    w[0, 0] = 0
    a = np.fft.irfft2(w, s=(n, n))
    return a / (a.std() + 1e-9)


def normal_from(h, k):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5 * k
    dy = (np.roll(h, 1, 0) - np.roll(h, -1, 0)) * 0.5 * k     # OpenGL：绿朝上
    v = np.stack([-dx, -dy, np.ones_like(h)], axis=2)
    v /= np.linalg.norm(v, axis=2, keepdims=True)
    return (v * 0.5 + 0.5)


def save(name, a, q=84):
    Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)).save(os.path.join(OUT, name), quality=q)


META = {}


def emit(cls, lum_lin, nrm, rough, tile, mean, strength, n, tint=None):
    """lum_lin：线性亮度花纹（任意均值）；归一到指定均值。"""
    lum = lum_lin / lum_lin.mean() * mean
    lum = np.clip(lum, 0, 1)
    real = float(lum.mean())
    col = to_srgb(lum)
    col = np.stack([col] * 3, axis=2) if tint is None else np.clip(to_srgb(lum[..., None] * np.array(tint)), 0, 1)
    save(cls + "_c.jpg", col)
    save(cls + "_n.jpg", nrm, 90)
    r = rough - rough.mean() + 0.85
    rm = np.stack([np.ones_like(r), np.clip(r, 0.05, 1.0), np.ones_like(r)], axis=2)
    save(cls + "_r.jpg", rm, 82)
    half = max(256, n // 2)
    Image.open(os.path.join(OUT, cls + "_c.jpg")).resize((half, half), Image.LANCZOS).save(os.path.join(OUT, cls + "_c_m.jpg"), quality=78)
    META[cls] = dict(tile=tile, mean=real, strength=strength, rmean=0.85)


def lib(cls, tex, n, mean, contrast, strength, tile=None, rough_gain=0.6):
    d = os.path.join(TEX, tex)
    meta = json.load(open(os.path.join(d, "meta.json"), encoding="utf-8"))

    def opn(key, mode, fallback=None):
        f = meta["maps"].get(key)
        if not f:
            return fallback
        return np.asarray(Image.open(os.path.join(d, f)).convert(mode).resize((n, n), Image.LANCZOS), np.float32) / 255.0

    c = to_lin(opn("color", "RGB"))
    lum = c @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    lum = lum / lum.mean()
    lum = 1.0 + (lum - 1.0) * contrast
    nr = opn("normal_gl", "RGB")
    if nr is None:
        nr = normal_from(lum, 2.0)
    ro = opn("rough", "L")
    if ro is None:
        ro = 0.85 + 0.03 * noise(n, 8)
    ro = 0.85 + (ro - ro.mean()) * rough_gain
    emit(cls, lum.astype(np.float64), nr, ro, tile or float(meta["size_m"][0]), mean, strength, n)


lib("灰泥", "painted_plaster_wall", 1024, 0.93, 0.55, 0.55)
lib("木", "oak_veneer_01", 1024, 0.74, 0.9, 0.6, tile=1.4)
lib("布", "rough_linen_natural", 512, 0.84, 0.8, 0.8, tile=0.32)
lib("绒", "velour_velvet", 512, 0.80, 0.8, 0.6, tile=0.45)
lib("毯", "Carpet016", 512, 0.82, 0.9, 1.0, tile=1.2)
lib("皮", "brown_leather", 512, 0.78, 0.6, 0.8)
lib("石", "smooth_concrete_floor", 512, 0.85, 0.7, 0.6)

# 漆面：细橘皮纹 + 轻微斑驳（刷过漆、摸过的样子）
h = noise(512, 9) * 0.6 + noise(512, 40) * 0.4
emit("漆", 1 + 0.018 * noise(512, 90) + 0.006 * noise(512, 3), normal_from(h, 0.10), 0.85 + 0.07 * noise(512, 60), 0.9, 0.94, 0.35, 512)

# 瓷砖：1.2 m 里 4×4 块（30 cm），白缝凹下去，每块深浅略不同
n = 1024
step = n // 4
yy, xx = np.mgrid[0:n, 0:n]
edge = np.minimum(np.minimum(xx % step, step - 1 - xx % step), np.minimum(yy % step, step - 1 - yy % step))
grout = np.clip((3.0 - edge) / 2.0, 0, 1)
bev = np.clip(edge / 9.0, 0, 1)
tone = 1 + 0.035 * rng.standard_normal((4, 4))[yy // step, xx // step] + 0.02 * noise(n, 60)
lum = tone * (1 - grout) + 0.62 * grout
emit("瓷", lum, normal_from(bev * 3.0 + 0.02 * noise(n, 5), 1.0), 0.55 * grout + 0.85 + 0.03 * noise(n, 30), 1.2, 0.90, 0.8, n)

# 纸 / 画布
h = noise(256, 2.2) * 0.6 + noise(256, 6, 1.0, 0.3) * 0.4
emit("纸", 1 + 0.025 * noise(256, 30) + 0.02 * noise(256, 2), normal_from(h, 0.35), 0.85 + 0.03 * noise(256, 8), 0.3, 0.93, 0.5, 256)

# 纸箱：牛皮纸纤维 + 瓦楞的浅棱
yy, xx = np.mgrid[0:512, 0:512]
corr = np.sin(2 * np.pi * xx / 16.0)
h = corr * 0.25 + noise(512, 2.5) * 0.3
lum = 1 + 0.07 * noise(512, 3, 1.0, 0.25) + 0.05 * noise(512, 70) + 0.02 * corr
emit("箱", lum, normal_from(h, 0.55), 0.85 + 0.05 * noise(512, 20), 0.5, 0.80, 0.6, 512)

# 胶粒 / 软木
g = noise(512, 7)
lum = 1 + 0.13 * np.clip(g, -1.5, 1.5) + 0.07 * noise(512, 2.5)
emit("粒", lum, normal_from(g + 0.4 * noise(512, 3), 0.55), 0.85 + 0.06 * g, 0.5, 0.76, 0.8, 512)

# 金属拉丝
b = noise(256, 3, 0.06, 1.0)
emit("金", 1 + 0.045 * b + 0.03 * noise(256, 50), normal_from(b * 0.3, 0.2), 0.85 + 0.08 * b, 0.4, 0.90, 0.25, 256)

# 叶
g = noise(256, 18)
emit("叶", 1 + 0.16 * g + 0.06 * noise(256, 3, 0.3, 1.0), normal_from(g, 1.2), 0.85 + 0.05 * g, 0.18, 0.78, 0.5, 256)

# 画册的法线、粗糙度（和颜色图同一张版面：地毯是绒面、小画是画布、谱纸是纸纹）
V = os.path.join(ROOT, "blender", "out", "F2L_tex", "v5")
bk = json.load(open(os.path.join(V, "画册.json"), encoding="utf-8"))
col = np.asarray(Image.open(os.path.join(V, "画册_1024.png")).convert("L"), np.float64) / 255.0
S = 1024.0 / bk["size"]
h = noise(1024, 2.0) * 0.25
r = np.full((1024, 1024), 0.85)
for name, (x, y, w, hh) in bk["rects"].items():
    sl = (slice(int(y * S), int((y + hh) * S)), slice(int(x * S), int((x + w) * S)))
    sh = col[sl].shape
    if name.startswith("地毯"):
        h[sl] = noise(1024, 3.2)[: sh[0], : sh[1]] * 0.9 + col[sl] * 1.5
        r[sl] = 0.97
    elif name.startswith("画_"):
        yy, xx = np.mgrid[0:sh[0], 0:sh[1]]
        h[sl] = 0.04 * (np.sin(np.pi * xx / 1.6) + np.sin(np.pi * yy / 1.6)) + noise(1024, 9)[: sh[0], : sh[1]] * 0.18 + col[sl] * 0.25
        r[sl] = 0.70
    elif "木" in name or "面" in name:
        h[sl] = col[sl] * 0.6
        r[sl] = 0.45
save("画册_n.jpg", normal_from(h, 0.55), 88)
save("画册_r.jpg", np.stack([np.ones_like(r), r, np.ones_like(r)], axis=2), 82)
META["画册"] = dict(tile=0, mean=1.0, strength=0.8, rmean=0.85)

json.dump(META, open(os.path.join(OUT, "料图.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
tot = sum(os.path.getsize(os.path.join(OUT, f)) for f in os.listdir(OUT) if f.endswith(".jpg"))
print("类", len(META), "图", len([f for f in os.listdir(OUT) if f.endswith(".jpg")]), "共 %.1f MB" % (tot / 1e6))
for k, v in META.items():
    print(k, round(v["mean"], 3), v["tile"])
