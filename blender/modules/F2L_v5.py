# -*- coding: utf-8 -*-
# F2L 第 5 版：琴房、画室、手工室、走廊、家庭画廊重做。由 F2L.py 末尾 exec 进它自己的命名空间，
# 所以这里直接用 F2L.py 的 PAL / tg / cuboids / join / FACES 等。
# LOD："hi" 出图用（带倒角、细分高）；"web" 网页桌面；"mob" 只给手机版换的轻网格（LITE）。
from mathutils import Vector   # noqa: E402

LOD = "hi"
LITE = {}            # 节点名 -> 手机版网格
NODEC = set()        # 网页版不再减面的节点
NOMERGE = set()      # 网页版不参与合并（节点名要留着）
try:
    OLD_NAMES = set(json.load(open(os.path.join(ROOT, "qa", "modules", "F2L", "旧节点名.json"), encoding="utf-8")))
except Exception:     # noqa: BLE001
    OLD_NAMES = set()
_BOOK = json.load(open(os.path.join(ROOT, "blender", "out", "F2L_tex", "v5", "画册.json"), encoding="utf-8"))
TEX_OK = TEX_OK + ("人字纹橡木", "F2L_画册", "F2L_画册湿")
FLOOR_MAT["F2_PIANO"] = "人字纹橡木"
FLOOR_LABEL["F2_PIANO"] = "人字拼橡木地板"
FLOOR_MAT["F2_ART"] = "木地板_浅"
FLOOR_LABEL["F2_ART"] = "旧木地板（上面有擦不掉的颜料点子）"


def _lin(hexc):
    h = hexc.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c]


def recol(key, hexc, rough=None, sheen=None, coat=None, metallic=None):
    bs = PAL[key].node_tree.nodes.get("Principled BSDF")
    r, g, b = _lin(hexc)
    bs.inputs["Base Color"].default_value = (r, g, b, 1.0)
    if rough is not None:
        bs.inputs["Roughness"].default_value = rough
    if coat is not None:
        bs.inputs["Coat Weight"].default_value = coat
    if metallic is not None:
        bs.inputs["Metallic"].default_value = metallic
    if sheen is not None and "Sheen Weight" in bs.inputs:
        bs.inputs["Sheen Weight"].default_value = sheen
        bs.inputs["Sheen Tint"].default_value = (min(1, r * 2.5 + 0.1), min(1, g * 2.5 + 0.1), min(1, b * 2.5 + 0.1), 1.0)


def book_mat(key="F2L_画册", rough=0.85, coat=0.0):
    if key in PAL:
        return PAL[key]
    img = bpy.data.images.load(os.path.join(ROOT, "blender", "out", "F2L_tex", "v5", "画册_2048.png"),
                               check_existing=True)
    m = bpy.data.materials.new(key)
    nt = m.node_tree
    bs = nt.nodes.get("Principled BSDF")
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = img
    nt.links.new(tx.outputs["Color"], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Coat Weight"].default_value = coat
    bs.inputs["Coat Roughness"].default_value = 0.08
    PAL[key] = m
    return m


def v5_materials():
    # 琴房配色：暖胡桃护墙、橄榄灰绿绒软墙、奶油上墙、酒红绒帘
    recol("吸音护墙", "#6E4A30", 0.38, coat=0.25)
    recol("琴房墙布", "#E8DCC2", 0.95)
    recol("帘香槟", "#7E1F2C", 0.82, sheen=0.55)
    recol("画室墙", "#DCC596", 0.92)
    recol("环氧地坪", "#B2A790", 0.45, coat=0.2)
    pm("画室护墙", "#5F8A86", 0.55)
    recol("画室护墙", "#5F8A86", 0.55)
    pm("走廊护墙", "#83927A", 0.55)
    pm("皮革黑", "#1D1815", 0.55)
    pm("漆_走廊白", "#F1EADB", 0.45)
    pm("龛内", "#9A5B45", 0.8)
    recol("走廊护墙", "#83927A", 0.55)
    recol("积木墙", "#BFD4D2", 0.9)
    recol("走廊墙", "#E9DCC6", 0.88)
    recol("照片墙", "#7C8B78", 0.9)
    pm("绒墙", "#76805F", 0.95)
    recol("绒墙", "#76805F", 0.95, sheen=0.45)
    pm("深绒", "#2E5257", 0.9)
    recol("深绒", "#2E5257", 0.9, sheen=0.5)
    pm("象牙键", "#F4EFE2", 0.18, coat=0.6)
    pm("云杉板", "#C99E62", 0.4, coat=0.5)
    pm("琴弦钢", "#B9BEC4", 0.25, metallic=1.0)
    pm("红毡", "#8E2229", 0.95)
    pm("琴漆深", "#6A3414", 0.22, coat=0.8)
    pm("乌木", "#17120F", 0.3, coat=0.4)
    pm("鼓皮", "#E9DFC4", 0.7)
    pm("银管", "#D6D9DC", 0.2, metallic=1.0)
    pm("石膏", "#ECEAE4", 0.92)
    pm("画布边", "#D9CDB0", 0.9)
    pm("苹果红", "#B3261E", 0.3, coat=0.4)
    pm("苹果肉", "#F0E2B6", 0.6)
    pm("梨黄", "#C9B23A", 0.45)
    pm("橘", "#E07A1E", 0.55)
    pm("毯子芥黄", "#C08A2E", 0.95)
    recol("毯子芥黄", "#C08A2E", 0.95, sheen=0.6)
    pm("饼干", "#B9813F", 0.8)
    pm("麻绳", "#B89B6A", 0.95)
    pm("城墙灰", "#CFC3AC", 0.45, coat=0.2)
    pm("城顶红", "#C4332C", 0.35, coat=0.3)
    book_mat()
    book_mat("F2L_画册湿", 0.16, 0.6)


# ------------------------------------------------------------------ 网格小工具
def auv(key, u, v):
    x, y, w, h = _BOOK["rects"][key]
    s = float(_BOOK["size"])
    return ((x + 0.5 + u * (w - 1)) / s, 1.0 - (y + 0.5 + (1.0 - v) * (h - 1)) / s)


def mesh_uv(name, verts, faces, uvs, m, smooth=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    uvl = me.uv_layers.new(name="UVMap")
    k = 0
    for fi, p in enumerate(me.polygons):
        for j, li in enumerate(p.loop_indices):
            uvl.data[li].uv = uvs[fi][j]
        p.use_smooth = smooth
        k += 1
    me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    ROOT_COLL.objects.link(o)
    return o


def aquad(name, key, bl, U, V, mat="F2L_画册", nu=1, nv=1, bow=(0, 0, 0)):
    """图集里的一张图贴成平面：bl 左下角（世界），U 右向整宽，V 上向整高；bow 让中间鼓出一点。"""
    bl, U, V, bw = Vector(bl), Vector(U), Vector(V), Vector(bow)
    vs, fs, uvs = [], [], []
    for j in range(nv + 1):
        for i in range(nu + 1):
            u, v = i / nu, j / nv
            vs.append(tuple(bl + U * u + V * v + bw * math.sin(math.pi * u)))
    for j in range(nv):
        for i in range(nu):
            a = j * (nu + 1) + i
            fs.append((a, a + 1, a + nu + 2, a + nu + 1))
            uvs.append([auv(key, i / nu, j / nv), auv(key, (i + 1) / nu, j / nv), auv(key, (i + 1) / nu, (j + 1) / nv),
                        auv(key, i / nu, (j + 1) / nv)])
    return mesh_uv(name, vs, fs, uvs, PAL[mat])


def raw(name, verts, faces, m, smooth=False):
    o = mk_mesh(name, verts, faces, PAL[m] if isinstance(m, str) else m, smooth=smooth)
    return o


def prism(name, pts, vec, m, key=None):
    """任意平面多边形（3D 点，从正面看逆时针）沿 vec 往后拉出厚度；key 给了就把正面贴上图集里那张图。"""
    n = len(pts)
    P0 = [Vector(p) for p in pts]
    P1 = [p - Vector(vec) for p in P0]
    vs = [tuple(p) for p in P0 + P1]
    fs = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
    for i in range(n):
        j = (i + 1) % n
        fs.append((j, i, i + n, j + n))
    fs = [tuple(f) for f in fs]
    o = raw(name, vs, fs, m)
    if key:
        front = mesh_front(name + "_面", [tuple(p + Vector(vec).normalized() * 0.0012) for p in P0], key)
        return [o, front]
    return [o]


def mesh_front(name, pts, key):
    P0 = [Vector(p) for p in pts]
    zs = [p.z for p in P0]
    # 横向取离散最大的水平轴
    xs = [p.x for p in P0]
    ys = [p.y for p in P0]
    ax = 0 if max(xs) - min(xs) > max(ys) - min(ys) else 1
    hs = [p[ax] for p in P0]
    uv = [auv(key, (p[ax] - min(hs)) / max(1e-6, max(hs) - min(hs)), (p.z - min(zs)) / max(1e-6, max(zs) - min(zs)))
          for p in P0]
    return mesh_uv(name, [tuple(p) for p in P0], [tuple(range(len(P0)))], [uv], PAL["F2L_画册"])


def tube(name, path, r, m, n=None, closed=False):
    n = n or (10 if LOD == "hi" else 6)
    o = kit.sweep([tuple(p) for p in path], tube_prof(r, n), closed=closed, mat=PAL[m], name=name)
    return o


def rbox(name, size, loc, m, bev=0.006, rot=None):
    """底面中心定位的盒子；只有出图版倒角。"""
    if LOD == "hi" and bev:
        return kit.beveled_box(size, loc, rot, PAL[m], name, anchor="bottom", width=bev)
    return kit.box(size, loc, rot, PAL[m], name, anchor="bottom")


def seg(hi, web, mob=None):
    return hi if LOD == "hi" else (web if LOD == "web" else (mob if mob is not None else web))


def one(name, objs, room, label, **kw):
    """合成一个节点。"""
    j = join(objs, name)
    for k in list(j.keys()):
        del j[k]
    tg(j, room, label, **kw)
    NODEC.add(j.name)
    return j


def built(name, fn, room, label, **kw):
    """按当前 LOD 建一件；网页导出时再建一份手机轻网格存进 LITE。"""
    global LOD
    j = one(name, fn(), room, label, **kw)
    if LOD == "web":
        LOD = "mob"
        t = join(fn(), "F2L_临时手机件")
        me = t.data
        bpy.data.objects.remove(t, do_unlink=True)
        me.name = name + "_手机件"
        me.use_fake_user = True
        LITE[j.name] = me
        LOD = "web"
    return j


# ------------------------------------------------------------------ 三角钢琴（白漆、黑白键、开盖见金色铁骨和琴弦）
PIANO_XY = (-12.35, 7.5)


def _piano_parts():
    ox, oy = PIANO_XY

    def W(u, v, z):
        return (ox + u, oy + v, F + z)

    outline = [(0.15, -0.75), (0.55, -0.75), (0.85, -0.70), (1.10, -0.56), (1.32, -0.34), (1.50, -0.14), (1.75, 0.04),
               (2.02, 0.18), (2.17, 0.35), (2.20, 0.55), (2.12, 0.70), (1.95, 0.75), (0.15, 0.75)]
    if LOD == "mob":
        outline = [(0.15, -0.75), (0.85, -0.70), (1.32, -0.34), (1.75, 0.04), (2.17, 0.35), (2.12, 0.70), (0.15, 0.75)]
    inner = _inset(outline, 0.055)
    n = len(outline)
    out = []
    # 外壳一圈
    vs, fs = [], []
    for (u, v), (iu, iv) in zip(outline, inner):
        vs += [W(u, v, 0.66), W(u, v, 0.99), W(iu, iv, 0.99), W(iu, iv, 0.66)]
    for i in range(n - 1):
        a, b = 4 * i, 4 * (i + 1)
        fs += [(a, b, b + 1, a + 1), (a + 1, b + 1, b + 2, a + 2), (a + 2, b + 2, b + 3, a + 3), (a + 3, b + 3, b, a)]
    e = 4 * (n - 1)
    fs += [(0, 1, 2, 3), (e, e + 3, e + 2, e + 1)]
    rim = raw("琴壳", vs, fs, "白漆钢琴")
    if LOD == "hi":
        kit.bevel(rim, 0.012, 3)
    out.append(rim)
    out.append(raw("底板", [W(u, v, 0.665) for u, v in outline], [tuple(range(n))], "白漆钢琴"))
    sb = [(max(u, 0.42), v) for u, v in inner]
    out.append(raw("音板", [W(u, v, 0.86) for u, v in sb], [tuple(range(n))], "云杉板"))
    # 金色铁骨
    fr = [(max(u, 0.46), v) for u, v in _inset(outline, 0.085)]
    out.append(tube("铁骨圈", [W(u, v, 0.892) for u, v in fr] + [W(fr[0][0], fr[0][1], 0.892)], 0.017, "黄铜", seg(10, 5, 4)))
    out.append(rbox("铁骨前板", (0.1, 1.3, 0.03), W(0.47, 0.0, 0.865), "黄铜"))

    def u_end(v):
        best = 0.5
        for i in range(n):
            (u1, v1), (u2, v2) = inner[i], inner[(i + 1) % n]
            if (v1 > v) != (v2 > v):
                best = max(best, u1 + (u2 - u1) * (v - v1) / (v2 - v1))
        return best

    if LOD != "mob":
        for v in (-0.35, 0.05, 0.4):
            out.append(tube("铁骨梁", [W(0.5, v * 0.6, 0.9), W(u_end(v) - 0.08, v, 0.9)], 0.012, "黄铜", seg(8, 4)))
        ns = seg(58, 30)
        for i in range(ns):
            v = -0.66 + 1.32 * i / (ns - 1)
            L = u_end(v) - 0.09 - 0.5
            if L > 0.05:
                out.append(kit.box((L, 0.0016, 0.0016), W(0.5 + L / 2, v, 0.917), None, PAL["琴弦钢"], "弦"))
    # 键盘
    out.append(rbox("键床", (0.165, 1.5, 0.055), W(0.075, 0.0, 0.66), "白漆钢琴", 0.008))
    for v in (-0.695, 0.695):
        out.append(rbox("琴键侧木", (0.19, 0.11, 0.15), W(0.075, v, 0.66), "白漆钢琴", 0.02))
    out.append(rbox("键后红毡", (0.008, 1.26, 0.016), W(0.158, 0.0, 0.736), "红毡", 0))
    out.append(rbox("键盖立板", (0.028, 1.28, 0.11), W(0.182, 0.0, 0.72), "白漆钢琴", 0.008))
    out.append(rbox("前板顶", (0.2, 1.38, 0.018), W(0.27, 0.0, 0.972), "白漆钢琴", 0.005))
    kw = 1.224 / 52
    notes = "ABCDEFG"
    if LOD == "mob":
        out.append(rbox("白键", (0.15, 1.224, 0.02), W(0.075, 0.0, 0.718), "象牙键", 0))
    for i in range(52):
        v = 0.612 - (i + 0.5) * kw          # 低音在弹琴人左手边（+v）
        if LOD != "mob":
            out.append(rbox("白键", (0.15, kw - 0.0016, 0.022), W(0.074, v, 0.718), "象牙键", 0.0018))
        if i < 51 and notes[i % 7] in "ACDFG":
            out.append(rbox("黑键", (0.095, 0.0125, 0.016), W(0.101, v - kw / 2, 0.738), "黑键", 0.0025))
    # 开着的琴盖（沿直边铰接，向曲边抬起）
    ang = math.radians(34)
    lid = [(max(u, 0.52), v) for u, v in outline]

    def L(u, v, t):
        d = 0.75 - v
        return W(u, 0.75 - d * math.cos(ang) + t * math.sin(ang), 0.995 + d * math.sin(ang) + t * math.cos(ang))

    vs = [L(u, v, 0.0) for u, v in lid] + [L(u, v, 0.022) for u, v in lid]
    fs = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        fs.append((i, j, j + n, i + n))
    lo = raw("琴盖", vs, fs, "白漆钢琴")
    if LOD == "hi":
        kit.bevel(lo, 0.006, 2)
    out.append(lo)
    out.append(tube("支杆", [W(1.12, -0.50, 0.99), L(1.12, -0.36, 0.0)], 0.011, "黄铜", seg(10, 5, 4)))
    # 三条车旋腿 + 铜轮
    prof = [(0, 0.05), (0.03, 0.05), (0.036, 0.09), (0.026, 0.13), (0.045, 0.47), (0.062, 0.56), (0.05, 0.6),
            (0.075, 0.625), (0.08, 0.665), (0, 0.665)]
    if LOD == "mob":
        prof = [(0, 0.05), (0.03, 0.05), (0.06, 0.56), (0.075, 0.665), (0, 0.665)]
    for (u, v) in ((0.27, 0.64), (0.27, -0.64), (1.83, 0.45)):
        out.append(kit.lathe(prof, seg(24, 10, 6), W(u, v, 0), None, PAL["白漆钢琴"], "琴腿"))
        out.append(kit.cylinder(0.028, 0.03, W(u - 0.014, v, 0.028), (0, 90, 0), PAL["黄铜"], "脚轮", segments=seg(16, 8, 6)))
        out.append(kit.cylinder(0.012, 0.03, W(u, v, 0.03), None, PAL["黄铜"], "脚轮叉", segments=seg(10, 6, 4)))
    # 踏板架和三个踏板
    for v in (-0.075, 0.075):
        out.append(tube("踏板柱", [W(0.45, v, 0.67), W(0.45, v * 1.5, 0.4), W(0.45, v, 0.14)], 0.018, "白漆钢琴", seg(10, 5, 4)))
    out.append(rbox("踏板盒", (0.09, 0.3, 0.07), W(0.45, 0.0, 0.075), "白漆钢琴", 0.012))
    for v in (-0.075, 0.0, 0.075):
        out.append(rbox("踏板", (0.1, 0.028, 0.012), W(0.37, v, 0.092), "黄铜", 0.004))
    return out


def _music_desk():
    ox, oy = PIANO_XY

    def W(u, v, z):
        return (ox + u, oy + v, F + z)

    out = prism("谱架板", [W(0.30, 0.36, 0.992), W(0.30, -0.36, 0.992), W(0.385, -0.36, 1.31), W(0.385, 0.36, 1.31)],
                (-0.016, 0, 0.0043), "白漆钢琴")
    out.append(rbox("谱架托条", (0.035, 0.74, 0.018), W(0.29, 0.0, 0.985), "黄铜", 0.004))
    return out


def piano_and_bench(r):
    ox, oy = PIANO_XY
    pno = built("F2L_白色三角钢琴", _piano_parts, r, "白色三角钢琴", clickable=True, collide=True, asset="piano_grand")
    built("F2L_琴谱架", _music_desk, r, "钢琴谱架")
    sheet = aquad("翻开的琴谱页", "琴谱", (ox + 0.296, oy + 0.29, F + 1.012), (0, -0.58, 0), (0.075, 0, 0.282),
                  nu=seg(12, 6), bow=(-0.006, 0, 0))
    sheet.name = "F2L_翻开的琴谱"
    tg(sheet, r, "翻开的琴谱", clickable=True)
    NODEC.add(sheet.name)
    # 旧节点：两页纸和谱线（垫在图后面，名字留着）
    for k, dy in enumerate((-0.14, 0.14)):
        pg = kit.box((0.003, 0.27, 0.27), (ox + 0.306, oy + dy, F + 1.016), (0, 15, 0), PAL["纸白"], "F2L_钢琴上琴谱_%d" % k,
                     anchor="bottom")
        tg(pg, r, "打开的琴谱")
    ln = [(ox + 0.33, oy + (-0.14 if k == 0 else 0.14), F + 1.06 + 0.04 * j, 0.002, 0.2, 0.003, 0)
          for k in range(2) for j in range(5)]
    tg(cuboids("F2L_琴谱五线谱", ln, PAL["黑键"]), r, "琴谱上的谱线")

    # 琴凳：白框车腿、深绿绒扣面
    def bench():
        bx, by = ox - 0.42, oy
        out = []
        prof = [(0, 0), (0.016, 0), (0.02, 0.03), (0.03, 0.34), (0.036, 0.38), (0.036, 0.41), (0, 0.41)]
        for dx in (-0.14, 0.14):
            for dy in (-0.33, 0.33):
                out.append(kit.lathe(prof, seg(16, 8, 5), (bx + dx, by + dy, F), None, PAL["白漆钢琴"], "凳腿"))
        out.append(rbox("凳框", (0.36, 0.76, 0.07), (bx, by, F + 0.41), "白漆钢琴", 0.012))
        NU, NV = seg(18, 8, 2), seg(36, 16, 2)
        vs, fs = [], []
        for i in range(NU + 1):
            for j in range(NV + 1):
                u, v = i / NU, j / NV
                edge = (math.sin(math.pi * min(0.98, max(0.02, u))) * math.sin(math.pi * min(0.98, max(0.02, v)))) ** 0.25
                dim = 0.0
                if LOD == "hi":
                    for bu in (0.3, 0.7):
                        for bv in (0.2, 0.4, 0.6, 0.8):
                            d2 = ((u - bu) * 0.36) ** 2 + ((v - bv) * 0.76) ** 2
                            dim = max(dim, 0.022 * math.exp(-d2 / 0.0012))
                vs.append((bx - 0.175 + 0.35 * u, by - 0.37 + 0.74 * v, F + 0.48 + 0.055 * edge - dim))
        for i in range(NU):
            for j in range(NV):
                a = i * (NV + 1) + j
                fs.append((a, a + NV + 1, a + NV + 2, a + 1))
        out.append(raw("凳面", vs, fs, "深绒", smooth=True))
        if LOD == "hi":
            for bu in (0.3, 0.7):
                for bv in (0.2, 0.4, 0.6, 0.8):
                    out.append(kit.lathe([(0.011, 0), (0.007, 0.006), (0, 0.008)], 12,
                                         (bx - 0.175 + 0.35 * bu, by - 0.37 + 0.74 * bv, F + 0.513), None, PAL["黄铜"], "扣"))
        return out

    built("F2L_琴凳", bench, r, "琴凳", collide=True, asset="piano_stool")

    # 琴灯、节拍器、摞着的琴谱、地上掉的谱页
    def lamp():
        lx, ly = ox + 0.40, oy - 0.56
        out = [kit.cylinder(0.065, 0.018, (lx, ly, F + 0.99), None, PAL["黄铜"], "灯座", segments=seg(24, 10, 6)),
               tube("灯颈", [(lx, ly, F + 1.0), (lx, ly, F + 1.24), (lx - 0.03, ly + 0.06, F + 1.34),
                            (lx - 0.08, ly + 0.14, F + 1.36)], 0.008, "黄铜", seg(10, 5, 4)),
               kit.cylinder(0.035, 0.26, (lx - 0.10, ly + 0.08, F + 1.355), (-90, 0, 0), PAL["黄铜"], "灯罩",
                            segments=seg(20, 10, 6))]
        return out

    built("F2L_钢琴琴灯", lamp, r, "黄铜琴灯")
    kit.light("point", (ox + 0.28, oy - 0.42, F + 1.30), 8, 2700, size=0.03, name="F2L_琴灯光", room=r)

    def metro():
        mx, my = ox + 0.36, oy + 0.56
        z = F + 0.99
        b, t, h = 0.06, 0.018, 0.23
        vs = [(mx - b, my - b, z), (mx + b, my - b, z), (mx + b, my + b, z), (mx - b, my + b, z),
              (mx - t, my - t, z + h), (mx + t, my - t, z + h), (mx + t, my + t, z + h), (mx - t, my + t, z + h)]
        fs = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        body = raw("节拍器身", vs, fs, "胡桃木")
        if LOD == "hi":
            kit.bevel(body, 0.004, 2)
        out = [body]
        out.append(tube("摆杆", [(mx - 0.052, my, z + 0.045), (mx - 0.034, my + 0.045, z + 0.215)], 0.0028, "不锈钢", seg(8, 4, 4)))
        out.append(kit.box((0.012, 0.026, 0.02), (mx - 0.043, my + 0.023, z + 0.133), None, PAL["黄铜"], "摆锤"))
        out.append(kit.box((0.004, 0.05, 0.12), (mx - 0.047, my, z + 0.1), (0, 10, 0), PAL["黄铜"], "刻度牌"))
        return out

    built("F2L_节拍器", metro, r, "节拍器", clickable=True)
    stack = [(ox + 0.24 + 0.012 * k, oy + 0.3, F + 0.996 + 0.012 * k, 0.2, 0.26, 0.012, 8 * k - 6) for k in range(3)]
    for k, b in enumerate(stack):
        o = kit.box((b[3], b[4], b[5]), (b[0], b[1], b[2]), b[6], PAL["书%d" % (k * 2 + 1)], "F2L_细_琴上谱本_%d" % k)
        tg(o, r, "琴谱本")
    for k, (x, y, a) in enumerate(((ox - 0.75, oy + 0.62, 24), (ox - 0.38, oy - 0.68, -37))):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        U, V = Vector((c * 0.3, s * 0.3, 0)), Vector((-s * 0.21, c * 0.21, 0))
        o = aquad("掉在地上的谱页", "琴谱小", Vector((x, y, F + 0.012 + 0.001 * k)) - U / 2 - V / 2, U, V)
        o.name = "F2L_细_地上谱页_%d" % k
        tg(o, r, "掉在地上的谱页")


# ------------------------------------------------------------------ 墙上的乐器（西墙）
def _wall(a, b, n, xw, y0):
    return (xw + n, y0 + a, F + b)


def _outline(half, xw, yc, zb, n, sc=1.0):
    """half = [(高, 半宽)] 从下到上，镜像成一圈。"""
    pts = [(h * sc, w * sc) for h, w in half]
    right = [_wall(w, h, n, xw, yc)[:2] + (F + zb + h,) for h, w in pts]
    left = [(xw + n, yc - w, F + zb + h) for h, w in reversed(pts[1:-1])]
    return right + left


VIOLIN = [(0.0, 0.0), (0.008, 0.05), (0.03, 0.088), (0.07, 0.105), (0.11, 0.1), (0.135, 0.085), (0.147, 0.064),
          (0.17, 0.056), (0.2, 0.056), (0.224, 0.064), (0.237, 0.083), (0.255, 0.079), (0.285, 0.084), (0.315, 0.077),
          (0.34, 0.056), (0.355, 0.028), (0.36, 0.0)]
GUITAR = [(0.0, 0.0), (0.012, 0.09), (0.045, 0.155), (0.11, 0.188), (0.18, 0.175), (0.245, 0.125), (0.285, 0.118),
          (0.33, 0.135), (0.385, 0.142), (0.44, 0.125), (0.475, 0.08), (0.49, 0.0)]


def violin(xw, yc, zb, sc=1.0):
    def fn():
        n0 = 0.11
        half = VIOLIN if LOD != "mob" else VIOLIN[::2]
        out = prism("琴身", _outline(half, xw, yc, zb, n0, sc), (0.04 * sc, 0, 0), "琴漆深", "提琴木")
        top = zb + 0.36 * sc

        def bx(w, h, d, a, b, n, m):
            return kit.box((d, w * sc, h * sc), (xw + n, yc + a * sc, F + zb + b * sc), None, PAL[m], "件", anchor="bottom")

        out.append(bx(0.028, 0.15, 0.022, 0, 0.345, n0 - 0.006, "琴漆深"))       # 琴颈
        out.append(bx(0.03, 0.27, 0.01, 0, 0.19, n0 + 0.016, "乌木"))           # 指板
        out.append(bx(0.022, 0.07, 0.024, 0, 0.49, n0 - 0.01, "琴漆深"))         # 弦轴箱
        out.append(kit.cylinder(0.022 * sc, 0.03 * sc, (xw + n0 + 0.004, yc + 0.015 * sc, F + zb + 0.575 * sc), (90, 0, 0),
                                PAL["琴漆深"], "琴头卷", segments=seg(20, 10, 6)))
        for k, (a, b) in enumerate(((-0.028, 0.505), (0.028, 0.522), (-0.028, 0.54), (0.028, 0.557))):
            out.append(bx(0.034, 0.008, 0.008, a, b - 0.004, n0, "乌木"))
        out.append(bx(0.05, 0.012, 0.022, 0, 0.14, n0, "云杉板"))              # 琴马
        out.append(bx(0.034, 0.085, 0.006, 0, 0.035, n0 + 0.012, "乌木"))       # 系弦板
        if LOD != "mob":
            for a in (-0.01, -0.0033, 0.0033, 0.01):
                out.append(bx(0.0012, 0.4, 0.0012, a, 0.1, n0 + 0.029, "琴弦钢"))
            for sg in (-1, 1):
                pts = [(xw + n0 + 0.003, yc + sg * (0.052 + 0.009 * math.sin(t * math.pi * 2)) * sc,
                        F + zb + (0.1 + 0.085 * t) * sc) for t in [i / 8 for i in range(9)]]
                out.append(tube("f孔", pts, 0.0032 * sc, "乌木", seg(6, 3)))
        out.append(kit.box((0.085, 0.012, 0.014), (xw + 0.045, yc, F + top + 0.1 * sc), None, PAL["黄铜"], "挂钩"))
        return out
    return fn


def guitar(xw, yc, zb, sc=1.0):
    def fn():
        n0 = 0.135
        half = GUITAR if LOD != "mob" else GUITAR[::2] + [GUITAR[-1]]
        out = prism("琴身", _outline(half, xw, yc, zb, n0, sc), (0.085 * sc, 0, 0), "胡桃木", "吉他面")

        def bx(w, h, d, a, b, n, m):
            return kit.box((d, w * sc, h * sc), (xw + n, yc + a * sc, F + zb + b * sc), None, PAL[m], "件", anchor="bottom")

        hole = (xw + n0 + 0.002, yc, F + zb + 0.31 * sc)
        out.append(kit.cylinder(0.058 * sc, 0.002, hole, (0, 90, 0), PAL["黄铜"], "音孔圈", segments=seg(36, 14, 8)))
        out.append(kit.cylinder(0.047 * sc, 0.003, hole, (0, 90, 0), PAL["乌木"], "音孔", segments=seg(36, 14, 8)))
        out.append(bx(0.12, 0.024, 0.012, 0, 0.12, n0, "乌木"))
        out.append(bx(0.056, 0.36, 0.022, 0, 0.47, n0 - 0.012, "胡桃木"))
        out.append(bx(0.05, 0.47, 0.008, 0, 0.36, n0 + 0.01, "乌木"))
        out.append(bx(0.085, 0.15, 0.02, 0, 0.83, n0 - 0.018, "胡桃木"))
        for k in range(3):
            for sg in (-1, 1):
                out.append(bx(0.022, 0.018, 0.012, sg * 0.05, 0.855 + 0.042 * k, n0 - 0.014, "不锈钢"))
        if LOD != "mob":
            for k in range(6):
                out.append(bx(0.0012, 0.76, 0.0012, -0.0175 + 0.007 * k, 0.13, n0 + 0.022, "琴弦钢"))
            for k in range(seg(14, 9)):
                out.append(bx(0.05, 0.003, 0.002, 0, 0.5 + 0.34 * (1 - 0.9 ** k) / (1 - 0.9 ** 14), n0 + 0.018, "不锈钢"))
        out.append(kit.box((0.1, 0.014, 0.016), (xw + 0.052, yc, F + zb + 0.82 * sc), None, PAL["黄铜"], "挂钩"))
        return out
    return fn


def french_horn(xw, yc, zc):
    def fn():
        n = seg(48, 24, 14)
        ring = lambda R, nn: [(xw + nn, yc + R * math.cos(2 * math.pi * i / n), F + zc + R * math.sin(2 * math.pi * i / n))
                              for i in range(n)]
        out = [tube("号管", ring(0.17, 0.075), 0.012, "黄铜", seg(12, 6, 4), True),
               tube("号管2", ring(0.14, 0.095), 0.011, "黄铜", seg(12, 5, 4), True)]
        if LOD != "mob":
            out.append(tube("号管3", ring(0.105, 0.06), 0.009, "黄铜", seg(10, 5), True))
        prof = [(0.013, 0), (0.018, 0.07), (0.03, 0.11), (0.055, 0.14), (0.1, 0.162), (0.128, 0.17), (0.122, 0.166),
                (0.05, 0.132), (0.012, 0.08)]
        out.append(kit.lathe(prof, seg(36, 16, 10), (xw + 0.06, yc + 0.08, F + zc - 0.11), (0, 100, 0), PAL["黄铜"], "喇叭口"))
        for k in range(3):
            y = yc - 0.05 + 0.042 * k
            out.append(kit.cylinder(0.017, 0.11, (xw + 0.1, y, F + zc - 0.035), None, PAL["黄铜"], "阀", segments=seg(14, 7, 5)))
            out.append(kit.cylinder(0.013, 0.012, (xw + 0.1, y, F + zc + 0.075), None, PAL["象牙键"], "阀帽", segments=seg(14, 7, 5)))
        out.append(tube("吹管", [(xw + 0.1, yc - 0.05, F + zc + 0.02), (xw + 0.1, yc - 0.17, F + zc + 0.09),
                               (xw + 0.09, yc - 0.25, F + zc + 0.17)], 0.008, "黄铜", seg(8, 5, 4)))
        out.append(kit.box((0.07, 0.014, 0.014), (xw + 0.036, yc, F + zc + 0.182), None, PAL["黄铜"], "挂钩"))
        return out
    return fn


def trumpet(xw, yc, zc):
    def fn():
        n = 0.075
        P_ = lambda a, b: (xw + n, yc + a, F + zc + b)
        out = [tube("主管", [P_(-0.27, 0.02), P_(0.1, 0.02)], 0.009, "黄铜", seg(12, 6, 4))]
        loop = [P_(-0.17, -0.055), P_(0.09, -0.055), P_(0.13, -0.036), P_(0.13, -0.018), P_(0.09, 0.0), P_(-0.17, 0.0),
                P_(-0.2, -0.018), P_(-0.2, -0.036)]
        out.append(tube("回管", loop, 0.0085, "黄铜", seg(10, 5, 4), True))
        prof = [(0.009, 0), (0.011, 0.07), (0.018, 0.13), (0.033, 0.165), (0.062, 0.188), (0.058, 0.184), (0.008, 0.11)]
        out.append(kit.lathe(prof, seg(32, 14, 8), P_(0.095, 0.02), (-90, 0, 0), PAL["黄铜"], "喇叭"))
        for k in range(3):
            a = -0.09 + 0.045 * k
            out.append(kit.cylinder(0.0155, 0.12, (xw + n + 0.012, yc + a, F + zc - 0.062), None, PAL["黄铜"], "活塞",
                                    segments=seg(14, 7, 5)))
            out.append(kit.cylinder(0.011, 0.014, (xw + n + 0.012, yc + a, F + zc + 0.07), None, PAL["象牙键"], "钮",
                                    segments=seg(12, 6, 5)))
        out.append(kit.cylinder(0.016, 0.02, P_(-0.29, 0.02), (-90, 0, 0), PAL["银管"], "号嘴", segments=seg(14, 8, 5)))
        out.append(kit.box((0.07, 0.014, 0.012), (xw + 0.036, yc - 0.13, F + zc - 0.072), None, PAL["黄铜"], "托钩"))
        out.append(kit.box((0.07, 0.014, 0.012), (xw + 0.036, yc + 0.07, F + zc - 0.072), None, PAL["黄铜"], "托钩"))
        return out
    return fn


def flute(xw, yc, zc):
    def fn():
        out = [kit.cylinder(0.0105, 0.66, (xw + 0.06, yc - 0.33, F + zc), (-90, 0, 0), PAL["银管"], "长笛管",
                            segments=seg(16, 8, 6))]
        if LOD != "mob":
            for k in range(11):
                out.append(kit.cylinder(0.011, 0.006, (xw + 0.068, yc - 0.16 + 0.037 * k, F + zc), (0, 90, 0), PAL["银管"],
                                        "键", segments=seg(12, 6)))
        for a in (-0.24, 0.24):
            out.append(kit.box((0.066, 0.016, 0.01), (xw + 0.034, yc + a, F + zc - 0.015), None, PAL["黄铜"], "托钩"))
        return out
    return fn


def tambourine(xw, yc, zc):
    def fn():
        n = seg(40, 18, 10)
        R = 0.14
        c = lambda i, rr, nn: (xw + nn, yc + rr * math.cos(2 * math.pi * i / n), F + zc + rr * math.sin(2 * math.pi * i / n))
        out = [tube("鼓圈", [c(i, R, 0.045) for i in range(n)], 0.018, "云杉板", seg(8, 5, 4), True)]
        out.append(raw("鼓面", [c(i, R - 0.006, 0.058) for i in range(n)], [tuple(range(n))], "鼓皮"))
        for k in range(8):
            a = 2 * math.pi * k / 8
            out.append(kit.cylinder(0.022, 0.008, (xw + 0.03, yc + 0.165 * math.cos(a), F + zc + 0.165 * math.sin(a)),
                                    (0, 90, 0), PAL["黄铜"], "铃片", segments=seg(14, 7, 5)))
        out.append(kit.box((0.05, 0.014, 0.014), (xw + 0.028, yc, F + zc + 0.158), None, PAL["黄铜"], "挂钩"))
        return out
    return fn


def instrument_wall(r, xw):
    xw = xw + 0.05      # 软墙板前面
    built("F2L_墙上吉他", guitar(xw, 1.55, 1.18), r, "墙上的吉他", clickable=True)
    built("F2L_墙上小提琴", violin(xw, 3.22, 1.45, 1.25), r, "墙上的小提琴", clickable=True)
    built("F2L_墙上儿童提琴", violin(xw, 3.75, 1.5, 0.92), r, "孩子的小号小提琴", clickable=True)
    built("F2L_墙上尤克里里", guitar(xw, 4.2, 1.44, 0.62), r, "墙上的尤克里里", clickable=True)
    built("F2L_墙上圆号", french_horn(xw, 4.82, 1.9), r, "墙上的圆号", clickable=True)
    built("F2L_墙上长笛", flute(xw, 3.45, 2.55), r, "墙上的长笛")
    built("F2L_墙上小号", trumpet(xw, 4.72, 2.42), r, "墙上的小号", clickable=True)
    built("F2L_墙上铃鼓", tambourine(xw, 6.15, 1.85), r, "墙上的铃鼓")

    def bow():
        return [tube("弓杆", [(xw + 0.075, 2.95, F + 1.42), (xw + 0.075, 2.92, F + 1.78), (xw + 0.075, 2.95, F + 2.14)],
                     0.004, "胡桃木", seg(8, 4, 4)),
                tube("弓毛", [(xw + 0.075, 2.975, F + 1.45), (xw + 0.075, 2.975, F + 2.12)], 0.0022, "纸白", seg(6, 3, 3)),
                kit.box((0.02, 0.04, 0.05), (xw + 0.075, 2.962, F + 1.44), None, PAL["乌木"], "弓根"),
                kit.box((0.085, 0.012, 0.012), (xw + 0.04, 2.93, F + 2.0), None, PAL["黄铜"], "挂钩")]

    built("F2L_墙上琴弓", bow, r, "琴弓")

    # 地上打开的小提琴盒（提琴盒外形，红绒里子，盖子斜立着）
    def case():
        cx, cy = xw + 0.24, 5.3
        half = [(-0.40, 0.10), (-0.34, 0.135), (-0.18, 0.14), (-0.02, 0.105), (0.12, 0.11), (0.28, 0.085), (0.38, 0.065), (0.41, 0.03)]
        ring = [(w, a) for a, w in half] + [(-w, a) for a, w in reversed(half)]

        def poly(sc):
            return [(cx + w * sc, cy + a * (0.985 if sc < 1 else 1.0)) for w, a in ring]

        out = [kit.extrude_polygon(poly(1.0), F, F + 0.028, PAL["乌木"], "盒底")]
        vs, fs = [], []
        n = len(ring)
        for (x, y), (xi, yi) in zip(poly(1.0), poly(0.86)):
            vs += [(x, y, F + 0.028), (x, y, F + 0.085), (xi, yi, F + 0.085), (xi, yi, F + 0.04)]
        for i in range(n):
            a, b = 4 * i, 4 * ((i + 1) % n)
            fs += [(a, b, b + 1, a + 1), (a + 1, b + 1, b + 2, a + 2), (a + 2, b + 2, b + 3, a + 3)]
        out.append(raw("盒帮", vs, fs, "皮革黑"))
        out.append(raw("绒里", [(x, y, F + 0.041) for x, y in poly(0.87)], [tuple(range(n))], "红毡"))
        hx, ang = cx - 0.15, math.radians(105)
        for sc, off, m in ((1.0, 0.0, "皮革黑"), (0.86, 0.012, "红毡")):
            pts = []
            for w, a in ring:
                d = 0.14 + w * sc
                pts.append((hx + d * math.cos(ang) + off, cy + a * sc, F + 0.085 + d * math.sin(ang)))
            f = raw("盒盖", pts, [tuple(range(n))], m)
            if f.data.polygons[0].normal.x < 0:
                f.data.flip_normals()
            out.append(f)
        out.append(tube("备弓", [(cx + 0.06, cy - 0.34, F + 0.05), (cx + 0.07, cy + 0.33, F + 0.05)], 0.004, "胡桃木", seg(8, 4, 4)))
        out.append(rbox("松香", (0.05, 0.07, 0.025), (cx - 0.02, cy + 0.26, F + 0.042), "云杉板", 0.006))
        for a in (-0.2, 0.2):
            out.append(kit.box((0.012, 0.05, 0.02), (hx - 0.004, cy + a, F + 0.08), None, PAL["黄铜"], "铰链"))
        return out

    built("F2L_打开的琴盒", case, r, "打开的提琴盒")


# ------------------------------------------------------------------ 软墙板、厚窗帘、地毯
def soft_wall(r, z0, z1, pw, mat, name, depth=0.048, skip=None, margin=0.14):
    def fn():
        out = []
        vs, fs = [], []
        N = seg(9, 4, 1)
        for fn_, a, b, n, nowall, gl in FACES[r][1]:
            if nowall:
                continue
            pa, pb, L, rot, t, ops = face_ops(r, a, b, n)
            extra = skip(pa, t, n, L) if skip else []
            iv = free_intervals(L, ops, margin, cond=lambda q: q[4] < z1 - F, extra=extra)
            for s0, s1 in iv:
                s0, s1 = max(s0, 0.06), min(s1, L - 0.06)
                if s1 - s0 < 0.18:
                    continue
                nc = max(1, int(round((s1 - s0) / pw)))
                w = (s1 - s0) / nc
                nr = 2
                hh = (z1 - z0) / nr
                for i in range(nc):
                    for j in range(nr):
                        base = len(vs)
                        for iy in range(N + 1):
                            for ix in range(N + 1):
                                u, v = ix / N, iy / N
                                if LOD == "mob":
                                    d = depth * 0.7
                                else:
                                    d = depth * (max(0.0, math.sin(math.pi * u)) * max(0.0, math.sin(math.pi * v))) ** 0.28
                                q = P(pa, t, n, s0 + i * w + 0.006 + u * (w - 0.012), FT + 0.006 + d)
                                vs.append((q[0], q[1], z0 + j * hh + 0.006 + v * (hh - 0.012)))
                        for iy in range(N):
                            for ix in range(N):
                                k = base + iy * (N + 1) + ix
                                fs.append((k, k + 1, k + N + 2, k + N + 1))
                if LOD != "mob":
                    for zz in (z0 - 0.012, z1 + 0.012):
                        q = P(pa, t, n, (s0 + s1) / 2, FT + 0.025)
                        yaw = math.degrees(math.atan2(t[1], t[0]))
                        out.append(kit.box((s1 - s0 + 0.02, 0.05, 0.035), (q[0], q[1], zz), yaw, PAL["胡桃木"], "压条"))
        o = raw("软包", vs, fs, mat, smooth=True)
        # 面朝屋里
        o.data.update()
        cx, cy = room_center(r)
        p0 = o.data.polygons[0]
        if (Vector((cx, cy, p0.center.z)) - p0.center).dot(p0.normal) < 0:
            o.data.flip_normals()
        return [o] + out

    j = built(name, fn, r, "软墙板（绒布软包）", role="wall_mounted")
    return j


def curtains(r, oid, m, label):      # noqa: F811  覆盖旧版：厚褶帘 + 帘头 + 系带
    for fn_, a, b, n, nowall, gl in FACES[r][1]:
        if nowall:
            continue
        pa, pb, L, rot, t, ops = face_ops(r, a, b, n)
        for (o_id, s, w, h, sl, sh, o, cl) in ops:
            if o_id != oid:
                continue
            top = min(F + sl + h + 0.2, C - 0.1)
            off = FT + 0.14
            q = P(pa, t, n, s, off)
            rod = kit.cylinder(0.018, w + 1.1, (q[0] - t[0] * (w / 2 + 0.55), q[1] - t[1] * (w / 2 + 0.55), top),
                               (0, 90, rot), PAL["黄铜"], "F2L_帘杆_" + oid, segments=seg(16, 8, 6))
            tg(rod, r, "窗帘杆", role="wall_mounted")
            pw = 0.52
            nx, nz = seg(56, 20, 8), seg(36, 10, 4)
            for sg in (-1, 1):
                sc = s + sg * (w / 2 + pw / 2 - 0.1)
                outer = sc + sg * pw / 2
                vs, fs = [], []
                for k in range(nz + 1):
                    z = F + 0.012 + (top - 0.04 - F - 0.012) * k / nz
                    zr = z - F
                    pinch = 1.0 - 0.56 * math.exp(-((zr - 1.15) / 0.38) ** 2)
                    pud = 1.0 + 0.1 * math.exp(-((zr - 0.0) / 0.18) ** 2)
                    for i in range(nx + 1):
                        u = i / nx
                        ss = outer - sg * pw * pinch * pud * (1 - u)
                        amp = 0.052 * (0.65 + 0.35 * pinch)
                        wave = amp * math.sin(u * math.pi * 11) + 0.012 * math.sin(u * 23 + zr * 3)
                        pt = P(pa, t, n, ss, off + wave)
                        vs.append((pt[0], pt[1], z))
                for k in range(nz):
                    for i in range(nx):
                        v0 = k * (nx + 1) + i
                        fs.append((v0, v0 + 1, v0 + nx + 2, v0 + nx + 1))
                cu = mk_mesh("F2L_窗帘_%s_%d" % (oid, sg), vs, fs, m, smooth=True)
                tg(cu, r, label, role="wall_mounted")
                NODEC.add(cu.name)
                tie = [P(pa, t, n, outer - sg * pw * 0.44 * u, off + 0.075 * math.sin(math.pi * u)) for u in
                       [i / 8 for i in range(9)]]
                tb = tube("F2L_帘系带_%s_%d" % (oid, sg), [(p[0], p[1], F + 1.15 - 0.05 * math.sin(math.pi * i / 8))
                                                          for i, p in enumerate(tie)], 0.016, "黄铜", seg(10, 5, 4))
                tg(tb, r, "窗帘系带", role="wall_mounted")
            # 帘头：一排垂弧
            vw = w + 1.06
            ns = seg(66, 30, 10)
            vs, fs = [], []
            for i in range(ns + 1):
                u = i / ns
                ss = s - vw / 2 + vw * u
                sag = 0.24 + 0.14 * abs(math.sin(u * math.pi * 3))
                wave = 0.028 * math.sin(u * math.pi * 30)
                p0 = P(pa, t, n, ss, off + 0.085)
                p1 = P(pa, t, n, ss, off + 0.085 + wave)
                vs.append((p0[0], p0[1], top + 0.05))
                vs.append((p1[0], p1[1], top + 0.05 - sag))
            for i in range(ns):
                fs.append((2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1))
            va = mk_mesh("F2L_帘头_%s" % oid, vs, fs, m, smooth=True)
            tg(va, r, "窗帘帘头", role="wall_mounted")
            NODEC.add(va.name)


def rug(name, key, cx, cy, sx, sy, room, label, z=None):
    z = F + 0.008 if z is None else z
    o = aquad(name, key, (cx - sx / 2, cy - sy / 2, z), (sx, 0, 0), (0, sy, 0), nu=2, nv=2)
    o.name = name
    tg(o, room, label, role="floor")
    NODEC.add(o.name)
    NOMERGE.add(o.name)
    # 流苏
    if LOD != "mob":
        nf = seg(90, 14)
        fr = []
        for i in range(nf):
            y = cy - sy / 2 + sy * (i + 0.5) / nf
            for sg in (-1, 1):
                fr.append((cx + sg * (sx / 2 + 0.035), y, z - 0.004, 0.07, sy / nf * 0.5, 0.003, 0))
        o2 = cuboids("F2L_法式地毯花边" if key == "地毯_琴" else "F2L_细_流苏_" + key, fr, PAL["地毯米"])
        tg(o2, room, "地毯花边" if key == "地毯_琴" else "地毯流苏", role="floor")
        NODEC.add(o2.name)
        NOMERGE.add(o2.name)
        if LOD == "web":
            me = bpy.data.meshes.new(o2.name + "_手机件")
            t = cuboids("F2L_临时花边", [(cx + sg * (sx / 2 + 0.035), cy, z - 0.004, 0.07, sy, 0.003, 0) for sg in (-1, 1)],
                        PAL["地毯米"])
            me = t.data
            bpy.data.objects.remove(t, do_unlink=True)
            me.use_fake_user = True
            LITE[o2.name] = me
    return o


def lived_in_corner(r):
    """沙发上搭着毯子、摊开的书、边几上的杯子和咬过的饼干。"""
    sx, sy = -11.35, 3.75

    def blanket():
        NX, NY = seg(24, 14, 4), seg(26, 14, 5)
        prof = [(-0.04, 0.556), (0.10, 0.566), (0.22, 0.566), (0.298, 0.556), (0.325, 0.515), (0.335, 0.40),
                (0.338, 0.27), (0.345, 0.14)]
        vs, fs, hem = [], [], []
        for i in range(NY + 1):
            tt = i / NY * (len(prof) - 1)
            k = min(int(tt), len(prof) - 2)
            f = tt - k
            y = prof[k][0] + (prof[k + 1][0] - prof[k][0]) * f
            z = prof[k][1] + (prof[k + 1][1] - prof[k][1]) * f
            hang = max(0.0, min(1.0, (tt - 3.0) / 3.0))
            for j in range(NX + 1):
                v = j / NX
                fold = math.sin(v * math.pi * 5 + tt * 0.35)
                x = sx + 0.07 + 0.52 * v + 0.05 * hang * (0.5 - v) + 0.02 * math.sin(tt * 1.3 + v * 4)
                zz = z + (1 - hang) * 0.011 * abs(fold) + (0.06 * math.sin(v * 4.2 + 0.6) * (i / NY) ** 6)
                yy = sy + y + hang * 0.028 * fold + (1 - hang) * 0.03 * math.sin(v * 3.1) * (1 - i / NY)
                vs.append((x, yy, F + zz))
                if i == NY and j % 2 == 0:
                    hem.append((x, yy, F + zz - 0.03, 0.006, 0.004, 0.06, 0))
        for i in range(NY):
            for j in range(NX):
                a = i * (NX + 1) + j
                fs.append((a, a + NX + 1, a + NX + 2, a + 1))
        out = [raw("毯", vs, fs, "毯子芥黄", smooth=True)]
        if LOD != "mob":
            out.append(cuboids("穗", hem, PAL["毯子芥黄"]))
        return out

    built("F2L_搭着的毯子", blanket, r, "搭着的毯子")
    book = aquad("摊开的书", "琴谱小", (sx + 0.12, sy + 0.02, F + 0.552), (-0.34, 0, 0), (0, 0.24, 0), nu=seg(8, 4),
                 bow=(0, 0, 0.012))
    book.name = "F2L_沙发上摊开的书"
    tg(book, r, "摊开的琴书")

    def table():
        tx, ty = sx - 1.05, sy + 0.05
        out = [kit.cylinder(0.22, 0.025, (tx, ty, F + 0.55), None, PAL["胡桃木"], "桌面", segments=seg(40, 40, 36)),
               kit.lathe([(0, 0), (0.14, 0), (0.13, 0.025), (0.025, 0.06), (0.022, 0.5), (0.05, 0.55), (0, 0.55)],
                         seg(20, 10, 6), (tx, ty, F), None, PAL["胡桃木"], "桌腿"),
               kit.lathe([(0, 0), (0.035, 0), (0.042, 0.085), (0.036, 0.085), (0.031, 0.012), (0, 0.012)], seg(24, 10, 6),
                         (tx + 0.05, ty - 0.04, F + 0.575), None, PAL["陶瓷白"], "杯"),
               kit.cylinder(0.085, 0.01, (tx - 0.07, ty + 0.05, F + 0.575), None, PAL["陶瓷白"], "碟",
                            segments=seg(28, 12, 6))]
        cook = [(tx - 0.07 + 0.042 * math.cos(a), ty + 0.05 + 0.042 * math.sin(a)) for a in
                [math.radians(d) for d in (40, 80, 120, 160, 200, 240, 280, 320, 340, 345, 5, 15)]]
        cook[9] = (tx - 0.052, ty + 0.047)
        out.append(kit.extrude_polygon(cook, F + 0.585, F + 0.597, PAL["饼干"], "饼干"))
        return out

    built("F2L_边几和茶点", table, r, "边几上的杯子和咬过一口的饼干")


# ------------------------------------------------------------------ 琴房
def piano_room():      # noqa: F811
    r = "F2_PIANO"
    x0, y0, x1, y1 = IB[r]
    wainscots(r, h=1.0, panel_w=0.72, label="胡桃木护墙板", m=PAL["吸音护墙"])
    rx0, ry0, rx1, ry1 = ROOFLIGHT
    lin = []
    for (cx, cy, sx, sy) in (((rx0 + rx1) / 2, ry0 + 0.01, rx1 - rx0, 0.02), ((rx0 + rx1) / 2, ry1 - 0.01, rx1 - rx0, 0.02),
                             (rx0 + 0.01, (ry0 + ry1) / 2, 0.02, ry1 - ry0 - 0.04),
                             (rx1 - 0.01, (ry0 + ry1) / 2, 0.02, ry1 - ry0 - 0.04)):
        lin.append((cx, cy, C + 0.2, sx, sy, 0.4, 0))
    o = cuboids("F2L_采光井井壁", lin, PAL["吊顶白"])
    tg(o, r, "采光井井壁（2×4 m）", role="ceiling")
    rim = parts.crown([(rx0 - 0.0, ry0, C), (rx1, ry0, C), (rx1, ry1, C), (rx0, ry1, C), (rx0, ry0, C)],
                      center=(rx0 - 5, ry0 - 5), name="F2L_采光井口线脚", room=r)
    tg(rim, r, "采光井口线脚", role="ceiling")
    kit.light("spot", ((rx0 + rx1) / 2, (ry0 + ry1) / 2, 9.1), 900, 6200, size=1.2, spot_deg=70, blend=0.8,
              target=((rx0 + rx1) / 2, (ry0 + ry1) / 2, F), name="F2L_采光井天光", room=r)
    recol("路易丝绒", "#8E3B45", 0.85, sheen=0.5)
    piano_and_bench(r)
    # 听琴座
    pc = (-11.35, 7.5)
    for i, a in enumerate((-155, -132, -112, -68, -48, -25)):
        rr = 3.4
        x, y = pc[0] + rr * math.cos(math.radians(a)), pc[1] + rr * math.sin(math.radians(a))
        D("路易椅", (x, y, F), facing_rot(a + 180), r, "路易十六式听琴椅", collide=True, float_ok=False)
    sx_, sy_ = pc[0], pc[1] - 3.75
    D("长沙发", (sx_, sy_, F), facing_rot(90), r, "路易十六式小长沙发", collide=True, clickable=True, float_ok=False)
    rug("F2L_听琴区椭圆地毯", "地毯_听", pc[0], pc[1] - 3.05, 3.3, 2.2, r, "听琴区地毯")
    rug("F2L_钢琴下法式地毯", "地毯_琴", -11.55, 7.5, 3.7, 2.75, r, "钢琴下的手织地毯", z=F + 0.0095)
    lived_in_corner(r)
    D("绿植", (x0 + 0.45, y0 + 0.45, F), 0, r, "盆栽")
    st_ = place("side_table_tall_01", (x1 - 0.42, 4.0, F), 0, r, "高边几", collide=True)
    sb = world_bbox(st_)
    vz = sb[1][2] if sb else F + 0.7
    vs_ = place("vase_ceramic_03", (x1 - 0.42, 4.0, vz), 0, r, "陶瓷花瓶")
    vb = world_bbox(vs_)
    fl = place("shrub_hydrangea", (x1 - 0.42, 4.0, vz), 0, r, "绣球花（插在瓶里）")
    fb = world_bbox(fl)
    if vb and fb:
        s = 0.45 / max(fb[1][0] - fb[0][0], fb[1][1] - fb[0][1])
        fl.scale = tuple(c * s for c in fl.scale)
        bpy.context.view_layer.update()
        fb = world_bbox(fl)
        vh = vb[1][2] - vb[0][2]
        fl.location.x += (vb[0][0] + vb[1][0]) / 2 - (fb[0][0] + fb[1][0]) / 2
        fl.location.y += (vb[0][1] + vb[1][1]) / 2 - (fb[0][1] + fb[1][1]) / 2
        fl.location.z += (vb[1][2] - 0.3 * vh) - fb[0][2]
    kit.tag(fl, float_ok=True, x_note="花茎插在瓶口里，下面是空的瓶腔，悬空检查跳过")
    place("musicstand_1", (-13.3, 9.5, F), facing_rot(-75), r, "谱架")
    place("musicstand_2", (-9.4, 9.9, F), facing_rot(-105), r, "谱架")
    place("cello", (x1 - 0.35, y1 - 0.5, F), facing_rot(-135), r, "大提琴")
    place("harp", (x0 + 0.65, 7.45, F), facing_rot(0), r, "竖琴")
    music_cabinet(r, -15.45, -13.25, y1)
    for key, fn, xc, w in (("睡莲", "monet_water_lilies_1906.jpg", -11.75, 0.95),
                           ("日出印象", "monet_impression_sunrise.jpg", -9.75, 1.05)):
        oil_painting(r, key, fn, (xc, y1 - 0.06), -90.0, w, F + 1.5)

    def credenza():
        cx, cy = -10.75, y1 - 0.3
        out = [rbox("柜身", (1.9, 0.44, 0.6), (cx, cy, F + 0.14), "胡桃木", 0.012),
               rbox("柜面", (2.0, 0.5, 0.035), (cx, cy, F + 0.74), "胡桃木", 0.008)]
        for dx in (-0.9, 0.9):
            for dy in (-0.17, 0.17):
                out.append(kit.cylinder(0.025, 0.14, (cx + dx, cy + dy, F), None, PAL["黄铜"], "脚", segments=seg(12, 6, 4)))
        for k in range(4):
            out.append(rbox("柜门", (0.45, 0.012, 0.5), (cx - 0.7 + 0.466 * k, cy - 0.225, F + 0.19), "胡桃木", 0.01))
            out.append(rbox("拉手", (0.012, 0.02, 0.1), (cx - 0.7 + 0.466 * k + (0.17 if k % 2 == 0 else -0.17), cy - 0.24,
                                                     F + 0.42), "黄铜", 0.003))
        return out

    built("F2L_唱机柜", credenza, r, "唱机和唱片柜", clickable=True, collide=True)

    def no_cab(pa, t, n, L):
        if n[1] < -0.9:          # 北墙：乐谱柜那段不包软墙板
            a = (-15.5 - pa[0]) * t[0]
            b = (-13.2 - pa[0]) * t[0]
            return [(min(a, b), max(a, b))]
        return []

    soft_wall(r, F + 1.06, F + 2.42, 0.56, "绒墙", "F2L_软墙板_琴房", skip=no_cab)
    instrument_wall(r, x0)
    place("chandelier_01", (-11.5, 3.2, C), 0, r, "水晶吊灯", top=C)
    kit.light("point", (-11.5, 3.2, C - 1.0), 120, 2800, size=0.15, name="F2L_琴房吊灯光", room=r)
    medallion(-11.5, 3.2, r, 0.55)
    for y in (2.5, 5.5, 8.5):
        sconce((x0, y), 0, r).location.x += 0.05
    for y in (2.5, 5.5):
        sconce((x1, y), 180, r).location.x -= 0.05
    curtains(r, "OF2_118", PAL["帘香槟"], "窗帘")
    curtains(r, "OF2_119", PAL["帘香槟"], "窗帘")
    o = plan.opening("OF2_167")
    seal = kit.box((0.02, 1.62, 0.02), (x1 - 0.002, 8.0, F + 2.61), None, PAL["黑键"], "F2L_隔声门密封条")
    tg(seal, r, "隔声门密封条", role="wall_mounted")


# ------------------------------------------------------------------ 画室
def easel_canvas(r, name, label, x, y, key, w=0.82, h=0.66, wet=True):
    """A 字画架 + 没干的画，朝南。"""
    def fn():
        out = []
        top = (x, y + 0.14, F + 1.95)
        for dx in (-0.36, 0.36):
            out.append(tube("前腿", [(x + dx, y - 0.14, F), (x + dx * 0.12, top[1], top[2])], 0.022, "橡木家具", seg(8, 4, 4)))
        out.append(tube("后腿", [(x, y + 0.62, F), top], 0.022, "橡木家具", seg(8, 4, 4)))
        out.append(rbox("画托", (w + 0.16, 0.1, 0.035), (x, y - 0.09, F + 0.72), "橡木家具", 0.006))
        out.append(rbox("画夹", (0.16, 0.05, 0.06), (x, y + 0.02, F + 0.755 + h * 0.985), "橡木家具", 0.006))
        for k in range(seg(7, 5, 3)):
            col = ("彩红", "彩黄", "彩蓝", "彩绿", "彩白", "彩紫", "彩橙")[k]
            out.append(kit.cylinder(0.014, 0.085, (x - w / 2 + 0.05 + 0.1 * k, y - 0.115, F + 0.768), (0, 90, 8 * k),
                                    PAL[col], "颜料管", segments=seg(10, 6, 4)))
        lean = 0.09
        out.append(raw("画布背", [(x - w / 2, y - 0.075 + 0.028, F + 0.758), (x + w / 2, y - 0.047, F + 0.758),
                              (x + w / 2, y - 0.047 + lean, F + 0.758 + h), (x - w / 2, y - 0.047 + lean, F + 0.758 + h)],
                       [(3, 2, 1, 0)], "画布边"))
        for sx in (-w / 2, w / 2):
            out.append(tube("画布边", [(x + sx, y - 0.062, F + 0.758), (x + sx, y - 0.062 + lean, F + 0.758 + h)],
                            0.012, "画布边", seg(8, 4, 4)))
        return out

    built(name, fn, r, "画架", collide=True)
    cv = aquad(name + "_画", key, (x - w / 2, y - 0.077, F + 0.758), (w, 0, 0), (0, 0.09, h),
               mat="F2L_画册湿" if wet else "F2L_画册")
    cv.name = name + "_画"
    tg(cv, r, label, clickable=True)
    NODEC.add(cv.name)


def leaning(r, name, key, bl, U, V):
    o = aquad(name, key, bl, U, V)
    o.name = name
    tg(o, r, "靠墙放着的画")
    n = Vector(U).cross(Vector(V)).normalized()
    b = Vector(bl) - n * 0.012
    back = prism(name + "_框", [tuple(b), tuple(b + Vector(U)), tuple(b + Vector(U) + Vector(V)), tuple(b + Vector(V))],
                 tuple(n * 0.02), "画布边")[0]
    tg(back, r, "画布框")


def wain_sel(r, h, m, label, skip):
    for fn_, a, b, n, nowall, gl in FACES[r][1]:
        if nowall or skip(n):
            continue
        pa, pb, L, rot, t, ops = face_ops(r, a, b, n)
        gs = glass_spans(a, b, pa, L, t, gl)
        for i, (s0, s1) in enumerate(free_intervals(L, ops, 0.1, cond=lambda q: q[4] < h + 0.02, extra=gs)):
            q = P(pa, t, n, s0, FT)
            ws = parts.wainscot(s1 - s0, h, panel_w=0.7, loc=(q[0], q[1], F), rot_deg=rot,
                                name="F2L_护墙板_%s_%s_%d" % (r, fn_, i), room=r, mat_name=m)
            kit.tag(ws, float_ok=True, label_zh=label)


def art_extra():
    r = "F2_ART"
    x0, y0, x1, y1 = IB[r]
    wain_sel(r, 0.92, PAL["画室护墙"], "画室护墙板", lambda n: n[0] < -0.9)

    def cloth():
        nx, ny = seg(30, 16, 4), seg(20, 10, 3)
        vs, fs = [], []
        for j in range(ny + 1):
            for i in range(nx + 1):
                u, v = i / nx, j / ny
                x = -19.95 + 3.3 * u + 0.07 * math.sin(v * 7) * (1 if u in (0.0, 1.0) else 0.2)
                y = 7.2 + 1.85 * v + 0.06 * math.sin(u * 9) * (1 if v in (0.0, 1.0) else 0.2)
                vs.append((x, y, F + 0.004 + 0.012 * max(0.0, math.sin(u * 17 + v * 5) * math.sin(v * 11 - u * 3)) ** 2))
        for j in range(ny):
            for i in range(nx):
                a = j * (nx + 1) + i
                fs.append((a, a + 1, a + nx + 2, a + nx + 1))
        out = [raw("地布", vs, fs, "画布边", smooth=True)]
        rnd = random.Random(29)
        for k in range(seg(70, 46, 14)):
            px, py = rnd.choice(((-19.15, 7.75), (-17.35, 8.1), (-18.4, 7.5))) 
            px, py, R = px + rnd.gauss(0, 0.3), min(8.95, max(7.3, py + rnd.gauss(0, 0.25))), rnd.uniform(0.01, 0.055)
            m = seg(14, 8, 5)
            pts = [(px + math.cos(2 * math.pi * i / m) * R * rnd.uniform(0.4, 1.4),
                    py + math.sin(2 * math.pi * i / m) * R * rnd.uniform(0.4, 1.4), F + 0.0175 + 0.0001 * (k % 9)) for i in range(m)]
            out.append(raw("渍", pts, [tuple(range(m))], "彩" + rnd.choice(("红", "橙", "黄", "绿", "蓝", "紫", "粉", "天蓝"))))
        return out

    built("F2L_铺地帆布", cloth, r, "沾满颜料的铺地帆布")
    # 调色板搭在画凳上
    def stool_palette():
        sx, sy = -18.45, 7.45
        out = [kit.cylinder(0.18, 0.035, (sx, sy, F + 0.58), None, PAL["橡木家具"], "凳面", segments=seg(28, 12, 8))]
        for dx in (-0.12, 0.12):
            for dy in (-0.12, 0.12):
                out.append(tube("凳腿", [(sx + dx * 1.25, sy + dy * 1.25, F), (sx + dx, sy + dy, F + 0.59)], 0.018,
                                "橡木家具", seg(8, 4, 4)))
        oval = [(sx + 0.2 * math.cos(a), sy - 0.02 + 0.145 * math.sin(a)) for a in
                [2 * math.pi * i / seg(32, 16, 8) for i in range(seg(32, 16, 8))]]
        out.append(kit.extrude_polygon(oval, F + 0.615, F + 0.624, PAL["云杉板"], "调色板"))
        for k, col in enumerate(("彩红", "彩橙", "彩黄", "彩绿", "彩天蓝", "彩蓝", "彩紫", "彩白")):
            a = 0.5 + k * 0.72
            out.append(kit.lathe([(0, 0), (0.03, 0), (0.022, 0.009), (0, 0.012)], seg(14, 7, 5),
                                 (sx + 0.135 * math.cos(a), sy - 0.02 + 0.095 * math.sin(a), F + 0.624), None, PAL[col], "颜料团"))
        out.append(tube("画笔", [(sx - 0.16, sy - 0.14, F + 0.635), (sx + 0.14, sy + 0.04, F + 0.635)], 0.006, "橡木家具", 6))
        out.append(tube("笔头", [(sx + 0.14, sy + 0.04, F + 0.635), (sx + 0.185, sy + 0.067, F + 0.635)], 0.009, "彩蓝", 6))
        return out


    # 一绳子的孩子画（北边，下面没有能站的家具；画底离地 ≥2.2）
    xa, xb, yr, zr = -23.85, -19.45, 9.55, F + 2.77
    sag = lambda u: zr - 0.08 * math.sin(math.pi * u)
    rope = tube("F2L_孩子画绳", [(xa + (xb - xa) * i / 16, yr, sag(i / 16)) for i in range(17)], 0.006, "麻绳", seg(8, 4, 4))
    tg(rope, r, "挂画的绳子", role="hanging")
    post = kit.cylinder(0.008, 0.02, (xa - 0.01, yr, zr - 0.01), None, PAL["黄铜"], "F2L_绳头", segments=8)
    tg(post, r, "绳扣", role="hanging")
    hang = kit.cylinder(0.003, C - zr, (xa, yr, zr), None, PAL["麻绳"], "F2L_吊绳头", segments=6)
    tg(hang, r, "吊绳", role="hanging")
    kj = json.load(open(os.path.join(ROOT, "blender", "out", "F2L_tex", "kids", "kids.json"), encoding="utf-8"))
    items = {it["file"]: it for it in kj["items"]}
    pegs = []
    files = ("kid_00.png", "kid_02.png", "kid_18.png", "kid_10.png", "kid_19.png", "kid_13.png", "kid_05.png",
             "kid_17.png", "kid_07.png")
    n = len(files)
    rnd = random.Random(8)
    for i, f in enumerate(files):
        it = items[f]
        u = (i + 0.55) / (n + 0.1)
        x = xa + (xb - xa) * u
        k = 0.40 / max(it["w"], it["h"])
        w, h = it["w"] * k, it["h"] * k
        z = sag(u) - 0.034 - h / 2
        a = math.radians(rnd.uniform(-5, 5))
        img_plane("绳上画_%d" % i, os.path.join("kids", f), (x, yr - 0.002, z), (math.cos(a), 0, math.sin(a)),
                  (-math.sin(a), 0, math.cos(a)), w, h, r, "绳上的孩子画（%s）" % it["theme"], atlas=f)
        ca, sa = math.cos(a), math.sin(a)
        cw, ch = w / 2 + 0.022, h / 2 + 0.022
        card = [(x + ca * p - sa * q, yr + 0.001, z + sa * p + ca * q) for p, q in ((-cw, -ch), (cw, -ch), (cw, ch), (-cw, ch))]
        co = raw("F2L_绳画衬纸_%d" % i, card, [(0, 1, 2, 3)], ("彩红", "彩黄", "彩蓝", "彩绿", "彩橙", "彩紫", "彩天蓝", "彩粉", "彩黄")[i])
        tg(co, r, "画的彩色衬纸", role="hanging")
        for dx in (-w * 0.3, w * 0.3):
            pegs.append((x + dx, yr - 0.008, sag(u) - 0.004, 0.016, 0.018, 0.06, 0))
    tg(cuboids("F2L_孩子画木夹", pegs, PAL["橡木家具"]), r, "木夹子", role="hanging")

    # 沾了颜料的水槽（北墙，柜子和门之间）
    def sink():
        cx, cy = -21.6, y1 - 0.34
        rnd = random.Random(19)
        cols = ("彩红", "彩蓝", "彩黄", "彩绿", "彩紫", "彩橙", "彩天蓝", "彩粉")
        out = []
        for dx in (-0.38, 0.38):
            for dy in (-0.21, 0.21):
                out.append(rbox("腿", (0.06, 0.06, 0.56), (cx + dx, cy + dy, F), "橡木家具", 0.008))
        out.append(rbox("下层板", (0.82, 0.48, 0.03), (cx, cy, F + 0.16), "橡木家具", 0.006))
        out.append(rbox("槽底", (0.86, 0.52, 0.04), (cx, cy, F + 0.56), "陶瓷白", 0.018))
        for dx in (-0.41, 0.41):
            out.append(rbox("槽侧", (0.045, 0.52, 0.17), (cx + dx, cy, F + 0.595), "陶瓷白", 0.018))
        for dy in (-0.238, 0.238):
            out.append(rbox("槽沿", (0.78, 0.045, 0.17), (cx, cy + dy, F + 0.595), "陶瓷白", 0.018))
        out.append(rbox("挡水板", (1.1, 0.014, 0.62), (cx, y1 - 0.05, F + 0.76), "陶瓷白", 0.004))
        for i in range(6):
            for j in range(3):
                if (i + j) % 2 == 0:
                    out.append(rbox("花砖", (0.17, 0.006, 0.19), (cx - 0.455 + 0.182 * i, y1 - 0.06, F + 0.775 + 0.2 * j), "彩天蓝", 0.003))
        out.append(tube("龙头", [(cx, y1 - 0.06, F + 0.9), (cx, y1 - 0.08, F + 1.06), (cx, y1 - 0.14, F + 1.13),
                               (cx, y1 - 0.23, F + 1.12), (cx, y1 - 0.25, F + 1.04)], 0.019, "黄铜", seg(12, 7, 4)))
        for dx in (-0.12, 0.12):
            out.append(tube("阀杆", [(cx + dx, y1 - 0.05, F + 0.92), (cx + dx, y1 - 0.11, F + 0.92)], 0.014, "黄铜", seg(8, 5, 4)))
            out.append(rbox("十字柄", (0.07, 0.016, 0.016), (cx + dx, y1 - 0.12, F + 0.912), "黄铜", 0.004))

        def blot(p, nrm, R, col=None, sq=1.0):
            nn = Vector(nrm)
            a = Vector((1, 0, 0)) if abs(nn.x) < 0.5 else Vector((0, 1, 0))
            b = nn.cross(a)
            m = seg(16, 9, 5)
            vs = [tuple(Vector(p) + a * math.cos(2 * math.pi * i / m) * R * rnd.uniform(0.55, 1.35) +
                        b * math.sin(2 * math.pi * i / m) * R * sq * rnd.uniform(0.55, 1.35)) for i in range(m)]
            f = raw("颜料渍", vs, [tuple(range(m))], col or rnd.choice(cols))
            if f.data.polygons[0].normal.dot(nn) < 0:
                f.data.flip_normals()
            return f

        # 槽里混着颜色的水
        for k, col in enumerate(("彩天蓝", "彩紫", "彩粉", "彩蓝", "彩绿")):
            out.append(blot((cx + (-0.2, 0.08, 0.2, -0.02, -0.14)[k], cy + (0.02, -0.05, 0.06, 0.08, -0.08)[k], F + 0.601 + 0.0006 * k),
                            (0, 0, 1), 0.13 - 0.016 * k, col))
        fy = cy - 0.2605
        for k in range(seg(9, 7, 4)):                      # 顺着槽前流下来的颜料道
            x = cx - 0.36 + 0.09 * k + rnd.uniform(-0.02, 0.02)
            L = rnd.uniform(0.05, 0.15)
            w = rnd.uniform(0.007, 0.016)
            col = rnd.choice(cols)
            out.append(raw("流痕", [(x - w, fy, F + 0.765), (x - w * 0.4, fy, F + 0.765 - L), (x + w * 0.4, fy, F + 0.765 - L),
                                  (x + w, fy, F + 0.765)], [(0, 1, 2, 3)], col))
            out.append(blot((x, fy - 0.0004, F + 0.765 - L), (0, -1, 0), w * 0.8, col))
        for i in range(seg(34, 20, 8)):
            if i % 2:
                out.append(blot((cx + rnd.uniform(-0.5, 0.5), y1 - 0.0665, F + rnd.uniform(0.82, 1.3)), (0, -1, 0), rnd.uniform(0.008, 0.035)))
            else:
                out.append(blot((cx + rnd.uniform(-0.38, 0.38), cy + rnd.choice((-0.238, 0.238)), F + 0.7665), (0, 0, 1),
                                rnd.uniform(0.008, 0.022)))
        out.append(kit.lathe([(0, 0), (0.06, 0), (0.068, 0.15), (0.06, 0.15), (0.054, 0.012), (0, 0.012)], seg(20, 10, 6),
                             (cx + 0.3, cy + 0.238, F + 0.766), None, PAL["陶土"], "洗笔罐"))
        for k in range(seg(7, 5, 3)):
            a = k * 1.1
            base = Vector((cx + 0.3, cy + 0.238, F + 0.79))
            tip = base + Vector((0.085 * math.cos(a), 0.055 * math.sin(a), 0.27))
            out.append(tube("笔", [base, tip], 0.006, "橡木家具", 5))
            out.append(tube("毛", [tip, tip + (tip - base).normalized() * 0.045], 0.011, cols[k], 5))
        for k in range(3):
            out.append(kit.lathe([(0, 0), (0.05, 0), (0.055, 0.11), (0.047, 0.11), (0.044, 0.01), (0, 0.01)], seg(16, 8, 5),
                                 (cx - 0.24 + 0.22 * k, cy, F + 0.19), None, PAL[("彩蓝", "彩红", "彩黄")[k]], "水桶"))
        return out

    built("F2L_颜料水槽", sink, r, "沾满颜料的水槽", clickable=True, collide=True)

    # 静物台：石膏几何体、石膏羊驼头像、水果盘（一个苹果咬过）
    def still():
        cx, cy = -19.2, 3.75
        n = seg(48, 40, 36)
        out = [kit.cylinder(0.42, 0.03, (cx, cy, F + 0.6), None, PAL["橡木家具"], "台面", segments=n),
               kit.cylinder(0.05, 0.6, (cx, cy, F), None, PAL["橡木家具"], "台柱", segments=seg(16, 8, 6)),
               kit.cylinder(0.24, 0.035, (cx, cy, F), None, PAL["橡木家具"], "台脚", segments=seg(40, 40, 36))]
        vs, fs = [], []
        for i in range(n):
            a = 2 * math.pi * i / n
            r1 = 0.44 + 0.035 * math.sin(a * 9)
            vs.append((cx + 0.425 * math.cos(a), cy + 0.425 * math.sin(a), F + 0.634))
            vs.append((cx + r1 * math.cos(a), cy + r1 * math.sin(a), F + 0.34 + 0.05 * math.sin(a * 4)))
        for i in range(n):
            j = (i + 1) % n
            fs.append((2 * i, 2 * i + 1, 2 * j + 1, 2 * j))
        fs.append(tuple(2 * i for i in range(n)))
        out.append(raw("衬布", vs, fs, "深绒", smooth=True))

        def ball(x, y, z, rr, m, sz=1.0):
            k = seg(14, 7, 5)
            prof = [(rr * math.sin(math.pi * i / k), rr * sz * (1 - math.cos(math.pi * i / k))) for i in range(k + 1)]
            return kit.lathe(prof, seg(24, 10, 7), (x, y, z), None, PAL[m], "球")

        z = F + 0.635
        out.append(rbox("石膏方", (0.13, 0.13, 0.13), (cx + 0.22, cy + 0.1, z), "石膏", 0.004, 24))
        out.append(ball(cx + 0.24, cy - 0.16, z, 0.075, "石膏"))
        out.append(kit.cylinder(0.075, 0.25, (cx + 0.02, cy + 0.27, z), None, PAL["石膏"], "石膏锥", r_top=0.002, segments=seg(28, 12, 8)))
        # 石膏羊驼头像
        px, py = cx - 0.18, cy + 0.08
        out.append(rbox("底座", (0.15, 0.15, 0.06), (px, py, z), "石膏", 0.008))
        out.append(kit.lathe([(0, 0), (0.075, 0), (0.05, 0.08), (0.04, 0.2), (0.042, 0.24), (0, 0.24)], seg(20, 10, 7),
                             (px, py, z + 0.06), None, PAL["石膏"], "颈"))
        out.append(ball(px, py - 0.015, z + 0.27, 0.058, "石膏", 0.95))
        out.append(ball(px, py - 0.075, z + 0.268, 0.034, "石膏", 0.85))
        for dx in (-0.03, 0.03):
            out.append(kit.cylinder(0.017, 0.085, (px + dx, py - 0.0, z + 0.36), (0, dx * 420, 0), PAL["石膏"], "耳",
                                    r_top=0.003, segments=seg(12, 7, 5)))
        for k in range(seg(9, 6, 0)):
            a = k * 2.4
            out.append(ball(px + 0.025 * math.cos(a), py + 0.01 + 0.025 * math.sin(a), z + 0.34 + 0.004 * (k % 3), 0.017, "石膏"))
        # 水果盘
        fx, fy = cx - 0.05, cy - 0.22
        out.append(kit.lathe([(0, 0), (0.07, 0), (0.15, 0.05), (0.14, 0.055), (0.065, 0.012), (0, 0.012)], seg(32, 14, 8),
                             (fx, fy, z), None, PAL["陶瓷白"], "果盘"))
        out.append(ball(fx - 0.055, fy, z + 0.012, 0.044, "橘"))
        out.append(ball(fx + 0.03, fy + 0.045, z + 0.012, 0.038, "梨黄", 1.25))
        out.append(ball(fx + 0.045, fy - 0.045, z + 0.012, 0.043, "苹果红"))
        out.append(ball(fx + 0.052, fy - 0.078, z + 0.035, 0.022, "苹果肉"))       # 咬掉的那一口
        return out

    built("F2L_静物台", still, r, "静物台（石膏像和水果）", clickable=True, collide=True)

    # 靠墙的画：东墙白板下面一排，南墙西头两张
    for i, (key, x) in enumerate((("画_过山车", -18.7), ("画_日落", -18.02), ("画_喷泉", -17.36))):
        w = 0.6 if i % 2 == 0 else 0.52
        h = w * 0.8
        leaning(r, "F2L_靠墙画_%d" % i, key, (x - w / 2, y1 - 0.24, F + 0.01), (w, 0, 0), (0, 0.15, h))
    leaning(r, "F2L_靠墙画_南0", "画_山", (-19.6, y0 + 0.2, F + 0.01), (-0.6, 0, 0), (0, -0.14, 0.48))
    leaning(r, "F2L_靠墙画_南1", "画_海", (-19.85, y0 + 0.27, F + 0.012), (-0.5, 0, 0), (0, -0.14, 0.4))
    # 画架下面滴的颜料
    rnd = random.Random(23)
    sp = []
    for i in range(46):
        cx, cy = rnd.choice(((-19.15, 7.8), (-17.35, 8.15), (-21.6, y1 - 0.65), (-22.3, 8.9)))
        sp.append(kit.cylinder(rnd.uniform(0.008, 0.04), 0.0012, (cx + rnd.gauss(0, 0.25), cy + rnd.gauss(0, 0.18), F), None,
                               PAL["彩" + rnd.choice(("红", "橙", "黄", "绿", "蓝", "紫", "粉", "白"))], "点", segments=seg(14, 7, 5)))
    o = join(sp, "F2L_细_画架下颜料点")
    tg(o, r, "滴在地上的颜料", role="floor")


# ------------------------------------------------------------------ 手工室：拼了一半的积木城堡
def art_more():
    r = "F2_ART"
    x0, y0, x1, y1 = IB[r]
    rnd = random.Random(57)
    kj = json.load(open(os.path.join(ROOT, "blender", "out", "F2L_tex", "kids", "kids.json"), encoding="utf-8"))
    items = {it["file"]: it for it in kj["items"]}
    cols = ("红", "橙", "黄", "绿", "蓝", "紫", "粉", "天蓝")
    # 北墙东段一整面夹着的画（三根绳，夹子夹着）
    xa, xb = -19.08, x1 - 0.1
    files = ["kid_%02d.png" % k for k in (1, 3, 4, 6, 8, 9, 11, 12, 14, 15, 16, 20, 21, 22, 23)]
    pegs, lines_ = [], []
    ny = y1 - 0.06
    for row, z in enumerate((F + 2.3, F + 1.78, F + 1.27)):
        lines_.append(((xa + xb) / 2, ny + 0.012, z + 0.19, xb - xa + 0.06, 0.006, 0.006, 0))
        for i in range(5):
            f = files[row * 5 + i]
            if f not in items:
                continue
            it = items[f]
            k = 0.40 / max(it["w"], it["h"])
            w, h = it["w"] * k, it["h"] * k
            x = xa + (xb - xa) * (i + 0.5) / 5 + rnd.uniform(-0.03, 0.03)
            a = math.radians(rnd.uniform(-6, 6))
            img_plane("墙上夹画_%d_%d" % (row, i), os.path.join("kids", f), (x, ny - 0.001 * (i % 3), z + 0.17 - h / 2),
                      (math.cos(a), 0, math.sin(a)), (-math.sin(a), 0, math.cos(a)), w, h, r, "墙上夹着的画（%s）" % it["theme"], atlas=f)
            pegs.append((x, ny - 0.008, z + 0.18, 0.022, 0.014, 0.06, 0))
    tg(cuboids("F2L_夹画墙绳", lines_, PAL["麻绳"]), r, "夹画的绳子", role="wall_mounted")
    tg(cuboids("F2L_夹画墙夹子", pegs, PAL["彩红"]), r, "红色小夹子", role="wall_mounted")

    # 西墙两窗之间：三条小围裙
    def aprons():
        out = []
        xw = x0 + 0.075
        for k, (y, col) in enumerate(((6.55, "软垫绿"), (7.2, "软垫黄"), (7.85, "软垫粉"))):
            nz, ny_ = seg(20, 10, 4), seg(14, 8, 3)
            vs, fs = [], []
            for i in range(nz + 1):
                v = i / nz
                z = F + 0.72 + 0.72 * v
                half = 0.23 - 0.05 * v if v < 0.58 else 0.2 - 0.085 * min(1.0, (v - 0.58) / 0.12)
                for j in range(ny_ + 1):
                    t = j / ny_
                    fold = 0.022 * math.sin(t * math.pi * 5 + k) * (1 - v)
                    vs.append((xw + 0.014 + fold, y - half + 2 * half * t, z - (0.02 * math.sin(t * math.pi) if i == 0 else 0)))
            for i in range(nz):
                for j in range(ny_):
                    a = i * (ny_ + 1) + j
                    fs.append((a, a + 1, a + ny_ + 2, a + ny_ + 1))
            out.append(raw("围裙", vs, fs, col, smooth=True))
            out.append(tube("挂带", [(xw + 0.02, y - 0.1, F + 1.43), (xw + 0.01, y, F + 1.56), (xw + 0.02, y + 0.1, F + 1.43)], 0.009, col, 6))
            out.append(kit.cylinder(0.014, 0.07, (x0, y, F + 1.555), (0, 90, 0), PAL["黄铜"], "挂钩", segments=seg(10, 6, 4)))
            out.append(tube("腰带", [(xw + 0.035, y - 0.23, F + 1.02), (xw + 0.045, y, F + 1.01), (xw + 0.035, y + 0.23, F + 1.02)], 0.009, "麻绳", 6))
            out.append(raw("口袋", [(xw + 0.045, y - 0.11, F + 0.8), (xw + 0.045, y + 0.11, F + 0.8), (xw + 0.045, y + 0.11, F + 0.95),
                                  (xw + 0.045, y - 0.11, F + 0.95)], [(0, 1, 2, 3)], col))
            for q in range(seg(7, 5, 2)):
                py, pz, R = y + rnd.uniform(-0.14, 0.14), F + rnd.uniform(0.8, 1.2), rnd.uniform(0.014, 0.036)
                m = seg(12, 7, 5)
                out.append(raw("渍", [(xw + 0.0475, py + R * rnd.uniform(0.5, 1.3) * math.cos(2 * math.pi * i / m),
                                      pz + R * rnd.uniform(0.5, 1.3) * math.sin(2 * math.pi * i / m)) for i in range(m)],
                               [tuple(range(m))], "彩" + rnd.choice(cols)))
        return out

    built("F2L_挂着的小围裙", aprons, r, "挂着的小围裙")

    def buckets():
        out = []
        for bx, by, z0 in ((-20.2, 7.9, 0.0), (-16.7, 8.55, 0.0), (-19.75, 8.55, 0.0), (-19.3, 6.0, 0.741)):
            col = rnd.choice(("不锈钢", "彩蓝", "彩红", "彩黄"))
            R = 0.085 if z0 == 0 else 0.055
            hh = R * 2.3
            out.append(kit.lathe([(0, 0), (R * 0.9, 0), (R, hh), (R * 0.9, hh), (R * 0.82, 0.015), (0, 0.015)], seg(20, 10, 6),
                                 (bx, by, F + z0), None, PAL[col], "桶"))
            for k in range(seg(12, 8, 3)):
                a = k * 2.399
                b = Vector((bx + R * 0.45 * math.cos(a), by + R * 0.45 * math.sin(a), F + z0 + 0.02))
                tip = b + Vector((math.cos(a) * R * 0.9, math.sin(a) * R * 0.9, hh + rnd.uniform(0.06, 0.16)))
                out.append(tube("笔杆", [b, tip], 0.0055, rnd.choice(("橡木家具", "彩红", "彩蓝")), 5))
                out.append(tube("笔毛", [tip, tip + (tip - b).normalized() * 0.04], 0.01, "彩" + rnd.choice(cols), 5))
        return out

    built("F2L_画笔桶", buckets, r, "插满画笔的桶")

    def rolls():
        cx, cy = -16.55, y1 - 0.45
        out = [kit.lathe([(0, 0), (0.17, 0), (0.21, 0.36), (0.19, 0.36), (0.155, 0.02), (0, 0.02)], seg(24, 12, 8), (cx, cy, F), None,
                         PAL["纸箱"], "筐")]
        for k in range(seg(9, 7, 4)):
            a = k * 2.399
            rr = 0.11 * math.sqrt((k + 0.3) / 9)
            b = Vector((cx + rr * math.cos(a), cy + rr * math.sin(a), F + 0.03))
            tip = b + Vector((math.cos(a) * 0.09, math.sin(a) * 0.07, rnd.uniform(0.55, 0.86)))
            out.append(tube("纸卷", [b, tip], 0.032, "纸白", seg(12, 8, 5)))
            out.append(tube("纸芯", [tip, tip + (tip - b).normalized() * 0.004], 0.016, "彩" + rnd.choice(cols), 6))
        return out

    built("F2L_卷起来的画纸", rolls, r, "筐里卷起来的画纸", collide=True)

    # 孩子的颜料手印（水槽西边的墙上、地布上）
    def hand(cx, cz, ang, col, plane_y):
        out = []
        ca, sa = math.cos(ang), math.sin(ang)

        def oval(px, pz, rx, rz, rot):
            m = seg(14, 8, 6)
            pts = []
            for i in range(m):
                t = 2 * math.pi * i / m
                a, b = rx * math.cos(t), rz * math.sin(t)
                a, b = a * math.cos(rot) - b * math.sin(rot) + px, a * math.sin(rot) + b * math.cos(rot) + pz
                pts.append((cx + ca * a - sa * b, plane_y, cz + sa * a + ca * b))
            return raw("印", pts, [tuple(range(m))], col)

        out.append(oval(0, 0, 0.034, 0.038, 0))
        for i, (dx, dz, L) in enumerate(((-0.05, 0.012, 0.024), (-0.024, 0.062, 0.028), (0.002, 0.07, 0.031), (0.027, 0.062, 0.028), (0.046, 0.038, 0.022))):
            out.append(oval(dx, dz, 0.0095, L, -dx * 7))
        return out

    hp = []
    for i in range(16 if LOD != "mob" else 8):
        hx = -23.55 + 1.15 * ((i * 0.618) % 1.0)
        hz = F + 1.04 + 0.55 * ((i * 0.377) % 1.0)
        hp += hand(hx, hz, rnd.uniform(-0.5, 0.5), "彩" + cols[i % 8], y1 - 0.004 - 0.0002 * i)
    o = join(hp, "F2L_墙上的小手印")
    tg(o, r, "墙上的颜料手印", role="wall_mounted")
    NODEC.add(o.name)
    # 地上擦不掉的颜料点和色块
    sp = []
    for i in range(seg(200, 110, 20)):
        if i % 3 == 0:
            px, py = rnd.uniform(-23.4, -17.0), rnd.uniform(4.2, 9.4)
        else:
            cx_, cy_ = rnd.choice(((-19.15, 7.4), (-17.35, 7.8), (-21.6, 10.1), (-19.9, 6.2), (-22.6, 8.8), (-18.4, 6.8)))
            px, py = cx_ + rnd.gauss(0, 0.45), min(y1 - 0.3, cy_ + rnd.gauss(0, 0.35))
        R = rnd.uniform(0.008, 0.03) if i % 9 else rnd.uniform(0.05, 0.11)
        m = seg(14, 8, 5)
        pts = [(px + R * rnd.uniform(0.45, 1.35) * math.cos(2 * math.pi * k / m), py + R * rnd.uniform(0.45, 1.35) * math.sin(2 * math.pi * k / m),
                F + 0.0012 + 0.00004 * (i % 23)) for k in range(m)]
        sp.append(raw("点", pts, [tuple(range(m))], "彩" + rnd.choice(cols + ("白",))))
    o = join(sp, "F2L_细_地板颜料渍")
    tg(o, r, "地板上擦不掉的颜料", role="floor")
    NODEC.add(o.name)
    big = D("绿植", (-23.55, 3.8, F), 25, r, "大盆绿植")
    big.scale = (0.86, 0.86, 0.86)          # 小一号：叶子不伸到低窗前面


def brick_castle():
    r = "F2_CRAFT"
    cx, cy, z = -10.56, 22.82, F + 0.645

    def fn():
        bh, bl, bw = 0.026, 0.052, 0.026
        out = {}

        def brick(col, x, y, zz, lx, ly):
            out.setdefault(col, []).append((x, y, zz + bh / 2, lx - 0.0015, ly - 0.0015, bh - 0.001, 0))

        def stud(col, x, y, zz):
            if LOD == "mob":
                return
            out.setdefault("studs_" + col, []).append((x, y, zz))

        W, D_ = 0.416, 0.312
        if LOD == "mob":                       # 手机版：墙和塔各一整块，不分砖
            objs = [rbox("底板", (W + 0.1, D_ + 0.1, 0.008), (cx, cy, z - 0.008), "彩绿", 0)]
            for bx_, by_, sx_, sy_, hh in ((cx, cy + D_ / 2, W, bw, 0.13), (cx - W / 2, cy, bw, D_, 0.13),
                                           (cx + W / 2, cy, bw, D_, 0.13), (cx - 0.13, cy - D_ / 2, 0.16, bw, 0.13),
                                           (cx + 0.13, cy - D_ / 2, 0.16, bw, 0.052)):
                objs.append(rbox("墙", (sx_, sy_, hh), (bx_, by_, z), "城墙灰", 0))
            for sx_, sy_, hh, roof in ((-1, 1, 0.23, True), (1, 1, 0.23, True), (-1, -1, 0.18, True), (1, -1, 0.052, False)):
                tx, ty = cx + sx_ * W / 2, cy + sy_ * D_ / 2
                objs.append(rbox("塔", (0.066, 0.066, hh), (tx, ty, z), "城墙灰", 0))
                if roof:
                    objs.append(kit.cylinder(0.052, 0.1, (tx, ty, z + hh), (0, 0, 45), PAL["城顶红"], "顶", r_top=0.004, segments=4))
            for k in range(8):
                objs.append(rbox("散块", (bl, bw, bh), (cx + 0.3 + 0.04 * k, cy - 0.3 + 0.05 * (k % 4), F + 0.644),
                                 ("彩红", "彩黄", "彩蓝", "彩白")[k % 4], 0, 23 * k))
            return objs
        # 底板
        base = [rbox("底板", (W + 0.1, D_ + 0.1, 0.008), (cx, cy, z - 0.008), "彩绿", 0.002)]
        # 四面墙：南墙只拼了一半（台阶状缺口）
        nx, ny = int(round(W / bl)), int(round(D_ / bl))
        for k in range(5):
            off = (k % 2) * bl / 2
            for i in range(nx):
                x = cx - W / 2 + bl * i + bl / 2 + off / 2
                col = "城墙灰" if (i * 3 + k) % 11 else "彩白"
                if not (k < 2 and i in (3, 4)):                     # 南门洞
                    if i < 5 or k < max(0, 5 - (i - 3)):
                        brick(col, x, cy - D_ / 2, z + k * bh, bl, bw)
                        if k == 4 or i >= 5:
                            stud(col, x - bl / 4, cy - D_ / 2, z + (k + 1) * bh)
                            stud(col, x + bl / 4, cy - D_ / 2, z + (k + 1) * bh)
                brick(col, x, cy + D_ / 2, z + k * bh, bl, bw)
            for j in range(1, ny):
                y = cy - D_ / 2 + bl * j
                for sx in (-1, 1):
                    brick("城墙灰", cx + sx * W / 2, y, z + k * bh, bw, bl)
        for i in range(0, nx, 2):
            brick("城墙灰", cx - W / 2 + bl * i + bl / 2, cy + D_ / 2, z + 5 * bh, bl / 1.6, bw)
        # 四座塔：后两座拼好带尖顶，前两座一座半截、一座只打了底
        for (sx, sy, lv, roof) in ((-1, 1, 9, True), (1, 1, 9, True), (-1, -1, 7, True), (1, -1, 2, False)):
            tx, ty = cx + sx * W / 2, cy + sy * D_ / 2
            for k in range(lv):
                brick("城墙灰" if k % 4 != 3 else "彩黄", tx, ty, z + k * bh, 0.066, 0.066)
            if roof:
                brick("彩蓝", tx, ty - 0.034, z + (lv - 3) * bh, 0.02, 0.004)
                for q, sz in enumerate((0.082, 0.064, 0.047, 0.03, 0.015)):
                    brick("城顶红", tx, ty, z + (lv + q) * bh, sz, sz)
                    if q < 4:
                        for dx in (-1, 1):
                            stud("城顶红", tx + dx * (sz / 2 - 0.008), ty, z + (lv + q + 1) * bh)
                base.append(tube("旗杆", [(tx, ty, z + (lv + 5) * bh), (tx, ty, z + (lv + 5) * bh + 0.06)], 0.002, "黑键", 4))
                base.append(raw("旗", [(tx, ty, z + (lv + 5) * bh + 0.06), (tx + 0.05, ty, z + (lv + 5) * bh + 0.048),
                                      (tx, ty, z + (lv + 5) * bh + 0.034)], [(0, 1, 2)], "彩黄"))
            else:
                for dx in (-0.016, 0.016):
                    for dy in (-0.016, 0.016):
                        stud("城墙灰", tx + dx, ty + dy, z + lv * bh)
        # 散在旁边还没装上的积木
        rnd = random.Random(12)
        for i in range(seg(34, 26, 12)):
            x = cx + rnd.uniform(0.27, 0.62)
            y = cy + rnd.uniform(-0.34, 0.16)
            col = rnd.choice(("城墙灰", "城墙灰", "彩红", "彩黄", "彩蓝", "彩白"))
            out.setdefault(col, []).append((x, y, F + 0.644 + bh / 2, bl - 0.002, bw - 0.002, bh - 0.001, rnd.uniform(0, 180)))
        objs = list(base)
        for col, bx in out.items():
            if col.startswith("studs_"):
                m = col[6:]
                for (x, y, zz) in bx:
                    objs.append(kit.cylinder(0.0075, 0.006, (x, y, zz - 0.0012), None, PAL[m], "凸点",
                                             segments=seg(12, 4, 4)))
            else:
                o = cuboids("砖", bx, PAL[col])
                if LOD == "hi":
                    kit.bevel(o, 0.0018, 1)
                objs.append(o)
        return objs

    built("F2L_拼了一半的积木城堡", fn, r, "拼了一半的积木城堡", clickable=True)
    bk = aquad("拼搭说明书", "说明书", (-10.28, 22.36, F + 0.647), (0.34, 0.02, 0), (-0.013, 0.23, 0), nu=seg(8, 4),
               bow=(0, 0, 0.012))
    bk.name = "F2L_拼搭说明书"
    tg(bk, r, "翻开的拼搭说明书")


# ------------------------------------------------------------------ 走廊和家庭画廊：真的画
def pictures():
    PK = ("画_山", "画_海", "画_花", "画_喷泉", "画_城堡", "画_日落", "画_羊驼", "画_过山车")
    r = "F2_CORR_W"
    x0, y0, x1, y1 = IB[r]
    wain_sel(r, 0.92, PAL["走廊护墙"], "走廊护墙板", lambda n: False)
    sizes = {"框大": (0.7, 0.55), "框中": (0.5, 0.4), "框小": (0.32, 0.42)}
    k = 0
    for i, x in enumerate((-22.6, -18.0, -16.4, -14.8, -13.2, -11.6, -10.0, -8.4)):
        if abs(x - (-20.0)) < 1.0:
            continue
        key = ("框中", "框小", "框大")[i % 3]
        w, h = sizes[key]
        pw, ph = (w - 0.1) * 1.3, (h - 0.1) * 1.3
        o = aquad("走廊画", PK[k % 8], (x + pw / 2, y0 + 0.0385, F + 1.2 + 0.065), (-pw, 0, 0), (0, 0, ph))
        o.name = "F2L_走廊画_%d" % i
        tg(o, r, "走廊里的画", role="wall_mounted")
        lp = tube("F2L_细_画灯_%d" % i, [(x - min(w, 0.4) / 2, y0 + 0.09, F + 1.2 + h * 1.3 + 0.06),
                                        (x + min(w, 0.4) / 2, y0 + 0.09, F + 1.2 + h * 1.3 + 0.06)], 0.016, "黄铜", seg(10, 6))
        lz = F + 1.2 + h * 1.3 + 0.06
        lp = join([lp, rbox("座", (0.08, 0.012, 0.07), (x, y0 + 0.006, lz - 0.005), "黄铜", 0),
                   tube("臂", [(x, y0 + 0.008, lz + 0.03), (x, y0 + 0.055, lz + 0.05), (x, y0 + 0.09, lz)], 0.008, "黄铜", 6)],
                  lp.name)
        tg(lp, r, "画灯", role="wall_mounted")
        k += 1
    for i, x in enumerate((-23.45, -9.25)):
        def stand(x=x):
            y = y0 + 0.28
            out = [kit.lathe([(0, 0), (0.15, 0), (0.14, 0.03), (0.04, 0.09), (0.032, 0.66), (0.07, 0.72), (0.16, 0.75),
                              (0.16, 0.78), (0, 0.78)], seg(24, 12, 7), (x, y, F), None, PAL["白漆木"], "花台"),
                   kit.lathe([(0, 0), (0.055, 0), (0.1, 0.08), (0.09, 0.15), (0.05, 0.2), (0.065, 0.23), (0, 0.23)],
                             seg(24, 12, 7), (x, y, F + 0.78), None, PAL["陶瓷白"], "花瓶")]
            rnd = random.Random(int(abs(x) * 10))
            for k_ in range(seg(22, 14, 7)):
                a = k_ * 2.399
                rr = 0.03 + 0.13 * math.sqrt(k_ / 22)
                p = Vector((x + rr * math.cos(a), y + rr * math.sin(a) * 0.8, F + 1.06 + 0.11 * (1 - rr / 0.17) + rnd.uniform(-0.03, 0.02)))
                out.append(tube("茎", [(x, y, F + 0.98), p], 0.004, "叶绿", 4))
                m = seg(10, 6, 5)
                vs = [tuple(p + Vector((math.cos(2 * math.pi * j / m) * (0.04 if j % 2 == 0 else 0.026),
                                        math.sin(2 * math.pi * j / m) * (0.04 if j % 2 == 0 else 0.026), 0.012 if j % 2 == 0 else 0)))
                      for j in range(m)] + [tuple(p + Vector((0, 0, -0.008)))]
                out.append(raw("花头", vs, [(j, (j + 1) % m, m) for j in range(m)],
                               ("软垫粉", "彩橙", "纸白", "彩黄", "彩粉")[k_ % 5]))
                if k_ % 2 == 0:
                    q = p + Vector((0.07 * math.cos(a + 1), 0.07 * math.sin(a + 1), -0.06))
                    d = Vector((-math.sin(a), math.cos(a), 0)) * 0.03
                    base_ = Vector((x, y, F + 1.0))
                    out.append(raw("叶", [tuple(base_), tuple((base_ + q) / 2 + d), tuple(q), tuple((base_ + q) / 2 - d)],
                                   [(0, 1, 2, 3)], "叶绿"))
            return out
        built("F2L_走廊花台_%d" % i, stand, r, "走廊花台", collide=True)
    # 家庭画廊（东墙沙龙挂法，只挂画）
    re_ = "F2_FRONT_E"
    a0, b0, a1, b1 = IB[re_]
    grid = ((0.9, 1.55, "框大"), (1.7, 1.75, "框中"), (1.7, 1.2, "框小"), (2.5, 1.55, "框大"), (3.3, 1.75, "框小"),
            (3.3, 1.2, "框中"), (4.1, 1.55, "框大"), (0.9, 2.3, "框小"), (2.5, 2.3, "框中"), (4.1, 2.3, "框小"))
    seq = ("画_城堡", "画_花", "画_羊驼", "画_山", "画_过山车", "画_喷泉", "画_日落", "画_海", "画_花", "画_羊驼")
    for i, (yy, zz, key) in enumerate(grid):
        y = b0 + yy * (b1 - b0) / 5.0
        w, h = sizes[key]
        pw, ph = w - 0.1, h - 0.1
        o = aquad("画廊画", seq[i], (a1 - 0.0385, y + pw / 2, F + zz - 0.25 + 0.05), (0, -pw, 0), (0, 0, ph))
        o.name = "F2L_画廊画_%d" % i
        tg(o, re_, "家庭画廊里的画", role="wall_mounted")


def corridor_more():
    r = "F2_CORR_W"
    x0, y0, x1, y1 = IB[r]
    rnd = random.Random(71)
    # 天花线脚：两层线条 + 齿饰
    def cornice():
        out = []
        cx, L = (x0 + x1) / 2, x1 - x0
        for yw, d in ((y0, 1), (y1, -1)):
            out.append(kit.box((L, 0.11, 0.07), (cx, yw + d * 0.055, C - 0.04), None, PAL["漆_走廊白"], "线1"))
            out.append(kit.box((L, 0.06, 0.05), (cx, yw + d * 0.03, C - 0.17), None, PAL["漆_走廊白"], "线2"))
            out.append(kit.box((L, 0.03, 0.035), (cx, yw + d * 0.015, F + 2.82), None, PAL["漆_走廊白"], "挂镜线"))
            if LOD != "mob":
                nd = int(L / (0.14 if LOD == "hi" else 0.3))
                out.append(cuboids("齿", [(x0 + 0.07 + 0.14 * i, yw + d * 0.025, C - 0.11, 0.06, 0.05, 0.065, 0) for i in range(nd)], PAL["漆_走廊白"]))
        return out

    built("F2L_走廊天花线脚", cornice, r, "走廊天花线脚")

    # 拱形壁龛（贴墙做出来的拱框 + 深色底 + 搁板），里面放花瓶、小羊驼、小城堡、地球仪
    def niche(nx, kind):
        def fn():
            w, zb, zs = 0.56, F + 1.08, F + 1.92
            R = w / 2
            n = seg(16, 10, 5)
            arch = [(nx + R * math.cos(math.pi * i / n), zs + R * math.sin(math.pi * i / n)) for i in range(n + 1)]
            pts = [(nx + R, zb)] + arch + [(nx - R, zb)]
            back = [(x, y0 + 0.012, z) for x, z in pts]
            b = raw("龛底", back, [tuple(range(len(back)))], "龛内")
            if b.data.polygons[0].normal.y < 0:
                b.data.flip_normals()
            out = [b]
            out.append(tube("龛框", [(x, y0 + 0.045, z) for x, z in pts], 0.042, "漆_走廊白", seg(12, 8, 4)))
            out.append(rbox("拱心石", (0.1, 0.1, 0.14), (nx, y0 + 0.05, zs + R - 0.04), "漆_走廊白", 0.012))
            out.append(rbox("搁板", (w + 0.16, 0.2, 0.05), (nx, y0 + 0.1, zb - 0.05), "漆_走廊白", 0.012))
            out.append(rbox("托", (0.08, 0.12, 0.13), (nx, y0 + 0.06, zb - 0.18), "漆_走廊白", 0.02))
            z, y = zb, y0 + 0.11
            sg = seg(24, 12, 7)

            def ball(px, py, pz, rr, m, sz=1.0):
                k = seg(12, 7, 4)
                prof = [(rr * math.sin(math.pi * i / k), rr * sz * (1 - math.cos(math.pi * i / k))) for i in range(k + 1)]
                return kit.lathe(prof, seg(20, 10, 6), (px, py, pz), None, PAL[m], "球")

            if kind == "花瓶":
                out.append(kit.lathe([(0, 0), (0.07, 0), (0.06, 0.03), (0.13, 0.15), (0.11, 0.25), (0.045, 0.34), (0.065, 0.4), (0.055, 0.4),
                                      (0.035, 0.34), (0, 0.34)], sg, (nx, y, z), None, PAL["彩蓝"], "瓶"))
                for k in range(seg(11, 8, 4)):
                    a = k * 2.399
                    tip = Vector((nx + 0.14 * math.cos(a) * (k % 3 + 1) / 3, y + 0.05 * math.sin(a), z + 0.55 + 0.1 * ((k * 7) % 5) / 5))
                    out.append(tube("枝", [(nx, y, z + 0.36), tip], 0.004, "叶绿", 4))
                    out.append(ball(tip.x, tip.y, tip.z - 0.03, 0.036, ("软垫粉", "彩白", "彩橙", "彩黄")[k % 4], 0.7))
            elif kind == "羊驼":
                for dx in (-0.08, -0.03, 0.04, 0.09):
                    out.append(kit.cylinder(0.018, 0.13, (nx + dx, y, z), None, PAL["石膏"], "腿", segments=seg(10, 6, 4)))
                out.append(ball(nx, y, z + 0.1, 0.095, "石膏", 0.8))
                out.append(tube("颈", [(nx + 0.06, y, z + 0.19), (nx + 0.1, y, z + 0.36)], 0.033, "石膏", seg(12, 8, 5)))
                out.append(ball(nx + 0.11, y, z + 0.33, 0.045, "石膏"))
                for dx in (0.09, 0.13):
                    out.append(kit.cylinder(0.012, 0.06, (nx + dx, y, z + 0.4), None, PAL["石膏"], "耳", r_top=0.002, segments=6))
                out.append(rbox("鞍", (0.1, 0.17, 0.02), (nx - 0.01, y, z + 0.245), "彩红", 0.006))
            elif kind == "城堡":
                out.append(rbox("座", (0.36, 0.14, 0.03), (nx, y, z), "胡桃木", 0.006))
                for dx, hh in ((-0.12, 0.2), (0.0, 0.14), (0.12, 0.25)):
                    out.append(kit.cylinder(0.045, hh, (nx + dx, y, z + 0.03), None, PAL["城墙灰"], "塔", segments=seg(16, 10, 6)))
                    out.append(kit.cylinder(0.06, 0.09, (nx + dx, y, z + 0.03 + hh), None, PAL["城顶红"], "顶", r_top=0.002, segments=seg(16, 10, 6)))
                out.append(rbox("墙", (0.24, 0.06, 0.09), (nx, y, z + 0.03), "城墙灰", 0.004))
            else:
                out.append(kit.lathe([(0, 0), (0.08, 0), (0.07, 0.02), (0.012, 0.04), (0.012, 0.09), (0, 0.09)], sg, (nx, y, z), None, PAL["黄铜"], "座"))
                out.append(ball(nx, y, z + 0.09, 0.115, "彩天蓝"))
                for dx, dz, rr in ((-0.04, 0.16, 0.04), (0.05, 0.22, 0.035), (0.03, 0.12, 0.03)):
                    out.append(raw("陆", [(nx + dx + rr * math.cos(a), y - 0.116 + 1.6 * ((rr * math.cos(a) + dx) ** 2 + (rr * math.sin(a) + dz - 0.205) ** 2),
                                          z + dz + rr * math.sin(a)) for a in [2 * math.pi * i / 9 for i in range(9)]], [tuple(range(9))], "彩绿"))
            return out
        return fn

    for i, (nx, kind) in enumerate(((-21.55, "地球仪"), (-17.33, "花瓶"), (-13.93, "羊驼"), (-9.05, "城堡"))):
        built("F2L_走廊壁龛_%d" % i, niche(nx, kind), r, "拱形壁龛里的" + kind)

    # 长条桌（靠南墙，深 0.3）+ 书和花
    def console():
        tx, ty = -11.6, y0 + 0.19
        out = [rbox("台面", (1.25, 0.32, 0.035), (tx, ty, F + 0.74), "胡桃木", 0.01),
               rbox("抽屉", (1.13, 0.26, 0.1), (tx, ty, F + 0.64), "胡桃木", 0.008)]
        for dx in (-0.55, 0.55):
            for dy in (-0.11, 0.11):
                out.append(kit.lathe([(0, 0), (0.016, 0), (0.022, 0.06), (0.03, 0.56), (0.036, 0.64), (0, 0.64)], seg(14, 8, 5),
                                     (tx + dx, ty + dy, F), None, PAL["胡桃木"], "桌腿"))
        for dx in (-0.28, 0.28):
            out.append(rbox("铜扣", (0.09, 0.016, 0.016), (tx + dx, ty + 0.14, F + 0.69), "黄铜", 0.004))
        for k in range(3):
            out.append(rbox("书", (0.24 - 0.02 * k, 0.18, 0.035), (tx - 0.36, ty, F + 0.775 + 0.036 * k), "书%d" % (k * 2 + 1), 0.004, 6 * k - 5))
        out.append(kit.lathe([(0, 0), (0.06, 0), (0.09, 0.08), (0.075, 0.16), (0.04, 0.2), (0.055, 0.23), (0, 0.23)], seg(22, 12, 7),
                             (tx + 0.34, ty, F + 0.775), None, PAL["陶瓷白"], "瓶"))
        for k in range(seg(9, 7, 4)):
            a = k * 2.399
            tip = Vector((tx + 0.34 + 0.1 * math.cos(a), ty + 0.07 * math.sin(a), F + 1.05 + 0.02 * (k % 3)))
            out.append(tube("枝", [(tx + 0.34, ty, F + 0.98), tip], 0.0035, "叶绿", 4))
            out.append(kit.cylinder(0.03, 0.012, tuple(tip), None, PAL[("彩黄", "彩白", "软垫粉")[k % 3]], "花", segments=seg(10, 7, 5)))
        out.append(kit.cylinder(0.1, 0.012, (tx, ty, F + 0.776), None, PAL["黄铜"], "铜盘", segments=seg(28, 14, 8)))
        return out

    built("F2L_走廊长条桌", console, r, "走廊长条桌", clickable=True, collide=True)

    def ottoman(px, col):
        def fn():
            py = y0 + 0.34
            out = [kit.lathe([(0, 0.1), (0.24, 0.1), (0.262, 0.14), (0.262, 0.34), (0.24, 0.4), (0.18, 0.43), (0.06, 0.445), (0, 0.438)],
                             seg(40, 40, 36), (px, py, F), None, PAL[col], "凳身")]
            out.append(tube("滚边", [(px + 0.262 * math.cos(a), py + 0.262 * math.sin(a), F + 0.34) for a in
                                   [2 * math.pi * i / seg(40, 40, 36) for i in range(seg(40, 40, 36))]], 0.011, "黄铜", 6, True))
            for k in range(4):
                a = k * math.pi / 2 + 0.78
                out.append(kit.cylinder(0.016, 0.1, (px + 0.17 * math.cos(a), py + 0.17 * math.sin(a), F), None, PAL["胡桃木"], "凳脚",
                                        r_top=0.028, segments=seg(10, 7, 5)))
            return out
        return fn

    for i, (px, col) in enumerate(((-18.35, "深绒"), (-14.0, "帘香槟"))):
        built("F2L_走廊软凳_%d" % i, ottoman(px, col), r, "走廊软凳", collide=True)

    # 第二排小画（挂得高一点，一样配画灯）
    PK = ("画_羊驼", "画_过山车", "画_城堡", "画_山", "画_花", "画_日落", "画_海", "画_喷泉")
    extra = ((-23.3, 1.55), (-22.55, 2.2), (-18.1, 2.12), (-16.4, 2.25), (-15.6, 1.45), (-14.75, 2.15), (-13.15, 2.05),
             (-11.6, 2.25), (-10.75, 1.45), (-9.95, 2.2), (-8.35, 2.1), (-7.65, 1.4))
    for i, (x, zb) in enumerate(extra):
        key = "框中"
        D(key, (x, y0, F + zb), 180, r, "孩子的画（画框）", role="wall_mounted")
        o = aquad("走廊画", PK[i % 8], (x + 0.2, y0 + 0.0385, F + zb + 0.05), (-0.4, 0, 0), (0, 0, 0.3))
        o.name = "F2L_走廊小画_%d" % i
        tg(o, r, "走廊里的画", role="wall_mounted")


def v5_web_extra():
    """琴房走廊以外的地毯换成有花纹的。"""
    r = "F2_CORR_W"
    x0, y0, x1, y1 = IB[r]
    rug("F2L_走廊长地毯", "地毯_廊", (x0 + x1) / 2 + 0.2, y0 + 0.75, x1 - x0 - 1.4, 0.92, r, "走廊长地毯", z=F + 0.012)


# ------------------------------------------------------------------ 料的纹理（网页版也带：颜色、法线、粗糙度）
PBR = os.path.join(ROOT, "blender", "out", "F2L_tex", "v5", "pbr")
_PM = json.load(open(os.path.join(PBR, "料图.json"), encoding="utf-8"))
_PCACHE = {}


def cls_of(name):
    n = name
    for p in ("F2L_网页_", "F2L_"):
        if n.startswith(p):
            n = n[len(p):]
            break

    def has(*ks):
        return any(k in n for k in ks)

    if has("灯泡", "绿灯", "出口绿", "玻璃", "glass", "Glass", "镜面", "_lamp", "水面", "FrontColor"):      # FrontColor=马桶，不贴木纹（样子由 qa/modules/F2L/v5c/改.py 上白瓷）
        return None
    if has("绒墙", "深绒", "帘香槟", "红毡", "毯子芥黄", "丝绒", "天鹅绒"):
        return "绒"
    if has("瓷砖", "防滑地砖"):
        return "瓷"
    if n == "琴房墙布":
        return "布"
    if n.endswith("墙") or n in ("吊顶白", "墙暖白", "墙石白", "石膏", "砖缝"):
        return "灰泥"
    if has("白漆", "漆_白", "陶瓷白", "白框", "象牙", "黑键", "乌木", "彩", "书", "绘本", "收纳箱", "隔板", "白板",
           "相框白", "相框黑", "苹果红", "梨黄", "橘", "风景", "铭牌", "城墙灰", "城顶红", "vase", "行李箱"):
        return "金" if n == "白板框" else "漆"
    if has("叶", "leaves", "petal", "Leaf"):
        return "叶"
    if has("黄铜", "黑铁", "钢", "相框金", "银管", "Metal", "Metall", "Screw", "chandelier", "lantern"):
        return "金"
    if has("地毯"):
        return "毯"
    if has("纸箱"):
        return "箱"
    if has("纸", "画布", "胶带"):
        return "纸"
    if has("橡胶", "软木", "饼干", "苹果肉"):
        return "粒"
    if has("石材", "环氧", "陶土", "陶泥"):
        return "石"
    if has("木", "胡桃", "云杉", "琴漆", "层板", "Wood", "wood", "Console", "bench", "Harp", "clock", "stolicka",
           "Washbasin", "side_table", "cello", "mirror", "Scene"):
        return "木"
    if has("软垫", "被子", "麻绳", "鼓皮", "linen", "布"):
        return "布"
    if has("皮革"):
        return "皮"
    return "漆"


def _pimg(fn, data=True):
    if fn not in _PCACHE:
        img = bpy.data.images.load(os.path.join(PBR, fn), check_existing=True)
        if data:
            img.colorspace_settings.name = "Non-Color"
        _PCACHE[fn] = img
    return _PCACHE[fn]


def _nr_nodes(nt, bs, prefix, r, strength):
    tr = nt.nodes.new("ShaderNodeTexImage")
    tr.image = _pimg(prefix + "_r.jpg")
    sp = nt.nodes.new("ShaderNodeSeparateColor")
    mu = nt.nodes.new("ShaderNodeMath")
    mu.operation = "MULTIPLY"
    mu.inputs[1].default_value = min(1.0, r / 0.85)
    nt.links.new(tr.outputs["Color"], sp.inputs["Color"])
    nt.links.new(sp.outputs["Green"], mu.inputs[0])
    nt.links.new(mu.outputs[0], bs.inputs["Roughness"])
    tn = nt.nodes.new("ShaderNodeTexImage")
    tn.image = _pimg(prefix + "_n.jpg")
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = strength
    nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bs.inputs["Normal"])


def dress(m, cls):
    md = _PM[cls]
    nt = m.node_tree
    bs = next((q for q in nt.nodes if q.type == "BSDF_PRINCIPLED"), None)
    if bs is None or bs.inputs["Base Color"].is_linked:
        return False
    if bs.inputs["Emission Strength"].default_value > 0.2 and sum(bs.inputs["Emission Color"].default_value[:3]) > 0.1:
        return False
    if bs.inputs["Transmission Weight"].default_value > 0.2 or bs.inputs["Alpha"].default_value < 0.9:
        return False
    c = list(bs.inputs["Base Color"].default_value[:3])
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = _pimg(cls + "_c.jpg", data=False)
    mx = nt.nodes.new("ShaderNodeMix")
    mx.data_type = "RGBA"
    mx.blend_type = "MULTIPLY"
    mx.inputs[0].default_value = 1.0
    nt.links.new(tx.outputs["Color"], mx.inputs[6])
    mx.inputs[7].default_value = tuple(min(1.0, v / md["mean"]) for v in c) + (1.0,)
    nt.links.new(mx.outputs[2], bs.inputs["Base Color"])
    if not bs.inputs["Roughness"].is_linked and not bs.inputs["Normal"].is_linked:
        _nr_nodes(nt, bs, cls, bs.inputs["Roughness"].default_value, md["strength"])
    m["x_pbr"] = cls
    return True


def box_uv(coll):
    """按真实尺寸给换了纹理的面铺 UV（世界坐标盒投影；共用网格用本地坐标×缩放）。"""
    from mathutils import Matrix
    bpy.context.view_layer.update()
    done = set()
    for o in kit._objs(coll):
        if o.type != "MESH" or o.data.name in done:
            continue
        me = o.data
        done.add(me.name)
        mats = list(me.materials)
        if not any(m and m.get("x_pbr") for m in mats):
            continue
        if not me.uv_layers:
            me.uv_layers.new(name="UVMap")
        uvl = me.uv_layers[0].data
        M = o.matrix_world.copy() if me.users == 1 else Matrix.Diagonal(o.matrix_world.to_scale()).to_4x4()
        N3 = M.to_3x3().inverted_safe().transposed()
        cos = [M @ v.co for v in me.vertices]
        for p in me.polygons:
            m = mats[p.material_index] if p.material_index < len(mats) else None
            if not m or not m.get("x_pbr"):
                continue
            tile = _PM[m["x_pbr"]]["tile"]
            n = N3 @ p.normal
            a, b, c = abs(n.x), abs(n.y), abs(n.z)
            i, j = (1, 2) if a >= b and a >= c else ((0, 2) if b >= c else (0, 1))
            for li in p.loop_indices:
                co = cos[me.loops[li].vertex_index]
                uvl[li].uv = (co[i] / tile, co[j] / tile)


def uv_norm(coll):
    """合并前把 UV 层名统一成一个，合完才不会串层。"""
    done = set()
    for o in kit._objs(coll):
        if o.type != "MESH" or o.data.name in done or not o.data.uv_layers:
            continue
        me = o.data
        done.add(me.name)
        while len(me.uv_layers) > 1:
            me.uv_layers.remove(me.uv_layers[-1])
        me.uv_layers[0].name = "UVMap"


def texture_all(coll):
    cnt = {}
    seen = set()
    for o in kit._objs(coll):
        if o.type != "MESH":
            continue
        for m in o.data.materials:
            if not m or m.name in seen:
                continue
            seen.add(m.name)
            if _img_nodes(m):
                continue
            cls = cls_of(m.name)
            if cls and m.node_tree and dress(m, cls):
                cnt[cls] = cnt.get(cls, 0) + 1
    for nm in ("F2L_画册", "F2L_画册湿"):
        for m in [q for q in bpy.data.materials if q.name.startswith(nm) and q.name.split("_网页")[0] == nm]:
            bs = next(q for q in m.node_tree.nodes if q.type == "BSDF_PRINCIPLED")
            if not bs.inputs["Normal"].is_linked:
                _nr_nodes(m.node_tree, bs, "画册", bs.inputs["Roughness"].default_value, 0.8)
    box_uv(coll)
    kit.log("套纹理 %s" % cnt)
    return cnt


def shrink_lib(coll, size):
    """库里的地板等大图缩到网页尺寸（只在导出进程里改，不落盘）。"""
    n = 0
    seen = set()
    for o in kit._objs(coll):
        if o.type != "MESH":
            continue
        for m in o.data.materials:
            if not m or m.name in seen or m.get("x_pbr") or "图集" in m.name or "画册" in m.name:
                continue
            seen.add(m.name)
            for nd in _img_nodes(m):
                if max(nd.image.size) > size:
                    nd.image = nd.image.copy()
                    nd.image.scale(size, size)
                    nd.image.pack()
                    n += 1
    return n


def mobile_mats(coll):
    """手机版：颜色图减半，法线、粗糙度图不带。"""
    half = bpy.data.images.load(os.path.join(ROOT, "blender", "out", "F2L_tex", "v5", "画册_512.png"), check_existing=True)
    seen = set()
    for o in kit._objs(coll):
        if o.type != "MESH":
            continue
        for m in o.data.materials:
            if not m or m.name in seen or not m.node_tree:
                continue
            seen.add(m.name)
            nt = m.node_tree
            bs = next((q for q in nt.nodes if q.type == "BSDF_PRINCIPLED"), None)
            if bs is None or not _img_nodes(m):
                continue
            for sock in ("Normal", "Roughness"):
                if bs.inputs[sock].is_linked:
                    bs.inputs[sock].default_value = bs.inputs[sock].default_value
                    nt.links.remove(bs.inputs[sock].links[0])
                    if sock == "Roughness":
                        md = m.get("x_pbr")
                        bs.inputs["Roughness"].default_value = 0.7 if not md or md not in ("漆", "瓷", "金") else 0.35
            used = bs.inputs["Base Color"].links[0].from_node if bs.inputs["Base Color"].is_linked else None
            for nd in [q for q in nt.nodes if q.type == "TEX_IMAGE" and q.image]:
                if nd != used and not any(l.to_node == used for l in nd.outputs["Color"].links):
                    nt.nodes.remove(nd)
                elif m.name.startswith("F2L_画册"):
                    nd.image = half
                elif m.get("x_pbr"):
                    nd.image = _pimg(m["x_pbr"] + "_c_m.jpg", data=False)
    return len(seen)
