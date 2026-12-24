# -*- coding: utf-8 -*-
"""
梦想城堡别墅 · 共享材质库

用法（建模脚本里）：
    import sys; sys.path.insert(0, ROOT + "/blender/lib")
    import mat
    m = mat.get("石灰岩_米白")          # 按中文名取共享材质（同名只建一次）
    mat.apply(obj, "板岩瓦_蓝灰")       # 直接给物体上材质
    mat.paint("#F2EFE8", 0.8)           # 纯色漆/塑料
    mat.names(), mat.info("草坪")

约定：
- 物体 UV 以米为单位（1 UV 单位 = 1 m，工具库的世界尺寸盒投影负责）。
  材质里用 Mapping 节点按贴图真实边长缩放（scale = 1/边长米），glTF 导出带 KHR_texture_transform。
- 颜色贴图 sRGB，其余 Non-Color；法线用 OpenGL 版。
- 网页需要的颜色/法线/粗糙度/金属度/AO 全部来自图片或常数；程序节点（水波纹等）只给 Cycles 锦上添花。
"""
import os
import math
import difflib

import bpy

ROOT = os.environ.get("CASTLE_ROOT") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TEX_DIR = os.path.join(ROOT, "assets", "textures")
HDRI_DIR = os.path.join(ROOT, "assets", "hdri")
MARK = "castle_mat"  # 材质自定义属性：标记这是材质库建的

# ---------------------------------------------------------------------------
# 一、贴图材质表
#   tex: assets/textures/<tex>/ 目录名
#   cat: 分组；normal: 法线强度；disp: 置换高度（米，只在 get(..., displace=True) 时用）
#   metal_map: 用金属度贴图；sheen/coat: 布料光泽/清漆层（glTF 有对应扩展）
# ---------------------------------------------------------------------------
TEX_SPECS = {
    # —— 外墙、屋顶、金属构件 ——
    "石灰岩_米白": dict(cat="外墙屋顶", tex="sandstone_blocks_08_cream", disp=0.02, note="城堡主墙：米白色石块砌筑（含灰缝）"),
    "石灰岩_光面": dict(cat="外墙屋顶", tex="Travertine009", disp=0.002, note="无灰缝的米白石灰华：线脚、窗套、柱子、栏杆、喷泉"),
    "灰泥_白": dict(cat="外墙屋顶", tex="white_stucco", disp=0.002, note="白色灰泥/拉毛粉刷：外墙抹灰面、塔楼"),
    "白砖": dict(cat="外墙屋顶", tex="whitewashed_brick", disp=0.008, note="白色刷浆砖墙：大围墙（孩子说的白色砖头）"),
    "板岩瓦_蓝灰": dict(cat="外墙屋顶", tex="grey_roof_tiles_02_bluish", disp=0.015, note="蓝灰色天然板岩鱼鳞瓦：城堡坡屋顶、塔楼尖顶"),
    "金属_金色": dict(cat="金属", tex="Metal048A", metal_map=True, note="金色金属（带细微磨痕）：大门装饰、栏杆花饰、尖顶"),
    "铜_旧绿": dict(cat="金属", tex="Metal058B", metal_map=True, note="氧化旧铜（铜绿斑）：塔尖、雨水管、喷泉雕塑"),
    "铸铁_黑": dict(cat="金属", tex="Metal046A", metal_map=True, note="黑色锻铁/铸铁：欧式大铁门、围栏、路灯杆"),
    "不锈钢_拉丝": dict(cat="金属", tex="Metal009", metal_map=True, note="拉丝不锈钢：厨房电器、电梯框、扶手"),
    # —— 室外地面 ——
    "草坪": dict(cat="室外地面", tex="Grass001", note="修剪过的绿草坪（主花园、草地）"),
    "草地_野": dict(cat="室外地面", tex="leafy_grass", note="夹落叶的自然草地：动物园、林下"),
    "草土混合": dict(cat="室外地面", tex="forrest_ground_01", note="草和泥土混合：动物园围栏内、踩踏处"),
    "砾石路": dict(cat="室外地面", tex="stadium_limestone_gravel_floor", disp=0.01, note="浅色石灰岩碎石：花园小路"),
    "石板铺地": dict(cat="室外地面", tex="rock_tile_floor", disp=0.005, note="浅灰花岗岩方石板：喷泉广场、门前"),
    "弹石车道": dict(cat="室外地面", tex="cobblestone_floor_08", disp=0.02, note="花岗岩弹石：车道、停车场"),
    "鹅卵石": dict(cat="室外地面", tex="ganges_river_pebbles", disp=0.03, note="散铺河卵石：池边、花坛边"),
    "木平台": dict(cat="室外地面", tex="wooden_planks", disp=0.004, note="户外木平台/栈道"),
    "橡胶地垫_红": dict(cat="室外地面", tex="rubberized_track", note="游乐场 EPDM 安全地垫（红）"),
    "橡胶地垫_绿": dict(cat="室外地面", tex="rubberized_track_green", note="游乐场 EPDM 安全地垫（绿）"),
    "橡胶地垫_蓝": dict(cat="室外地面", tex="rubberized_track_blue", note="游乐场 EPDM 安全地垫（蓝）"),
    "树皮覆盖土": dict(cat="室外地面", tex="wood_chips", disp=0.01, note="树皮/木片覆盖：花坛、树下"),
    "沙": dict(cat="室外地面", tex="sand_01", disp=0.005, note="沙坑、沙地"),
    "泳池马赛克": dict(cat="室外地面", tex="Tiles132A", note="泳池池底/池壁浅蓝马赛克（约5cm一块）"),
    "苔藓": dict(cat="室外地面", tex="concrete_moss", note="苔藓覆盖：雨林房地面、假山背阴面"),
    "泥土": dict(cat="室外地面", tex="dirt", disp=0.01, note="裸露泥土：花坛土面、菜地"),
    "岩石": dict(cat="室外地面", tex="rock_boulder_dry", disp=0.02, note="浅灰岩石：假山、景石"),
    "岩石_青苔": dict(cat="室外地面", tex="mossy_rock", disp=0.02, note="长青苔的岩石：雨林、瀑布、水边"),
    "树皮": dict(cat="室外地面", tex="bark_platanus", disp=0.01, note="悬铃木树皮：树干"),
    "沥青": dict(cat="室外地面", tex="clean_asphalt", note="沥青路面（园外道路）"),
    "混凝土_光面": dict(cat="室外地面", tex="smooth_concrete_floor", note="光面混凝土：车库、设备间、结构面"),
    # —— 室内：石材、木材、瓷砖 ——
    "白大理石": dict(cat="室内", tex="Marble012", note="白色卡拉拉大理石（灰色细纹）：大厅地面、楼梯、卫生间"),
    "深色大理石": dict(cat="室内", tex="Marble017", note="黑色大理石带白纹（黑金花风格）：门槛、台面、壁炉"),
    "棋盘格大理石": dict(cat="室内", tex="Tiles012", note="黑白棋盘格大理石地砖（每块约50cm）：欧式门厅、舞厅"),
    "大理石拼花_灰白": dict(cat="室内", tex="floor_tiles_06", note="灰白两色大理石拼花地砖（低调款）：走廊、餐厅"),
    "人字纹橡木": dict(cat="室内", tex="herringbone_parquet", note="人字纹橡木地板：客厅、琴房、卧室"),
    "木地板_浅": dict(cat="室内", tex="laminate_floor", note="浅色长条木地板：卧室、画室"),
    "胡桃木_深": dict(cat="室内", tex="walnut_dark", note="深色胡桃木：家具、门、钢琴凳"),
    "白橡木": dict(cat="室内", tex="oak_veneer_01", note="浅色橡木：家具、书桌、床架"),
    "樱桃木_亮漆": dict(cat="室内", tex="lacquered_cherry_wood_lift", coat=0.6, note="亮漆樱桃木：高级家具、餐桌"),
    "红漆木": dict(cat="室内", tex="red_lacquer_wood", coat=1.0, note="朱红漆木（圆明园/中式）：孩子房的柱子、隔扇、家具"),
    "地毯_米白": dict(cat="室内", tex="Carpet016", sheen=0.4, note="米白色羊毛地毯"),
    "瓷砖_卫生间白": dict(cat="室内", tex="Tiles107_dim", note="白色釉面大砖（1m 贴图内 4×4 块）：卫生间、厨房墙面"),
    "台面_石材白": dict(cat="室内", tex="Marble019", note="白色石材台面：厨房、卫生间台面"),
    # —— 布料、皮革 ——
    "天鹅绒_红": dict(cat="布料皮革", tex="velour_velvet", sheen=1.0, note="酒红天鹅绒：窗帘、沙发、剧场椅"),
    "天鹅绒_墨绿": dict(cat="布料皮革", tex="velour_velvet_green", sheen=1.0, note="墨绿天鹅绒"),
    "天鹅绒_宝蓝": dict(cat="布料皮革", tex="velour_velvet_blue", sheen=1.0, note="宝蓝天鹅绒"),
    "天鹅绒_香槟金": dict(cat="布料皮革", tex="velour_velvet_gold", sheen=1.0, note="香槟金天鹅绒：圆明园风孩子房软装"),
    "亚麻布_本色": dict(cat="布料皮革", tex="rough_linen_natural", sheen=0.3, note="本色亚麻：床品、窗帘、靠垫"),
    "亚麻布_浅蓝": dict(cat="布料皮革", tex="rough_linen", sheen=0.3, note="浅蓝亚麻"),
    "皮革_棕": dict(cat="布料皮革", tex="brown_leather", note="棕色皮革：沙发、书房椅"),
    "皮革_白": dict(cat="布料皮革", tex="leather_white", note="白色皮革：餐椅、床头"),
    "毛绒布": dict(cat="布料皮革", tex="curly_teddy_natural", sheen=1.0, note="米白卷毛泰迪绒：玩偶沙发、抱枕、地垫"),
    # —— 室内墙面底纹（乳胶漆用常数颜色 + 这张的法线） ——
}

# 别名：同一个材质的另一种叫法
ALIASES = {
    "汉白玉": "白大理石",
    "草地": "草坪",
    "石灰岩": "石灰岩_米白",
    "板岩瓦": "板岩瓦_蓝灰",
    "大理石_白": "白大理石",
    "大理石_深": "深色大理石",
    "金色金属": "金属_金色",
    "黑铁": "铸铁_黑",
    "橡胶地垫": "橡胶地垫_红",
}


# 总图 v1 房间 floor_finish 是设计描述，按这张表换成材质库名（mat.finish 用）。「近似」= 库里没有完全一样的，先用最像的。
FINISH_MAP = {
    "白色大理石拼花": ("大理石拼花_灰白", ""),
    "白色+黑色大理石放射拼花": ("棋盘格大理石", "近似：库里没有放射拼花，先用黑白棋盘格"),
    "白色大理石": ("白大理石", ""),
    "防滑大理石": ("白大理石", "近似：防滑做法看不出"),
    "橡木凡尔赛拼花": ("人字纹橡木", "近似：库里没有凡尔赛方格拼花，先用人字拼"),
    "橡木人字拼": ("人字纹橡木", ""),
    "橡木地板": ("木地板_浅", ""),
    "防滑木纹地板": ("木地板_浅", "近似"),
    "深色木地板": ("胡桃木_深", ""),
    "深色木地板+云纹地毯": ("胡桃木_深", "近似：地毯另做（地毯_米白 或 kit.place 地毯）"),
    "软木": ("木地板_浅", "近似：库里没有软木"),
    "地毯": ("地毯_米白", ""),
    "防滑瓷砖": ("瓷砖_卫生间白", ""),
    "陶土砖": ("陶土砖", "近似：常数色，库里没有陶土砖贴图"),
    "防滑石材": ("石板铺地", ""),
    "防滑哑光石材": ("石板铺地", ""),
    "火烧面浅灰石材": ("石板铺地", ""),
    "防滑石材+可换草皮盘": ("石板铺地", "近似：草皮盘另做"),
    "橡胶软垫": ("橡胶地垫_绿", ""),
    "软木+橡胶软垫": ("橡胶地垫_绿", "近似"),
    "耐污环氧地坪": ("混凝土_光面", "近似"),
    "环氧地坪": ("混凝土_光面", "近似"),
    "36 mm 钢化均质夹层防滑玻璃（1 m 格金属框）": ("玻璃_防滑", "金属框另做"),
    "防滑户外木": ("木平台", ""),
}
_FINISH_KEYWORDS = [("玻璃", "玻璃_防滑"), ("地毯", "地毯_米白"), ("大理石", "白大理石"), ("人字", "人字纹橡木"),
                    ("深色木", "胡桃木_深"), ("户外木", "木平台"), ("木", "木地板_浅"), ("瓷砖", "瓷砖_卫生间白"),
                    ("橡胶", "橡胶地垫_绿"), ("石", "石板铺地"), ("混凝土", "混凝土_光面"), ("环氧", "混凝土_光面")]


def finish_name(desc):
    """设计地面名（总图 rooms[].floor_finish）→ (材质库名, 说明)。库里本来就有的名字原样返回。"""
    if desc in TEX_SPECS or desc in SPECIAL_SPECS or desc in ALIASES:
        return (ALIASES.get(desc, desc), "")
    if desc in FINISH_MAP:
        return FINISH_MAP[desc]
    for k, v in _FINISH_KEYWORDS:
        if k in desc:
            return (v, "关键词兜底：『%s』→ %s" % (desc, v))
    raise KeyError("地面名『%s』对不上材质库，也没有关键词可兜底；请用 mat.names() 里的名字" % desc)


def finish(desc):
    """按设计地面名取材质：mat.finish(plan.room(id)['floor_finish'])。对照表见 FINISH_MAP。"""
    nm, _ = finish_name(desc)
    if nm == "陶土砖":
        return paint("#B0623F", 0.8, name="陶土砖")
    return get(nm)


def _srgb2lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex2lin(h):
    """'#RRGGBB'（sRGB）→ 线性 RGBA 元组，给 Principled 的颜色输入用。"""
    h = h.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    return (_srgb2lin(r), _srgb2lin(g), _srgb2lin(b), 1.0)


def kelvin_rgb(k):
    """色温 → 线性 Rec.709 RGB（最大分量归一到 1）。用普朗克黑体谱 × CIE1931 拟合（Wyman 2013）积分。"""
    def g(x, mu, s1, s2):
        s = s1 if x < mu else s2
        return math.exp(-0.5 * ((x - mu) / s) ** 2)
    X = Y = Z = 0.0
    for lam in range(380, 781, 5):
        l = float(lam)
        xb = 1.056 * g(l, 599.8, 37.9, 31.0) + 0.362 * g(l, 442.0, 16.0, 26.7) - 0.065 * g(l, 501.1, 20.4, 26.2)
        yb = 0.821 * g(l, 568.8, 46.9, 40.5) + 0.286 * g(l, 530.9, 16.3, 31.1)
        zb = 1.217 * g(l, 437.0, 11.8, 36.0) + 0.681 * g(l, 459.0, 26.0, 13.8)
        m = l * 1e-9
        p = 1.0 / (m ** 5 * (math.exp(1.4388e-2 / (m * k)) - 1.0))
        X += p * xb; Y += p * yb; Z += p * zb
    r = 3.2406 * X - 1.5372 * Y - 0.4986 * Z
    gg = -0.9689 * X + 1.8758 * Y + 0.0415 * Z
    b = 0.0557 * X - 0.2040 * Y + 1.0570 * Z
    mx = max(r, gg, b)
    return (max(r, 0) / mx, max(gg, 0) / mx, max(b, 0) / mx)


# ---------------------------------------------------------------------------
# 二、常数/特殊材质表（不需要贴图；建法见 _build_special）
# ---------------------------------------------------------------------------
SPECIAL_SPECS = {
    "金属_金色_亮": dict(cat="金属", kind="metal", color="#F2C46B", rough=0.18, note="抛光金（常数）：小件装饰、灯具、把手"),
    "黄铜_拉丝": dict(cat="金属", kind="metal", color="#D9B77A", rough=0.35, note="拉丝黄铜（常数）：五金、灯具"),
    "镜面": dict(cat="金属", kind="metal", color="#F5F5F5", rough=0.02, note="镜子（银镜，常数）"),
    "漆金属_黑": dict(cat="金属", kind="paint", color="#1B1B1C", rough=0.38, coat=0.3, note="黑色烤漆金属：窗框、栏杆、路灯（无锈的新铁件）"),
    "漆金属_白": dict(cat="金属", kind="paint", color="#ECEAE4", rough=0.35, coat=0.3, note="白色烤漆金属：窗框、温室骨架"),
    "玻璃_清": dict(cat="玻璃水", kind="glass", color="#FFFFFF", rough=0.0, ior=1.5, note="清玻璃：窗、玻璃电梯、栏板"),
    "玻璃_磨砂": dict(cat="玻璃水", kind="glass", color="#F4F7F8", rough=0.35, ior=1.5, note="磨砂玻璃：卫生间隔断、灯罩"),
    "玻璃_防滑": dict(cat="玻璃水", kind="glass_tex", tex="anti_slip_glass", color="#FFFFFF", ior=1.5,
                    note="防滑玻璃（带釉点）：玻璃楼梯踏步、雨林房玻璃地面"),
    "玻璃_彩色_蓝": dict(cat="玻璃水", kind="glass", color="#4F86D9", rough=0.03, ior=1.52, note="彩色玻璃（花窗）"),
    "玻璃_彩色_绿": dict(cat="玻璃水", kind="glass", color="#4FB26A", rough=0.03, ior=1.52, note="彩色玻璃（花窗）"),
    "玻璃_彩色_琥珀": dict(cat="玻璃水", kind="glass", color="#E8A23A", rough=0.03, ior=1.52, note="彩色玻璃（花窗）"),
    "玻璃_彩色_玫红": dict(cat="玻璃水", kind="glass", color="#D2457A", rough=0.03, ior=1.52, note="彩色玻璃（花窗）"),
    "水_泳池": dict(cat="玻璃水", kind="water", color="#E6F7FA", note="泳池水（透射+Cycles 程序波纹）；web_role=water，网页端换水着色器"),
    "水_鱼池": dict(cat="玻璃水", kind="water", color="#CFE8D8", note="鱼池/喷泉水，略带绿；web_role=water"),
    "灯罩_暖白": dict(cat="灯光", kind="lamp", color="#FFF1DC", kelvin=2700, strength=6.0,
                   note="暖白发光灯罩 2700K（强度可调：mat.lamp(强度)）"),
    "灯泡_暖白": dict(cat="灯光", kind="lamp", color="#FFFFFF", kelvin=2700, strength=30.0, note="裸灯泡/灯带 2700K 高亮"),
    "乳胶漆_白": dict(cat="纯色", kind="paint", color="#EEEBE4", rough=0.85, plaster=True, note="室内白色乳胶漆（带细微墙面起伏）"),
    "乳胶漆_米白": dict(cat="纯色", kind="paint", color="#E6DCC8", rough=0.85, plaster=True, note="暖米白乳胶漆"),
    "乳胶漆_浅灰": dict(cat="纯色", kind="paint", color="#CFCDC8", rough=0.85, plaster=True, note="浅灰乳胶漆"),
    "漆_白_半光": dict(cat="纯色", kind="paint", color="#F0EEE8", rough=0.35, note="白色半光木器漆：门、踢脚线、护墙板、窗套"),
    "琉璃_金黄": dict(cat="纯色", kind="paint", color="#E0A526", rough=0.15, coat=1.0, note="金黄琉璃（圆明园风）：瓦件、装饰"),
    "琉璃_碧绿": dict(cat="纯色", kind="paint", color="#2E7D5B", rough=0.15, coat=1.0, note="碧绿琉璃（圆明园风）"),
    "塑料_红": dict(cat="纯色", kind="paint", color="#D7332B", rough=0.35, note="儿童游乐设施塑料"),
    "塑料_黄": dict(cat="纯色", kind="paint", color="#F2C230", rough=0.35, note="儿童游乐设施塑料"),
    "塑料_蓝": dict(cat="纯色", kind="paint", color="#2E6FD0", rough=0.35, note="儿童游乐设施塑料"),
    "塑料_绿": dict(cat="纯色", kind="paint", color="#3DAA4A", rough=0.35, note="儿童游乐设施塑料"),
    "塑料_橙": dict(cat="纯色", kind="paint", color="#F07A22", rough=0.35, note="儿童游乐设施塑料"),
    "塑料_紫": dict(cat="纯色", kind="paint", color="#8A55C8", rough=0.35, note="儿童游乐设施塑料"),
    "塑料_粉": dict(cat="纯色", kind="paint", color="#F2A3C0", rough=0.35, note="儿童游乐设施塑料"),
    "塑料_白": dict(cat="纯色", kind="paint", color="#F2F2EE", rough=0.3, note="白色塑料/亚克力：灯具、设备"),
}


# ---------------------------------------------------------------------------
# 公共函数
# ---------------------------------------------------------------------------
def names(cat=None):
    """全部材质名（可按分组过滤）。分组：外墙屋顶 / 金属 / 室外地面 / 室内 / 布料皮革 / 玻璃水 / 灯光 / 纯色"""
    out = []
    for d in (TEX_SPECS, SPECIAL_SPECS):
        out += [k for k, v in d.items() if cat is None or v["cat"] == cat]
    return out


def categories():
    seen = []
    for d in (TEX_SPECS, SPECIAL_SPECS):
        for v in d.values():
            if v["cat"] not in seen:
                seen.append(v["cat"])
    return seen


def _resolve(name):
    if name in TEX_SPECS or name in SPECIAL_SPECS:
        return name
    if name in ALIASES:
        return ALIASES[name]
    allk = names() + list(ALIASES)
    close = difflib.get_close_matches(name, allk, n=6, cutoff=0.3)
    close += [k for k in allk if (name in k or k in name) and k not in close]
    raise KeyError(f"材质库里没有『{name}』。相近的有：{close[:8] or '无'}；全部名字用 mat.names() 查看")


def _meta(tex):
    import json
    p = os.path.join(TEX_DIR, tex, "meta.json")
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def info(name):
    """返回材质说明：分组、贴图文件、真实尺寸（米）、来源、许可、备注。"""
    key = _resolve(name)
    if key in TEX_SPECS:
        s = TEX_SPECS[key]
        m = _meta(s["tex"])
        return dict(name=key, cat=s["cat"], kind="texture", tex=s["tex"],
                    files={k: os.path.normpath(os.path.join("assets", "textures", s["tex"], v)) for k, v in m["maps"].items()},
                    size_m=m["size_m"], size_estimated=m.get("size_estimated", False),
                    source=m["source"], url=m["url"], license=m["license"], authors=m.get("authors"),
                    derived_from=m.get("derived_from"), derive=m.get("derive"), note=s["note"])
    s = SPECIAL_SPECS[key]
    d = dict(name=key, cat=s["cat"], kind=s["kind"], note=s["note"], color=s.get("color"),
             roughness=s.get("rough"), license="本项目自建（常数/程序）", source="本项目")
    if s.get("tex"):
        m = _meta(s["tex"])
        d.update(tex=s["tex"], size_m=m["size_m"],
                 files={k: os.path.normpath(os.path.join("assets", "textures", s["tex"], v)) for k, v in m["maps"].items()})
    if s.get("plaster"):
        d.update(tex="painted_plaster_wall（仅法线）", files={"normal_gl": "assets/textures/painted_plaster_wall/painted_plaster_wall_normal_gl.jpg"})
    if s["kind"] == "water":
        d["web_role"] = "water"
    if s["kind"] == "lamp":
        d.update(kelvin=s["kelvin"], strength=s["strength"])
    return d


def get(name, displace=False):
    """按名字返回共享材质（同名只建一次）。displace=True 时返回带真置换的 Cycles 变体『<名>_置换』（需要细分网格）。"""
    key = _resolve(name)
    mname = key + ("_置换" if displace else "")
    m = bpy.data.materials.get(mname)
    if m is not None and m.get(MARK):
        return m
    if key in TEX_SPECS:
        m = _build_tex(mname, TEX_SPECS[key], displace)
    else:
        if displace:
            raise ValueError(f"『{key}』是常数材质，没有置换版")
        m = _build_special(mname, SPECIAL_SPECS[key])
    m[MARK] = key
    m["castle_cat"] = (TEX_SPECS.get(key) or SPECIAL_SPECS.get(key))["cat"]
    return m


def apply(obj, name_or_mat, replace=True):
    """给物体上材质。replace=True 时清空原有槽位只留这一个。"""
    m = name_or_mat if isinstance(name_or_mat, bpy.types.Material) else get(name_or_mat)
    if replace:
        obj.data.materials.clear()
    obj.data.materials.append(m)
    return m


def paint(color_hex, roughness=0.5, name=None, metallic=0.0, coat=0.0, plaster=False):
    """纯色漆/塑料/乳胶漆。plaster=True 时叠一层墙面细纹法线（乳胶漆墙）。同参数只建一次。"""
    nm = name or f"漆_{color_hex.upper().lstrip('#')}_{roughness:.2f}" + ("_墙" if plaster else "") + (f"_金{metallic:.1f}" if metallic else "")
    m = bpy.data.materials.get(nm)
    if m is not None and m.get(MARK):
        return m
    spec = dict(cat="纯色", kind="metal" if metallic >= 0.5 else "paint", color=color_hex, rough=roughness,
                coat=coat, plaster=plaster, metallic=metallic)
    m = _build_special(nm, spec)
    m[MARK] = nm
    m["castle_cat"] = "纯色"
    return m


def plastic(color_hex, name=None):
    """塑料（粗糙度 0.35）。"""
    return paint(color_hex, 0.35, name=name or f"塑料_{color_hex.upper().lstrip('#')}")


def stained_glass(color_hex, name=None):
    """彩色玻璃（透射）。"""
    nm = name or f"玻璃_彩色_{color_hex.upper().lstrip('#')}"
    m = bpy.data.materials.get(nm)
    if m is not None and m.get(MARK):
        return m
    m = _build_special(nm, dict(cat="玻璃水", kind="glass", color=color_hex, rough=0.03, ior=1.52))
    m[MARK] = nm
    return m


def lamp(strength=6.0, kelvin=2700, name=None, shade_hex="#FFF1DC"):
    """暖白发光灯罩。strength 为发光强度（Blender 的 Emission Strength），kelvin 色温。"""
    nm = name or f"灯罩_{kelvin}K_{strength:g}"
    m = bpy.data.materials.get(nm)
    if m is not None and m.get(MARK):
        return m
    m = _build_special(nm, dict(cat="灯光", kind="lamp", color=shade_hex, kelvin=kelvin, strength=strength))
    m[MARK] = nm
    return m


def world(hdri="晴天正午_少云", strength=None, rotation_deg=None, scene=None):
    """按 assets/hdri/catalog.json 给场景设置 HDRI 天光。rotation_deg 为绕 Z 旋转（默认按 catalog）。返回 world。"""
    import json
    cat = json.load(open(os.path.join(HDRI_DIR, "catalog.json"), encoding="utf-8"))
    items = {h["name"]: h for h in cat["hdris"]}
    if hdri not in items:
        raise KeyError(f"没有 HDRI『{hdri}』，可选：{list(items)}")
    h = items[hdri]
    scene = scene or bpy.context.scene
    w = bpy.data.worlds.get("castle_" + hdri) or bpy.data.worlds.new("castle_" + hdri)
    nt = w.node_tree
    nt.nodes.clear()
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    bg = nt.nodes.new("ShaderNodeBackground")
    out = nt.nodes.new("ShaderNodeOutputWorld")
    env.image = bpy.data.images.load(os.path.join(HDRI_DIR, h["file_4k"]), check_existing=True)
    rot = h.get("rotation_deg", 0.0) if rotation_deg is None else rotation_deg
    mp.inputs["Rotation"].default_value[2] = math.radians(rot)
    bg.inputs["Strength"].default_value = h["strength"] if strength is None else strength
    nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], env.inputs["Vector"])
    nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    scene.world = w
    return w


# ---------------------------------------------------------------------------
# 内部：建节点
# ---------------------------------------------------------------------------
def _new_mat(name):
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (600, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (250, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return m, nt, bsdf, out


def _img(path, color):
    im = bpy.data.images.load(os.path.normpath(path), check_existing=True)
    im.colorspace_settings.name = "sRGB" if color else "Non-Color"
    return im


def _gltf_output_group():
    """glTF 导出器认这个名字的节点组，用它导出 AO（occlusionTexture）。Cycles/EEVEE 不受影响。"""
    # 插槽要和 glTF 导入器自己建的一样（io_scene_gltf2 create_settings_group），否则之后导入 glb 时
    # 导入器复用这个组会因缺 'Iridescence Factor' 等插槽崩掉。
    g = bpy.data.node_groups.get("glTF Material Output")
    if g is None:
        g = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
        g.nodes.new("NodeGroupOutput")
        g.nodes.new("NodeGroupInput").location = (-200, 0)
    have = {s.name for s in g.interface.items_tree if getattr(s, "in_out", None) == "INPUT"}
    for nm, dv in (("Occlusion", 1.0), ("Thickness", 0.0), ("Dispersion", 0.0), ("Iridescence Factor", 0.0),
                   ("Iridescence Thickness Minimum", 100.0)):
        if nm not in have:
            s = g.interface.new_socket(nm, in_out="INPUT", socket_type="NodeSocketFloat")
            s.default_value = dv
    return g


def _uv_mapping(nt, size_m, x=-900):
    tc = nt.nodes.new("ShaderNodeTexCoord"); tc.location = (x - 250, 0)
    mp = nt.nodes.new("ShaderNodeMapping"); mp.location = (x, 0)
    mp.vector_type = "POINT"
    mp.inputs["Scale"].default_value = (1.0 / size_m[0], 1.0 / size_m[1], 1.0)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
    return mp


def _tex_node(nt, mp, path, color, y, label):
    n = nt.nodes.new("ShaderNodeTexImage")
    n.image = _img(path, color)
    n.location = (-550, y)
    n.label = label
    nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])
    return n


def _build_tex(mname, s, displace):
    meta = _meta(s["tex"])
    d = os.path.join(TEX_DIR, s["tex"])
    maps = meta["maps"]
    m, nt, bsdf, out = _new_mat(mname)
    mp = _uv_mapping(nt, meta["size_m"])
    L = nt.links
    col = _tex_node(nt, mp, os.path.join(d, maps["color"]), True, 400, "颜色")
    L.new(col.outputs["Color"], bsdf.inputs["Base Color"])
    if "rough" in maps:
        r = _tex_node(nt, mp, os.path.join(d, maps["rough"]), False, 100, "粗糙度")
        L.new(r.outputs["Color"], bsdf.inputs["Roughness"])
    if s.get("metal_map") and "metal" in maps:
        mt = _tex_node(nt, mp, os.path.join(d, maps["metal"]), False, 250, "金属度")
        L.new(mt.outputs["Color"], bsdf.inputs["Metallic"])
    else:
        bsdf.inputs["Metallic"].default_value = 0.0
    if "normal_gl" in maps:
        n = _tex_node(nt, mp, os.path.join(d, maps["normal_gl"]), False, -200, "法线GL")
        nm = nt.nodes.new("ShaderNodeNormalMap"); nm.location = (-200, -200)
        nm.inputs["Strength"].default_value = s.get("normal", 1.0)
        L.new(n.outputs["Color"], nm.inputs["Color"])
        L.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    if "ao" in maps:
        a = _tex_node(nt, mp, os.path.join(d, maps["ao"]), False, -500, "AO")
        g = nt.nodes.new("ShaderNodeGroup"); g.node_tree = _gltf_output_group(); g.location = (600, -250)
        g.label = "glTF 输出（AO）"
        L.new(a.outputs["Color"], g.inputs["Occlusion"])
    if s.get("sheen"):
        bsdf.inputs["Sheen Weight"].default_value = s["sheen"]
        bsdf.inputs["Sheen Roughness"].default_value = 0.4
    if s.get("coat"):
        bsdf.inputs["Coat Weight"].default_value = s["coat"]
        bsdf.inputs["Coat Roughness"].default_value = 0.05
    if displace and "disp" in maps:
        dn = _tex_node(nt, mp, os.path.join(d, maps["disp"]), False, -800, "置换")
        dp = nt.nodes.new("ShaderNodeDisplacement"); dp.location = (250, -500)
        dp.inputs["Midlevel"].default_value = 0.5
        dp.inputs["Scale"].default_value = s.get("disp", 0.01)
        L.new(dn.outputs["Color"], dp.inputs["Height"])
        L.new(dp.outputs["Displacement"], out.inputs["Displacement"])
        m.displacement_method = "BOTH"
    m["castle_tex"] = s["tex"]
    m["castle_size_m"] = list(meta["size_m"])
    return m


def _glass_common(m):
    m.surface_render_method = "DITHERED"
    m.use_raytrace_refraction = True
    m.thickness_mode = "SLAB"
    m.use_transparent_shadow = True


def _build_special(mname, s):
    m, nt, bsdf, out = _new_mat(mname)
    L = nt.links
    kind = s["kind"]
    I = bsdf.inputs
    I["Base Color"].default_value = hex2lin(s.get("color", "#FFFFFF"))
    if kind == "metal":
        I["Metallic"].default_value = 1.0
        I["Roughness"].default_value = s.get("rough", 0.3)
    elif kind == "paint":
        I["Metallic"].default_value = s.get("metallic", 0.0)
        I["Roughness"].default_value = s.get("rough", 0.5)
        if s.get("coat"):
            I["Coat Weight"].default_value = s["coat"]
            I["Coat Roughness"].default_value = 0.08
        if s.get("plaster"):
            meta = _meta("painted_plaster_wall")
            mp = _uv_mapping(nt, meta["size_m"])
            n = _tex_node(nt, mp, os.path.join(TEX_DIR, "painted_plaster_wall", meta["maps"]["normal_gl"]), False, -200, "墙面细纹法线")
            nm = nt.nodes.new("ShaderNodeNormalMap"); nm.location = (-200, -200)
            nm.inputs["Strength"].default_value = 0.6
            L.new(n.outputs["Color"], nm.inputs["Color"]); L.new(nm.outputs["Normal"], I["Normal"])
    elif kind in ("glass", "glass_tex"):
        I["Metallic"].default_value = 0.0
        I["Transmission Weight"].default_value = 1.0
        I["IOR"].default_value = s.get("ior", 1.5)
        I["Roughness"].default_value = s.get("rough", 0.0)
        if kind == "glass_tex":
            meta = _meta(s["tex"])
            d = os.path.join(TEX_DIR, s["tex"])
            mp = _uv_mapping(nt, meta["size_m"])
            c = _tex_node(nt, mp, os.path.join(d, meta["maps"]["color"]), True, 400, "釉点颜色")
            L.new(c.outputs["Color"], I["Base Color"])
            r = _tex_node(nt, mp, os.path.join(d, meta["maps"]["rough"]), False, 100, "粗糙度")
            L.new(r.outputs["Color"], I["Roughness"])
            n = _tex_node(nt, mp, os.path.join(d, meta["maps"]["normal_gl"]), False, -200, "法线GL")
            nm = nt.nodes.new("ShaderNodeNormalMap"); nm.location = (-200, -200)
            L.new(n.outputs["Color"], nm.inputs["Color"]); L.new(nm.outputs["Normal"], I["Normal"])
        _glass_common(m)
    elif kind == "water":
        I["Metallic"].default_value = 0.0
        I["Transmission Weight"].default_value = 1.0
        I["IOR"].default_value = 1.333
        I["Roughness"].default_value = 0.02
        # Cycles 锦上添花：程序噪声波纹（导出 glTF 时不带，网页换水着色器）
        tc = nt.nodes.new("ShaderNodeTexCoord"); tc.location = (-900, -300)
        ns = nt.nodes.new("ShaderNodeTexNoise"); ns.location = (-650, -300)
        ns.noise_dimensions = "3D"
        ns.inputs["Scale"].default_value = 1.6
        ns.inputs["Detail"].default_value = 6.0
        ns.inputs["Roughness"].default_value = 0.55
        bp = nt.nodes.new("ShaderNodeBump"); bp.location = (-300, -300)
        bp.inputs["Strength"].default_value = 0.25
        bp.inputs["Distance"].default_value = 0.02
        L.new(tc.outputs["Object"], ns.inputs["Vector"])
        L.new(ns.outputs["Fac"], bp.inputs["Height"])
        L.new(bp.outputs["Normal"], I["Normal"])
        _glass_common(m)
        m.thickness_mode = "SPHERE"
        m["web_role"] = "water"
    elif kind == "lamp":
        I["Roughness"].default_value = 0.6
        I["Emission Color"].default_value = (*kelvin_rgb(s["kelvin"]), 1.0)
        I["Emission Strength"].default_value = s["strength"]
        m["kelvin"] = s["kelvin"]
        m["web_role"] = "lamp"
    m.diffuse_color = I["Base Color"].default_value[:]  # 视口纯色显示
    return m
