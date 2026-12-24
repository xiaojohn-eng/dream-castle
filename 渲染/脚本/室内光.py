# -*- coding: utf-8 -*-
"""室内光.py —— 屋里的光只管这一处：白天、傍晚、夜晚，灯、天光、窗外景、白平衡、曝光一次定好。标准见 00-设计/第 5 版-室内光约定.md。

    import 室内光
    室内光.apply("白天", 镜头)     # 天空、相机、ggr.preset 都设好以后、出图以前，室内每张叫一次（接口见 室内光-接口.md）
    这张图一出完就自动把场景改回原样，所以同一批里的户外镜头不受影响。镜头自己写的「曝光」不听，曝光都是现量的。
    室内光.用(场景, 天="白天", 层="日光" / "灯光" / "全", 固定=None)   # 烘焙分两层、或几张图要用同一组数时用；用完自己叫 室内光.还原()

返回 {"日光倍数","灯倍数","窗外景倍数","曝光","白平衡","秒",...}；中间出了错就全部还原，返回 {"错":...}，照旧出图。
只改内存里的场景，不存盘。层="日光" / "灯光"：只留一层（烘焙分两层用），默认 "全"。

道理：场景里灯是按真瓦数写的，太阳和天却只有真的几百分之一，所以大白天也是灯说了算，又黄又暗。
先出三张小图（日光、窗外景、灯各一张），量出各有多亮，再定日光乘多少、曝光多少、白平衡几度。
"""
import json
import os
import time

import bpy
import numpy as np
from mathutils import Vector

# 灯=灯乘多少；灯占比=灯光在屋里总光里占几成；日光=日光倍数的上下限；平均=整张平均亮度要到多少；红减蓝=白东西的红减蓝要到多少；
# 窗比屋=窗外景比屋里亮几倍；色温=白平衡的上下限
数 = {
    "白天": {"灯": 0.3, "灯占比": 0.20, "日光": (6.0, 150.0), "平均": 138, "红减蓝": 7, "窗比屋": 1.9, "色温": (4300, 11000)},
    "傍晚": {"灯": 0.8, "灯占比": 0.50, "日光": (3.0, 80.0), "平均": 107, "红减蓝": 28, "窗比屋": 1.5, "色温": (3600, 9000)},
    "夜晚": {"灯": 1.0, "灯占比": None, "日光": (1.0, 1.0), "平均": 80, "红减蓝": 42, "窗比屋": None, "色温": (2900, 6500)},
}
数["夜景"] = 数["夜晚"]
曝光限 = (-7.0, 5.0)
小图宽 = 320
Y = np.array([0.2126, 0.7152, 0.0722], np.float32)
_撤 = []                       # 还原用：一串函数，倒着叫
最近 = {}                      # 上一次量的底色和窗罩，验收算数用
_外窗 = {}                     # 物体名 → 是不是通到屋外的窗（一个进程里只判一次）


def log(m):
    print("[室内光 %s] %s" % (time.strftime("%H:%M:%S"), m), flush=True)


# ------------------------------------------------------------------ 还原
def 还原():
    """把本文件改过的全部改回去。"""
    while _撤:
        try:
            _撤.pop()()
        except (ReferenceError, KeyError, RuntimeError, AttributeError):
            pass


def _设(东西, 名, 值):
    旧 = getattr(东西, 名)
    _撤.append(lambda: setattr(东西, 名, 旧))
    setattr(东西, 名, 值)


# ------------------------------------------------------------------ 玻璃
def _principled(m):
    return next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None) if m and m.node_tree else None


def _是玻璃(m):
    b = _principled(m)
    if b is None:
        return False
    t = b.inputs["Transmission Weight"]
    return not t.is_linked and t.default_value > 0.5


def _输出(nt):
    return next((x for x in nt.nodes if x.type == "OUTPUT_MATERIAL" and x.is_active_output), None) or \
        next((x for x in nt.nodes if x.type == "OUTPUT_MATERIAL"), None)


def _旋钮(名, 值):
    """一个共用的数：很多材质一起读，改一处全变。"""
    g = bpy.data.node_groups.get(名)
    if g is None:
        g = bpy.data.node_groups.new(名, "ShaderNodeTree")
        g.interface.new_socket("值", in_out="OUTPUT", socket_type="NodeSocketFloat")
        v = g.nodes.new("ShaderNodeValue")
        v.name = "值"
        g.links.new(v.outputs[0], g.nodes.new("NodeGroupOutput").inputs[0])
    g.nodes["值"].outputs[0].default_value = 值
    return g


def _透(m):
    """漫反射光线、阴影光线碰到玻璃直接穿过去：不改玻璃的样子，只是不再吃掉一半天光。"""
    nt = m.node_tree
    out = _输出(nt)
    if out is None or not out.inputs["Surface"].is_linked:
        return
    surf = out.inputs["Surface"].links[0].from_socket
    lp, mx, tr, big = (nt.nodes.new(t) for t in ("ShaderNodeLightPath", "ShaderNodeMixShader", "ShaderNodeBsdfTransparent", "ShaderNodeMath"))
    big.operation = "MAXIMUM"
    nt.links.new(lp.outputs["Is Shadow Ray"], big.inputs[0])
    nt.links.new(lp.outputs["Is Diffuse Ray"], big.inputs[1])
    nt.links.new(big.outputs[0], mx.inputs[0])
    nt.links.new(surf, mx.inputs[1])
    nt.links.new(tr.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs["Surface"])
    新 = [n.name for n in (lp, mx, tr, big)]

    def undo():
        nt.links.new(surf, out.inputs["Surface"])
        for n in 新:
            nt.nodes.remove(nt.nodes[n])
    _撤.append(undo)


def _通屋外(o, dg, sc):
    """这块玻璃是不是一面朝天、一面朝屋里：从玻璃面往两边各打 16 条射线，数能一直飞出去的。"""
    if o.name in _外窗:
        return _外窗[o.name]
    gl = [i for i, s in enumerate(o.material_slots) if s.material and _是玻璃(s.material)]
    me, mw = o.data, o.matrix_world
    ps = sorted((p for p in me.polygons if p.material_index in gl), key=lambda p: -p.area)[:3]
    票 = 0
    nm = mw.to_3x3().inverted_safe().transposed()
    for p in ps:
        n = (nm @ p.normal).normalized()
        c = mw @ p.center
        u = n.orthogonal().normalized()
        v = n.cross(u)
        开 = [0, 0]                                       # 每一面单独判：玻璃正反两个面的朝向相反，混着数就分不出里外
        for k in range(16):
            r = ((k + 0.5) / 16) ** 0.5
            a = 2.39996 * k
            d0 = (u * (r * np.cos(a)) + v * (r * np.sin(a)) + n * max(0.08, (1 - r * r) ** 0.5)).normalized()
            for j, sg in enumerate((1, -1)):
                d = d0 * sg
                q = c + n * sg * 0.004
                for _ in range(8):
                    hit, loc, _n, idx, ob, _m = sc.ray_cast(dg, q, d)
                    if not hit:
                        开[j] += 1
                        break
                    同片 = ob.name == o.name and (loc - c).length < 0.12      # 同一块玻璃的另一面
                    if not (ob.hide_render or 同片):
                        break
                    q = loc + d * 0.002
        票 += max(开) >= 4 and min(开) <= 2
    _外窗[o.name] = bool(ps) and 票 * 2 > len(ps)
    return _外窗[o.name]


def _窗贴膜(sc, 近=70.0):
    """通到屋外的窗，玻璃换一份副本：相机和反光看出去的景乘「窗外景倍数」（像摄影师给窗贴减光膜），照进屋的光不变。返回窗数。"""
    g = _旋钮("室内光_窗外景", 1.0)
    dg = bpy.context.evaluated_depsgraph_get()
    p0 = sc.camera.matrix_world.translation
    副, n = {}, 0
    for o in sc.objects:
        if o.type != "MESH" or o.hide_render or not any(s.material and _是玻璃(s.material) for s in o.material_slots):
            continue
        if (o.matrix_world @ (sum((Vector(c) for c in o.bound_box), Vector()) / 8) - p0).length > 近 or not _通屋外(o, dg, sc):
            continue
        n += 1
        for s in o.material_slots:
            m = s.material
            if m is None or not _是玻璃(m):
                continue
            if m.name not in 副:
                c = m.copy()
                c.name = m.name + "_室内光窗"
                nt, b = c.node_tree, _principled(c)
                bc = b.inputs["Base Color"]
                lp, big, kn, sq, mr, cb, 反 = (nt.nodes.new(t) for t in ("ShaderNodeLightPath", "ShaderNodeMath", "ShaderNodeGroup", "ShaderNodeMath",
                                                                    "ShaderNodeMix", "ShaderNodeCombineColor", "ShaderNodeMath"))
                kn.node_tree = g
                big.operation, sq.operation = "MAXIMUM", "MULTIPLY"
                nt.links.new(lp.outputs["Is Camera Ray"], big.inputs[0])
                反.operation = "SUBTRACT"                          # 穿过第一面以后的光线也算「反光」，要减掉，不然两面各乘一次
                反.use_clamp = True
                nt.links.new(lp.outputs["Is Glossy Ray"], 反.inputs[0])
                nt.links.new(lp.outputs["Is Transmission Ray"], 反.inputs[1])
                nt.links.new(反.outputs[0], big.inputs[1])
                nt.links.new(kn.outputs[0], sq.inputs[0])          # 玻璃底色在一个面上按开方算，所以先平方
                nt.links.new(kn.outputs[0], sq.inputs[1])
                for i in range(3):
                    nt.links.new(sq.outputs[0], cb.inputs[i])
                mr.data_type, mr.blend_type = "RGBA", "MULTIPLY"
                nt.links.new(big.outputs[0], mr.inputs[0])
                if bc.is_linked:
                    nt.links.new(bc.links[0].from_socket, mr.inputs[6])
                else:
                    mr.inputs[6].default_value = bc.default_value
                nt.links.new(cb.outputs[0], mr.inputs[7])
                nt.links.new(mr.outputs[2], bc)
                副[m.name] = c
                _撤.append(lambda c=c: bpy.data.materials.remove(c))
            旧接, 旧材 = s.link, m

            def undo(s=s, 旧接=旧接, 旧材=旧材):
                if 旧接 == "DATA":
                    s.link = "DATA"
                else:
                    s.material = 旧材
            _撤.append(undo)
            s.link = "OBJECT"
            s.material = 副[m.name]
    return n


# ------------------------------------------------------------------ 灯
def _是天光(o):
    return o.data.type == "SUN" or any(w in o.name for w in ("天光", "日光", "阳光", "太阳")) or getattr(o.data.cycles, "is_portal", False)


def _灯们(sc):
    """[(改强度的函数)]：灯具里的灯，和自己发光的材质。每个函数收一个倍数。"""
    组 = {"灯": [], "天": []}
    见 = set()
    for o in sc.objects:
        if o.type != "LIGHT" or o.hide_render or o.data.name in 见:
            continue
        见.add(o.data.name)
        d, v = o.data, o.data.energy
        _撤.append(lambda d=d, v=v: setattr(d, "energy", v))
        组["天" if _是天光(o) else "灯"].append(lambda k, d=d, v=v: setattr(d, "energy", v * k))
    for m in bpy.data.materials:
        if not (m.users and m.node_tree):
            continue
        for n in list(m.node_tree.nodes):
            if n.type == "BSDF_PRINCIPLED":
                s, c = n.inputs["Emission Strength"], n.inputs["Emission Color"]
                if not s.is_linked and (s.default_value <= 0 or (not c.is_linked and max(c.default_value[:3]) <= 0)):
                    continue
            elif n.type == "EMISSION":
                s = n.inputs["Strength"]
            else:
                continue
            nt = m.node_tree
            if s.is_linked:
                src, mu = s.links[0].from_socket, nt.nodes.new("ShaderNodeMath")
                mu.operation = "MULTIPLY"
                nt.links.new(src, mu.inputs[0])
                nt.links.new(mu.outputs[0], s)
                mu.inputs[1].default_value = 1.0

                def undo(nt=nt, src=src, s=s, nm=mu.name):
                    nt.links.new(src, s)
                    nt.nodes.remove(nt.nodes[nm])
                _撤.append(undo)
                组["灯"].append(lambda k, q=mu.inputs[1]: setattr(q, "default_value", k))
            else:
                v = s.default_value
                _撤.append(lambda s=s, v=v: setattr(s, "default_value", v))
                组["灯"].append(lambda k, s=s, v=v: setattr(s, "default_value", v * k))
    return 组


# ------------------------------------------------------------------ 小图
def _小图(sc, 夹):
    """按现在的场景出一张小图，返回 (线性颜色 H×W×3, 底色 H×W×3)。"""
    f = os.path.join(夹, "室内光小图_%d.exr" % os.getpid())
    sc.render.filepath = f
    bpy.ops.render.render(write_still=True)
    import OpenImageIO as oiio
    im = oiio.ImageInput.open(f)
    层, n = {}, 0                                         # 每一层在文件里单独一张分图
    while im.seek_subimage(n, 0):
        sp = im.spec()
        a = im.read_image(n, 0, 0, sp.nchannels, "float").reshape(sp.height, sp.width, sp.nchannels)
        for w in ("Combined", "Diffuse Color"):
            ix = [next((i for i, c in enumerate(sp.channelnames) if c.endswith(w + "." + x)), None) for x in "RGB"]
            if None not in ix:
                层[w] = np.nan_to_num(a[..., ix].astype(np.float32), nan=0.0, posinf=0.0)
        n += 1
    im.close()
    os.remove(f)
    return 层["Combined"], 层.get("Diffuse Color")


class _显:
    """把线性图按场景现在的看图变换（AgX、曝光、白平衡）变成 0–255 的显示值。"""
    def __init__(self, sc, 夹):
        self.sc, self.f = sc, os.path.join(夹, "室内光显_%d.png" % os.getpid())

    def __call__(self, a, 曝光, 色温):
        vs, st = self.sc.view_settings, self.sc.render.image_settings
        vs.exposure, vs.use_white_balance, vs.white_balance_temperature = 曝光, True, 色温
        if hasattr(st, "media_type"):
            st.media_type = "IMAGE"
        st.file_format, st.color_mode, st.color_depth = "PNG", "RGB", "8"
        h, w = a.shape[:2]
        im = bpy.data.images.new("室内光显", w, h, float_buffer=True, alpha=False)
        im.pixels.foreach_set(np.dstack([a, np.ones((h, w), np.float32)])[::-1].astype(np.float32).ravel())
        im.update()
        im.save_render(self.f, scene=self.sc)
        bpy.data.images.remove(im)
        g = bpy.data.images.load(self.f, check_existing=False)
        x = np.empty(w * h * 4, np.float32)
        g.pixels.foreach_get(x)
        bpy.data.images.remove(g)
        os.remove(self.f)
        return x.reshape(h, w, 4)[::-1, :, :3] * 255.0


def 白东西(底色):
    """底色又亮又没颜色的地方：白墙、白门、白瓷。"""
    lo, hi = 底色.min(-1), 底色.max(-1)
    return (lo > 0.5) & (hi - lo < 0.10 * hi + 0.01)


def _均(y, 罩):
    """平均亮度，太阳斑只按第 92 百分位算，免得一块光斑说了算。"""
    v = y[罩]
    return float(np.minimum(v, np.percentile(v, 92)).mean()) if v.size > 50 else 0.0


def 定(日, 景, 灯, 底色, 天, 显, 曝光限=曝光限):
    """三层小图 → 该用的数。日=日光照进屋（不含窗外景），景=窗外景，灯=灯和发光材质，都是没乘倍数的线性值。"""
    q = 数[天]
    窗 = (景 @ Y) > np.maximum(0.02, 0.5 * (日 @ Y)) if 景 is not None else np.zeros(日.shape[:2], bool)
    屋 = ~窗
    if 屋.mean() < 0.15:
        屋 = np.ones_like(屋)
    最近.update(底色=底色, 窗=窗)
    日均, 灯均 = _均(日 @ Y, 屋), _均(灯 @ Y, 屋)
    g, K = q["灯"], 1.0
    if q["灯占比"]:
        s = q["灯占比"]
        K = float(np.clip(灯均 * g * (1 - s) / s / max(日均, 1e-6), *q["日光"]))
    合 = 日 * K + 灯 * g
    T = 1.0
    if 景 is not None and q["窗比屋"] and 窗.any():
        T = float(np.clip(_均(合 @ Y, 屋) * q["窗比屋"] / max(1e-6, _均(景 @ Y, 窗) * K), 0.004, 1.0))
    if 景 is not None:
        合 = 合 + 景 * K * T
    白 = 白东西(底色) & 屋 if 底色 is not None else np.zeros_like(屋)
    够白 = 白.mean() > 0.01
    if not 够白 and 底色 is not None:                    # 没有白东西的屋：拿光本身的颜色当白纸
        亮底 = (底色.min(-1) > 0.08) & 屋
        光 = np.where(亮底[..., None], 合 / np.maximum(底色, 0.08), 0) * 0.75
    e, t = 0.0, 6500.0
    for _ in range(2):
        lo, hi = 曝光限
        for _ in range(8):
            e = (lo + hi) / 2
            if (显(合, e, t) @ np.array([.299, .587, .114])).mean() < q["平均"]:
                lo = e
            else:
                hi = e
        lo, hi = q["色温"]
        for _ in range(7):
            t = (lo * hi) ** 0.5
            if 够白:
                c = np.median(显(合, e, t)[白], axis=0)
            elif 底色 is not None and 亮底.any():
                c = np.median(显(光, e, t)[亮底], axis=0)
            else:
                break
            if c[0] - c[2] < q["红减蓝"]:
                lo = t
            else:
                hi = t
    return {"日光倍数": round(K, 2), "灯倍数": g, "窗外景倍数": round(T, 4), "曝光": round(e, 3), "白平衡": round(t), "日均": round(日均, 5),
            "灯均": round(灯均, 5), "白东西占比": round(float(白.mean()), 3), "窗占比": round(float(窗.mean()), 3)}


# ------------------------------------------------------------------ 主函数
def _出完还原(*_a):
    """这张图写好盘以后（render_complete 在存盘之后）自动改回去，免得后面的户外镜头带着屋里的设置。"""
    _摘钩()
    还原()


def _摘钩():
    for hl in (bpy.app.handlers.render_complete, bpy.app.handlers.render_cancel):
        for h in [h for h in hl if getattr(h, "__name__", "") == "_出完还原"]:
            hl.remove(h)


def apply(天, 镜头=None):
    """出图的口子。"""
    r = 用(bpy.context.scene, 天=天, 室内=(镜头 or {}).get("室内", True) is not False)
    if r and "错" not in r:
        bpy.app.handlers.render_complete.append(_出完还原)
        bpy.app.handlers.render_cancel.append(_出完还原)
    return r


def _天(sc):
    """现在的天空复制一份来改，原来那份不动（户外镜头还要用）。返回改强度的口和原强度。"""
    w0 = sc.world
    w = w0.copy()
    w.name = "室内光_天"
    sc.world = w

    def undo():
        if sc.world == w:
            sc.world = w0
        bpy.data.worlds.remove(w)
    _撤.append(undo)
    口 = [n.inputs["Strength"] for n in w.node_tree.nodes if n.type == "BACKGROUND"]
    return [(s, s.default_value) for s in 口]


def 用(sc=None, 天="白天", 室内=True, 层="全", 固定=None, 临时夹=None):
    """见文件头。固定={"日光倍数","灯倍数","窗外景倍数","曝光","白平衡"}：不量，直接用这几个数（同一间屋的几张图要一致时用）。"""
    sc = sc or bpy.context.scene
    _摘钩()
    还原()
    if not 室内:
        return None
    t0 = time.time()
    try:
        r = _用(sc, 天, 层, 固定, 临时夹 or ("/dev/shm" if os.path.isdir("/dev/shm") else bpy.app.tempdir))
        r["秒"] = round(time.time() - t0, 1)
        log("%s：%s" % (天, r))
        return r
    except Exception as e:  # noqa: BLE001  出错也不能让图出不来：全还原，照旧出
        import traceback
        print(traceback.format_exc(), flush=True)
        还原()
        log("没用上，照旧出图：%s" % e)
        return {"错": "%s: %s" % (type(e).__name__, e)}


def _用(sc, 天, 层, 固定, 夹):
    q = 数[天]
    旧世界 = _天(sc)
    组 = _灯们(sc)
    for m in list(bpy.data.materials):
        if m.users and m.node_tree and _是玻璃(m):
            _透(m)
    n窗 = _窗贴膜(sc) if q["窗比屋"] else 0
    旋 = _旋钮("室内光_窗外景", 1.0)

    def 设(日k, 灯k, 景t):
        for s, v in 旧世界:
            s.default_value = v * 日k
        for f in 组["天"]:
            f(日k if 天 in ("白天", "傍晚") else 0.0)
        for f in 组["灯"]:
            f(灯k)
        旋.nodes["值"].outputs[0].default_value = 景t
    if 固定:
        r = dict(固定)
    else:
        r = _量(sc, 天, 设, 夹, bool(q["窗比屋"]))
    r["通屋外的窗"] = n窗
    设(0.0 if 层 == "灯光" else r["日光倍数"], 0.0 if 层 == "日光" else r["灯倍数"], r["窗外景倍数"])
    vs = sc.view_settings
    vs.exposure, vs.use_white_balance, vs.white_balance_temperature = r["曝光"], True, r["白平衡"]
    return r


def _量(sc, 天, 设, 夹, 有景):
    """出三张小图来定数；出图设置用完原样放回。"""
    rd, cy, st, vl = sc.render, sc.cycles, sc.render.image_settings, sc.view_layers[0]
    存 = [(rd, k, getattr(rd, k)) for k in ("resolution_x", "resolution_y", "resolution_percentage", "use_compositing", "use_persistent_data", "filepath")]
    存 += [(cy, k, getattr(cy, k)) for k in ("samples", "adaptive_threshold", "time_limit", "denoising_prefilter", "denoising_quality")]
    存 += [(st, k, getattr(st, k)) for k in ("media_type", "file_format", "color_mode", "color_depth", "exr_codec") if hasattr(st, k)]
    存 += [(vl, "use_pass_diffuse_color", vl.use_pass_diffuse_color)]
    try:
        比 = rd.resolution_y / rd.resolution_x
        rd.resolution_x, rd.resolution_y, rd.resolution_percentage = 小图宽, max(32, int(round(小图宽 * 比))), 100
        rd.use_compositing, rd.use_persistent_data = False, True
        cy.samples, cy.adaptive_threshold, cy.time_limit = 48, 0.04, 6.0
        cy.denoising_prefilter, cy.denoising_quality = "FAST", "FAST"
        vl.use_pass_diffuse_color = True

        def 拍():
            if hasattr(st, "media_type"):
                st.media_type = "MULTI_LAYER_IMAGE"
            st.file_format, st.color_depth = "OPEN_EXR_MULTILAYER", "16"
            return _小图(sc, 夹)
        设(1.0, 0.0, 0.0 if 有景 else 1.0)
        日, 底色 = 拍()
        景 = None
        if 有景:
            设(1.0, 0.0, 1.0)
            景 = np.maximum(拍()[0] - 日, 0)
        设(0.0, 1.0, 0.0 if 有景 else 1.0)
        灯 = 拍()[0]
        return 定(日, 景, 灯, 底色, 天, _显(sc, 夹))
    finally:
        for o, k, v in 存:
            try:
                setattr(o, k, v)
            except TypeError:
                pass


def 四个数(显图, 底色=None, 窗=None):
    """验收的四个数：平均亮度、白东西的红减蓝、死黑、死白（窗除外）。显图是 0–255。"""
    y = 显图 @ np.array([.299, .587, .114])
    屋 = ~窗 if 窗 is not None else np.ones(y.shape, bool)
    白 = (白东西(底色) & 屋) if 底色 is not None else None
    c = 显图[白].mean(0) if 白 is not None and 白.mean() > 0.002 else None
    return {"平均亮度": round(float(y.mean()), 1), "白东西红减蓝": round(float(c[0] - c[2]), 1) if c is not None else None,
            "死黑%": round(float((y < 12).mean() * 100), 2), "死白%": round(float(((y > 250) & 屋).mean() * 100), 2)}


if __name__ == "__main__":
    print(json.dumps(数, ensure_ascii=False))
