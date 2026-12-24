# -*- coding: utf-8 -*-
"""FTN 自画贴图（numpy，打包进 .blend，随 glb 导出）：暖白大理石、湿石青苔、水帘、涟漪、白沫、鱼缸蓝、鱼身图集。"""
import math
import bpy
import numpy as np


def _img(name, rgba, alpha=False, noncolor=False):
    old = bpy.data.images.get(name)
    if old:
        return old
    h, w = rgba.shape[:2]
    img = bpy.data.images.new(name, w, h, alpha=True)
    img.pixels.foreach_set(np.ascontiguousarray(rgba[::-1], dtype=np.float32).ravel())
    img.pack()
    if noncolor:
        img.colorspace_settings.name = "Non-Color"
    return img


def vnoise(w, h, fx, fy, seed):
    """可平铺的值噪声，0..1；fx, fy 为横竖格数。"""
    rr = np.random.default_rng(seed)
    g = rr.random((fy, fx))
    x = np.linspace(0, fx, w, endpoint=False)
    y = np.linspace(0, fy, h, endpoint=False)
    xi, yi = x.astype(int), y.astype(int)
    tx, ty = x - xi, y - yi
    tx = tx * tx * (3 - 2 * tx)
    ty = ty * ty * (3 - 2 * ty)
    x0, x1, y0, y1 = xi % fx, (xi + 1) % fx, yi % fy, (yi + 1) % fy
    a = g[y0][:, x0] * (1 - tx) + g[y0][:, x1] * tx
    b = g[y1][:, x0] * (1 - tx) + g[y1][:, x1] * tx
    return a * (1 - ty)[:, None] + b * ty[:, None]


def fbm(w, h, f, seed, octs=5, gain=0.55):
    s, a, t = 0.0, 1.0, 0.0
    for o in range(octs):
        s = s + a * vnoise(w, h, f * 2 ** o, f * 2 ** o, seed + o * 31)
        t += a
        a *= gain
    return s / t


def _rgb(hexs):
    return np.array([int(hexs[i:i + 2], 16) / 255 for i in (1, 3, 5)], dtype=np.float32)


def _mix(a, b, t):
    t = np.clip(t, 0, 1)[..., None]
    return a * (1 - t) + b * t


def _rgba(col, a=None):
    out = np.ones(col.shape[:2] + (4,), dtype=np.float32)
    out[..., :3] = col
    if a is not None:
        out[..., 3] = np.clip(a, 0, 1)
    return out


def marble(size=1024):
    n1 = fbm(size, size, 4, 1, 6)
    n2 = fbm(size, size, 6, 2, 6)
    yy, xx = np.mgrid[0:size, 0:size] / size
    vein = np.abs(np.sin(2 * math.pi * (xx * 2 + yy * 3 + 2.6 * (n1 - 0.5) + 1.2 * (n2 - 0.5))))
    vein2 = np.abs(np.sin(2 * math.pi * (xx * 5 - yy * 2 + 4.0 * (n2 - 0.5))))
    col = _mix(np.ones((size, size, 3)) * _rgb("#F1E7D2"), _rgb("#E2D2B4"), (n2 - 0.42) * 3.2)
    col = _mix(col, _rgb("#B89C7A"), np.clip(1 - vein * 7.5, 0, 1) * 0.85)
    col = _mix(col, _rgb("#CDB590"), np.clip(1 - vein2 * 6.0, 0, 1) * 0.5)
    col = _mix(col, _rgb("#FBF6EA"), (fbm(size, size, 10, 7, 4) - 0.55) * 2.6)
    col = col * (0.965 + 0.07 * vnoise(size, size, 256, 256, 9))[..., None]
    return _img("FTN_暖白大理石", _rgba(col.astype(np.float32)))


def mossy(size=512):
    """湿石青苔：暖石底上竖向水痕，下沿成片青苔。v 向下为下沿。"""
    n = fbm(size, size, 5, 11, 6)
    st = vnoise(size, size, 70, 3, 12)
    st2 = vnoise(size, size, 23, 2, 13)
    yy = (np.arange(size) / size)[:, None] * np.ones((1, size))
    col = _mix(np.ones((size, size, 3)) * _rgb("#CDBC9A"), _rgb("#E6D9BD"), (n - 0.45) * 3)
    col = _mix(col, _rgb("#8E8260"), (st - 0.56) * 3.0 * (0.35 + yy) + (st2 - 0.6) * 1.8)
    moss = np.clip((yy - 0.55) * 2.6 + (n - 0.55) * 4.5, 0, 1)
    mc = _mix(np.ones((size, size, 3)) * _rgb("#56682C"), _rgb("#8A9446"), (fbm(size, size, 32, 14, 3) - 0.45) * 3)
    col = col * (1 - moss[..., None]) + mc * moss[..., None]
    return _img("FTN_湿石青苔", _rgba(col.astype(np.float32)))


def marble_shade(size=1024):
    """浮雕后面的凹底：积灰发暗、竖向水锈，衬得雕花跳出来。"""
    n = fbm(size, size, 5, 71, 6)
    st = vnoise(size, size, 23, 9, 72) * 0.5 + fbm(size, size, 12, 73, 4) * 0.5
    col = _mix(np.ones((size, size, 3)) * _rgb("#BFAC8A"), _rgb("#D5C5A4"), (n - 0.45) * 3)
    col = _mix(col, _rgb("#8A7A5C"), (st - 0.55) * 2.0)
    col = _mix(col, _rgb("#76805A"), (fbm(size, size, 9, 74, 4) - 0.6) * 4)
    col = col * (0.92 + 0.14 * vnoise(size, size, 256, 256, 75))[..., None]
    return _img("FTN_石雕凹底", _rgba(col.astype(np.float32)))


def m_shade():
    return mat_tex("FTN_石雕凹底", marble_shade(), rough=0.42, coat=0.15)


def m_gold_patina():
    """旧镀金：亮处金黄、凹处和斑块发暗发绿（不再像塑料）。"""
    n = 512
    a, b = fbm(n, n, 7, 81, 5), fbm(n, n, 19, 82, 4)
    col = _mix(np.ones((n, n, 3)) * _rgb("#C29A48"), _rgb("#94702F"), (a - 0.46) * 3.5)
    col = _mix(col, _rgb("#5A4A26"), (b - 0.57) * 5)
    col = _mix(col, _rgb("#55603C"), (fbm(n, n, 5, 83, 4) - 0.63) * 5)
    return mat_tex("FTN_金箔", _img("FTN_金箔旧色", _rgba(col.astype(np.float32))), rough=0.4, metallic=1.0)


def m_gold_old():
    """铸铜贴金做旧：颜色图 × 顶点凹凸色。"""
    m = bpy.data.materials.get("FTN_金箔_旧")
    if m:
        return m
    m = m_gold_patina().copy()
    m.name = "FTN_金箔_旧"
    nt = m.node_tree
    bs = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tex = bs.inputs["Base Color"].links[0].from_node
    va = nt.nodes.new("ShaderNodeVertexColor")
    va.layer_name = "cav"
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
    ins = {i.identifier: i for i in mix.inputs}
    ins["Factor_Float"].default_value = 1.0
    nt.links.new(tex.outputs["Color"], ins["A_Color"])
    nt.links.new(va.outputs["Color"], ins["B_Color"])
    nt.links.new(next(o for o in mix.outputs if o.identifier == "Result_Color"), bs.inputs["Base Color"])
    return m


def m_mist():
    n = 128
    y, x = np.mgrid[0:n, 0:n] / (n - 1) * 2 - 1
    r = np.sqrt(x * x + y * y)
    a = np.clip(1 - r, 0, 1) ** 1.4 * np.clip((fbm(n, n, 6, 91, 5) - 0.3) * 2.2, 0, 1) * 0.55
    col = np.ones((n, n, 3), np.float32) * np.array((0.93, 0.96, 1.0), np.float32)
    return mat_tex("FTN_水雾", _img("FTN_水雾图", _rgba(col, a.astype(np.float32)), alpha=True), rough=0.95, emit=0.3,
                   alpha=True, web_role="water")


def curtain(w=256, h=512):
    """水帘：竖向细水股，越往下越碎。u 沿盆沿，v 向下。"""
    a = vnoise(w, h, 48, 3, 21) * 0.65 + vnoise(w, h, 110, 8, 22) * 0.35
    brk = vnoise(w, h, 64, 56, 23)
    yy = (np.arange(h) / h)[:, None] * np.ones((1, w))
    al = np.clip((a - 0.40) * 3.4, 0, 1) * 0.82
    al = al * np.clip(1 - (yy - 0.35) * 1.5 * (1 - brk) * 1.6, 0.05, 1)
    al += np.clip((brk - 0.72) * 5, 0, 1) * np.clip(yy * 1.6 - 0.2, 0, 1) * 0.9
    al += np.clip(0.12 - yy, 0, 1) * 5.0          # 盆沿处一道亮水唇
    col = _mix(np.ones((h, w, 3)) * _rgb("#CFE8F4"), _rgb("#FFFFFF"), al)
    return _img("FTN_水帘", _rgba(col.astype(np.float32), al), alpha=True)


def jet(w=128, h=512):
    """喷水股：中间实、边上透，沿长度有节。"""
    n = vnoise(w, h, 9, 40, 31) * 0.6 + vnoise(w, h, 24, 90, 32) * 0.4
    al = np.clip(0.34 + (n - 0.45) * 2.2, 0.08, 0.95)
    col = _mix(np.ones((h, w, 3)) * _rgb("#D6EEF8"), _rgb("#FFFFFF"), (n - 0.4) * 2.5)
    return _img("FTN_水股", _rgba(col.astype(np.float32), al), alpha=True)


def ripple(size=512):
    """落水处一圈圈水纹 + 中间白沫。"""
    yy, xx = (np.mgrid[0:size, 0:size] + 0.5) / size * 2 - 1
    r = np.sqrt(xx * xx + yy * yy)
    nz = fbm(size, size, 8, 41, 4)
    rr = r + 0.05 * (nz - 0.5)
    rings = np.clip(np.sin(2 * math.pi * rr * 5.2) * 2.2 - 1.2, 0, 1) * np.clip(1 - r, 0, 1) * 1.1
    foam = np.clip((0.34 - r) * 5, 0, 1) * np.clip((fbm(size, size, 40, 42, 3) - 0.40) * 5, 0, 1)
    al = np.clip(rings + foam, 0, 0.95)
    al[r > 0.99] = 0
    col = np.ones((size, size, 3)) * _rgb("#F3FAFD")
    return _img("FTN_涟漪白沫", _rgba(col.astype(np.float32), al), alpha=True)


def tankblue(w=256, h=256):
    """鱼缸里的蓝：上亮下深，带从水面射下的光柱。v 向下。"""
    yy = (np.arange(h) / h)[:, None] * np.ones((1, w))
    top, mid, bot = _rgb("#8FE6F5"), _rgb("#1E9CCB"), _rgb("#0A4C7E")
    col = _mix(np.ones((h, w, 3)) * top, mid, yy * 2.0)
    col = _mix(col, bot, (yy - 0.5) * 2.0)
    ray = vnoise(w, h, 14, 1, 51) * 0.6 + vnoise(w, h, 37, 1, 52) * 0.4
    col = _mix(col, _rgb("#CFF6FF"), np.clip((ray - 0.52) * 2.6, 0, 1) * np.clip(0.9 - yy, 0, 1) * 0.8)
    col = col * (0.94 + 0.12 * fbm(w, h, 6, 53, 4))[..., None]
    return _img("FTN_鱼缸蓝", _rgba(col.astype(np.float32)))


# 鱼身图集：8 条横带，每条一种鱼。band 序号即种类
SPECIES = ["blue_tang", "yellow_tang", "angelfish", "butterflyfish", "anthias", "gramma", "damsel", "discus"]


def fish_atlas(w=512, h=512):
    col = np.zeros((h, w, 3), dtype=np.float32)
    bh = h // 8
    s = (np.arange(w) / w)[None, :] * np.ones((bh, 1))          # 0 嘴 → 1 尾尖
    v = (1 - 2 * (np.arange(bh) + 0.5) / bh)[:, None] * np.ones((1, w))   # +1 背 → -1 腹
    nz = fbm(w, bh, 16, 61, 4)

    def fill(c):
        return np.ones((bh, w, 3)) * _rgb(c)

    def paint(c, col_, mask):
        return np.where(mask[..., None], _rgb(c), col_)
    bands = []
    c = fill("#1F63E0")                                        # 蓝倒吊
    c = _mix(c, _rgb("#49A0FF"), -v * 0.6)
    c = paint("#101830", c, ((v - 0.25 - 0.35 * np.sin(s * 3.6)) ** 2 < 0.05) & (s > 0.22) & (s < 0.74))
    c = paint("#FFD21E", c, s > 0.76)
    bands.append(c)
    c = fill("#FFD60A")                                        # 黄三角倒吊
    c = _mix(c, _rgb("#FFF27A"), -v * 0.7)
    c = paint("#FFFFFF", c, (np.abs(v) < 0.1) & (s > 0.66) & (s < 0.76))
    bands.append(c)
    c = fill("#E8EEF2")                                        # 神仙鱼
    c = _mix(c, _rgb("#FFD98A"), v - 0.4)
    for x0, ww in ((0.17, 0.055), (0.44, 0.075), (0.70, 0.06)):
        c = paint("#15161A", c, np.abs(s - x0 - 0.03 * v) < ww)
    bands.append(c)
    c = fill("#FFF6D6")                                        # 蝴蝶鱼
    c = paint("#FFB300", c, s > 0.62)
    c = paint("#FFC928", c, np.abs(v) > 0.62)
    c = paint("#161616", c, np.abs(s - 0.17 + 0.02 * v) < 0.045)
    c = paint("#D2491E", c, ((s - 0.4 - 0.12 * v) % 0.13 < 0.02) & (s > 0.3) & (s < 0.62))
    bands.append(c)
    c = fill("#FF6A3D")                                        # 花鮨
    c = _mix(c, _rgb("#FF3F86"), v * 0.9)
    c = _mix(c, _rgb("#FFD0B0"), -v - 0.45)
    c = _mix(c, _rgb("#FFB13B"), (nz - 0.55) * 4)
    bands.append(c)
    c = _mix(fill("#8B2FD1"), _rgb("#FFC400"), (s - 0.40) * 5)   # 紫黄鲈
    c = paint("#FFC400", c, (s > 0.55))
    bands.append(c)
    c = fill("#14C8D8")                                        # 雀鲷/霓虹
    c = _mix(c, _rgb("#0B3FA0"), v - 0.2)
    c = paint("#FF2D2D", c, (v < -0.15) & (s > 0.4))
    c = paint("#8CF7FF", c, (np.abs(v - 0.18) < 0.13) & (s < 0.72))
    bands.append(c)
    c = fill("#E2452C")                                        # 七彩神仙
    wav = np.sin(34 * (v + 0.12 * np.sin(s * 19) + 0.25 * nz))
    c = _mix(c, _rgb("#38C8E8"), (wav - 0.45) * 3)
    bands.append(c)
    for i, c in enumerate(bands):
        eye = ((s - 0.11) / 0.032) ** 2 + ((v - 0.22) / 0.17) ** 2
        c = paint("#FFFFFF", c, eye < 1.0)
        c = paint("#0A0A0A", c, eye < 0.45)
        col[i * bh:(i + 1) * bh] = c
    return _img("FTN_鱼身图集", _rgba(col))


def mat_tex(name, img, rough=0.3, emit=0.0, alpha=False, coat=0.0, metallic=0.0, web_role=None, ior=1.45):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    bs = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = img
    nt.links.new(tx.outputs["Color"], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Metallic"].default_value = metallic
    bs.inputs["IOR"].default_value = ior
    if coat:
        bs.inputs["Coat Weight"].default_value = coat
        bs.inputs["Coat Roughness"].default_value = 0.08
    if emit:
        nt.links.new(tx.outputs["Color"], bs.inputs["Emission Color"])
        bs.inputs["Emission Strength"].default_value = emit
    if alpha:
        nt.links.new(tx.outputs["Alpha"], bs.inputs["Alpha"])
        m.surface_render_method = "BLENDED"
    if web_role:
        m["web_role"] = web_role
    return m


def m_marble():
    return mat_tex("FTN_暖白大理石", marble(), rough=0.26, coat=0.25)


def m_mossy():
    return mat_tex("FTN_湿石青苔", mossy(), rough=0.18, coat=0.5)


def m_curtain():
    return mat_tex("FTN_水膜", curtain(), rough=0.04, emit=0.22, alpha=True, web_role="water", ior=1.33)


def m_jet():
    return mat_tex("FTN_水柱", jet(), rough=0.04, emit=0.28, alpha=True, web_role="water", ior=1.33)


def m_ripple():
    return mat_tex("FTN_涟漪", ripple(), rough=0.1, emit=0.2, alpha=True, web_role="water", ior=1.33)


def tankblue_far(w=1024, h=384):
    """鱼缸中间背景：上亮下深的蓝，带光柱和两层远处礁石（斑驳石面、亮顶边、珊瑚丛）。"""
    y = (np.arange(h) / h)[:, None] * np.ones((1, w))          # 0 = 上
    col = _mix(np.ones((h, w, 3)) * _rgb("#59C3EA"), _rgb("#1574B4"), np.clip(y * 1.7, 0, 1))
    col = _mix(col, _rgb("#072F5C"), np.clip((y - 0.55) * 2.4, 0, 1))
    ray = np.clip((vnoise(w, h, 14, 1, 141) - 0.5) * 2.4, 0, 1) * np.clip(1 - y * 1.5, 0, 1)
    col = col + ray[..., None] * 0.2
    yy, xx = np.mgrid[0:h, 0:w]
    rr = np.random.default_rng(190)
    corals = ("#B4607F", "#C9774A", "#7C5FA8", "#3F9A86", "#C7A24E")
    for k, (base, amp, c, a) in enumerate(((0.58, 0.30, "#17598A", 0.72), (0.77, 0.26, "#0B3A62", 0.92))):
        ridge = base - amp * (vnoise(w, 1, 9, 1, 150 + k)[0] * 0.65 + vnoise(w, 1, 31, 1, 160 + k)[0] * 0.35)
        d = y - ridge[None, :] - (fbm(w, h, 14, 170 + k, 5) - 0.5) * 0.2 - (fbm(w, h, 60, 175 + k, 3) - 0.5) * 0.05
        m = np.clip(d * h / 5 + 0.5, 0, 1) * a
        big, mid = fbm(w, h, 11, 180 + k, 4), fbm(w, h, 36, 185 + k, 3)
        tone = 0.55 + 0.75 * big + 0.55 * (mid - 0.5)
        crack = np.clip(1 - np.abs(fbm(w, h, 20, 195 + k, 4) - 0.5) * 15, 0, 1)
        rock = np.array(_rgb(c), np.float32) * (tone * (1 - 0.22 * crack))[..., None]
        rim = np.clip(1 - d / 0.07, 0, 1) * np.clip(mid * 2 - 0.55, 0, 1)
        rock = rock + rim[..., None] * np.array([0.06, 0.2, 0.26], np.float32) * (1 - 0.4 * k)
        for n in range(70):                                      # 石面上的珊瑚丛
            cx = int(rr.integers(0, w))
            cy = int(np.clip((ridge[cx] + rr.uniform(0.0, 0.2)) * h, 0, h - 1))
            r = rr.uniform(7, 19)
            x0, x1, y0, y1 = max(cx - 40, 0), min(cx + 40, w), max(cy - 70, 0), min(cy + 70, h)
            dx = (xx[y0:y1, x0:x1] - cx) / r
            dy = (yy[y0:y1, x0:x1] - cy) / (r * 1.7)
            bumpy = (mid[y0:y1, x0:x1] - 0.5) * 2.6
            blob = np.clip((1 - np.sqrt(dx * dx + dy * dy) + bumpy) * 3, 0, 1) * (0.55 if k else 0.4)
            cc = np.array(_rgb(corals[int(rr.integers(0, len(corals)))]), np.float32)
            cc = cc * (0.55 + 0.6 * np.clip(0.5 - dy, 0, 1))[..., None]
            rock[y0:y1, x0:x1] = rock[y0:y1, x0:x1] * (1 - blob[..., None]) + cc * blob[..., None]
        col = col * (1 - m[..., None]) + np.clip(rock, 0, 1) * m[..., None]
    return _img("FTN_鱼缸蓝_远", _rgba(np.clip(col, 0, 1).astype(np.float32)))


def m_tankblue_far():
    return mat_tex("FTN_鱼缸蓝", tankblue_far(), rough=0.6, emit=0.9)


def m_fish():
    return mat_tex("FTN_鱼身", fish_atlas(), rough=0.28, emit=0.35, coat=0.4)


def paving(w=1024, h=448, seed=505):
    """喷泉外圈石铺地：一张图管 30° 一段、径向 2.25 米。返回 (颜色, 法线, 粗糙度)。行 0 = 外沿。"""
    rr = np.random.default_rng(seed)
    base = np.array([162, 149, 129], np.float32) / 255
    col = np.zeros((h, w, 3), np.float32)
    hgt = np.full((h, w), -6.0, np.float32)          # 毫米；默认是缝
    rows = [104, 112, 112, 120]                      # 从外沿往里
    y0 = 0
    for ri, rh in enumerate(rows):
        n = 8 + (ri % 2)
        cuts = np.sort((np.arange(n) * w / n + rr.uniform(-22, 22, n) + ri * 61) % w).astype(int)
        for k in range(n):
            a, b = cuts[k], cuts[(k + 1) % n] + (w if k == n - 1 else 0)
            xs = np.arange(a + 2, b - 1) % w
            ys = np.arange(y0 + 2, y0 + rh - 1)
            if len(xs) < 8:
                continue
            tone = 1 + rr.uniform(-0.11, 0.1)
            hue = np.array([1 + rr.uniform(-0.03, 0.04), 1.0, 1 - rr.uniform(-0.03, 0.05)], np.float32)
            col[np.ix_(ys, xs)] = np.clip(base * tone * hue, 0, 1)
            ix = np.arange(len(xs))[None, :]
            iy = np.arange(len(ys))[:, None]
            edge = np.minimum(np.minimum(ix, len(xs) - 1 - ix), np.minimum(iy, len(ys) - 1 - iy))
            hgt[np.ix_(ys, xs)] = -5.0 + 5.0 * np.clip(edge / 4.0, 0, 1) + rr.uniform(-0.8, 0.8)
        y0 += rh
    joint = hgt <= -5.9
    n1 = fbm(w, h, 6, seed + 1, 5)
    moss_n = fbm(w, h, 11, seed + 2, 4)
    jc = _mix(np.ones((h, w, 3)) * _rgb("#7A6C58"), _rgb("#5E6A38"), (moss_n - 0.5) * 5)
    col = np.where(joint[..., None], jc, col)
    speck = vnoise(w, h, 430, 190, seed + 3) - 0.5
    speck2 = vnoise(w, h, 170, 75, seed + 4) - 0.5
    col = col * (1 + 0.22 * speck + 0.16 * speck2 + 0.2 * (n1 - 0.5))[..., None]
    pits = np.clip((vnoise(w, h, 300, 130, seed + 5) - 0.74) * 5, 0, 1)
    col = col * (1 - 0.22 * pits)[..., None]
    hgt = hgt + 1.6 * speck2 + 1.2 * speck - 1.5 * pits + 3.0 * (n1 - 0.5)
    yy = np.linspace(1, 0, h)[:, None] * np.ones((1, w))     # 1 = 外沿，0 = 靠池
    wet = np.clip((0.3 + 0.34 * (fbm(w, h, 4, seed + 6, 5) - 0.5) - yy) * 9, 0, 1)
    col = col * (1 - 0.26 * wet)[..., None]
    algae = np.clip((0.14 - yy) * 8, 0, 1) * np.clip((moss_n - 0.46) * 5, 0, 1)
    col = _mix(col, _rgb("#5F6B40"), algae * 0.6)
    k = 1 / 5.0
    dx = (np.roll(hgt, -1, axis=1) - np.roll(hgt, 1, axis=1)) * 0.5
    dr = np.gradient(hgt, axis=0)
    nv = np.stack((-dx * k, dr * k, np.ones_like(hgt)), axis=-1)
    nv /= np.linalg.norm(nv, axis=-1, keepdims=True)
    rough = np.clip(0.84 + 0.12 * (n1 - 0.5) - 0.48 * wet + 0.08 * joint, 0.22, 1.0)
    orm = np.ones((h, w, 3), np.float32)
    orm[..., 1] = rough
    return (_img("FTN_外圈石铺地_色", _rgba(np.clip(col, 0, 1).astype(np.float32))),
            _img("FTN_外圈石铺地_法", _rgba((nv * 0.5 + 0.5).astype(np.float32)), noncolor=True),
            _img("FTN_外圈石铺地_糙", _rgba(orm), noncolor=True))


def m_paving():
    name = "FTN_外圈石铺地"
    m = bpy.data.materials.get(name)
    if m:
        return m
    col, nrm, rgh = paving()
    m = mat_tex(name, col, rough=0.8)
    nt = m.node_tree
    bs = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tn = nt.nodes.new("ShaderNodeTexImage")
    tn.image = nrm
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = 0.9
    nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bs.inputs["Normal"])
    tr = nt.nodes.new("ShaderNodeTexImage")
    tr.image = rgh
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tr.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bs.inputs["Roughness"])
    return m
