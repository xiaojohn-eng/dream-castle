# -*- coding: utf-8 -*-
# F2L 第 6 版：游戏要用的件（蛋形小人高 1.10、宽 0.72）。由 F2L.py 末尾 exec 进它自己的命名空间（排在 F2L_v5.py 后面）。
# 约定见 00-设计/第 6 版-模型互动接口约定.md：会动会用的件一件一个节点、一件一份网格，不链接复制。
from mathutils import Matrix, Vector   # noqa: E402

TEX_OK = TEX_OK + ("F2L_地琴漆", "F2L_大画布料") + tuple("F2L_画布_%02d料" % i for i in range(1, 6))
NOMERGE.update(OLD_NAMES)      # 旧版里单独的件，别让新东西把它们并掉


def set_origin(o, p):
    """把原点挪到 p（世界坐标），形状不动；手机版轻网格一起挪。"""
    p = Vector(p)
    T = Matrix.Translation(Vector(o.location) - p)       # 只挪差值，挪过一次的再挪也对
    o.data.transform(T)
    o.location = p
    if o.name in LITE:
        LITE[o.name].transform(T)


def base_origin(o):
    """原点放到自己底部正中。"""
    co = [v.co for v in o.data.vertices]
    lo = [min(c[i] for c in co) for i in range(3)]
    hi = [max(c[i] for c in co) for i in range(3)]
    set_origin(o, o.location + Vector(((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2])))


def mid_origin(o):
    co = [v.co for v in o.data.vertices]
    lo = [min(c[i] for c in co) for i in range(3)]
    hi = [max(c[i] for c in co) for i in range(3)]
    set_origin(o, o.location + Vector([(lo[i] + hi[i]) / 2 for i in range(3)]))


def part(name, fn, room, label, origin="base", grab=False, sit=False, **kw):
    """一件游戏能认的东西：单独节点、单独网格、不并进别的件。"""
    j = built(name, fn, room, label, **kw)
    NOMERGE.add(j.name)
    if origin == "base":
        base_origin(j)
    elif origin == "mid":
        mid_origin(j)
    if grab:
        j["x_grab"] = True
    if sit:
        j["x_sit"] = True
    return j


def img_mat(key, fn, rough=0.6, coat=0.0):
    if key in PAL:
        return PAL[key]
    img = bpy.data.images.load(os.path.join(ROOT, "blender", "out", "F2L_tex", "v5", fn), check_existing=True)
    m = bpy.data.materials.new(key)
    nt = m.node_tree
    bs = nt.nodes.get("Principled BSDF")
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = img
    tx.extension = "EXTEND"
    nt.links.new(tx.outputs["Color"], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Coat Weight"].default_value = coat
    bs.inputs["Coat Roughness"].default_value = 0.08
    PAL[key] = m
    return m


def canvas(name, label, room, bl, U, V, mat, **kw):
    """能画的画布：只有正面一个平面，贴图坐标 0–1 铺满。"""
    bl, U, V = Vector(bl), Vector(U), Vector(V)
    o = mesh_uv(name, [tuple(bl), tuple(bl + U), tuple(bl + U + V), tuple(bl + V)], [(0, 1, 2, 3)],
                [[(0, 0), (1, 0), (1, 1), (0, 1)]], mat)
    o.name = name
    tg(o, room, label, clickable=True, x_paint=True, float_ok=True, **kw)
    NODEC.add(o.name)
    NOMERGE.add(o.name)
    mid_origin(o)
    return o


def game_materials():
    img_mat("F2L_地琴漆", "地琴键.png", 0.2, 0.7)
    pm("鼓漆红", "#A3202B", 0.18, coat=0.8)
    pm("镲铜", "#C9A04C", 0.3, metallic=1.0)
    pm("鼓皮", "#EDE4CB", 0.65)
    pm("地琴毯", "#1F2A4A", 0.95)
    pm("画笔木", "#B9813F", 0.4, coat=0.3)


# ------------------------------------------------------------------ 地板大钢琴：两个八度 24 键，踩着弹
FP_X1, FP_Y0, FP_W, FP_L = -10.05, 0.95, 0.35, 1.4


def floor_piano():
    r = "F2_PIANO"
    z0 = F + 0.012
    x0 = FP_X1 - 14 * FP_W
    cx, cy = (x0 + FP_X1) / 2, FP_Y0 + FP_L / 2

    def mat_():
        out = [rbox("毯面", (14 * FP_W + 0.12, FP_L + 0.12, 0.011), (cx, cy, F + 0.001), "地琴毯", 0.004)]
        for dy in (-FP_L / 2 - 0.075, FP_L / 2 + 0.075):
            out.append(rbox("铜边", (14 * FP_W + 0.18, 0.03, 0.016), (cx, cy + dy, F + 0.001), "黄铜", 0.004))
        for dx in (-7 * FP_W - 0.075, 7 * FP_W + 0.075):
            out.append(rbox("铜边", (0.03, FP_L + 0.12, 0.016), (cx + dx, cy, F + 0.001), "黄铜", 0.004))
        return out

    part("F2L_地琴毯", mat_, r, "地板大钢琴的地毯", role="floor", origin="base")

    def key(num, x, y, lx, ly, zz, h, black, label):
        def fn():
            if LOD == "mob":
                o = kit.box((lx, ly, h), (x, y, zz), None, PAL["F2L_地琴漆"], "键", anchor="bottom")
            else:
                o = kit.beveled_box((lx, ly, h), (x, y, zz), None, PAL["F2L_地琴漆"], "键", anchor="bottom",
                                    width=0.009 if not black else 0.006, segments=1)
            bpy.context.view_layer.update()
            me = o.data
            if not me.uv_layers:
                me.uv_layers.new(name="UVMap")
            uvl = me.uv_layers[0].data
            M = o.matrix_world
            u0 = 0.5 if black else 0.0
            for p in me.polygons:
                for li in p.loop_indices:
                    co = M @ me.vertices[me.loops[li].vertex_index].co
                    u = max(0.0, min(1.0, (co.x - (x - lx / 2)) / lx))
                    v = max(0.0, min(1.0, (co.y - (y - ly / 2)) / ly))
                    uvl[li].uv = (u0 + 0.004 + u * 0.492, 0.002 + v * 0.996)
            return [o]

        nm = "F2L_地琴_%02d" % num
        j = built(nm, fn, r, label, clickable=True)
        NOMERGE.add(j.name)
        set_origin(j, (x, y, zz + h))          # 原点在键面正中
        j["x_bounce"] = True
        return j

    white_names = ("哆", "来", "咪", "发", "嗦", "拉", "西")
    order = ("W", "B", "W", "B", "W", "W", "B", "W", "B", "W", "B", "W")
    num, wi = 0, 0
    for octave in range(2):
        for k in order:
            num += 1
            if k == "W":
                x = FP_X1 - (wi + 0.5) * FP_W          # 01 在东头，往西越来越高
                key(num, x, cy, FP_W - 0.012, FP_L, z0, 0.04, False, "地板钢琴白键（%s）" % white_names[wi % 7])
                wi += 1
            else:
                x = FP_X1 - wi * FP_W
                key(num, x, FP_Y0 + 0.43, 0.2, 0.86, z0 + 0.04, 0.014, True, "地板钢琴黑键")
    return num


# ------------------------------------------------------------------ 一套小鼓（打鼓的人坐南边、脸朝北）
def drum_kit():
    r = "F2_PIANO"
    CX, CY = -8.15, 1.7

    def ring(c, rad, axis, rr, m, n):
        a = Vector(axis).normalized()
        u = a.orthogonal().normalized()
        v = a.cross(u)
        pts = [Vector(c) + (u * math.cos(2 * math.pi * i / n) + v * math.sin(2 * math.pi * i / n)) * rad for i in range(n)]
        return tube("圈", [tuple(p) for p in pts] + [tuple(pts[0])], rr, m, seg(8, 5, 4))

    def disc(c, rad, axis, m, th=0.006):
        a = Vector(axis).normalized()
        o = kit.cylinder(rad, th, (0, 0, 0), None, PAL[m], "面", segments=seg(40, 40, 36))
        q = Vector((0, 0, 1)).rotation_difference(a)
        o.rotation_mode = "QUATERNION"
        o.rotation_quaternion = q
        o.location = Vector(c)
        return o

    def legs(x, y, h, spread, m="不锈钢"):
        out = [tube("杆", [(x, y, F + 0.12), (x, y, F + h)], 0.011, m, seg(8, 5, 4))]
        for k in range(3):
            a = math.radians(90 + 120 * k)
            out.append(tube("脚", [(x, y, F + 0.18), (x + spread * math.cos(a), y + spread * math.sin(a), F + 0.008)],
                            0.009, m, seg(8, 4, 4)))
        return out

    def drum(key, label, c, rad, depth, axis, stand=None, head_label=None):
        a = Vector(axis).normalized()
        c = Vector(c)

        def shell():
            out = [disc(c, rad, a, "鼓漆红", depth)]
            for t in (0.0, depth):
                out.append(ring(c + a * t, rad + 0.004, a, 0.011, "不锈钢", seg(40, 40, 36)))
            u = a.orthogonal().normalized()
            v = a.cross(u)
            if LOD != "mob":
                for k in range(8):
                    d = u * math.cos(k * math.pi / 4) + v * math.sin(k * math.pi / 4)
                    out.append(tube("耳", [tuple(c + a * depth * 0.22 + d * (rad + 0.012)),
                                          tuple(c + a * depth * 0.78 + d * (rad + 0.012))], 0.008, "不锈钢", 6))
            if stand:
                out += stand()
            return out

        part("F2L_鼓_" + key, shell, r, label, clickable=True, origin="base")
        part("F2L_鼓面_" + key, lambda: [disc(c + a * (depth + 0.001), rad - 0.008, a, "鼓皮")], r,
             head_label or (label + "的鼓面"), origin="mid", clickable=True)

    def kick_extra():
        out = []
        for sx in (-1, 1):
            out.append(tube("撑脚", [(CX + sx * 0.22, CY + 0.34, F + 0.2), (CX + sx * 0.34, CY + 0.42, F + 0.008)], 0.012, "不锈钢", 6))
        out.append(rbox("踏板", (0.09, 0.22, 0.025), (CX, CY - 0.08, F + 0.002), "不锈钢", 0.006))
        out.append(tube("槌", [(CX, CY - 0.02, F + 0.04), (CX, CY + 0.075, F + 0.22)], 0.007, "不锈钢", 6))
        out.append(tube("通鼓架", [(CX, CY + 0.2, F + 0.49), (CX, CY + 0.2, F + 0.68)], 0.016, "不锈钢", 8))
        for sx in (-1, 1):
            out.append(tube("通鼓臂", [(CX, CY + 0.2, F + 0.66), (CX + sx * 0.17, CY + 0.18, F + 0.68)], 0.012, "不锈钢", 6))
        return out

    drum("底鼓", "大鼓", (CX, CY + 0.08, F + 0.255), 0.24, 0.3, (0, 1, 0), stand=kick_extra)
    tilt = (0.0, -0.22, 0.975)
    drum("通鼓_1", "小嗵鼓", (CX - 0.18, CY + 0.2, F + 0.62), 0.125, 0.14, tilt)
    drum("通鼓_2", "中嗵鼓", (CX + 0.19, CY + 0.2, F + 0.61), 0.14, 0.15, tilt)
    drum("军鼓", "军鼓", (CX - 0.42, CY - 0.2, F + 0.45), 0.15, 0.12, (0, 0, 1),
         stand=lambda: legs(CX - 0.42, CY - 0.2, 0.45, 0.17))
    drum("落地鼓", "落地鼓", (CX + 0.43, CY - 0.18, F + 0.27), 0.17, 0.28, (0, 0, 1),
         stand=lambda: [tube("腿", [(CX + 0.43 + 0.19 * math.cos(a), CY - 0.18 + 0.19 * math.sin(a), F + 0.44),
                                   (CX + 0.43 + 0.22 * math.cos(a), CY - 0.18 + 0.22 * math.sin(a), F + 0.008)], 0.009,
                             "不锈钢", 6) for a in (0.5, 2.6, 4.7)])

    def cymbal(x, y, z, rad):
        prof = [(0, 0.03), (0.035, 0.028), (0.055, 0.012), (rad, 0.0), (rad, -0.004), (0.055, 0.006), (0.0, 0.02)]
        return kit.lathe(prof, seg(36, 22, 12), (x, y, z), None, PAL["镲铜"], "镲")

    for key, label, x, y, zz, rad in (("踩镲", "踩镲", CX - 0.66, CY + 0.02, 0.70, 0.15),
                                      ("吊镲", "吊镲", CX - 0.5, CY + 0.42, 0.98, 0.2),
                                      ("叮叮镲", "叮叮镲", CX + 0.52, CY + 0.32, 0.88, 0.22)):
        part("F2L_" + key, lambda x=x, y=y, zz=zz: legs(x, y, zz, 0.2), r, label + "的架子", clickable=True)

        def plates(x=x, y=y, zz=zz, rad=rad, key=key):
            out = [cymbal(x, y, F + zz, rad)]
            if key == "踩镲":
                out.append(cymbal(x, y, F + zz - 0.035, rad))
            out.append(kit.cylinder(0.014, 0.025, (x, y, F + zz + 0.025), None, PAL["不锈钢"], "帽", segments=seg(10, 6, 4)))
            return out

        part("F2L_镲片_" + key, plates, r, label + "的镲片", origin="mid", clickable=True)

    def stool():
        x, y = CX - 0.05, CY - 0.57
        out = [kit.lathe([(0, 0), (0.17, 0), (0.18, 0.035), (0.17, 0.07), (0, 0.078)], seg(40, 40, 36), (x, y, F + 0.32), None,
                         PAL["皮革黑"], "凳面")]
        out += legs(x, y, 0.33, 0.18)
        return out

    part("F2L_鼓凳", stool, r, "鼓凳", sit=True, collide=True)
    for i, dx in enumerate((-0.035, 0.045)):
        def stick(dx=dx):
            x, y, zz = CX - 0.42 + dx, CY - 0.2, F + 0.585
            out = [tube("棒", [(x, y - 0.17, zz), (x + dx * 0.5, y + 0.15, zz)], 0.009, "画笔木", seg(8, 5, 4)),
                   kit.lathe([(0, 0), (0.014, 0.012), (0, 0.026)], seg(10, 8, 6), (x + dx * 0.5, y + 0.155, zz - 0.013), None,
                             PAL["画笔木"], "头")]
            return out

        part("F2L_鼓棒_%d" % (i + 1), stick, r, "鼓棒", grab=True)
    rug("F2L_鼓毯", "地毯_听", CX, CY, 1.66, 1.6, r, "鼓下面的小地毯")


# ------------------------------------------------------------------ 唱机单独一件
def record_player():
    r = "F2_PIANO"
    cx, cy = -10.75, IB[r][3] - 0.3

    def fn():
        out = [rbox("唱机", (0.42, 0.34, 0.09), (cx - 0.6, cy, F + 0.775), "云杉板", 0.012)]
        out.append(kit.cylinder(0.14, 0.01, (cx - 0.63, cy, F + 0.865), None, PAL["乌木"], "唱片", segments=seg(40, 16, 8)))
        out.append(kit.cylinder(0.045, 0.012, (cx - 0.63, cy, F + 0.866), None, PAL["苹果红"], "唱片心", segments=seg(24, 10, 6)))
        out.append(tube("唱臂", [(cx - 0.43, cy + 0.11, F + 0.9), (cx - 0.47, cy - 0.02, F + 0.895),
                               (cx - 0.56, cy - 0.07, F + 0.878)], 0.007, "黄铜", seg(8, 4, 4)))
        return out

    j = part("F2L_唱机", fn, r, "唱片机", clickable=True)
    j["x_switch"] = "record"


# ------------------------------------------------------------------ 画架（自己做的，画布单独一件）
def easel(name, label, x, y, turn, cnum, w=0.82, h=0.66, **kw):
    """turn：0 朝南，90 朝东，180 朝北。"""
    r = "F2_ART"
    R = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(math.radians(turn), 4, "Z") @ Matrix.Translation((-x, -y, 0))

    def fn():
        top = (x, y + 0.1, F + 1.62)
        out = []
        for dx in (-0.34, 0.34):
            out.append(tube("前腿", [(x + dx, y - 0.14, F), (x + dx * 0.12, top[1], top[2])], 0.022, "橡木家具", seg(8, 5, 4)))
        out.append(tube("后腿", [(x, y + 0.48, F), top], 0.022, "橡木家具", seg(8, 5, 4)))
        out.append(rbox("画托", (w + 0.14, 0.1, 0.035), (x, y - 0.11, F + 0.46), "橡木家具", 0.006))
        out.append(rbox("画夹", (0.16, 0.05, 0.05), (x, y - 0.01, F + 0.495 + h), "橡木家具", 0.006))
        for k in range(seg(6, 4, 2)):
            col = ("彩红", "彩黄", "彩蓝", "彩绿", "彩紫", "彩橙")[k]
            out.append(kit.cylinder(0.014, 0.085, (x - w / 2 + 0.05 + 0.11 * k, y - 0.135, F + 0.51), (0, 90, 8 * k),
                                    PAL[col], "颜料管", segments=seg(10, 6, 4)))
        lean = 0.075
        out.append(raw("画布背", [(x - w / 2, y - 0.07, F + 0.496), (x + w / 2, y - 0.07, F + 0.496),
                              (x + w / 2, y - 0.07 + lean, F + 0.496 + h), (x - w / 2, y - 0.07 + lean, F + 0.496 + h)],
                       [(3, 2, 1, 0)], "画布边"))
        for sx in (-w / 2, w / 2):
            out.append(tube("画布边", [(x + sx, y - 0.082, F + 0.496), (x + sx, y - 0.082 + lean, F + 0.496 + h)],
                            0.012, "画布边", seg(8, 4, 4)))
        for o in out:
            bpy.context.view_layer.update()
            o.matrix_world = R @ o.matrix_world
        return out

    part(name, fn, r, label, collide=True, **kw)
    m = img_mat("F2L_画布_%02d料" % cnum, "画布_%02d.png" % cnum, 0.35 if cnum <= 2 else 0.8, 0.25 if cnum <= 2 else 0.0)
    pts = [R @ Vector(p) for p in ((x - w / 2, y - 0.096, F + 0.496), (x + w / 2, y - 0.096, F + 0.496),
                                   (x - w / 2, y - 0.096 + 0.075, F + 0.496 + h))]
    canvas("F2L_画布_%02d" % cnum, "画架上能画的画布", r, pts[0], pts[1] - pts[0], pts[2] - pts[0], m)


def easels():
    x0 = IB["F2_ART"][0]
    y0 = IB["F2_ART"][1]
    easel("F2L_没干的画架", "画架", -19.15, 8.34, 180, 1)
    easel("F2L_画羊驼的画架", "画架", -17.35, 8.69, 180, 2, 0.66, 0.53)
    easel("F2L_画架（画着画）", "画架（画着画）", x0 + 1.45, 9.1, 90, 3, 0.66, 0.53, asset="easel_painted")
    easel("F2L_画架_西", "画架", x0 + 1.25, 6.2, 90, 4, 0.66, 0.53)
    easel("F2L_画架_南", "画架", -18.25, y0 + 1.45, 180, 5, 0.66, 0.53)


# ------------------------------------------------------------------ 一面墙的大画布（4.0 × 2.2 米）
def big_canvas():
    r = "F2_ART"
    x1 = IB[r][2]
    ya, yb, z0, z1 = 4.9, 8.9, F + 0.12, F + 2.32
    canvas("F2L_大画布", "给一家人泼颜料的大画布", r, (x1 - 0.03, yb, z0), (0, ya - yb, 0), (0, 0, z1 - z0),
           img_mat("F2L_大画布料", "大画布.png", 0.75))

    def frame():
        out = []
        for zz in (z0 - 0.045, z1):
            out.append(rbox("框", (0.05, yb - ya + 0.09, 0.045), (x1 - 0.028, (ya + yb) / 2, zz), "橡木家具", 0.008))
        for yy in (ya - 0.022, yb + 0.022):
            out.append(rbox("框", (0.05, 0.045, z1 - z0), (x1 - 0.028, yy, z0), "橡木家具", 0.008))
        rnd = random.Random(31)
        for k in range(seg(26, 18, 0)):          # 框上、墙上泼出去的颜料点
            y = rnd.uniform(ya - 0.25, yb + 0.25)
            z = z1 + rnd.uniform(0.06, 0.2) if k % 2 else rnd.uniform(F + 0.05, F + 0.5)
            if not k % 2:
                y = rnd.choice((ya - rnd.uniform(0.07, 0.3), yb + rnd.uniform(0.07, 0.3)))
            m = seg(12, 8, 5)
            rr = rnd.uniform(0.012, 0.045)
            pts = [(x1 - 0.004, y + rr * rnd.uniform(0.5, 1.4) * math.sin(2 * math.pi * i / m),
                    z + rr * rnd.uniform(0.5, 1.4) * math.cos(2 * math.pi * i / m)) for i in range(m)]
            f = raw("点", pts, [tuple(range(m))], "彩" + rnd.choice(("红", "橙", "黄", "绿", "蓝", "紫", "粉", "天蓝")))
            if f.data.polygons[0].normal.x > 0:
                f.data.flip_normals()
            out.append(f)
        return out

    part("F2L_大画布框", frame, r, "大画布的木框", role="wall_mounted", origin="base")


# ------------------------------------------------------------------ 8 桶颜料、画笔、调色盘
COLS8 = (("红", "红色"), ("橙", "橙色"), ("黄", "黄色"), ("绿", "绿色"), ("天蓝", "天蓝色"), ("蓝", "蓝色"),
         ("紫", "紫色"), ("粉", "粉色"))


def paint_set():
    r = "F2_ART"
    bx = -17.4
    for i, (c, cn) in enumerate(COLS8):
        y = 5.05 + 0.27 * i
        mat = "彩" + c

        def bucket(y=y, mat=mat, i=i):
            R = 0.11
            out = [kit.lathe([(0, 0), (R * 0.86, 0), (R, 0.21), (R * 1.06, 0.215), (R * 1.06, 0.228), (R * 0.93, 0.228),
                              (R * 0.9, 0.2)], seg(40, 40, 36), (bx, y, F), None, PAL["漆_走廊白"], "桶身"),
                   kit.cylinder(R * 0.915, 0.008, (bx, y, F + 0.185), None, PAL[mat], "颜料", segments=seg(40, 40, 36)),
                   kit.lathe([(R * 0.93, 0.0), (R * 0.99, 0.002), (R * 0.965, 0.07), (R * 0.93, 0.068)], seg(40, 40, 36),
                             (bx, y, F + 0.085), None, PAL[mat], "色带")]
            out.append(tube("提手", [(bx + R * 1.04 * math.cos(a), y + 0.05 * math.sin(a), F + 0.2 + R * 0.45 * math.sin(a))
                                   for a in [math.pi * k / 8 for k in range(9)]], 0.004, "不锈钢", seg(6, 4, 3)))
            if LOD != "mob":
                rnd = random.Random(100 + i)
                for k in range(3):                       # 沿桶口流下来的几道
                    a = rnd.uniform(0, 6.28)
                    L = rnd.uniform(0.04, 0.1)
                    q = [(bx + R * 1.072 * math.cos(a + da), y + R * 1.072 * math.sin(a + da), F + z)
                         for da, z in ((-0.12, 0.229), (-0.05, 0.229 - L), (0.05, 0.229 - L), (0.12, 0.229))]
                    out.append(raw("流", q, [(0, 1, 2, 3)], mat))
            return out

        part("F2L_颜料桶_%02d" % (i + 1), bucket, r, "一桶%s颜料" % cn, grab=True, clickable=True)

        def brush(y=y, mat=mat, i=i):
            a = 2.2 + 0.7 * (i % 3)
            b = Vector((bx + 0.03 * math.cos(a), y + 0.03 * math.sin(a), F + 0.13))
            d = Vector((0.3 * math.cos(a), 0.3 * math.sin(a), 0.92)).normalized()
            n = seg(8, 5, 4)
            return [tube("毛", [b, b + d * 0.07], 0.02, mat, n),
                    tube("箍", [b + d * 0.07, b + d * 0.115], 0.016, "不锈钢", n),
                    tube("杆", [b + d * 0.115, b + d * 0.43], 0.011, "画笔木", n)]

        part("F2L_画笔_%02d" % (i + 1), brush, r, "%s的大画笔" % cn, grab=True)

    def palette(px, py, pz):
        def fn():
            m = seg(32, 18, 10)
            oval = [(px + 0.2 * math.cos(2 * math.pi * i / m), py + 0.145 * math.sin(2 * math.pi * i / m)) for i in range(m)]
            out = [kit.extrude_polygon(oval, pz, pz + 0.01, PAL["云杉板"], "板")]
            for k, (c, _) in enumerate(COLS8):
                a = 0.4 + k * 0.72
                out.append(kit.lathe([(0, 0), (0.03, 0), (0.022, 0.01), (0, 0.013)], seg(14, 8, 5),
                                     (px + 0.135 * math.cos(a), py + 0.095 * math.sin(a), pz + 0.01), None, PAL["彩" + c], "团"))
            return out
        return fn

    part("F2L_调色盘_01", palette(-19.85, 7.73, F + 0.615), r, "沾满颜料的调色盘", grab=True)
    part("F2L_调色盘_02", palette(-17.4, 4.66, F + 0.002), r, "沾满颜料的调色盘", grab=True)

    def stool():
        sx, sy = -19.85, 7.75
        out = [kit.cylinder(0.18, 0.035, (sx, sy, F + 0.58), None, PAL["橡木家具"], "凳面", segments=seg(40, 40, 36))]
        for dx in (-0.12, 0.12):
            for dy in (-0.12, 0.12):
                out.append(tube("凳腿", [(sx + dx * 1.25, sy + dy * 1.25, F), (sx + dx, sy + dy, F + 0.59)], 0.018,
                                "橡木家具", seg(8, 5, 4)))
        return out

    part("F2L_画凳", stool, r, "画凳", sit=True)


# ------------------------------------------------------------------ 墙上乐器和凳子：游戏要抱、要坐
def game_instruments():
    for o in list(ROOT_COLL.all_objects):
        if o.type != "MESH":
            continue
        n = o.name
        if n.startswith("F2L_墙上"):
            NOMERGE.add(n)
            if n != "F2L_墙上琴弓":
                base_origin(o)
                o["x_grab"] = True
        elif n == "F2L_节拍器":
            NOMERGE.add(n)
            base_origin(o)
            o["x_grab"] = True
        elif n == "F2L_琴凳" or n.startswith("F2L_走廊软凳"):
            NOMERGE.add(n)
            base_origin(o)


# ------------------------------------------------------------------ 面数：圆的、带曲面的件再减一道
_SMOOTH = ("墙上吉他", "墙上小提琴", "墙上儿童提琴", "墙上尤克里里", "墙上圆号", "墙上小号", "墙上长笛", "墙上铃鼓", "鼓_", "鼓面_", "镲",
           "颜料桶", "画笔_", "调色盘", "壁龛", "静物台", "花台", "软凳", "颜料水槽", "画笔桶", "卷起来", "搭着的毯子", "边几和茶点",
           "琴盒", "唱机", "软墙板", "长条桌", "小围裙", "帘系带", "帘头", "鼓凳", "陶罐")
_old_web, _old_mobile, _old_merge = web_version, mobile_version, merge_small
# 检查第 9 条：这些圆件源头给足段数（≥36），两档都不再减面
_ROUND = ("src_高凳", "src_绿植", "画凳", "静物台", "落地扇", "鼓凳", "颜料桶", "F2L_鼓_", "鼓面_", "走廊软凳", "拉坯机", "泥坯",
          "边几和茶点")


def _keep_round(coll):
    NODEC.update(o.name for o in kit._objs(coll) if any(k in o.name for k in _ROUND))


def web_version(coll, asset_ratio=0.3, own_ratio=0.5):      # noqa: F811
    _keep_round(coll)
    _old_web(coll, asset_ratio, own_ratio)

    def pick(o, t):
        return 0.45 if t > 120 and o.name not in NODEC and any(k in o.name for k in _SMOOTH) else None

    kit.log("网页版：圆件再减 %d 个" % decimate(coll, pick, "_网页圆"))


def mobile_version(coll):      # noqa: F811
    _keep_round(coll)
    r = _old_mobile(coll)

    def pick(o, t):
        n = o.name
        if n in NODEC or t <= 120 or o.get("x_atlas") or "地琴" in n or "画布" in n or "地毯" in n:
            return None
        if any(k in n for k in _SMOOTH):
            return 0.4
        if o.get("asset") or o.data.users > 1:       # 素材和实例
            return 0.38
        if any(k in n for k in ("静物台", "颜料水槽", "谱架", "水晶吊灯", "墙上圆号", "长条桌")):
            return 0.55
        if any(k in n for k in ("懒人沙发", "雕花镜", "花瓶", "白色三角钢琴")):
            return 0.55
        return None

    kit.log("手机版：再减 %d 个" % decimate(coll, pick, "_手机减"))
    return r


def merge_small(coll):      # noqa: F811
    r = _old_merge(coll)
    o = coll.all_objects.get("F2L_合并_F2_ART_陶泥")
    if o and not coll.all_objects.get("F2L_合并_F2_ART_陶泥_0"):
        o.name = "F2L_合并_F2_ART_陶泥_0"           # 旧版叫这个名，别让网页找不到
    return r


# ------------------------------------------------------------------ 防倒：高柜、钟、层架顶上两只角码贴墙；梯子两只挂钩
def brackets():
    names = ("F2L_落地钟", "F2L_乐谱柜", "F2L_颜料柜", "F2L_晾陶罐架", "F2L_分格收纳柜", "F2L_折叠梯")
    todo = [o for o in ROOT_COLL.all_objects if o.name in names or o.name.startswith("F2L_层架立柱_")]
    parts_ = {}
    for o in todo:
        r = o.get("room") or ""
        lo, hi = world_bbox(o)
        x0, y0, x1, y1 = IB[r]
        # 背靠哪面墙：离得最近的那面；差不多近时挑挨墙那边更长的
        gaps = {"w": lo[0] - x0, "e": x1 - hi[0], "s": lo[1] - y0, "n": y1 - hi[1]}
        near = [k for k in gaps if gaps[k] <= min(gaps.values()) + 0.08]
        side = max(near, key=lambda k: (hi[1] - lo[1]) if k in "we" else (hi[0] - lo[0]))
        ax = 1 if side in "we" else 0                  # 沿墙的方向
        d = 0 if side in "we" else 1                   # 朝墙的方向
        sign = -1 if side in "ws" else 1
        wall = {"w": x0, "e": x1, "s": y0, "n": y1}[side]
        back = lo[d] if sign < 0 else hi[d]
        clock = o.name.endswith("落地钟")
        top = hi[2] - (0.16 if clock else 0.0)
        L = hi[ax] - lo[ax]
        inset = L * 0.28 if clock else 0.025
        if abs(wall - back) > 0.45:
            kit.log("角码：%s 离墙 %.2f，没装" % (o.name, abs(wall - back)))
            continue
        for u in (lo[ax] + inset, hi[ax] - inset):
            a, b = wall, back - sign * (0.12 if clock else 0.06)
            flat = [0.0, 0.0, top, 0.0, 0.0, 0.008, 0]
            flat[ax], flat[d] = u, (a + b) / 2
            flat[3 + ax], flat[3 + d] = 0.04, abs(a - b)
            up = [0.0, 0.0, top + 0.035, 0.0, 0.0, 0.07, 0]
            up[ax], up[d] = u, wall - sign * 0.003
            up[3 + ax], up[3 + d] = 0.04, 0.006
            parts_.setdefault(r, []).extend([tuple(flat), tuple(up)])
        kit.log("角码：%s 靠 %s 墙，高 %.2f" % (o.name, side, top - F))
    for r, bx in parts_.items():
        br = cuboids("F2L_角码_" + r, bx, PAL["不锈钢"])
        tg(br, r, "防倒角码", role="wall_mounted")
        NOMERGE.add(br.name)


# ------------------------------------------------------------------ 打开关：灯、能坐的
def game_flags():
    import re
    hp = ROOT_COLL.all_objects.get("F2L_墙上的小手印")
    if hp:
        hp["x_mobile_drop"] = True
    bk = ROOT_COLL.all_objects.get("F2L_画笔桶")      # 手机版：有 8 支能抱的大画笔了，装饰笔桶省掉
    if bk:
        bk["x_mobile_drop"] = True
    for o in ROOT_COLL.all_objects:
        if o.type != "MESH":
            continue
        lab = o.get("label_zh") or ""
        if re.search("琴灯|壁灯|吊灯|落地灯", o.name) and "画灯" not in o.name:
            o["x_switch"] = "lamp"
        if re.search("琴凳|画凳|高凳|软凳|鼓凳|听琴椅|长沙发|长凳|陶艺凳", o.name + lab):
            o["x_sit"] = True
