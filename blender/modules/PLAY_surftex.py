"""网页版料子纹理：颜色图（近白，乘料子原色）、法线图、糙度图。全部可平铺，程序自绘（CC0）。
跑法：PLAY_tex.py 之后再跑本脚本。输出 assets/r5/PLAY/tex/s_*.jpg 与 plaza/meadow/rides 的 _n/_r。"""
import json, os
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "assets", "r5", "PLAY", "tex")
S = 512
rng = np.random.default_rng(7)


def noise(lo, hi, sx=1.0, sy=1.0, n=S):
    """频带 [lo,hi] 周/张 的可平铺噪声，归一到 [-1,1]。sx<1 = 沿横向拉长。"""
    f = np.fft.fft2(rng.standard_normal((n, n)))
    fy = np.fft.fftfreq(n)[:, None] * n * sy
    fx = np.fft.fftfreq(n)[None, :] * n * sx
    r = np.hypot(fx, fy)
    f *= (r >= lo) & (r <= hi)
    a = np.real(np.fft.ifft2(f))
    return a / (np.abs(a).max() + 1e-9)


def save_c(name, a):
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    im = im.convert("RGB")
    im.save(os.path.join(OUT, name + "_c.jpg"), quality=88)
    im.resize((256, 256), Image.LANCZOS).save(os.path.join(OUT, name + "_c_s.jpg"), quality=86)


def save_n(name, h, strength):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * strength
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * strength
    n = np.dstack([-dx, dy, np.ones_like(h)])          # OpenGL：绿色朝上
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    Image.fromarray(((n * 0.5 + 0.5) * 255).astype(np.uint8)).save(os.path.join(OUT, name + "_n.jpg"), quality=90)


def save_r(name, g):
    """G=糙度系数（均值约 0.85），R/B 全 1（金属度系数）。"""
    a = np.full(g.shape + (3,), 255, np.uint8)
    a[..., 1] = np.clip(g * 255, 0, 255).astype(np.uint8)
    Image.fromarray(a).save(os.path.join(OUT, name + "_r.jpg"), quality=90)


yy, xx = np.mgrid[0:S, 0:S].astype(float)

# 漆面 / 塑料壳：细橘皮、淡云斑、少量划痕
cloud, peel = noise(1, 6), noise(30, 90)
scr = np.clip(noise(20, 120, sx=0.08) - 0.55, 0, 1) * np.clip(noise(2, 8), 0, 1)
save_c("s_paint", 244 + cloud * 9 + peel * 3 + scr * 40)
save_n("s_paint", peel * 0.5 + cloud * 0.2 - scr * 1.5, 0.45)
save_r("s_paint", 0.85 + noise(2, 14) * 0.13 + scr * 0.3)

# 木板：横向 8 条，木纹拉长，板缝下凹
row = (yy // 64).astype(int)
tone = rng.uniform(-14, 10, 8)[row]
grain = noise(8, 90, sx=0.07)
ring = np.sin((yy + noise(1, 6, sx=0.3) * 22) * 0.42)
seam = ((yy % 64) < 2.5).astype(float)
end = np.zeros_like(xx)
for i in range(8):
    x0 = int(rng.integers(0, S))
    end[i * 64:(i + 1) * 64, x0:x0 + 2] = 1
gap = np.clip(seam + end, 0, 1)
save_c("s_wood", 236 + tone + grain * 24 + ring * 7 - gap * 95)
save_n("s_wood", grain * 0.35 - gap * 1.6, 1.3)
save_r("s_wood", 0.84 + grain * 0.12 + gap * 0.1)

# 帆布：经纬编织
w = np.sin(xx * 2 * np.pi / 8) * np.where((yy // 4).astype(int) % 2 == 0, 1, -1)
v = np.sin(yy * 2 * np.pi / 8) * np.where((xx // 4).astype(int) % 2 == 0, 1, -1)
slub = noise(4, 60, sx=0.15)
save_c("s_cloth", 240 + (w + v) * 6 + slub * 9 + noise(1, 5) * 7)
save_n("s_cloth", (w + v) * 0.35 + slub * 0.25, 0.9)
save_r("s_cloth", 0.9 + slub * 0.07)

# 颗粒面：树皮土、碎石、胶垫、混凝土
g1, g2, g3 = noise(12, 40), noise(60, 160), noise(2, 7)
chip = np.clip(noise(20, 34) * 2.2, -1, 1)
save_c("s_grain", 222 + chip * 30 + g2 * 24 + g3 * 14)
save_n("s_grain", chip * 0.7 + g1 * 0.5 + g2 * 0.25, 1.8)
save_r("s_grain", 0.9 + g2 * 0.08)

# 砖：0.96 m 见方，4 块 × 16 行，错缝
rh = 32
row = (yy // rh).astype(int)
ox = xx + (row % 2) * 64
col = (ox // 128).astype(int) % 4
mort = ((yy % rh) < 3.5) | ((ox % 128) < 3.5)
tint = rng.uniform(-22, 16, (16, 4))[row % 16, col]
face = 228 + tint + noise(10, 90) * 14
save_c("s_brick", np.where(mort, 196 + noise(40, 120) * 14, face))
save_n("s_brick", np.where(mort, -1.2, 0.0) + noise(20, 90) * 0.18, 1.6)
save_r("s_brick", 0.88 + noise(8, 60) * 0.09)


# 现有彩图配法线和糙度（按明暗当高低）
def from_color(png, name, size, strength, extra=None, base_r=0.85):
    a = np.asarray(Image.open(os.path.join(OUT, png)).convert("L").resize((size, size), Image.LANCZOS), float) / 255.0
    h = a.copy()
    for k in (1, 2):
        h = (h + np.roll(h, k, 0) + np.roll(h, -k, 0) + np.roll(h, k, 1) + np.roll(h, -k, 1)) / 5
    if extra is not None:
        h = h + extra
    save_n(name, h, strength)
    save_r(name, base_r + (0.5 - a) * 0.22)


from_color("plaza.png", "plaza", 512, 2.6)
from_color("meadow.png", "meadow", 512, 2.2, noise(30, 120) * 0.35)
ex = np.zeros((1024, 1024))
k = 1024 / 2048.0
yc, xc = np.mgrid[0:1024, 0:1024].astype(float)
weave = (np.sin(xc * 2 * np.pi / 6) + np.sin(yc * 2 * np.pi / 6)) * 0.05
ex[int(897 * k):int(1151 * k), :int(1024 * k)] = weave[int(897 * k):int(1151 * k), :int(1024 * k)]
wg = noise(8, 90, sx=0.07, n=1024) * 0.12
ex[int(1921 * k):, :int(511 * k)] = wg[int(1921 * k):, :int(511 * k)]
from_color("rides.png", "rides", 1024, 1.5, ex)
print("纹理图好了：", len([f for f in os.listdir(OUT) if f.startswith("s_") or f.endswith(("_n.jpg", "_r.jpg"))]))
