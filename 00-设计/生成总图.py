#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""梦想城堡别墅 · 生成 master_plan.json（v1-定稿）

v1 按独立审看 30 条和合理性研究 17 条改定。所有坐标都由本文件的参数算出：
房间多边形围到墙中心线 -> 由房间边界自动求墙 -> 门按「两间之间+大概位置」落墙 ->
正背立面窗按统一窗轴 x=0、±5.5、±9.25、±13.75、±18.25 对称布置，其余外墙窗按墙长排。
用法（在项目根下跑）：
  nice -n 10 env OMP_NUM_THREADS=2 .venv-design/bin/python 00-设计/生成总图.py
"""
import json
import math
from pathlib import Path

from shapely.geometry import LineString, Point, Polygon, box
from shapely.geometry.polygon import orient
from shapely.ops import unary_union
from shapely.prepared import prep

HERE = Path(__file__).resolve().parent
OUT = HERE / "master_plan.json"
REF = "00-设计/研究/合理性/参考图/"


def r3(v):
    return round(float(v), 3)


def ngon(c, r, n=16, a0=0.0):
    return Polygon([(r3(c[0] + r * math.cos(math.radians(a0 + 360.0 * i / n))),
                     r3(c[1] + r * math.sin(math.radians(a0 + 360.0 * i / n)))) for i in range(n)])


def plist(g):
    g = g.buffer(0)
    if g.geom_type != "Polygon":
        raise SystemExit(f"几何不是单个多边形：{g.geom_type}")
    if len(g.interiors):
        raise SystemExit("几何带洞，不能写成单个多边形")
    g = orient(g.simplify(0.0005), 1.0)
    return [[r3(x), r3(y)] for x, y in list(g.exterior.coords)[:-1]]


def pieces(g):
    if g.is_empty:
        return []
    if g.geom_type == "Polygon":
        return [g]
    return [p for p in getattr(g, "geoms", []) if p.geom_type == "Polygon"]


B = box
# ---------------- 层高 ----------------
F1_Z, F1_C = 0.15, 4.55
F2_Z, F2_C = 4.95, 8.75
SLAB = 9.15
RF_Z = 10.35
LEVELS = [
    {"id": "F1", "name_zh": "一层", "floor_z": F1_Z, "ceiling_z": F1_C, "storey_h": 4.8},
    {"id": "F2", "name_zh": "二层", "floor_z": F2_Z, "ceiling_z": F2_C, "storey_h": 4.2},
    {"id": "RF", "name_zh": "屋顶层", "floor_z": RF_Z, "structure_z": SLAB,
     "notes_zh": "屋面结构板顶 9.15，上面 1.2 m 架空层（保温、管线、检修、排水），平台完成面 10.35；泳池是抬高池，水面 10.75"},
]
LZ = {"F1": (F1_Z, F2_Z), "F2": (F2_Z, SLAB), "RF": (SLAB, 20.0)}

# ---------------- 城堡主体 ----------------
XW, YD, TR = 24.0, 25.0, 3.5
EXT_T, INT_T = 0.6, 0.2
TW = {"SW": (-XW, 0.0), "SE": (XW, 0.0), "NW": (-XW, YD), "NE": (XW, YD)}
TPOLY = {k: ngon(c, TR) for k, c in TW.items()}
ST_C = {"E": (26.7, 12.0), "W": (-26.7, 12.0)}        # 走廊尽端楼梯塔（审看第 2 条）
ST_R = 2.35                                           # 墙中心线半径（外半径 2.5、墙厚 0.3）
STPOLY = {k: ngon(c, ST_R, 12) for k, c in ST_C.items()}
ST_CONN = {"E": B(24, 11, 26.7, 13), "W": B(-26.7, 11, -24, 13)}
GATE = B(-4.3, -1.2, 4.3, 5.0)                        # 中轴门楼主塔（审看第 4 条）
PORCH = B(-4.3, -1.2, 4.3, 0.0)
POOL_OVER = B(-13, 25, 13, 26.2)                      # 泳池向北挑出外墙 0.9 m（审看第 11 条）


def tbox(k):
    cx, cy = TW[k]
    x0, x1 = (cx, cx + TR) if cx < 0 else (cx - TR, cx)
    y0, y1 = (cy, cy + TR) if cy == 0 else (cy - TR, cy)
    return B(x0, y0, x1, y1)


def troom(k):
    return unary_union([TPOLY[k], tbox(k)])


def stroom(k):
    return unary_union([STPOLY[k], ST_CONN[k]])


RECT = B(-XW, 0, XW, YD)
OUT_F1 = unary_union([RECT] + list(TPOLY.values()) + [stroom("E"), stroom("W")])
OUT_F2 = unary_union([OUT_F1, PORCH])
TERRACE = B(-14, 5, 14, YD)
OUT_RF = unary_union([TERRACE, GATE, POOL_OVER])
LEVEL_OUTLINE = {"F1": OUT_F1, "F2": OUT_F2, "RF": OUT_RF}
ATR_C, ATR_R = (0.0, 12.0), 5.2

# ---------------- 房间 ----------------
ROOMS = []


def R(rid, level, name, module, geom, wishes, style, finish, notes="", **kw):
    d = {"id": rid, "level": level, "name_zh": name, "module": module, "_g": geom, "wish_ids": wishes,
         "style_zh": style, "floor_finish": finish, "notes_zh": notes}
    d.update(kw)
    ROOMS.append(d)


# 一层 · 中轴组
R("F1_FOYER", "F1", "玄关门厅（门楼下）", "F1C", B(-4.3, 0, 4.3, 5), ["W09", "W03"],
  "门楼塔底的石拱门厅：白色大理石拼花地面，拱券墙垛，水晶小吊灯", "白色大理石拼花",
  "正门在南墙正中（原点），无门槛；东西两侧是带拱券的墙垛（承门楼塔），穿过拱券就是门厅东段、西段")
R("F1_FOYER_W", "F1", "门厅西段·衣柜换鞋凳", "F1C", B(-7, 0, -4.3, 5), ["W11", "W09"],
  "南墙嵌墙衣柜和换鞋凳；西墙 3.0 m 拱门，左手一眼看到打闹区", "白色大理石拼花",
  "拱门处有 0.9 m 高矮栅门，防幼儿冲向大门")
R("F1_FOYER_E", "F1", "门厅东段·衣柜换鞋凳", "F1C", B(4.3, 0, 7, 5), ["W10", "W09"],
  "南墙嵌墙衣柜和换鞋凳；东墙 3.0 m 拱门，右手一眼看到餐厅长桌", "白色大理石拼花")
R("F1_HALL", "F1", "中庭圆厅", "ATR", B(-7, 5, 7, 19), ["W12", "W16", "W17", "W21"],
  "通高圆形大厅：12 根白色大理石柱围成圆环（起始角 15°，正南正北正东正西都是柱间），黑白大理石放射拼花，四角弧形壁龛",
  "白色+黑色大理石放射拼花", "正中玻璃旋转楼梯（中间一根玻璃花柱），东侧透明观光电梯")
R("F1_LIVING", "F1", "客厅（花园大沙龙）", "F1C", B(-11.5, 19, 11.5, 25), ["W21", "W28"],
  "法式大沙龙：浅灰蓝护墙板，白色大理石电壁炉，三樘落地法式门（x=0、±5.5）通花园平台", "橡木凡尔赛拼花")
R("F1_SUN", "F1", "花园阳光房（设计师加的）", "F1C", B(11.5, 19, 16, 25), ["W28", "W31"],
  "原设备间的位置改成阳光房：藤编椅、绿植、看花园的大窗", "陶土砖", "设备间已搬到车库旁的设备房")
R("F1_WC1_V", "F1", "客卫前室", "F1C", B(7, 14, 11, 15.2), ["W20"], "洗手台和镜子，挡住厕所门", "防滑石材")
R("F1_WC1", "F1", "一层客用卫生间", "F1C", B(7, 15.2, 11, 19), ["W20"], "米白石材+黄铜五金", "防滑哑光石材",
  "门外开，带扶手，能从外面打开")
# 一层 · 餐厨组
R("F1_DINING", "F1", "餐厅", "F1A", B(7, 0, 24, 9).difference(tbox("SE")), ["W10"],
  "宴会餐厅：14 人长餐桌，两盏铜质大吊灯，奶油白护墙板；东侧落地门通餐厅露台", "橡木凡尔赛拼花")
R("F1_TSE", "F1", "东南塔·早餐圆厅", "F1A", troom("SE"), ["W10", "W09"], "圆塔早餐角，一圈弧形窗", "橡木人字拼")
R("F1_SERVERY", "F1", "备餐间", "F1A", B(7, 9, 11, 14), ["W10"], "白色柜体，备餐台和餐具柜", "防滑瓷砖")
R("F1_PANTRY", "F1", "备餐储藏间（冷库）", "F1A", B(11, 9, 15, 16), ["W10"], "通顶食品架、步入式冷库", "防滑瓷砖")
R("F1_KITCHEN", "F1", "厨房", "F1A", B(15, 9, 24, 16), ["W10"],
  "开放式大厨房：大理石中岛（一段降低给孩子坐着帮忙），法式电炉灶，铜锅挂架；东墙两扇窗", "防滑石材",
  "全电厨房（不用燃气）")
R("F1_MUD", "F1", "后门厅·洗衣·洗爪", "F1A", unary_union([B(11, 16, 24, 19), B(16, 19, 24, 21.5)]),
  ["W32", "W31", "W20"], "从花园和动物园回来先到这里：换鞋凳、雨衣挂钩、小狗洗爪池；一角是洗衣烘干熨烫", "防滑石材",
  "东墙后门通菜园和花园小路；原洗衣房并进来")
R("F1_WC2", "F1", "花园卫生间", "F1A", B(16, 21.5, 20.5, 25), ["W20"], "给在花园和泳池玩的人用，带淋浴冲脚", "防滑石材")
R("F1_TNE", "F1", "东北塔·花园茶室", "F1A", troom("NE"), ["W21", "W28"], "圆塔茶室，爸爸妈妈喝下午茶", "橡木人字拼")
R("F1_STAIR_E", "F1", "东楼梯塔底层", "F1A", stroom("E"), ["W20"], "螺旋石梯起步，塔底门直通室外", "防滑石材",
  "二楼东走廊尽端的疏散楼梯，一层只对室外开门")
# 一层 · 儿童组
R("F1_PLAY", "F1", "儿童打闹区", "F1B", B(-24, 0, -7, 12).difference(tbox("SW")), ["W11", "W28"],
  "全软地面：攀爬墙、球池、软垫跑道，整面城堡壁画；二楼滑梯从西南塔滑出来", "软木+橡胶软垫",
  "所有柱角包软；和室内小森林之间是玻璃墙")
R("F1_TSW", "F1", "西南塔·攀爬滑梯塔", "F1B", troom("SW"), ["W11", "W28"],
  "攀爬网和螺旋滑梯出口；出口前 2 m 软垫缓冲区，不对着玻璃和柱子", "橡胶软垫")
R("F1_PETS", "F1", "室内小森林·宠物角（设计师猜的）", "F1B", B(-24, 12, -13, 19), ["W30", "W32"],
  "屋里的一片绿：耐阴苔藓蕨类、能整盘换的草皮、猫爬架树、小鱼缸墙；西墙整面落地玻璃（含宠物门）", "防滑石材+可换草皮盘",
  "西墙外是宠物院；上方是二楼雨林景箱，吊顶降到 3.55，配植物补光灯")
R("F1_TOYS", "F1", "玩具收纳间", "F1B", B(-13, 12, -7, 16), ["W11", "W19"], "整墙带标签的玩具柜", "软木")
R("F1_WC3", "F1", "儿童卫生间", "F1B", B(-13, 16, -7, 19), ["W20"], "矮洗手台、小马桶、踏步凳", "防滑瓷砖",
  "门开向玩具间，打闹区的孩子不用穿过圆厅")
R("F1_MEDIA", "F1", "家庭影音室", "F1B", B(-24, 19, -11.5, 25).difference(tbox("NW")), ["W21"],
  "深蓝丝绒墙面，阶梯沙发，星空顶灯", "地毯", "上方是二楼雨林景箱，吊顶降到 3.55")
R("F1_TNW", "F1", "西北塔·故事塔", "F1B", troom("NW"), ["W21", "W28"], "一圈书架和窗台软垫", "地毯")
R("F1_STAIR_W", "F1", "西楼梯塔底层", "F1B", stroom("W"), ["W20"], "螺旋石梯起步，塔底门直通室外", "防滑石材")

# 二层 · 门楼与前厅（左手块）
R("F2_GATE", "F2", "门楼二层·楼梯厅", "F2L", GATE, ["W09", "W28"],
  "门楼塔二层：小螺旋梯上屋顶平台和塔顶观星台；正面落地门通石栏阳台，正对喷泉", "白色大理石",
  "塔楼梯顶门带儿童门禁")
R("F2_FRONT_W", "F2", "前厅西侧·绘本角", "F2L", B(-7, 0, -4.3, 5), ["W14"], "窗边软垫和绘本架", "橡木地板")
R("F2_FRONT_E", "F2", "前厅东侧·全家照片廊", "F2L", B(4.3, 0, 7, 5), ["W13"], "挂全家照片的小廊", "橡木地板")
R("F2_GALLERY", "F2", "二楼环廊（中庭回廊）", "ATR", B(-7, 5, 7, 19), ["W12", "W16"],
  "围着中庭圆洞的回廊：16.76 mm 以上钢化夹层玻璃栏板 1.2 m 高，铜质扶手", "白色大理石",
  "电梯门朝东直接开到回廊；楼梯在北侧落点出梯，面朝屋里，右手卧室、左手琴房画室")
R("F2_REAR", "F2", "二楼后起居角", "F2RB", B(-7, 19, 7, 25), ["W21", "W31"],
  "看大花园的家庭起居角：三扇北窗、长窗台软垫", "橡木人字拼")
# 二层 · 东翼卧室（审看第 1 条重排：卧室贴外墙，卫生间靠走廊）
R("F2_GP1", "F2", "外公外婆房", "F2RB", B(7, 0, 12, 6.5), ["W13", "W22"],
  "暖白护墙板，双床可合可分，床边起夜灯带；南窗看喷泉", "防滑木纹地板",
  "门开在回廊上，离电梯门约 6.5 m；门宽 1.1 m 无门槛")
R("F2_GP1_BATH", "F2", "外公外婆卫生间", "F2RB", B(7, 6.5, 11.5, 11), ["W20", "W22"],
  "无障碍卫浴：平地淋浴、坐便两侧抓杆、淋浴坐台、紧急呼叫（坐着和倒地都够得到）", "防滑瓷砖")
R("F2_PASS_S", "F2", "南小过道", "F2RB", B(11.5, 6.5, 13.5, 11), ["W13"], "通客房的小过道", "橡木地板")
R("F2_GUEST", "F2", "客房", "F2RB", B(12, 0, 16, 6.5), ["W13", "W22"], "简洁法式客房", "橡木地板")
R("F2_GUEST_BATH", "F2", "客房卫生间", "F2RB", B(13.5, 6.5, 16, 11), ["W20"], "淋浴卫生间", "防滑瓷砖")
R("F2_CORR_E", "F2", "东走廊", "F2RB", B(7, 11, 24, 13), ["W13"], "两侧挂全家照片，尽端防火门进东楼梯塔", "橡木地板")
R("F2_STAIR_E", "F2", "东楼梯塔", "F2RB", stroom("E"), ["W13"], "塔内螺旋石梯，下到一层直出室外", "防滑石材")
R("F2_GP2_BATH", "F2", "爷爷奶奶卫生间", "F2RB", B(7, 13, 11.5, 17.6), ["W20", "W22"],
  "无障碍卫浴：同外公外婆卫生间", "防滑瓷砖")
R("F2_PASS_N", "F2", "北小过道", "F2RB", B(11.5, 13, 13.5, 17.6), ["W13"], "通妹妹房的小过道", "橡木地板")
R("F2_GP2", "F2", "爷爷奶奶房", "F2RB", B(7, 17.6, 11.5, 25), ["W13", "W22"],
  "暖白护墙板，双床可合可分；北窗看大花园", "防滑木纹地板", "门开在回廊北端，离电梯门约 6.5 m")
R("F2_SISTER_BATH", "F2", "妹妹卫生间", "F2RA", B(13.5, 13, 16, 17.6), ["W20"], "淋浴卫生间，矮洗手台", "防滑瓷砖")
R("F2_SISTER", "F2", "妹妹房", "F2RA", B(11.5, 17.6, 16, 25), ["W13", "W22"],
  "淡粉+奶白，北窗看花园；设计师加的小惊喜：窗边小公主帐篷床、一面量身高的彩虹墙", "橡木地板")
R("F2_MASTER_CLOSET", "F2", "主卧衣帽间", "F2RA", B(16, 13, 19.5, 16.5), ["W22", "W28"], "胡桃木衣柜、梳妆台", "橡木地板")
R("F2_MASTER", "F2", "爸爸妈妈主卧", "F2RA",
  B(16, 13, 24, 25).difference(B(16, 13, 19.5, 16.5)).difference(tbox("NE")), ["W13", "W22", "W28"],
  "全屋最好的套房：香槟色丝绸墙布、四柱床、壁炉、起居角；北面落地门通花园阳台", "橡木凡尔赛拼花",
  "套房 = 主卧 + 衣帽间 + 东北塔圆形浴室 + 花园阳台")
R("F2_MASTER_TOWER", "F2", "东北塔·主卧圆形浴室", "F2RA", troom("NE"), ["W20", "W22", "W28"],
  "圆塔浴室：独立浴缸、双洗手台、一圈弧形窗看花园", "防滑大理石")
R("F2_KID", "F2", "小设计师的圆明园房", "KID", B(16, 3.5, 24, 11), ["W13", "W22", "W23", "W24", "W25"],
  "中式皇家园林风：月洞门、青绿+金+朱红的彩画藻井、红柱金饰、博古架、隔扇花窗、福海楼阁壁画；双层床做成小楼阁；十二生肖玩偶沙发",
  "深色木地板+云纹地毯",
  "月洞门在北墙 x=19.5（圆洞直径 2.0）；一进门右手是靠西墙的小楼阁（x 16.1~18.7、y 4.4~9.4，台面 +2.1：下层书房净高约 1.95，"
  "上层卧榻净高约 1.7，护栏高出床垫 0.5、缝 ≤0.09）；玩偶沙发靠东墙两扇窗之间（y 6.3~8.2）；福海楼阁壁画在北墙门东侧；"
  "博古架在南墙 x 20.5~24，里面一扇暗门通藏宝阁；北墙门西侧挂十二生肖钟，整点对应的生肖亮灯；彩画藻井在房间正中吊顶")
R("F2_KID_BATH", "F2", "孩子卫生间", "KID", B(16, 0, 20.5, 3.5), ["W20", "W25"],
  "青花瓷砖、圆形洗手盆、浴缸；南窗同正立面款式，磨砂玻璃", "防滑瓷砖")
R("F2_KID_TOWER", "F2", "孩子的小塔楼·藏宝阁", "KID", troom("SE"), ["W23", "W25", "W28"],
  "一圈博古架放宝贝；一架小旋梯上到塔尖秘密基地（+9.15 起，圆窗看整个庄园）", "深色木地板")
# 二层 · 西翼
R("F2_PIANO", "F2", "琴房", "F2L", B(-16, 0, -7, 11), ["W14"],
  "白色三角钢琴，吸音护墙板做成法式线脚；屋顶玻璃采光井 2×4 m 洒下天光", "橡木地板", "隔声墙、隔声门")
R("F2_ART", "F2", "画室", "F2L", B(-24, 0, -16, 11).difference(tbox("SW")), ["W14"],
  "南窗+西窗，画架、陶艺桌、整面可擦写墙", "耐污环氧地坪", "西南塔小门通滑梯出发台")
R("F2_TSW", "F2", "西南塔·滑梯出发台（设计师加的）", "F2L", troom("SW"), ["W11", "W28"],
  "封闭筒式螺旋滑梯：转 1.5 圈、滑道中心半径 1.2 m、长约 11 m、平均坡约 23°，一次只进一人", "橡胶软垫")
R("F2_CORR_W", "F2", "西走廊", "F2L", B(-24, 11, -7, 13), ["W14", "W18"],
  "北侧整面玻璃墙看雨林房，尽端防火门进西楼梯塔", "橡木地板")
R("F2_STAIR_W", "F2", "西楼梯塔", "F2L", stroom("W"), ["W14"], "塔内螺旋石梯，下到一层直出室外", "防滑石材")
R("F2_WC", "F2", "二层公共卫生间", "F2L", B(-12, 13, -7, 17), ["W20"], "两个隔间+无障碍间", "防滑瓷砖")
R("F2_STORE", "F2", "杂物间", "F2L", B(-12, 17, -7, 21), ["W19"], "通顶层架，一个空房间专门堆杂物", "环氧地坪")
R("F2_CRAFT", "F2", "积木手工室（设计师加的）", "F2L", B(-12, 21, -7, 25), ["W14", "W28"],
  "大拼搭桌、作品展示墙；北窗看花园", "软木")
R("F2_RAIN", "F2", "雨林玻璃地板房", "RAIN", B(-24, 13, -12, 25).difference(tbox("NW")), ["W18", "W30"],
  "脚下 1.2 m 深的雨林景箱：苔藓蕨类打底、龟背竹海芋、藤蔓垂下，雾化+灯光+小溪，藏十来只小动物模型让孩子找；四周植物墙",
  "36 mm 钢化均质夹层防滑玻璃（1 m 格金属框）",
  "景箱 +3.75~+4.95，一层下方吊顶降到 3.55；每 4~6 块玻璃留 1 块可掀检修板；景箱排风除湿，玻璃底面防雾；北面落地门通雨林小阳台")
R("F2_TNW", "F2", "西北塔·雨林瀑布塔", "RAIN", troom("NW"), ["W18", "W28"], "整面绿植墙+小瀑布流进景箱的小溪", "防滑石材")

# 屋顶层
R("RF_GATE", "RF", "门楼塔·钟房（上到塔顶观星台）", "ROOF", GATE, ["W09", "W28"],
  "十二生肖大钟的机芯房；小螺旋梯继续上到 +18.0 的露天观星台（1.3 m 垛口护墙、望远镜）", "防滑石材",
  "屋顶第二出口：门开向屋顶南走道")
R("RF_DECK_S", "RF", "屋顶南走道", "ROOF", B(-6.5, 5, 6.5, 6.3), ["W15"], "连东西平台和门楼塔门", "防滑户外木")
R("RF_PAVILION", "RF", "屋顶玻璃亭", "ATR", B(-6.5, 6.3, 6.5, 18), ["W15", "W16", "W17"],
  "四面玻璃墙，上面玻璃穹顶（顶 +15.8），金色铁艺肋；穹顶上口电动排风窗，遮阳帘在两层玻璃中间", "白色大理石",
  "中庭圆洞四周：金色立柱+扶手+夹层玻璃嵌板，1.2 m 高")
R("RF_DECK_W", "RF", "屋顶西平台·躺椅区", "ROOF", B(-14, 5, -6.5, 18), ["W15"], "木平台、躺椅、遮阳伞、花箱", "防滑户外木",
  "琴房的玻璃采光井在这里，四周有 1.1 m 栏杆")
R("RF_DECK_E", "RF", "屋顶东平台", "ROOF", B(6.5, 5, 14, 18).difference(B(8, 5, 14, 11)), ["W15"], "户外餐桌", "防滑户外木")
R("RF_POOLHOUSE", "RF", "泳池更衣淋浴间", "ROOF", B(8, 5, 14, 11), ["W15", "W20"],
  "两间更衣、两个淋浴、一个卫生间、毛巾柜；下面架空层放 ≥6 m³ 平衡水箱和过滤", "防滑石材")
R("RF_POOLDECK", "RF", "屋顶泳池平台", "ROOF", unary_union([B(-14, 18, 14, YD), POOL_OVER]), ["W15"],
  "抬高的无边泳池（水面 +10.75）和池边平台，上面星星镂空顶棚", "火烧面浅灰石材",
  "池南 y=19.2 有 1.2 m 玻璃泳池护栏和两扇外开自闭自锁门（门闩高 1.5 m）")

SIDE_RULE = lambda c: "右" if c.x > 7 else ("左" if c.x < -7 else ("后" if c.y > 19 else "中"))
for r in ROOMS:
    r["polygon"] = plist(r["_g"])
    g = Polygon(r["polygon"])
    r["_p"] = g
    r["area_m2"] = round(g.area, 2)
    r["side"] = SIDE_RULE(g.centroid)

# ---------------- 墙 ----------------
GLASS_PAIRS = {("F1_PETS", "F1_PLAY"), ("F2_CORR_W", "F2_RAIN")}
DECKS = {"RF_DECK_W", "RF_DECK_E", "RF_POOLDECK", "RF_DECK_S"}
WEIR_Y = 26.2
POOL_WATER_Z = 10.75


def wall_kind(level, a, b, p0, p1):
    if level == "RF":
        if a in DECKS and b in DECKS:
            return "virtual", 0.0, [RF_Z, RF_Z]
        if "RF_PAVILION" in (a, b):
            return "glass", 0.15, [RF_Z, RF_Z + 4.0]
        if b == "" and a == "RF_POOLDECK":
            if abs(p0[1] - WEIR_Y) < 1e-6 and abs(p1[1] - WEIR_Y) < 1e-6:
                return "weir", 0.4, [SLAB + 0.3, POOL_WATER_Z]
            if p0[1] > YD - 1e-6 and p1[1] > YD - 1e-6 and abs(abs(p0[0]) - 13) < 1e-6:
                return "pool_wall", 0.4, [SLAB + 0.3, POOL_WATER_Z]
            return "parapet", 0.3, [SLAB, RF_Z + 1.3]
        if b == "" and a in DECKS:
            return "parapet", 0.3, [SLAB, RF_Z + 1.3]
        if "RF_GATE" in (a, b):
            return "exterior", 0.6, [SLAB, 18.0]
        return "exterior", 0.3, [SLAB, RF_Z + 3.0]
    z0, z1 = LZ[level]
    if b == "":
        return "exterior", EXT_T, [0.0 if level == "F1" else z0, z1]
    if tuple(sorted((a, b))) in GLASS_PAIRS:
        return "glass", 0.12, [z0, z1]
    return "interior", INT_T, [z0, z1]


def try_merge(s, t):
    (a0, a1), (b0, b1) = s, t
    da = (a1[0] - a0[0], a1[1] - a0[1])
    db = (b1[0] - b0[0], b1[1] - b0[1])
    la, lb = math.hypot(*da), math.hypot(*db)
    if abs(da[0] * db[1] - da[1] * db[0]) > 1e-6 * la * lb:
        return None
    close = lambda p, q: abs(p[0] - q[0]) < 1e-6 and abs(p[1] - q[1]) < 1e-6
    for p, q, u, v in ((a0, a1, b0, b1), (a1, a0, b0, b1), (a0, a1, b1, b0), (a1, a0, b1, b0)):
        if close(q, u):
            return (p, v)
    return None


def build_walls(level):
    rooms = [r for r in ROOMS if r["level"] == level]
    preps = [(r["id"], prep(r["_p"])) for r in rooms]
    lines = unary_union([LineString(list(r["_p"].exterior.coords)) for r in rooms])
    segs = []
    for ln in getattr(lines, "geoms", [lines]):
        cs = list(ln.coords)
        for a, b in zip(cs[:-1], cs[1:]):
            dx, dy = b[0] - a[0], b[1] - a[1]
            L = math.hypot(dx, dy)
            if L < 1e-4:
                continue
            mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
            nx, ny = -dy / L, dx / L
            sides = []
            for s in (1, -1):
                pt = Point(mx + s * 0.02 * nx, my + s * 0.02 * ny)
                sides.append(next((rid for rid, pp in preps if pp.contains(pt)), ""))
            if sides[0] == sides[1]:
                continue
            segs.append([tuple(sorted(sides)), (r3(a[0]), r3(a[1])), (r3(b[0]), r3(b[1]))])
    changed = True
    while changed:
        changed = False
        for i in range(len(segs)):
            for j in range(i + 1, len(segs)):
                if segs[i][0] != segs[j][0]:
                    continue
                m = try_merge(segs[i][1:], segs[j][1:])
                if m:
                    segs[i] = [segs[i][0], m[0], m[1]]
                    del segs[j]
                    changed = True
                    break
            if changed:
                break
    walls = []
    for n, (key, p0, p1) in enumerate(sorted(segs, key=lambda s: (s[0], s[1])), 1):
        a, b = (key[1], key[0]) if key[0] == "" else key
        kind, t, z = wall_kind(level, a, b, p0, p1)
        walls.append({"id": f"W{level}_{n:03d}", "level": level, "p0": list(p0), "p1": list(p1),
                      "thickness": t, "kind": kind, "z": [r3(z[0]), r3(z[1])], "rooms": [a, b or "outside"],
                      "length": r3(math.hypot(p1[0] - p0[0], p1[1] - p0[1]))})
    return walls


WALLS = []
for lv in ("F1", "F2", "RF"):
    WALLS += build_walls(lv)

# ---------------- 门 ----------------
def stpt(k, ang):
    c = ST_C[k]
    return (c[0] + ST_R * math.cos(math.radians(ang)), c[1] + ST_R * math.sin(math.radians(ang)))


DOORS = [
    ("F1_FOYER", None, "door", 2.4, 3.6, (0, 0), "城堡正门（双扇橡木铁艺门，无门槛，门前 1.2 m 深石拱门洞当雨篷）", "arch"),
    ("F1_FOYER", "F1_HALL", "arch", 3.6, 4.0, (0, 5), "门厅到圆厅大拱门", "arch"),
    ("F1_FOYER", "F1_FOYER_W", "arch", 3.6, 3.8, (-4.3, 2.5), "门楼墙垛拱券（西）", "arch"),
    ("F1_FOYER", "F1_FOYER_E", "arch", 3.6, 3.8, (4.3, 2.5), "门楼墙垛拱券（东）", "arch"),
    ("F1_FOYER_E", "F1_DINING", "arch", 3.0, 3.6, (7, 2.5), "右手拱门：一进门就看到餐厅", "arch"),
    ("F1_FOYER_W", "F1_PLAY", "arch", 3.0, 3.6, (-7, 2.5), "左手拱门：一进门就看到打闹区（0.9 m 矮栅门）", "arch"),
    ("F1_HALL", "F1_DINING", "arch", 3.6, 3.8, (7, 7), "圆厅到餐厅拱门", "arch"),
    ("F1_HALL", "F1_SERVERY", "door", 1.2, 2.6, (7, 11.5), "备餐间门", "rect"),
    ("F1_HALL", "F1_WC1_V", "door", 0.9, 2.4, (7, 14.6), "客卫前室门", "rect"),
    ("F1_WC1_V", "F1_WC1", "door", 0.9, 2.4, (9, 15.2), "客卫门", "rect"),
    ("F1_HALL", "F1_LIVING", "arch", 5.0, 4.0, (0, 19), "圆厅到客厅大拱门", "arch"),
    ("F1_HALL", "F1_PLAY", "arch", 3.6, 3.8, (-7, 8.5), "圆厅到打闹区拱门", "arch"),
    ("F1_HALL", "F1_TOYS", "door", 1.2, 2.6, (-7, 14), "玩具间门", "rect"),
    ("F1_TOYS", "F1_WC3", "door", 0.9, 2.4, (-10, 16), "儿童卫生间门（开向玩具间）", "rect"),
    ("F1_DINING", "F1_TSE", "arch", 2.4, 3.2, (22.25, 3.5), "早餐圆厅拱门", "arch"),
    ("F1_DINING", "F1_KITCHEN", "door", 1.6, 2.8, (19.5, 9), "餐厅到厨房双开门", "rect"),
    ("F1_DINING", "F1_SERVERY", "door", 1.2, 2.6, (9, 9), "餐厅到备餐间门", "rect"),
    ("F1_DINING", None, "french_door", 2.0, 3.2, (24, 7.6), "餐厅东侧落地门（通餐厅露台）", "rect"),
    ("F1_SERVERY", "F1_PANTRY", "door", 1.0, 2.4, (11, 11.5), "备餐储藏间门", "rect"),
    ("F1_PANTRY", "F1_KITCHEN", "door", 1.2, 2.6, (15, 12.5), "储藏间到厨房门", "rect"),
    ("F1_MUD", "F1_KITCHEN", "door", 1.2, 2.6, (20, 16), "后门厅到厨房门", "rect"),
    ("F1_MUD", "F1_PANTRY", "door", 1.0, 2.4, (13, 16), "后门厅到储藏间门", "rect"),
    ("F1_MUD", None, "door", 1.6, 2.8, (24, 18.75), "后门（通菜园和花园）", "rect"),
    ("F1_MUD", "F1_WC2", "door", 0.9, 2.4, (18.25, 21.5), "花园卫生间门", "rect"),
    ("F1_MUD", "F1_TNE", "door", 1.2, 2.6, (22.25, 21.5), "花园茶室门", "rect"),
    ("F1_LIVING", None, "french_door", 2.4, 3.4, (-5.5, 25), "客厅落地门（西）", "rect"),
    ("F1_LIVING", None, "french_door", 2.4, 3.4, (0, 25), "客厅落地门（中）", "arch"),
    ("F1_LIVING", None, "french_door", 2.4, 3.4, (5.5, 25), "客厅落地门（东）", "rect"),
    ("F1_LIVING", "F1_MEDIA", "door", 1.6, 2.8, (-11.5, 22), "影音室双开门", "rect"),
    ("F1_LIVING", "F1_SUN", "arch", 3.0, 3.4, (11.5, 22), "到阳光房", "arch"),
    ("F1_PLAY", "F1_TSW", "arch", 2.4, 3.2, (-22.25, 3.5), "攀爬滑梯塔拱门", "arch"),
    ("F1_PLAY", "F1_PETS", "glass_door", 1.6, 2.6, (-18.5, 12), "到室内小森林的玻璃门", "rect"),
    ("F1_PLAY", "F1_TOYS", "door", 1.2, 2.6, (-10, 12), "玩具间门", "rect"),
    ("F1_PLAY", None, "french_door", 2.4, 3.4, (-24, 7.25), "打闹区西侧落地门（通西花园）", "rect"),
    ("F1_PETS", None, "glass_wall", 5.0, 3.6, (-24, 16.0), "整面落地玻璃墙（含宠物门和 0.9 m 玻璃门）", "rect"),
    ("F1_MEDIA", "F1_TNW", "door", 1.2, 2.6, (-22.25, 21.5), "故事塔门", "rect"),
    ("F1_STAIR_E", None, "door", 0.9, 2.2, stpt("E", 15), "东楼梯塔底门（直通室外）", "arch"),
    ("F1_STAIR_W", None, "door", 0.9, 2.2, stpt("W", 165), "西楼梯塔底门（直通室外）", "arch"),
    # 二层
    ("F2_GALLERY", "F2_GATE", "arch", 3.0, 3.2, (0, 5), "回廊到门楼楼梯厅", "arch"),
    ("F2_GALLERY", "F2_FRONT_W", "arch", 1.8, 3.0, (-5.65, 5), "到绘本角", "arch"),
    ("F2_GALLERY", "F2_FRONT_E", "arch", 1.8, 3.0, (5.65, 5), "到照片廊", "arch"),
    ("F2_FRONT_W", "F2_GATE", "arch", 1.8, 3.0, (-4.3, 2.5), "门楼墙垛拱券（西）", "arch"),
    ("F2_FRONT_E", "F2_GATE", "arch", 1.8, 3.0, (4.3, 2.5), "门楼墙垛拱券（东）", "arch"),
    ("F2_GATE", None, "french_door", 1.6, 3.0, (0, -1.2), "门楼二层落地门（通正面石栏阳台）", "arch"),
    ("F2_GALLERY", "F2_REAR", "arch", 4.0, 3.4, (0, 19), "回廊到后起居角", "arch"),
    ("F2_GALLERY", "F2_GP1", "door", 1.1, 2.4, (7, 5.75), "外公外婆房门（宽 1.1 无门槛）", "rect"),
    ("F2_GALLERY", "F2_CORR_E", "arch", 1.6, 3.0, (7, 12), "到东走廊", "arch"),
    ("F2_GALLERY", "F2_GP2", "door", 1.1, 2.4, (7, 18.3), "爷爷奶奶房门（宽 1.1 无门槛）", "rect"),
    ("F2_GALLERY", "F2_PIANO", "door", 1.6, 2.6, (-7, 8), "琴房双开隔声门", "rect"),
    ("F2_GALLERY", "F2_CORR_W", "arch", 1.6, 3.0, (-7, 12), "到西走廊", "arch"),
    ("F2_GALLERY", "F2_WC", "door", 0.9, 2.4, (-7, 15), "二层公共卫生间门", "rect"),
    ("F2_GALLERY", "F2_STORE", "door", 1.0, 2.4, (-7, 18), "杂物间门", "rect"),
    ("F2_REAR", "F2_CRAFT", "door", 1.0, 2.4, (-7, 23), "积木手工室门", "rect"),
    ("F2_GP1", "F2_GP1_BATH", "door", 1.0, 2.4, (9.25, 6.5), "卫生间推拉门", "rect"),
    ("F2_CORR_E", "F2_PASS_S", "door", 1.0, 2.4, (12.5, 11), "南小过道门", "rect"),
    ("F2_PASS_S", "F2_GUEST", "door", 0.9, 2.4, (12.75, 6.5), "客房门", "rect"),
    ("F2_GUEST", "F2_GUEST_BATH", "door", 0.9, 2.4, (14.75, 6.5), "客房卫生间门", "rect"),
    ("F2_CORR_E", "F2_KID", "door", 2.0, 2.0, (19.5, 11), "月洞门（圆形门洞直径 2.0 m）", "round"),
    ("F2_KID", "F2_KID_BATH", "door", 0.9, 2.4, (18.25, 3.5), "孩子卫生间门", "rect"),
    ("F2_KID", "F2_KID_TOWER", "door", 1.0, 2.2, (22.25, 3.5), "博古架暗门（通藏宝阁）", "rect"),
    ("F2_CORR_E", "F2_STAIR_E", "door", 1.2, 2.4, (24, 12), "东楼梯塔防火门", "rect"),
    ("F2_CORR_E", "F2_PASS_N", "door", 1.0, 2.4, (12.5, 13), "北小过道门", "rect"),
    ("F2_PASS_N", "F2_SISTER", "door", 0.9, 2.4, (12.5, 17.6), "妹妹房门", "rect"),
    ("F2_SISTER", "F2_SISTER_BATH", "door", 0.9, 2.4, (14.75, 17.6), "妹妹卫生间门", "rect"),
    ("F2_GP2", "F2_GP2_BATH", "door", 1.0, 2.4, (9.25, 17.6), "卫生间推拉门", "rect"),
    ("F2_CORR_E", "F2_MASTER", "door", 1.6, 2.8, (21.75, 13), "主卧双开门", "rect"),
    ("F2_MASTER", "F2_MASTER_CLOSET", "door", 1.0, 2.4, (19.5, 14.75), "衣帽间门", "rect"),
    ("F2_MASTER", "F2_MASTER_TOWER", "arch", 2.0, 2.8, (22.25, 21.5), "圆形浴室拱门", "arch"),
    ("F2_MASTER", None, "french_door", 1.6, 3.0, (18.25, 25), "主卧落地门（通花园阳台）", "rect"),
    ("F2_CORR_W", "F2_ART", "door", 1.6, 2.6, (-20, 11), "画室双开门", "rect"),
    ("F2_ART", "F2_TSW", "door", 1.0, 2.4, (-22.25, 3.5), "滑梯塔小门（一次进一人）", "rect"),
    ("F2_CORR_W", "F2_RAIN", "glass_door", 1.6, 2.6, (-18, 13), "雨林房玻璃门", "rect"),
    ("F2_RAIN", "F2_TNW", "arch", 2.0, 2.6, (-22.25, 21.5), "瀑布塔拱门", "arch"),
    ("F2_RAIN", None, "french_door", 1.6, 3.0, (-18.25, 25), "雨林房落地门（通雨林小阳台）", "rect"),
    ("F2_CORR_W", "F2_STAIR_W", "door", 1.2, 2.4, (-24, 12), "西楼梯塔防火门", "rect"),
    # 屋顶
    ("RF_GATE", "RF_DECK_S", "door", 1.2, 2.4, (0, 5), "门楼塔门（屋顶第二出口，带门禁）", "arch"),
    ("RF_PAVILION", "RF_DECK_S", "glass_door", 3.0, 2.8, (0, 6.3), "玻璃亭南门", "rect"),
    ("RF_PAVILION", "RF_DECK_W", "glass_door", 2.4, 2.8, (-6.5, 12), "玻璃亭西门", "rect"),
    ("RF_PAVILION", "RF_DECK_E", "glass_door", 2.4, 2.8, (6.5, 14.5), "玻璃亭东门", "rect"),
    ("RF_PAVILION", "RF_POOLDECK", "glass_door", 3.0, 2.8, (0, 18), "玻璃亭北门（门外 1.2 m 是泳池护栏）", "rect"),
    ("RF_DECK_W", "RF_POOLDECK", "open", 7.0, 0.0, (-10.25, 18), "开敞（平台相连）", "rect"),
    ("RF_DECK_E", "RF_POOLDECK", "open", 7.0, 0.0, (10.25, 18), "开敞（平台相连）", "rect"),
    ("RF_DECK_S", "RF_DECK_W", "open", 1.1, 0.0, (-6.5, 5.65), "开敞", "rect"),
    ("RF_DECK_S", "RF_DECK_E", "open", 1.1, 0.0, (6.5, 5.65), "开敞", "rect"),
    ("RF_POOLHOUSE", "RF_DECK_E", "door", 1.0, 2.4, (8, 8), "更衣淋浴间门", "rect"),
]
MANUAL_WINDOWS = [("F1_DINING", (24, 4.9)), ("F1_KITCHEN", (24, 10.0)), ("F1_PLAY", (-24, 4.6)), ("F1_PLAY", (-24, 9.9))]
DOOR_KINDS = {"door", "arch", "french_door", "glass_door", "open", "glass_wall"}
LEVEL_OF = {r["id"]: r["level"] for r in ROOMS}
OPENINGS = []


def seg_project(w, pt):
    (x0, y0), (x1, y1) = w["p0"], w["p1"]
    L = w["length"]
    ux, uy = (x1 - x0) / L, (y1 - y0) / L
    t = (pt[0] - x0) * ux + (pt[1] - y0) * uy
    tc = min(max(t, 0.0), L)
    return t, math.hypot(x0 + ux * tc - pt[0], y0 + uy * tc - pt[1])


def find_wall(a, b, hint):
    lv = LEVEL_OF[a]
    want = sorted([a, b or "outside"])
    cand = [wl for wl in WALLS if wl["level"] == lv and sorted(wl["rooms"]) == want]
    if not cand:
        raise SystemExit(f"找不到 {a} 与 {b} 之间的墙")
    best = min(cand, key=lambda wl: seg_project(wl, hint)[1])
    return best, seg_project(best, hint)[0]


for a, b, kind, w, h, hint, name, shape in DOORS:
    best, t = find_wall(a, b, hint)
    L = best["length"]
    if L < w + 0.2:
        raise SystemExit(f"{name}：墙 {best['id']} 长 {L} 放不下宽 {w} 的门")
    t = min(max(t, w / 2 + 0.1), L - w / 2 - 0.1)
    OPENINGS.append({"id": "", "wall": best["id"], "kind": kind, "center_offset": r3(t), "width": w, "height": h,
                     "sill": 0.0, "rooms": [a, b or "outside"], "name_zh": name, "shape": shape})

# ---------------- 外墙窗 ----------------
AXES = [0.0, 5.5, -5.5, 9.25, -9.25, 13.75, -13.75, 18.25, -18.25]
NOWIN = {"F1_PANTRY", "F2_STORE", "F1_WC1_V"}
TOWER_ROOMS = {"F1_TSE": "SE", "F1_TNE": "NE", "F1_TSW": "SW", "F1_TNW": "NW",
               "F2_KID_TOWER": "SE", "F2_MASTER_TOWER": "NE", "F2_TSW": "SW", "F2_TNW": "NW"}
STAIR_ROOMS = {"F1_STAIR_E": "E", "F2_STAIR_E": "E", "F1_STAIR_W": "W", "F2_STAIR_W": "W"}
WET = ("BATH", "WC", "POOLHOUSE")
WIN_F1 = (1.5, 3.0, 0.6)     # 一层窗：宽 1.5、高 3.0、窗台 0.6
WIN_F2 = (1.6, 3.0, 0.5)     # 二层法式长窗：宽 1.6、高 3.0、窗台 0.5，外加 1.1 m 铁艺小阳台护栏


def spans_on(wid):
    return [(o["center_offset"] - o["width"] / 2, o["center_offset"] + o["width"] / 2) for o in OPENINGS if o["wall"] == wid]


def free(wid, c, w):
    return all(not (c + w / 2 + 0.3 > s0 and c - w / 2 - 0.3 < s1) for s0, s1 in spans_on(wid))


def add_win(wl, c, w, h, sill, room, frosted=False):
    OPENINGS.append({"id": "", "wall": wl["id"], "kind": "window", "center_offset": r3(c), "width": w, "height": h,
                     "sill": sill, "rooms": list(wl["rooms"]), "name_zh": "窗（磨砂玻璃）" if frosted else "窗",
                     "shape": "rect", "frosted": frosted, "room": room})


for room, hint in MANUAL_WINDOWS:
    wl, t = find_wall(room, None, hint)
    add_win(wl, t, *WIN_F1, room)
MANUAL_WALLS = {o["wall"] for o in OPENINGS if o["kind"] == "window"}

STAIR_OUT = [Point(c).buffer(2.9) for c in ST_C.values()]
for wl in WALLS:
    if wl["kind"] != "exterior" or wl["id"] in MANUAL_WALLS:
        continue
    room = wl["rooms"][0]
    if wl["rooms"][1] != "outside":
        room = next(x for x in wl["rooms"] if x not in DECKS)
    if room in NOWIN:
        continue
    lv = wl["level"]
    (x0, y0), (x1, y1) = wl["p0"], wl["p1"]
    L = wl["length"]
    wet = any(k in room for k in WET)
    horiz = abs(y0 - y1) < 1e-6 and (y0 <= 0.0 + 1e-6 or abs(y0 - YD) < 1e-6) and lv in ("F1", "F2")
    if horiz:      # 正立面、背立面：按窗轴对称
        w, h, sill = WIN_F1 if lv == "F1" else WIN_F2
        xa, xb = sorted((x0, x1))
        for ax in AXES:
            if xa + w / 2 + 0.25 <= ax <= xb - w / 2 - 0.25:
                c = abs(ax - x0)
                if free(wl["id"], c, w):
                    add_win(wl, c, w, h, sill, room, frosted=wet)
        continue
    if lv == "RF":
        w, h, sill = (1.2, 0.6, 1.8) if room != "RF_GATE" else (0.9, 1.6, 1.0)
        n = int((L - 0.8) // 3.0)
        for i in range(n):
            c = L * (i + 0.5) / n
            if free(wl["id"], c, w):
                add_win(wl, c, w, h, sill, room)
        continue
    tower = TOWER_ROOMS.get(room)
    stair = STAIR_ROOMS.get(room)
    if (tower or stair) and L < 1.6:
        cc = TW[tower] if tower else ST_C[stair]
        mx = (x0 + x1) / 2 - cc[0]
        my = (y0 + y1) / 2 - cc[1]
        ang = math.degrees(math.atan2(my, mx)) % 360
        if tower:
            w, h, sill = (0.8, 2.6, 0.9) if lv == "F1" else (0.8, 2.2, 0.9)
            k = round((ang - 11.25) / 22.5)
            ok = k % 2 == 0
        else:
            w, h, sill = (0.5, 1.2, 1.2)
            toward = 180 if stair == "E" else 0
            ok = abs(((ang - toward + 180) % 360) - 180) > 60 and round((ang - 15) / 30) % 2 == 1
        if ok and L >= w + 0.3 and free(wl["id"], L / 2, w):
            add_win(wl, L / 2, w, h, sill, room)
        continue
    w, h, sill = WIN_F1 if lv == "F1" else WIN_F2
    if wet:
        w, h, sill = (0.9, 1.4, 1.6) if lv == "F1" else (0.9, 1.4, 1.3)
    n = int((L - 0.8) // (3.2 if lv == "F1" else 3.0))
    if n < 1 and L >= w + 0.8:
        n = 1
    for i in range(n):
        c = L * (i + 0.5) / n
        px, py = x0 + (x1 - x0) * c / L, y0 + (y1 - y0) * c / L
        if any(s.contains(Point(px, py)) for s in STAIR_OUT):
            continue
        if free(wl["id"], c, w):
            add_win(wl, c, w, h, sill, room, frosted=wet)

WMAP = {w["id"]: w for w in WALLS}
for n, o in enumerate(sorted(OPENINGS, key=lambda o: (o["wall"], o["center_offset"])), 1):
    o["id"] = f"O{WMAP[o['wall']]['level']}_{n:03d}"
OPENINGS.sort(key=lambda o: o["id"])

# ---------------- 塔、楼梯、电梯、屋顶、立面 ----------------
NAMES = {"SW": "西南角塔", "SE": "东南角塔", "NW": "西北角塔", "NE": "东北角塔"}
TOWERS = []
for k, c in TW.items():
    TOWERS.append({"id": f"T_{k}", "name_zh": NAMES[k], "kind": "round", "center": list(c), "radius": TR,
                   "outer_radius": TR + EXT_T / 2, "sides": 16, "base_z": 0.0, "wall_top_z": 12.9,
                   "corbel_ring": {"z": [12.1, 12.9], "projection": 0.35, "zh": "塔檐下一圈突出的托架环（雉堞廊样子）"},
                   "upper_windows": {"count": 8, "z": [9.6, 11.4], "width": 0.6},
                   "roof": "cone", "roof_base_radius": 4.2, "roof_top_z": 22.0, "finial_zh": "金色尖饰+风向旗",
                   "rooms": [r["id"] for r in ROOMS if TOWER_ROOMS.get(r["id"]) == k], "owner_walls": "SHELL_A",
                   "owner_roof": "SHELL_B"})
for k, c in ST_C.items():
    TOWERS.append({"id": f"T_STAIR_{k}", "name_zh": ("东" if k == "E" else "西") + "楼梯塔", "kind": "round",
                   "center": list(c), "radius": ST_R, "outer_radius": 2.5, "sides": 12, "base_z": 0.0,
                   "wall_top_z": 12.0, "roof": "cone", "roof_base_radius": 2.9, "roof_top_z": 17.5,
                   "finial_zh": "金色尖饰", "rooms": [f"F1_STAIR_{k}", f"F2_STAIR_{k}"], "owner_walls": "SHELL_A",
                   "owner_roof": "SHELL_B",
                   "stair": {"kind": "spiral", "center": list(c), "r_inner": 1.05, "r_outer": 2.2, "deg_per_tread": 10,
                             "riser_h": 0.16, "risers": 30, "from": "F1", "to": "F2",
                             "zh": "塔内螺旋石梯，中柱半径 1.05，离内侧 0.25 m 处踏步深 0.227 m，扶手 0.9 m"}})
TOWERS.append({"id": "T_GATE", "name_zh": "中轴门楼主塔", "kind": "square", "polygon": plist(GATE), "base_z": 0.0,
               "wall_top_z": 18.0, "roof": "open_deck", "deck_z": 18.0, "parapet_h": 1.3,
               "turrets": [{"center": [x, y], "radius": 0.9, "roof_top_z": 23.5} for x in (-4.3, 4.3) for y in (-1.2, 5.0)],
               "clock": {"center": [0.0, -1.5, 12.3], "diameter": 2.6, "z": [11.0, 13.6],
                         "zh": "十二生肖大钟：钟面一圈是十二生肖，呼应圆明园十二生肖兽首"},
               "porch": {"polygon": plist(PORCH), "arch_width": 3.2, "arch_height": 4.2,
                         "zh": "正门前 1.2 m 深石拱门洞，当雨篷"},
               "stair": {"kind": "spiral", "center": [-2.4, 2.0], "r_inner": 0.15, "r_outer": 1.5,
                         "stops": [{"level": "F2", "z": F2_Z}, {"level": "RF", "z": RF_Z}, {"name": "观星台", "z": 18.0}],
                         "zh": "门楼塔楼梯：二楼楼梯厅 -> 屋顶南走道 -> 塔顶观星台；顶门带儿童门禁"},
               "rooms": ["F1_FOYER", "F2_GATE", "RF_GATE"], "owner_walls": "SHELL_A", "owner_roof": "SHELL_B",
               "designer_added": True})

FOOT_OUT = OUT_F2.buffer(EXT_T / 2, join_style=2)

STAIR = {"kind": "spiral", "center": [0.0, 12.0], "r_inner": 1.1, "r_outer": 2.9, "from": "F1", "to": "RF",
         "clockwise": False, "start_angle_deg": 105.0, "deg_per_tread": 10.0,
         "tread_depth_at_0_25m": r3((1.1 + 0.25) * math.radians(10.0)),
         "flights": [{"from": "F1", "to": "F2", "runs": [15, 15], "landing_deg": 30, "riser_h": 0.16},
                     {"from": "F2", "to": "RF", "runs": [17, 17], "landing_deg": 30, "riser_h": 0.1588}],
         "landings": [{"level": "F2", "angle_deg": [75, 105], "bridge_to": "F2_GALLERY", "bridge_dir_deg": 90,
                       "zh": "二层落点在北侧，出梯面朝屋里：右手卧室，左手琴房画室；地面嵌指向标"},
                      {"level": "RF", "angle_deg": [115, 145], "bridge_to": "RF_PAVILION", "bridge_dir_deg": 130}],
         "treads_zh": "三层夹层超白玻璃踏步（钢化均质），中间一层夹压花；整面细磨砂防滑点",
         "flower_column": {"center": [0.0, 12.0], "radius": 1.0, "z": [F1_Z, 14.5],
                           "zh": "通高玻璃花柱：双层玻璃圆筒里种垂吊花和蕨类，自动滴灌+补光"},
         "handrails": {"inner_h": 0.9, "outer_guard_h": 1.2},
         "guard_zh": "一层到二层外侧：无立柱钢化夹层玻璃栏板（≥16.76 mm）；二层以上外侧：金色金属立柱（间距约 1.2 m）+扶手+夹层玻璃嵌板",
         "rf_child_lock": True}
ELEV = {"center": [4.2, 12.0], "size": [1.8, 1.8], "car_size": [1.1, 1.4], "car_area_m2": 1.54,
        "door_width": 0.9, "load_kg": 385, "speed_mps": 0.63, "stops": ["F1", "F2", "RF"], "door_angle_deg": 0.0,
        "shaft_z": [F1_Z - 1.4, RF_Z + 3.2],
        "kind_zh": "家用全透明观光电梯：香槟金细钢框+大块玻璃，导轨配重露出来；轿厢 1.1×1.4（轮椅可进，载重约 385 kg）",
        "rf_child_lock": True}

DORMERS = ([{"roof": "R_FRONT_E" if x > 0 else "R_FRONT_W", "center": [x, 0.0], "width": 1.6, "sill_z": 9.5,
             "top_z": 11.9, "pediment_zh": "三角山花+石雕卷草"} for x in (9.25, -9.25)]
           + [{"roof": "R_EAST" if x > 0 else "R_WEST", "center": [x, 0.0], "width": 1.6, "sill_z": 9.5, "top_z": 11.9,
               "pediment_zh": "三角山花+石雕卷草"} for x in (18.25, -18.25)]
           + [{"roof": "R_EAST" if x > 0 else "R_WEST", "center": [x, y], "width": 1.6, "sill_z": 9.5, "top_z": 11.9,
               "pediment_zh": "弧形山花"} for x in (XW, -XW) for y in (5.5, 18.5)])
ROOF = {
    "structure_z": SLAB,
    "pitched": [
        {"id": "R_FRONT_W", "name_zh": "正面西段坡屋顶", "polygon": plist(B(-14, 0, -4.3, 5)), "eave_z": SLAB,
         "ridge_z": 12.72, "pitch_deg": 55, "ridge": [[-11.8, 2.5], [-4.3, 2.5]], "shape": "hip"},
        {"id": "R_FRONT_E", "name_zh": "正面东段坡屋顶", "polygon": plist(B(4.3, 0, 14, 5)), "eave_z": SLAB,
         "ridge_z": 12.72, "pitch_deg": 55, "ridge": [[4.3, 2.5], [11.8, 2.5]], "shape": "hip"},
        {"id": "R_WEST", "name_zh": "西翼坡屋顶", "polygon": plist(B(-XW, 0, -14, YD)), "eave_z": SLAB,
         "ridge_z": 16.29, "pitch_deg": 55, "ridge": [[-19, 5], [-19, 20]], "shape": "hip"},
        {"id": "R_EAST", "name_zh": "东翼坡屋顶", "polygon": plist(B(14, 0, XW, YD)), "eave_z": SLAB,
         "ridge_z": 16.29, "pitch_deg": 55, "ridge": [[19, 5], [19, 20]], "shape": "hip"},
    ],
    "material_zh": "蓝灰天然板岩瓦（55° 陡坡），铅灰色屋脊，金色尖饰",
    "dormers": DORMERS,
    "chimneys": [{"center": [x, y], "section": [1.2, 0.8], "top_z": 18.5, "zh": "石砌高烟囱，顶部雕花线脚"}
                 for x, y in ((-19, 3.0), (19, 3.0), (-19, 22.0), (19, 22.0), (-10, 2.5), (10, 2.5))],
    "gutters": [{"id": "G_W", "line": [[-14, 5], [-14, 25]], "width": 0.6, "outlets": 2, "overflows": 2},
                {"id": "G_E", "line": [[14, 5], [14, 25]], "width": 0.6, "outlets": 2, "overflows": 2},
                {"id": "G_S", "line": [[-14, 5], [14, 5]], "width": 0.6, "outlets": 2, "overflows": 2,
                 "zh": "被门楼塔分成东西两段"}],
    "flat_terrace": {"polygon": plist(TERRACE), "z": RF_Z, "parapet_h": 1.3,
                     "zh": "屋顶平台在后半部（面向大花园），正面是坡屋顶、塔楼和门楼主塔"},
}
BALCONIES = [
    {"id": "B_FRONT", "level": "F2", "name_zh": "门楼正面石栏阳台", "polygon": plist(B(-3.5, -3.2, 3.5, -1.5)),
     "floor_z": F2_Z, "guard_h": 1.2, "supports_zh": "4 个石雕牛腿托住", "guard_zh": "石栏杆，瓶柱净距 ≤ 0.09 m",
     "rooms": ["F2_GATE"]},
    {"id": "B_MASTER", "level": "F2", "name_zh": "主卧花园阳台", "polygon": plist(B(16.4, 25.3, 20.1, 27.3)),
     "floor_z": F2_Z, "guard_h": 1.2, "supports_zh": "2 个石雕牛腿", "guard_zh": "石栏杆，瓶柱净距 ≤ 0.09 m",
     "rooms": ["F2_MASTER"]},
    {"id": "B_RAIN", "level": "F2", "name_zh": "雨林小阳台", "polygon": plist(B(-20.1, 25.3, -16.4, 27.3)),
     "floor_z": F2_Z, "guard_h": 1.2, "supports_zh": "2 个石雕牛腿", "guard_zh": "石栏杆，瓶柱净距 ≤ 0.09 m",
     "rooms": ["F2_RAIN"]},
]
FACADE = {
    "window_axes_x": sorted(AXES),
    "window_types": [
        {"id": "W1", "level": "F1", "width": WIN_F1[0], "height": WIN_F1[1], "sill": WIN_F1[2],
         "surround_w": 0.25, "mullions": "十字石棂（一竖一横）", "head": "平顶+石雕楣"},
        {"id": "W2", "level": "F2", "width": WIN_F2[0], "height": WIN_F2[1], "sill": WIN_F2[2],
         "surround_w": 0.25, "mullions": "十字石棂", "head": "平顶+小山花", "guard_zh": "窗外 1.1 m 铁艺小阳台护栏，竖杆净距 ≤ 0.09 m"},
        {"id": "WT", "level": "塔", "width": 0.8, "height": 2.2, "sill": 0.9, "surround_w": 0.2, "mullions": "一竖",
         "head": "半圆拱"},
        {"id": "WS", "level": "楼梯塔", "width": 0.5, "height": 1.2, "sill": 1.2, "surround_w": 0.15,
         "mullions": "无", "head": "半圆拱"},
        {"id": "WB", "level": "卫生间", "note": "同所在立面款式，换磨砂玻璃"}],
    "plinth": {"z": [0.0, 0.9], "projection": 0.10, "zh": "浅灰粗面石基座"},
    "string_course": {"z": 4.95, "height": 0.3, "projection": 0.12, "zh": "一二层之间的腰线"},
    "cornice": {"z": 9.15, "height": 0.6, "projection": 0.45, "zh": "檐口线脚带齿饰"},
    "quoins": {"zh": "墙角石：0.6/0.4 m 交替，比墙面略亮"},
    "wall_material_zh": "米白色石灰石（不是纯白），细石缝，墙脚和窗边有淡淡雨痕",
    "door_columns": {"zh": "正门门洞两侧各一根石柱，柱头卷草"},
}
ROOFLIGHTS = [{"room": "F2_PIANO", "polygon": plist(B(-13.5, 6.5, -9.5, 8.5)), "area_m2": 8.0,
               "zh": "琴房屋顶玻璃采光井，上面在屋顶西平台，四周 1.1 m 栏杆"}]

INTERFACES = [
    {"what": "楼板", "rule_zh": "外壳出结构板，板顶 = 该层 floor_z − 0.03；0.03 m 面层（地砖、木地板、地毯、软垫）归室内块"},
    {"what": "墙面饰面", "rule_zh": "外壳出墙体到结构面；饰面从结构面起贴，厚 0.02 m，归室内块"},
    {"what": "吊顶", "rule_zh": "吊顶、线脚、灯具归室内块，吊顶底面 = 该层 ceiling_z（雨林景箱下方为 3.55）"},
    {"what": "门窗", "rule_zh": "所有门窗洞、门窗框和门窗扇归外壳（SHELL_A 开洞，SHELL_B 出框扇和窗套）；室内块只做门把手以外的装饰门套"},
    {"what": "塔", "rule_zh": "所有塔（4 座角塔、2 座楼梯塔、门楼主塔、小角塔）的墙、窗、托架环、尖顶归外壳；塔里的东西（家具、楼梯踏步除外）归所在房间的室内块，门楼塔顶观星台和钟房归 ROOF"},
    {"what": "楼梯", "rule_zh": "中庭玻璃楼梯和花柱、电梯归 ATR；楼梯塔和门楼塔里的螺旋石梯归 SHELL_A"},
    {"what": "栏杆", "rule_zh": "中庭回廊、玻璃亭圆洞栏杆归 ATR；阳台、女儿墙、窗外小阳台护栏归 SHELL_B；屋顶泳池护栏归 ROOF"},
    {"what": "屋顶平台", "rule_zh": "结构板和女儿墙归外壳；架空层以上的木平台、泳池、顶棚、更衣间装修归 ROOF"},
    {"what": "室外边界", "rule_zh": "城堡外墙外皮以外归场地块；正门前平台和坡道归 SITE_A；阳台和泳池挑出部分下方的地面归场地块"},
    {"what": "坐标", "rule_zh": "全部照 master_plan.json，单位米；对象名前缀用模块代码"},
]

BUILDING = {
    "footprint": plist(FOOT_OUT),
    "footprint_centerline": plist(OUT_F2),
    "level_outlines": {k: plist(v) for k, v in LEVEL_OUTLINE.items()},
    "main_block_centerline": [[-XW, 0], [XW, 0], [XW, YD], [-XW, YD]],
    "towers": TOWERS,
    "exterior_wall_thickness": EXT_T,
    "walls": WALLS,
    "openings": OPENINGS,
    "atrium": {"center": list(ATR_C), "radius": ATR_R, "z": [F1_Z, RF_Z],
               "rotunda_columns": {"count": 12, "radius": 5.8, "diameter": 0.6, "start_angle_deg": 15, "z": [F1_Z, F1_C]},
               "dome": {"center": list(ATR_C), "radius": 6.3, "spring_z": RF_Z + 3.6, "top_z": 15.8,
                        "zh": "玻璃穹顶，金色铁艺肋；顶上一圈电动排风窗，夏夜拔风；遮阳帘在两层玻璃中间"},
               "guards": {"F2": "无立柱钢化夹层玻璃栏板 ≥16.76 mm，高 1.2 m", "RF": "金色金属立柱+扶手+夹层玻璃嵌板，高 1.2 m"}},
    "stair": STAIR,
    "elevator": ELEV,
    "vertical_circulation": [
        {"id": "ATR_STAIR", "kind": "stair", "levels": ["F1", "F2", "RF"],
         "entries": {"F1": [0.0, 8.7], "F2": [0.0, 15.6], "RF": [-1.7, 14.4]}},
        {"id": "STAIR_E", "kind": "stair", "levels": ["F1", "F2"], "entries": {"F1": list(stpt("E", 15)), "F2": [24.0, 12.0]}},
        {"id": "STAIR_W", "kind": "stair", "levels": ["F1", "F2"], "entries": {"F1": list(stpt("W", 165)), "F2": [-24.0, 12.0]}},
        {"id": "GATE_STAIR", "kind": "stair", "levels": ["F2", "RF"], "entries": {"F2": [-2.4, 2.0], "RF": [0.0, 5.0]}},
        {"id": "ELEV", "kind": "elevator", "levels": ["F1", "F2", "RF"], "entries": {"F1": [5.2, 12.0], "F2": [5.2, 12.0], "RF": [5.2, 12.0]}},
    ],
    "roof": ROOF,
    "balconies": BALCONIES,
    "facade": FACADE,
    "rooflights": ROOFLIGHTS,
    "entrance": {"polygon": plist(B(-6, -6, 6, -1.5)), "z": [0.0, F1_Z],
                 "zh": "正门前石材平台，2.6% 缓坡没有台阶，轮椅和婴儿车直接进"},
}

# ---------------- 室外 ----------------
SITE_B = [-130.0, -112.0, 130.0, 140.0]
SITE_P = B(*SITE_B)
GATE_Y = -111.0


def circle_pts(c, r, n=32):
    return [[r3(c[0] + r * math.cos(2 * math.pi * i / n)), r3(c[1] + r * math.sin(2 * math.pi * i / n))] for i in range(n)]


def ellipse(c, a, b, n=28):
    return Polygon([(c[0] + a * math.cos(2 * math.pi * i / n), c[1] + b * math.sin(2 * math.pi * i / n)) for i in range(n)])


FOUNTAIN_C = (0.0, -46.0)
FORECOURT = B(-36, -81, 36, -18)                    # 审看第 7、12 条：北缘南移到 -18，东西收窄到 ±36
ARRIVAL = B(-15, -18, 15, -6)
FC_PATHS = [
    {"centerline": [[0, -81], [0, -18]], "width": 5.0, "surface": "米黄石板", "zh": "中轴大道", "kid_route": True},
    {"centerline": [[-36, -46], [36, -46]], "width": 4.0, "surface": "米黄石板", "zh": "东西横轴", "kid_route": True},
    {"centerline": [[-36, -81], [28.8, -18]], "width": 2.4, "surface": "白色碎石", "zh": "斜向小路"},
    {"centerline": [[36, -81], [-28.8, -18]], "width": 2.4, "surface": "白色碎石", "zh": "斜向小路"},
    {"centerline": circle_pts(FOUNTAIN_C, 12.75) + [circle_pts(FOUNTAIN_C, 12.75)[0]], "width": 2.5,
     "surface": "米黄石板", "zh": "喷泉环路", "kid_route": True},
]
cut = unary_union([LineString(p["centerline"]).buffer(p["width"] / 2, cap_style=2) for p in FC_PATHS]
                  + [Point(FOUNTAIN_C).buffer(14.0)])
BEDS = sorted([p for p in pieces(FORECOURT.buffer(-1.0, join_style=2).difference(cut)) if p.area > 15],
              key=lambda g: (round(g.centroid.y), g.centroid.x))
FLOWERBEDS = []
for i, p in enumerate(BEDS):
    c = p.centroid
    cs = list(p.exterior.coords)[:-1]
    edges = sorted(zip(cs, cs[1:] + cs[:1]), key=lambda e: -math.dist(e[0], e[1]))[:2]
    inner = [{"centerline": [[r3(c.x), r3(c.y)], [r3((a[0] + b[0]) / 2 * 0.85 + c.x * 0.15), r3((a[1] + b[1]) / 2 * 0.85 + c.y * 0.15)]],
              "width": 1.2, "surface": "白碎石"} for a, b in edges]
    FLOWERBEDS.append({"id": f"FB{i + 1:02d}", "polygon": plist(p), "area_m2": round(p.area, 1), "inner_paths": inner,
                       "feature": {"kind": "日晷" if i % 2 == 0 else "小石凳", "location": [r3(c.x), r3(c.y)]},
                       "pattern": {"texture_id": f"parterre_{i % 4 + 1:02d}", "symmetry": "以 x=0 为轴左右镜像", "hedge_h": 0.4,
                                   "zh": "黄杨矮篱勾卷草花纹（贴图薄板+少量立体绿篱），中间填彩色碎石和四季花"}})

DRIVE = [[0, GATE_Y], [0, -84], [32, -84], [39, -77], [39, -20], [32, -13], [15, -12]]
PARKING = B(58, -76, 92, -46)
GARAGE = B(60, -36, 86, -14)
PLAYGROUND = B(-112, -100, -42, -8)
ZOO = B(-127, 40, -42, 136)
FISHPOOL = B(-15, 58, 15, 72)
FISH_ZONE = B(-31, 53, 24, 80)
KOI = ellipse((52, 100), 20, 11)

# 过山车：站台 -> 提升 -> 顶部慢弯 -> 首降 -> 高速倾斜弯 R12 -> 驼峰一 -> 下降螺旋 R9（3/4 圈）
#         -> 从驼峰一顶下面钻过（交叉）-> 驼峰二、三 -> 回程 -> 磁力刹车 -> 站台
CO_LOCAL = [("L", 16, "station", lambda u: 1.0),
            ("L", 20, "lift", lambda u: 1.0 + 6.5 * u),
            ("A", 7, 180, +1, "lift", lambda u: 7.5),
            ("L", 22, "run", lambda u: 1.4 + 6.1 * (1 + math.cos(math.pi * u)) / 2),
            ("L", 4, "run", lambda u: 1.4),
            ("A", 12, 180, -1, "run", lambda u: 1.4),
            ("L", 24, "run", lambda u: (1.4 + 1.6 * (1 - math.cos(math.pi * min(u * 24 / 13, 1.0))))),
            ("A", 9, 270, -1, "run", lambda u: 4.6 - 3.6 * (1 - math.cos(math.pi * u)) / 2),
            ("L", 27, "run", lambda u: 1.0),
            ("A", 6, 90, +1, "run", lambda u: 1.0),
            ("L", 37, "run", lambda u: (1.0 + 1.1 * (1 - math.cos(2 * math.pi * u * 37 / 19))) if u * 37 < 19
             else 1.0 + 0.8 * (1 - math.cos(2 * math.pi * (u * 37 - 19) / 18))),
            ("A", 6, 90, +1, "run", lambda u: 1.0),
            ("L", 50, "run", lambda u: 1.0),
            ("A", 6, 90, +1, "run", lambda u: 1.0),
            ("L", 18, "brake", lambda u: 1.0)]
CO_START, CO_HEAD = (30.0, -18.0), 90.0
CO_SHIFT = (-76.0, -55.0)
G, FRIC = 9.81, 0.015
LIFT_V = 3.1          # 链条提升和顶部慢弯（驱动轮）出弯车速 3.1 m/s


def coaster():
    x, y, hd = CO_START[0], CO_START[1], CO_HEAD
    pts = []
    for prim in CO_LOCAL:
        if prim[0] == "L":
            _, L, seg, zf = prim
            n = max(2, round(L / 1.0))
            for i in range(n):
                u = i / n
                pts.append([x + math.cos(math.radians(hd)) * L * u, y + math.sin(math.radians(hd)) * L * u, zf(u), seg])
            x += math.cos(math.radians(hd)) * L
            y += math.sin(math.radians(hd)) * L
        else:
            _, Rr, ang, turn, seg, zf = prim
            cx = x + Rr * math.cos(math.radians(hd + 90 * turn))
            cy = y + Rr * math.sin(math.radians(hd + 90 * turn))
            a0 = math.degrees(math.atan2(y - cy, x - cx))
            L = math.radians(ang) * Rr
            n = max(3, round(L / 1.0))
            for i in range(n):
                u = i / n
                a = math.radians(a0 + turn * ang * u)
                pts.append([cx + Rr * math.cos(a), cy + Rr * math.sin(a), zf(u), seg])
            a = math.radians(a0 + turn * ang)
            x, y = cx + Rr * math.cos(a), cy + Rr * math.sin(a)
            hd += turn * ang
    if math.dist((x, y), CO_START) > 1e-6:
        raise SystemExit(f"过山车没闭合：终点 {x:.3f},{y:.3f}")
    track = [[r3(p[0] + CO_SHIFT[0]), r3(p[1] + CO_SHIFT[1]), r3(p[2]), p[3]] for p in pts]
    return track


def coaster_physics(track):
    """按能量守恒算车速（损耗折合 1.5% 坡），再按车速和转弯曲率算理想倾斜角。校验脚本用同一套算法复核。"""
    n = len(track)
    s = [0.0]
    for i in range(1, n):
        s.append(s[-1] + math.dist(track[i - 1][:3], track[i][:3]))
    v = [0.0] * n
    run0 = next(i for i in range(n) if track[i][3] == "run")
    for i in range(n):
        seg = track[i][3]
        if seg == "station":
            v[i] = 1.5
        elif seg == "lift":
            v[i] = LIFT_V
        elif seg == "run":
            v2 = LIFT_V ** 2 + 2 * G * (track[run0 - 1][2] - track[i][2]) - 2 * G * FRIC * (s[i] - s[run0 - 1])
            v[i] = math.sqrt(max(v2, 0.0))
    br = [i for i in range(n) if track[i][3] == "brake"]
    vb = v[br[0] - 1]
    for k, i in enumerate(br):
        v[i] = vb + (1.5 - vb) * k / max(len(br) - 1, 1)
    bank = []
    for i in range(n):
        a, b_, c = track[i - 1][:2], track[i][:2], track[(i + 1) % n][:2]
        A, Bv, C = math.dist(b_, c), math.dist(a, c), math.dist(a, b_)
        area2 = abs((b_[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b_[1] - a[1]))
        kap = 0.0 if area2 < 1e-9 else 2 * area2 / (A * Bv * C)
        bank.append(round(math.degrees(math.atan(v[i] ** 2 * kap / G)), 1))
    return v, bank, s


TRACK4 = coaster()
CO_V, CO_BANK, CO_S = coaster_physics(TRACK4)
TRACK = [[p[0], p[1], p[2]] for p in TRACK4]
TRACK_L = round(CO_S[-1] + math.dist(TRACK4[-1][:3], TRACK4[0][:3]), 1)
st_pts = [p for p in TRACK4 if p[3] == "station"]
STATION_POLY = B(max(p[0] for p in st_pts) + 0.7, min(p[1] for p in st_pts) - 1, max(p[0] for p in st_pts) + 3.0,
                 max(p[1] for p in st_pts) + 1)
drop0 = next(i for i, p in enumerate(TRACK4) if p[3] == "run")

GARDEN_ZONES = [
    {"id": "GZ_LAWN", "kind": "lawn", "name_zh": "城堡后大草坪", "polygon": plist(B(-34, 31, 34, 52))},
    {"id": "GZ_MAZE", "kind": "maze", "name_zh": "绿篱迷宫（设计师加的）", "polygon": plist(B(40, 35, 80, 75)), "designer_added": True,
     "zh": "1.6 m 高紫杉绿篱（贴图薄板+顶面），中心小凉亭"},
    {"id": "GZ_BUTTERFLY", "kind": "flower", "name_zh": "蝴蝶花园（设计师加的）", "polygon": plist(B(88, 35, 124, 75)),
     "designer_added": True, "zh": "醉鱼草、马利筋、薰衣草，一座玻璃蝴蝶屋"},
    {"id": "GZ_VEG", "kind": "vegetable", "name_zh": "菜园和香草园", "polygon": plist(B(44, -2, 64, 28))},
    {"id": "GZ_ROSE", "kind": "flower", "name_zh": "玫瑰花境", "polygon": plist(B(-30, 84, 30, 100))},
    {"id": "GZ_GROVE", "kind": "grove", "name_zh": "果园树林（树屋在这里）", "polygon": plist(B(80, 84, 126, 134))},
    {"id": "GZ_WOOD", "kind": "grove", "name_zh": "白桦林·萤火虫步道", "polygon": plist(B(-38, 104, 30, 136))},
    {"id": "GZ_WEST", "kind": "lawn", "name_zh": "西花园草坡", "polygon": plist(B(-50, -4, -32, 14))},
    {"id": "GZ_PETYARD", "kind": "pet", "name_zh": "宠物院", "polygon": plist(B(-40, 15, -28, 30)),
     "zh": "宠物门外 180 m²，1.8 m 围栏，猫的一半加顶网"},
    {"id": "GZ_HEDGE", "kind": "hedge", "name_zh": "围墙内侧绿篱带", "polygon": plist(B(-128, 137, 128, 139))},
]
GARDEN_PATHS = [
    {"centerline": [[0, -1.5], [0, -18]], "width": 4.0, "surface": "米黄石板", "zh": "正门穿过落客广场到前庭", "kid_route": True},
    {"centerline": [[-36, -46], [-42, -46]], "width": 3.0, "surface": "米黄石板", "zh": "前庭到游乐场", "kid_route": True},
    {"centerline": [[-4.5, GATE_Y], [-4.5, -84]], "width": 2.0, "surface": "米黄石板", "zh": "大门内人行道"},
    {"centerline": [[-4, -84], [-32, -84], [-39, -77], [-39, -20], [-32, -13], [-15, -12]], "width": 3.0,
     "surface": "白色碎石", "zh": "西侧步行花径（原西半环车道）"},
    {"centerline": [[0, 31], [0, 56]], "width": 4.0, "surface": "米黄石板", "zh": "客厅到泳池"},
    {"centerline": [[-10, 31], [-30, 55], [-42, 82]], "width": 2.5, "surface": "砾石", "zh": "到动物园大门"},
    {"centerline": [[-24.3, 17], [-28, 17]], "width": 1.5, "surface": "石板", "zh": "宠物门到宠物院"},
    {"centerline": [[-34, 30], [-60, 38], [-75, 40]], "width": 2.0, "surface": "砾石", "zh": "宠物院到猫狗专用门"},
    {"centerline": [[10, 31], [30, 45], [40, 55]], "width": 2.5, "surface": "砾石", "zh": "到迷宫入口"},
    {"centerline": [[30, 31], [88, 31], [106, 35]], "width": 2.5, "surface": "砾石", "zh": "到蝴蝶花园"},
    {"centerline": [[24.5, 70], [34, 90]], "width": 2.5, "surface": "砾石", "zh": "泳池到锦鲤池"},
    {"centerline": [[72, 100], [86, 108], [100, 110]], "width": 2.0, "surface": "木屑", "zh": "到树屋"},
    {"centerline": [[-30, 110], [30, 118], [70, 125]], "width": 2.0, "surface": "木栈道", "zh": "萤火虫步道"},
    {"centerline": [[27.8, 6.25], [44, 6.25]], "width": 3.0, "surface": "米黄石板", "zh": "餐厅露台到菜园"},
    {"centerline": [[24.3, 18.75], [44, 18.75]], "width": 2.0, "surface": "砾石", "zh": "后门到菜园"},
    {"centerline": [[58, -55], [42, -55]], "width": 2.0, "surface": "米黄石板", "zh": "停车场人行道（过车道处画斑马线）", "crossing": True},
    {"centerline": [[0, 80], [0, 84]], "width": 3.0, "surface": "米黄石板", "zh": "泳池到玫瑰花境"},
]
PADDOCKS = [
    {"id": "Z_ALPACA", "animal_zh": "羊驼", "polygon": plist(B(-125, 98, -70, 136)), "count": 3, "fence_h": 1.5,
     "fence_zh": "木柱+横木，不用上大下小的牛网和带刺铁丝",
     "shelter": {"polygon": plist(B(-122, 128, -112, 134)), "zh": "三面墙背风棚，每只约 4 m²"}},
    {"id": "Z_DEER", "animal_zh": "梅花鹿", "polygon": plist(B(-125, 42, -92, 94)), "count": 4, "fence_h": 2.4,
     "fence_zh": "底部离地 ≤50 mm", "shelter": {"polygon": plist(B(-122, 44, -112, 50)), "zh": "木棚舍，冬天挡风"}},
    {"id": "Z_RABBIT", "animal_zh": "兔子", "polygon": plist(B(-68, 118, -46, 136)), "count": 8, "fence_h": 1.2,
     "roof_net": True, "fence_zh": "焊接网孔 13 mm，地下埋防挖网，加顶网防猫和鹰",
     "shelter": {"polygon": plist(B(-66, 130, -60, 134)), "zh": "兔子村小木屋群"}},
    {"id": "Z_CAT", "animal_zh": "小猫", "polygon": plist(B(-88, 42, -75, 78)), "count": 3, "fence_h": 1.8, "roof_net": True,
     "fence_zh": "全封顶网", "shelter": {"polygon": plist(B(-86, 44, -80, 50)), "zh": "猫屋和猫爬架"}},
    {"id": "Z_DOG", "animal_zh": "小狗", "polygon": plist(B(-75, 42, -62, 78)), "count": 2, "fence_h": 1.8,
     "fence_zh": "底部埋网防挖", "shelter": {"polygon": plist(B(-73, 44, -67, 50)), "zh": "狗屋和敏捷训练架"}},
]
BARN = {"polygon": plist(B(-66, 84, -48, 98)), "name_zh": "谷仓·饲养小屋", "height": 7.0,
        "rooms_zh": ["饲料间（防鼠）", "工具间", "兽医检查角", "隔离间", "饲养员休息室"]}
OVERHANGS = [{"id": b["id"], "polygon": b["polygon"], "z_bottom": F2_Z - 0.4, "owner": "SHELL_B"} for b in BALCONIES] + \
            [{"id": "POOL_OVER", "polygon": plist(B(-13, 25.3, 13, 27.7)), "z_bottom": 9.0, "owner": "ROOF"}]

OUTDOOR = {
    "perimeter": {"path": [[-129, GATE_Y], [129, GATE_Y], [129, 139], [-129, 139]], "closed": True, "height": 2.4,
                  "style_zh": "以白砖为主：1.6 m 白砖实墙 + 0.8 m 铁艺花饰压顶，总高 2.4 m；每 12 m 一樘 3 m 宽铁艺透景窗；每 6 m 一根白砖柱带灯；铁艺用透明贴图薄板",
                  "see_through_every_m": 12, "pier_every_m": 6},
    "gate": {"center": [0, GATE_Y], "width": 8.0, "height": 5.5, "facing_deg": -90,
             "style_zh": "欧式双开铸铁大门：黑色+局部贴金（顶冠、徽章、卷草、矛尖），门扇顶中间高两边低，圆头矛尖高于 2.0 m，门下缝 ≤0.1 m；白石门柱顶石瓶；电动开启，侧边人行小门；门上方净高 ≥4 m 过消防车"},
    "allee": {"rows": [[[x, y] for y in range(-108, -85, 6)] for x in (-8, 8)], "species_zh": "椴树", "height": 9,
              "zh": "大门内两侧各一排树，把视线收向喷泉和城堡"},
    "driveway": {"centerline": DRIVE, "width": 6.0, "surface": "米黄色透水石材铺装",
                 "zh": "车只走东半边：大门 -> 前庭东侧 -> 落客广场东端掉头"},
    "driveway_branches": [{"centerline": [[39, -61], [58, -61]], "width": 6.0, "to": "parking"},
                          {"centerline": [[39, -25], [60, -25]], "width": 6.0, "to": "garage"}],
    "arrival_court": {"polygon": plist(ARRIVAL), "speed_limit_kmh": 5, "bollards_x": -15,
                      "zh": "正门前石板落客广场：车从东侧进出掉头，西端升降桩"},
    "service_road": {"centerline": [[-3, -104], [-122, -104], [-122, 38], [-90, 38]], "width": 3.5,
                     "zh": "运草料、清粪、兽医车走的服务车道，沿西围墙内侧到动物园南门；和游乐场之间隔绿篱",
                     "compost": {"location": [-116, 30], "zh": "堆肥点"}},
    "parking": {"polygon": plist(PARKING), "spaces": 16, "space_size": [2.5, 5.3], "zh": "访客停车场，植草砖"},
    "garage": {"polygon": plist(GARAGE), "bays": 6, "height": 7.5,
               "roof_zh": "四坡蓝灰板岩屋顶，南坡整面太阳能瓦（约 60 kW）",
               "rooms_zh": ["6 车位车库（带充电桩）", "设备房（地源热泵主机、新风主机、净水、配电、储能；埋管通主楼）", "花园工具间"]},
    "forecourt": {"polygon": plist(FORECOURT), "zh": "法式规则前庭：中轴对称的刺绣花坛群，中心是喷泉"},
    "fountain": {"center": list(FOUNTAIN_C), "basin_radius": 9.0, "tiers": 3, "top_z": 7.0, "basin_wall_h": 0.45,
                 "water_depth": 0.35,
                 "style_zh": "巴洛克三层喷泉（参照拉托娜喷泉）：一圈圈往上收的大理石台，每层沿边一圈金色青蛙和乌龟往中间喷水，顶上金色小天使；夜里暖白灯"},
    "flowerbeds": FLOWERBEDS,
    "paths": FC_PATHS + GARDEN_PATHS,
    "playground": {"polygon": plist(PLAYGROUND), "surface_zh": "EPDM 彩色软地面（跌落区厚 80 mm）", "fence_h": 1.2,
                   "items": [{"id": "PG_SWING", "name_zh": "秋千（4 座）", "location": [-100, -14]},
                             {"id": "PG_SLIDE", "name_zh": "城堡造型滑梯塔", "location": [-86, -14]},
                             {"id": "PG_SAND", "name_zh": "沙坑", "location": [-72, -14]},
                             {"id": "PG_TRAMP", "name_zh": "地埋蹦床", "location": [-58, -14]},
                             {"id": "PG_CAROUSEL", "name_zh": "小旋转木马（设计师加的）", "location": [-100, -22], "designer_added": True}],
                   "zh": "北边是儿童游戏区，南边是过山车；过山车圈里种灌木铺树皮，人进不去"},
    "coaster": {"track": TRACK, "bank_deg": CO_BANK, "seg": [p[3] for p in TRACK4], "speed_mps": [round(v, 2) for v in CO_V],
                "closed": True, "max_height": max(p[2] for p in TRACK), "length_m": TRACK_L, "min_turn_radius": 6.0,
                "friction_equiv_grade": FRIC, "lift_speed_mps": LIFT_V,
                "station": {"polygon": plist(STATION_POLY), "platform_z": 1.0, "zh": "站台在东侧直道旁，带顶棚和出入闸门"},
                "elements_zh": "站台 16 m -> 链条提升 18° -> 顶部慢弯 R7 -> 首降（最陡约 24°）-> 高速倾斜弯 R12 -> 驼峰一（4.6 m）"
                               " -> 下降螺旋 R9 四分之三圈 -> 从驼峰一顶下面钻过 -> 驼峰二（3.2 m）、三（2.6 m）-> 回程 -> 磁力刹车 18 m -> 站台",
                "train_zh": "2 节车厢×4 座，下坡最快约 40 km/h，磁力刹车；身高 ≥0.9 m 有大人陪、≥1.05 m 可以自己坐；买按 GB 8408-2018 造的正规产品",
                "fence": {"offset_m": 2.0, "height": 1.4, "zh": "轨道外 2 m 一圈安全围栏，只在站台开门；支架、树、灯杆离轨道中心 ≥1.5 m"}},
    "zoo": {"polygon": plist(ZOO), "paddocks": PADDOCKS, "barn": BARN,
            "gates": [{"location": [-42, 82], "double_gate": True, "zh": "主入口双重门"},
                      {"location": [-75, 40], "double_gate": True, "zh": "猫狗专用双重门（宠物院小路到这里）"},
                      {"location": [-90, 40], "double_gate": True, "width": 4.0, "zh": "服务车双重门"}],
            "feeding_deck": {"polygon": plist(B(-66, 100, -46, 116)), "zh": "亲子喂食平台（木板围栏、碎石地面、洗手池）"},
            "paths": [{"centerline": [[-90, 40], [-90, 98]], "width": 3.5}, {"centerline": [[-90, 82], [-42, 82]], "width": 3.0}],
            "legal_zh": "梅花鹿、羊驼买有检疫证的人工繁育个体（国家畜禽遗传资源目录里的特种畜禽）"},
    "fish_pool": {"polygon": plist(FISHPOOL), "depth": [0.6, 1.6], "heated": True,
                  "zh": "有鱼的大泳池：30×14 m，北边一整面玻璃墙隔开的大鱼缸，水不相通；东边另有能和小鱼玩的触摸浅池",
                  "aquarium": {"polygon": plist(B(-15, 72.3, 15, 76.3)), "water_depth": 2.2, "water_level": "和泳池水面同高",
                               "glass_wall": {"p0": [-15, 72.15], "p1": [15, 72.15], "thickness": 0.3,
                                              "material_zh": "超白亚克力整板，上下都嵌在混凝土槽里，上口有梁压住"},
                               "fish_zh": "锦鲤、金鱼，恒温 18-24 ℃，独立过滤；底铺白沙和石头，后墙做假礁石",
                               "shade": {"polygon": plist(B(-15, 72, 15, 77)), "zh": "鱼缸上方花架遮阳"},
                               "service_walk_zh": "鱼缸北侧检修走道"},
                  "touch_pond": {"polygon": plist(B(16, 60, 22, 70)), "water_depth": 0.3,
                                 "zh": "触摸浅池：不放消毒药水，砂石和水草过滤，养小型观赏鱼，孩子坐在边上伸脚让小鱼亲"},
                  "cabana": {"polygon": plist(B(-30, 58, -22, 68)), "zh": "泳池小屋：更衣 2 间、淋浴 2 个、厕所 1 个、泳池和鱼缸的过滤机房"},
                  "fence": {"polygon": plist(FISH_ZONE), "height": 1.3,
                            "zh": "1.3 m 玻璃护栏+外开自闭自锁门（门闩高 1.5 m），护栏外 0.9 m 内不放能踩的东西"}},
    "koi_pond": {"polygon": plist(KOI), "depth": [0.5, 1.5],
                 "safety_shelf": {"width": 2.0, "max_depth": 0.5, "inner_1_5m_max_depth": 0.3,
                                  "zh": "岸边 2 m 宽卵石浅滩+水草，水深 ≤0.5 m（贴岸 1.5 m 内 ≤0.3 m），深区在中间"},
                 "island": {"center": [52, 100], "radius": 3.0},
                 "bridges": [{"p0": [52, 89], "p1": [52, 97], "zh": "红色小拱桥一"}, {"p0": [52, 103], "p1": [52, 111], "zh": "红色小拱桥二"}],
                 "bridge_rail_h": 1.05, "zh": "锦鲤池中间一个小岛，两座 8 m 小拱桥接上去"},
    "garden": {"zones": GARDEN_ZONES},
    "extras": [
        {"id": "E01", "name_zh": "门楼塔顶露天观星台", "kind": "observatory", "location": [0.0, 1.9], "designer_added": True},
        {"id": "E02", "name_zh": "花园树屋", "kind": "treehouse", "location": [100, 110], "designer_added": True,
         "zh": "橡树上 2.5 m 高的小木屋，绳网吊桥和带护栏的楼梯"},
        {"id": "E03", "name_zh": "二楼滑到一楼的螺旋滑梯", "kind": "slide", "location": [-24, 0], "designer_added": True,
         "turns": 1.5, "center_radius": 1.2, "length_m": 11.3, "avg_slope_deg": 23, "exit_buffer_m": 2.0},
        {"id": "E04", "name_zh": "绿篱迷宫", "kind": "maze", "location": [60, 55], "designer_added": True},
        {"id": "E05", "name_zh": "蝴蝶花园", "kind": "butterfly", "location": [106, 55], "designer_added": True},
        {"id": "E06", "name_zh": "萤火虫灯步道", "kind": "lights", "location": [20, 120], "designer_added": True},
        {"id": "E07", "name_zh": "锦鲤池小岛和两座红色小拱桥", "kind": "bridge", "location": [52, 100], "designer_added": True},
        {"id": "E08", "name_zh": "小旋转木马", "kind": "ride", "location": [-100, -22], "designer_added": True},
        {"id": "E09", "name_zh": "星星图案镂空顶棚", "kind": "pergola", "location": [0, 21.5], "designer_added": True},
        {"id": "E10", "name_zh": "十二生肖大钟", "kind": "clock", "location": [0, -1.5], "designer_added": True},
        {"id": "E11", "name_zh": "触摸浅池（和小鱼玩）", "kind": "pond", "location": [19, 65], "designer_added": True},
    ],
}

ROOFTOP = {
    "infinity_pool": {"polygon": plist(B(-13, 20.4, 13, 26.2)), "water_z": POOL_WATER_Z, "rim_z": POOL_WATER_Z,
                      "rim_width": 0.4, "depth": [0.5, 1.0], "floor_inner_z": POOL_WATER_Z - 1.0,
                      "basin_bottom_z": SLAB + 0.3, "structure_z": SLAB, "service_gap_m": 0.3,
                      "infinity_edges": [{"p0": [-13, WEIR_Y], "p1": [13, WEIR_Y], "faces": "北（朝大花园）", "weir_top_z": POOL_WATER_Z}],
                      "catch_deck": {"polygon": plist(B(-13, WEIR_Y, 13, WEIR_Y + 1.5)), "deck_z": 9.20, "water_depth": 0.15,
                                     "grating": True, "guard_line": [[-13, WEIR_Y + 1.5], [13, WEIR_Y + 1.5]],
                                     "guard_top_z": 10.35, "guard_above_deck_m": 1.15,
                                     "zh": "溢水堰外的下沉接水平台（格栅盖板），玻璃护栏顶比水面低 0.40 m、比接水台面高 1.15 m"},
                      "transparent_bottom": {"polygon": plist(B(-13, 25.3, 13, WEIR_Y)), "zh": "挑出外墙的 0.9 m 做透明池底，花园露台抬头能看到水波"},
                      "steps": [{"location": [-8, 20.4], "count": 3}, {"location": [8, 20.4], "count": 3}],
                      "balance_tank_m3": 8, "weight_t": "约 110~120",
                      "beams_zh": "池下沿 y 向每 3.5 m 一道梁（跨 6 m，落在 y=19 内墙和北外墙上），请结构专业核",
                      "zh": "抬高的无边泳池：26×5.8 m，池沿高出平台 0.40 m 可以坐；东头 0.5 m 深儿童区，西头 1.0 m；池底深灰马赛克，池壁一圈暖光灯"},
    "pool_fence": {"line": [[-14, 19.2], [14, 19.2]], "height": 1.2,
                   "gates": [{"location": [-9, 19.2], "opens": "外开（离开泳池方向）", "self_closing": True, "latch_h": 1.5},
                             {"location": [9, 19.2], "opens": "外开（离开泳池方向）", "self_closing": True, "latch_h": 1.5}]},
    "pergola": {"polygon": plist(B(-14, 18, 14, YD)), "top_z": RF_Z + 3.4, "layers": 3,
                "columns": [[x, 18.3] for x in (-12.5, -7.5, -2.5, 2.5, 7.5, 12.5)] + [[-13.6, 24.6], [13.6, 24.6]],
                "pattern_zh": "2-3 层错开叠的香槟金铝格栅，镂空成星星、月亮和法式花窗，地上是碎碎的星星光斑；北边中间不落柱"},
    "pool_house": {"room": "RF_POOLHOUSE", "polygon": plist(B(8, 5, 14, 11))},
    "pavilion": {"room": "RF_PAVILION", "polygon": plist(B(-6.5, 6.3, 6.5, 18)), "dome_top_z": 15.8},
    "gate_deck": {"tower": "T_GATE", "room": "RF_GATE", "deck_z": 18.0, "parapet_h": 1.3, "zh": "露天观星台，放一台望远镜"},
    "child_lock_zh": "电梯、中庭楼梯、门楼塔楼梯到屋顶都要大人刷卡",
}

# ---------------- 愿望 ----------------
WISHES = [
    ("W01", "想做一个三维的别墅", "整套按真实尺寸建三维模型，网页里能转着看、分层看、走进去", "保留", "孩子要的就是能看能逛的 3D", ["SHELL_A", "SITE_A"], []),
    ("W02", "一进门是一个西式的大喷泉", "大门进来沿林荫道正对巴洛克三层大喷泉（直径 18 m 水池）", "保留", "进门第一眼最震撼", ["FTN"], []),
    ("W03", "整个别墅是西式的氛围", "法国卢瓦尔河谷文艺复兴城堡：米白石墙、蓝灰板岩陡屋顶、圆塔尖顶、老虎窗、高烟囱", "保留", "西式城堡里最温柔好看的一种", ["SHELL_A", "SHELL_B", "SITE_A"], ["F1_FOYER"]),
    ("W04", "大喷泉旁边围了很多花坛", "喷泉四周 8 块法式刺绣花坛，左右对称", "保留", "", ["SITE_A"], []),
    ("W05", "花坛旁边有很多小路，可以走进去", "中轴、横轴、两条斜路、喷泉环路，每块花坛里还有 2 条弯进去的小径和日晷或石凳", "保留", "", ["SITE_A"], []),
    ("W06", "外面有一个白色砖头砌的大围栏围着整个别墅", "以白砖为主的 2.4 m 围墙：1.6 m 白砖实墙+0.8 m 铁艺压顶，每 12 m 一樘铁艺透景窗", "调整", "全是实墙像被关起来；开透景窗，从外面看得到花园，主体仍是白砖", ["SITE_A"], []),
    ("W07", "有个欧洲那种大铁门", "8 m 宽欧式双开铸铁大门，局部贴金，圆头矛尖", "保留", "尖头改圆头，孩子爬门不会扎到", ["SITE_A"], []),
    ("W08", "进去有停车场，车可以开进去", "车从大门沿前庭东侧开到正门前的落客广场掉头；东边 16 位停车场和 6 车位车库", "调整", "车只走东半边，孩子从正门去喷泉、游乐场都不用过车道", ["SITE_A", "SITE_B"], []),
    ("W09", "别墅是城堡的形状", "四座圆角塔、中轴门楼主塔（塔顶观星台、十二生肖大钟）、两座楼梯塔、陡屋顶、老虎窗、高烟囱", "保留", "", ["SHELL_A", "SHELL_B"], ["F1_FOYER", "F1_TSE"]),
    ("W10", "进门右手边是餐厅和厨房", "一进门右手一道拱门直接看到餐厅长桌；后面是早餐圆厅、备餐间、厨房", "保留", "", ["F1A", "F1C"], ["F1_DINING", "F1_KITCHEN", "F1_TSE", "F1_SERVERY", "F1_PANTRY", "F1_FOYER_E"]),
    ("W11", "左手边是小朋友打闹的地方", "一进门左手一道拱门直接看到打闹区（全软地面、攀爬墙、球池、滑梯出口）", "保留", "", ["F1B", "F1C"], ["F1_PLAY", "F1_TSW", "F1_TOYS", "F1_FOYER_W"]),
    ("W12", "中间有一个大的旋转楼梯", "通高圆厅正中一座玻璃旋转楼梯，从一楼转到屋顶", "保留", "", ["ATR"], ["F1_HALL", "F2_GALLERY"]),
    ("W13", "楼梯上去右手边是卧室，有好几个", "二楼出楼梯面朝屋里，右手（东）6 间卧室，每间都有外窗和卫生间", "保留", "", ["F2RA", "F2RB", "KID"], ["F2_MASTER", "F2_KID", "F2_GP1", "F2_GP2", "F2_SISTER", "F2_GUEST"]),
    ("W14", "左手边是琴房、画室什么的", "二楼左手（西）：琴房、画室、积木手工室", "保留", "", ["F2L"], ["F2_PIANO", "F2_ART", "F2_CRAFT"]),
    ("W15", "再上一层，顶端是一个很大的无边泳池，上面是镂空的", "屋顶后半部做平台，26×5.8 m 抬高的无边泳池朝大花园，上面星星镂空顶棚", "调整", "正面留坡屋顶和塔楼保住城堡样子；泳池抬高、溢水堰外做下沉接水台，护栏比水面低，才真的「无边」", ["ROOF"], ["RF_POOLDECK", "RF_DECK_W", "RF_DECK_E", "RF_POOLHOUSE"]),
    ("W16", "楼梯旁边有透明电梯，直通最顶层的无边泳池", "楼梯东边一部全玻璃观光电梯，停一楼、二楼、屋顶", "保留", "老人上下楼也靠它；到屋顶要大人刷卡", ["ATR"], ["F1_HALL", "F2_GALLERY", "RF_PAVILION"]),
    ("W17", "楼梯是玻璃做的，里头有很多花", "夹层玻璃踏步里夹压花，中间一根半径 1.0 m 的通高玻璃花柱种真花", "保留", "", ["ATR"], ["F1_HALL", "RF_PAVILION"]),
    ("W18", "二楼左手一个房间，底下像亚马逊雨林，上面铺满玻璃，踩上去很神奇", "雨林玻璃地板房：1.2 m 深雨林景箱，上铺防滑钢化夹层玻璃", "调整", "全用塑料花会假、会落灰；仿真花草加真苔藓、雾和小溪，更像真的", ["RAIN"], ["F2_RAIN", "F2_TNW"]),
    ("W19", "一个空房间用来堆杂物", "二楼杂物间 20 m²，一楼还有玩具收纳间", "保留", "", ["F2L"], ["F2_STORE", "F1_TOYS"]),
    ("W20", "每层都要有厕所", "一层 3 处（客卫、儿童卫生间、花园卫生间）、二层 7 处、屋顶泳池更衣间 1 处", "保留", "", ["F1A", "F1B", "F1C", "F2RA", "F2RB", "F2L", "KID", "ROOF"], ["F1_WC1", "F1_WC2", "F1_WC3", "F2_WC", "RF_POOLHOUSE"]),
    ("W21", "非常美丽，非常大", "主体每层约 1300 m²，一层层高 4.8 m，二层 4.2 m，庄园约 6.6 公顷", "保留", "", ["SHELL_A", "SITE_A"], ["F1_HALL", "F1_LIVING"]),
    ("W22", "二楼右手至少六个房间：爸爸妈妈的、妹妹的、外公外婆的、爷爷奶奶的", "父母、妹妹、外公外婆、爷爷奶奶、孩子自己、客房，共 6 间", "保留", "老人房门开在回廊上，出门几步就是电梯", ["F2RA", "F2RB", "KID"], ["F2_MASTER", "F2_SISTER", "F2_GP1", "F2_GP2", "F2_KID", "F2_GUEST"]),
    ("W23", "我的房间里有一张很大的双层床，下面学习，上面睡觉", "双层床做成小楼阁：台面 +2.1 m，下层书房，上层卧榻，带抽屉的小楼梯", "调整", "直梯晚上爬容易摔；台面抬高，坐着学习不顶头", ["KID"], ["F2_KID"]),
    ("W24", "旁边堆满可爱玩偶，做成能坐的沙发", "十二生肖毛绒玩偶堆成大沙发，下面结实的沙发底座", "保留", "", ["KID"], ["F2_KID"]),
    ("W25", "我的房间像圆明园一样（不要绿色系了）", "月洞门、彩画藻井、红柱金饰、博古架、隔扇花窗、福海楼阁壁画、十二生肖钟", "保留", "按孩子最后改的来", ["KID"], ["F2_KID", "F2_KID_BATH", "F2_KID_TOWER"]),
    ("W26", "整个房子夏天很凉快，冬天很暖和", "厚墙保温、三层 Low-E 玻璃、地源热泵+地暖、新风热回收、外遮阳、穹顶拔风、屋顶架空隔热、车库太阳能", "保留", "", ["SHELL_A", "SHELL_B", "SITE_B"], []),
    ("W27", "一层喷泉旁边有游乐场，建一个小过山车", "前庭西边紧挨着的游乐场：家庭过山车（约 350 m、最高 7.5 m、倾斜弯、螺旋、三个驼峰）+秋千滑梯沙坑", "保留", "", ["PLAY"], []),
    ("W28", "把设计师想象中的梦幻房子也设计进去；这也是送给爸爸妈妈的房子", "加了门楼观星台、生肖大钟、树屋、滑梯、迷宫、蝴蝶花园、萤火虫灯、触摸浅池等；父母主卧是全屋最好的套房", "新增", "", ["ROOF", "SITE_C", "F1B", "F2L", "F2RA"], ["F2_MASTER", "RF_GATE", "F2_TSW"]),
    ("W29", "晴天有很多小动物", "动物白天在草场晒太阳，每个分区有棚舍躲雨", "保留", "", ["ZOO"], []),
    ("W30", "房子里要有一个……（话说了一半）", "设计师猜的：一层室内小森林·宠物角、二层雨林房", "新增", "可能是口误改口；猜的不占别的愿望", ["F1B", "RAIN"], ["F1_PETS", "F2_RAIN"]),
    ("W31", "房子外面的大花园要很大很大", "城堡后面约 2.1 公顷的大花园（不含动物园）", "保留", "", ["SITE_C"], ["F2_REAR"]),
    ("W32", "像动物园一样，养羊驼、小兔子、梅花鹿、小猫、小狗、鱼", "西北角小动物园：羊驼、梅花鹿、兔子村、猫院、狗场、谷仓；鱼在鱼缸、触摸池和锦鲤池", "保留", "", ["ZOO", "FTN"], ["F1_PETS", "F1_MUD"]),
    ("W33", "做个大泳池，里头装着鱼", "大泳池北边玻璃墙大鱼缸（水不相通）+东边触摸浅池真的能和小鱼玩", "调整", "人和鱼泡同一池水，鱼和人都会生病；触摸浅池不放消毒水，能把脚伸进去让小鱼亲", ["FTN"], []),
]
WISH_J = [{"id": i, "child_zh": c, "design_zh": d, "change": ch, "why_zh": y, "modules": m, "rooms": rr} for i, c, d, ch, y, m, rr in WISHES]
for r in ROOMS:
    for wid in r["wish_ids"]:
        wj = next(w for w in WISH_J if w["id"] == wid)
        if r["id"] not in wj["rooms"]:
            wj["rooms"].append(r["id"])
        if r["module"] not in wj["modules"]:
            wj["modules"].append(r["module"])

# ---------------- 模块（18 块）、预算、波次 ----------------
MODINFO = {
    # code: (名称, 波次, 依赖, 三角形, 贴图套数, 贴图MB, 网页MB, 首屏MB, 加载组)
    "SHELL_A": ("外壳·墙板洞与塔身", 1, [], 250000, 4, 0.8, 2.0, 0.6, "outdoor"),
    "SITE_A": ("入口与前庭", 1, [], 180000, 6, 1.4, 2.5, 0.45, "outdoor"),
    "FTN": ("水景", 1, [], 100000, 4, 0.6, 1.2, 0.3, "outdoor"),
    "ATR": ("中庭", 1, [], 220000, 4, 0.9, 2.0, 0.0, "shared"),
    "PLAY": ("游乐场", 1, [], 150000, 3, 0.6, 1.5, 0.25, "outdoor"),
    "SHELL_B": ("外壳·屋顶门窗线脚", 2, ["SHELL_A"], 200000, 3, 0.8, 2.0, 0.45, "outdoor"),
    "F1C": ("一层·中轴组", 2, ["SHELL_A"], 120000, 3, 0.9, 2.6, 0.0, "F1"),
    "KID": ("孩子的圆明园房", 2, ["SHELL_A"], 160000, 4, 0.8, 2.0, 0.0, "F2"),
    "RAIN": ("雨林玻璃地板房", 2, ["SHELL_A"], 100000, 3, 0.6, 1.4, 0.0, "F2"),
    "ROOF": ("屋顶层", 2, ["SHELL_A", "ATR"], 120000, 3, 0.6, 1.2, 0.2, "outdoor"),
    "F1A": ("一层·餐厨组", 3, ["SHELL_A", "F1C"], 140000, 3, 0.9, 2.6, 0.0, "F1"),
    "F1B": ("一层·儿童组", 3, ["SHELL_A", "F1C"], 140000, 3, 0.9, 2.6, 0.0, "F1"),
    "F2RA": ("二层·主卧套房与妹妹房", 3, ["SHELL_A"], 140000, 2, 0.6, 1.6, 0.0, "F2"),
    "F2RB": ("二层·老人房客房与走廊", 3, ["SHELL_A"], 140000, 2, 0.6, 1.6, 0.0, "F2"),
    "F2L": ("二层左手·琴画手工与门楼", 3, ["SHELL_A"], 120000, 2, 0.5, 1.4, 0.0, "F2"),
    "SITE_B": ("东侧停车车库菜园", 4, ["SITE_A"], 100000, 3, 0.6, 1.2, 0.2, "outdoor"),
    "SITE_C": ("后花园与加料小品", 4, ["SITE_A"], 120000, 4, 0.8, 1.5, 0.25, "outdoor"),
    "ZOO": ("小动物园", 4, ["SITE_A"], 200000, 3, 0.8, 1.8, 0.25, "outdoor"),
}
ZONES = {k: [] for k in MODINFO}
ROOM_Z = {"F1": [F1_Z, F2_Z], "F2": [F2_Z, SLAB]}
for r in ROOMS:
    if r["level"] == "RF":
        z = [SLAB, 17.0] if r["module"] == "ATR" else ([SLAB, 24.0] if r["id"] == "RF_GATE" else [SLAB, 20.0])
    else:
        z = ROOM_Z[r["level"]]
    ZONES[r["module"]].append({"polygon": r["polygon"], "z": z, "room": r["id"]})
ring = FOOT_OUT.difference(OUT_F2)
for qb in (B(-40, -10, 0, 12.5), B(0, -10, 40, 12.5), B(-40, 12.5, 0, 40), B(0, 12.5, 40, 40)):
    for p in pieces(ring.intersection(qb)):
        if p.area > 0.01:
            ZONES["SHELL_A"].append({"polygon": plist(p), "z": [0.0, SLAB], "part": "外墙外半圈"})
ZONES["SHELL_A"].append({"polygon": plist(PORCH), "z": [0.0, F2_Z], "part": "门楼塔底石拱门洞"})
for pr in ROOF["pitched"]:
    ZONES["SHELL_B"].append({"polygon": pr["polygon"], "z": [SLAB, 23.5], "part": pr["name_zh"]})
for k in TW:
    for p in pieces(TPOLY[k].difference(RECT)):
        ZONES["SHELL_B"].append({"polygon": plist(p), "z": [SLAB, 22.5], "part": f"{NAMES[k]}塔顶"})
for k in ST_C:
    for p in pieces(stroom(k).difference(RECT)):
        ZONES["SHELL_B"].append({"polygon": plist(p), "z": [SLAB, 18.0], "part": f"楼梯塔{k}塔顶"})
for oh in OVERHANGS:
    ZONES[oh["owner"]].append({"polygon": oh["polygon"], "z": [oh["z_bottom"], oh["z_bottom"] + 1.8], "part": oh["id"]})
FTN_ZONES = [Point(FOUNTAIN_C).buffer(11.0, quad_segs=8), FISH_ZONE, KOI.buffer(2.0, quad_segs=4)]
for g, z in zip(FTN_ZONES, ([-2.0, 8.0], [-3.0, 4.0], [-2.0, 3.0])):
    ZONES["FTN"].append({"polygon": plist(g), "z": z})
ZONES["PLAY"].append({"polygon": plist(PLAYGROUND), "z": [-1.0, 10.0]})
ZONES["ZOO"].append({"polygon": plist(ZOO), "z": [-1.0, 10.0]})
REG = {"SITE_A": B(-130, -112, 42, -4), "SITE_B": B(42, -112, 130, 30)}
REG["SITE_C"] = SITE_P.difference(REG["SITE_A"]).difference(REG["SITE_B"])
holes = unary_union([FOOT_OUT] + [Polygon(o["polygon"]) for o in OVERHANGS] + FTN_ZONES + [PLAYGROUND, ZOO])
cuts = sorted({round(h.centroid.x, 3) for h in pieces(holes)})
xs = [SITE_B[0]] + [c for c in cuts if SITE_B[0] < c < SITE_B[2]] + [SITE_B[2]]
for code, reg in REG.items():
    rest = reg.difference(holes)
    for x0, x1 in zip(xs[:-1], xs[1:]):
        for p in pieces(rest.intersection(B(x0, SITE_B[1], x1, SITE_B[3]))):
            if p.area > 0.5:
                ZONES[code].append({"polygon": plist(p), "z": [-3.0, 12.0]})
for oh in OVERHANGS:
    c = Polygon(oh["polygon"]).centroid
    code = next(k for k, reg in REG.items() if reg.contains(c))
    ZONES[code].append({"polygon": oh["polygon"], "z": [-3.0, oh["z_bottom"] - 0.1], "part": f"{oh['id']} 下方地面"})

MODTEXT = {
    "SHELL_A": dict(style="卢瓦尔城堡的米白石灰石墙体：0.6 m 厚外墙、楼板、所有门窗洞；四座 16 边形角塔、两座 12 边形楼梯塔、中轴门楼主塔的塔身；楼梯塔和门楼塔里的螺旋石梯",
                    must=["照 walls 表出墙（kind=exterior/interior/glass/parapet/weir/pool_wall；virtual 不建）", "照 openings 表开洞（shape=rect/arch/round）",
                          "楼板顶 = floor_z − 0.03", "门楼塔：正面 1.2 m 深石拱门洞、塔身到 18.0、塔顶垛口护墙", "两座楼梯塔：外半径 2.5，塔内螺旋石梯 30 步"],
                    refs=["01-卢瓦尔河谷城堡外观/"], dims=["主体 48×25 m（墙中心线）", "外墙厚 0.6", "层高 4.8 / 4.2，屋面板顶 9.15", "角塔中心线半径 3.5、墙顶 12.9", "楼梯塔中心 (±26.7, 12)、墙顶 12.0", "门楼塔 x −4.3~4.3、y −1.2~5.0、墙顶 18.0"],
                    cams=[([0, -40, 1.7], [0, 5, 7], "正立面全景（看对称和门楼）"), ([45, 12, 6], [0, 12, 6], "东立面（楼梯塔）"), ([0, 60, 8], [0, 12, 7], "北立面")]),
    "SHELL_B": dict(style="蓝灰板岩 55° 陡坡屋顶、老虎窗（三角山花）、6 座高烟囱、角塔圆锥尖顶和托架环、金色尖饰；所有门窗框扇、十字石棂、窗套、腰线、檐口齿饰、墙角石、基座、阳台和牛腿、二层窗外铁艺小阳台",
                    must=["roof.pitched 四块坡屋顶", "roof.dormers 8 个、roof.chimneys 6 座、roof.gutters 3 条", "towers 的 roof_top_z、corbel_ring、upper_windows", "门楼塔四角小圆塔尖顶 23.5、十二生肖大钟", "facade 的窗型、基座、腰线、檐口、墙角石", "balconies 3 个"],
                    refs=["01-卢瓦尔河谷城堡外观/", "03-欧式铁艺大门与白砖围墙/（只看金饰）"], dims=["屋脊：正面 12.72、两翼 16.29", "角塔尖顶 22.0、楼梯塔尖顶 17.5、门楼小圆塔 23.5", "烟囱顶 18.5、截面 1.2×0.8", "檐口 z 9.15 高 0.6 外凸 0.45"],
                    cams=[([30, -35, 3], [0, 5, 13], "屋顶天际线（山字形）"), ([-30, -10, 14], [-19, 10, 14], "西翼屋顶老虎窗烟囱")]),
    "SITE_A": dict(style="法式规则前庭：黄杨矮篱刺绣花坛（贴图薄板+少量立体）、浅色砂石路、林荫道；白砖为主的围墙和欧式铸铁大门；落客广场",
                   must=["大门、围墙（铁艺用透明贴图薄板，不建几何）", "林荫道两排树", "车道（只走东半边）和落客广场、升降桩", "8 块花坛（含 inner_paths、日晷石凳）和前庭小路", "大门内人行道、西侧步行花径、服务车道南段", "正门前平台和缓坡"],
                   refs=["02-法式规则花坛与巴洛克喷泉/", "03-欧式铁艺大门与白砖围墙/"], dims=["大门 8×5.5 m", "围墙高 2.4（白砖 1.6+铁艺 0.8），每 6 m 砖柱，每 12 m 透景窗", "前庭 x −36~36、y −81~−18", "车道宽 6，服务车道宽 3.5"],
                   cams=[([0, -104, 1.7], [0, -12, 9], "大门进来看城堡与喷泉"), ([9, -124, 1.7], [0, -111, 3], "门外看大铁门和白砖围墙"), ([25, -20, 12], [0, -60, 0], "俯看花坛花纹")]),
    "SITE_B": dict(style="东侧后勤：植草砖停车场、板岩屋顶车库（南坡太阳能瓦、设备房）、菜园和香草园",
                   must=["停车场 16 位（2.5×5.3）", "车库 6 位+设备房+工具间", "两条车道支路", "菜园"], refs=["01-卢瓦尔河谷城堡外观/（车库屋顶同款板岩）"],
                   dims=["停车场 x 58~92、y −76~−46", "车库 x 60~86、y −36~−14、高 7.5"], cams=[([50, -85, 4], [75, -45, 2], "停车场和车库"), ([40, 30, 5], [54, 12, 0], "菜园")]),
    "SITE_C": dict(style="城堡后的大花园：大草坪、玫瑰花境、白桦林萤火虫步道、果园树林和树屋、绿篱迷宫、蝴蝶花园、西花园草坡、宠物院、内侧绿篱",
                   must=["garden.zones 各区", "迷宫绿篱用贴图薄板+顶面", "树屋（橡树上 2.5 m，绳网吊桥）", "萤火虫灯（夜景）", "宠物院（猫的一半加顶网）", "服务车道北段和堆肥点", "树和草都用实例化"],
                   refs=["02-法式规则花坛与巴洛克喷泉/（只看砂石路）"], dims=["大草坪 x −34~34、y 31~52", "迷宫 40×40 m、绿篱高 1.6"],
                   cams=[([40, 110, 45], [0, 20, 6], "城堡后立面与大花园（鸟瞰）"), ([0, 46, 1.7], [0, 12, 8], "后草坪回看城堡"), ([90, 100, 3], [100, 110, 4], "树屋")]),
    "FTN": dict(style="巴洛克三层喷泉（拉托娜式：一圈圈往上收的大理石台、金色青蛙乌龟喷水）；有鱼的大泳池+亚克力鱼缸墙+触摸浅池+泳池小屋；锦鲤池小岛双拱桥",
                must=["喷泉三层、水池直径 18 m、水深 0.35", "大泳池 30×14、鱼缸 30×4×2.2 深（亚克力上下嵌槽、上口有梁）", "触摸浅池 0.3 m 深", "泳池小屋", "1.3 m 玻璃护栏和自闭门", "锦鲤池 2 m 浅滩、小岛、两座 8 m 拱桥（栏杆 1.05）"],
                refs=["02-法式规则花坛与巴洛克喷泉/", "14-鱼缸墙泳池/"], dims=["喷泉中心 (0, −46)", "大泳池 x −15~15、y 58~72", "锦鲤池椭圆中心 (52,100)、半轴 20×11"],
                cams=[([18, -66, 2.2], [0, -46, 3], "喷泉与花坛"), ([26, 50, 2.5], [0, 66, 0], "有鱼的大泳池"), ([0, 66, -0.9], [0, 72.3, -1.0], "水下看鱼")]),
    "PLAY": dict(style="游乐场：卡通外壳两人一排的小车厢、两根圆钢管轨道+中间粗管、单柱彩色支架；站台带顶棚闸门；北边儿童游戏区（秋千、城堡滑梯塔、沙坑、蹦床、旋转木马），EPDM 软地面",
                 must=["照 coaster.track 逐点建轨道，按 bank_deg 倾斜", "seg=lift 段装链条、brake 段装磁力刹车", "站台、围栏（离轨道 2 m）", "儿童游戏区 5 件"], refs=["15-家庭小过山车/", "10-儿童游戏室/"],
                 dims=[f"轨道约 {TRACK_L} m、最高 7.5 m、最小转弯半径 6 m", "游乐场 x −112~−42、y −100~−8"],
                 cams=[([-38, -80, 3.0], [-76, -63, 4], "游乐场小过山车"),
                       ([TRACK4[drop0][0], TRACK4[drop0][1], round(TRACK4[drop0][2] + 1.3, 2)],
                        [TRACK4[drop0 + 15][0], TRACK4[drop0 + 15][1], round(TRACK4[drop0 + 15][2] + 0.5, 2)], "过山车车上视角（首降顶点）"),
                       ([-43.6, -62, 2.6], [-60, -55, 2.0], "站台看出站和提升")]),
    "ZOO": dict(style="家庭小动物园：木柱横木围栏、碎石木屑地面、谷仓饲养小屋、亲子喂食平台；羊驼、梅花鹿、兔子、猫、狗（实例化动物）",
                must=["5 个分区和棚舍（猫院、兔子村加顶网）", "谷仓饲养小屋", "喂食平台", "3 道双重门", "园内两条路"], refs=["13-家庭小动物园/"],
                dims=["羊驼 2090 m²、栏 1.5", "梅花鹿 1716 m²、栏 2.4"], cams=[([-58, 78, 5], [-108, 66, 1], "梅花鹿"), ([-72, 96, 2.2], [-100, 118, 1.2], "羊驼")]),
    "ATR": dict(style="通高圆厅：12 根白色大理石柱、黑白放射拼花、壁龛；玻璃旋转楼梯（夹层玻璃踏步、中间压花、不锈钢圆片夹具）、玻璃花柱、香槟金框透明电梯（导轨配重露出）、回廊栏杆、屋顶玻璃亭和穹顶",
                must=["stair：中心 (0,12)、内半径 1.1、外半径 2.9、每步 10°、两段各 15+15 和 17+17 步带 30° 休息平台", "花柱半径 1.0、通到 14.5", "电梯井 1.8×1.8、轿厢 1.1×1.4", "柱环起始角 15°", "二层无立柱玻璃栏板、屋顶层金色立柱栏杆", "玻璃亭和穹顶（顶 15.8）", "圆厅地面拼花和四角壁龛"],
                refs=["04-玻璃旋转楼梯/", "05-透明观光电梯/"], dims=["中庭圆洞半径 5.2", "楼梯起步角 105°、逆时针", "二层落点 75°~105°（北侧）"],
                cams=[([0, 1.2, 1.6], [0, 12, 5.5], "从门厅透过拱门看楼梯电梯"), ([4.5, 7.5, 6.6], [0, 12, 3], "二楼回廊俯看花柱"), ([-5.6, 7.0, 11.9], [0, 12, 9], "屋顶玻璃亭")]),
    "F1A": dict(style="右手餐厨：奶油白护墙板、凡尔赛拼花、铜吊灯；开放大厨房大理石中岛；早餐圆厅；后门厅洗衣洗爪；花园茶室", must=["餐厅 14 人长桌", "厨房中岛和电炉灶", "后门厅洗爪池和洗衣角", "早餐圆厅、茶室家具"],
                refs=["01-卢瓦尔河谷城堡外观/（室内线脚同风格）"], dims=["餐厅 141 m²", "厨房 63 m²"], cams=[([8.5, 1.2, 1.6], [20, 12, 1.5], "餐厅与厨房"), ([22.5, 10.0, 1.6], [16, 14, 1.2], "厨房中岛")]),
    "F1B": dict(style="左手儿童组：软垫地面、攀爬墙、球池、城堡壁画、绳网；室内小森林（苔藓蕨类、猫爬架树、鱼缸墙）；影音室；故事塔", must=["打闹区全部软包", "滑梯出口 2 m 缓冲垫", "宠物角整面落地玻璃", "影音阶梯沙发"],
                refs=["10-儿童游戏室/"], dims=["打闹区 192 m²", "宠物角吊顶 3.55"], cams=[([-8.5, 10.5, 1.6], [-20, 3, 1.5], "儿童打闹区"), ([-13.9, 18.1, 1.6], [-21, 14, 1.2], "室内小森林宠物角")]),
    "F1C": dict(style="中轴：门楼下石拱门厅和东西两段衣柜廊；花园大沙龙（浅灰蓝护墙板、壁炉、三樘落地门）；阳光房；客卫", must=["门厅拱券墙垛", "左手矮栅门", "客厅壁炉和家具", "阳光房藤椅"],
                refs=["01-卢瓦尔河谷城堡外观/"], dims=["门厅 x −7~7、y 0~5", "客厅 138 m²"], cams=[([-10.5, 19.9, 1.6], [6, 23, 1.5], "客厅"), ([0, 0.9, 1.6], [6, 3, 1.6], "进门右手看餐厅")]),
    "F2RA": dict(style="爸爸妈妈套房：香槟色丝绸墙布、四柱床、壁炉、塔楼圆形浴室；妹妹房淡粉奶白、小公主帐篷床、彩虹身高墙", must=["主卧家具和壁炉", "圆形浴室独立浴缸", "衣帽间", "妹妹房帐篷床"],
                 refs=["10-儿童游戏室/04.jpg（女孩房家具）"], dims=["主卧 71.5 m²+衣帽间 12+浴室塔 40", "妹妹房 32 m²"],
                 cams=[([20.5, 14.0, 6.5], [18, 23, 6.2], "爸爸妈妈主卧"), ([15.0, 18.6, 6.5], [12.5, 24, 5.8], "妹妹房")]),
    "F2RB": dict(style="外公外婆、爷爷奶奶房：暖白护墙板、双床、起夜灯带；无障碍卫浴；客房；东走廊照片墙；后起居角", must=["老人卫生间抓杆、淋浴坐台、呼叫按钮（照 GB 55019 数字）", "走廊照片墙", "后起居角窗台软垫"],
                 refs=[], dims=["老人房各约 32 m²", "抓杆高出坐便 0.25~0.35"], cams=[([11.0, 1.2, 6.5], [8, 5, 6], "外公外婆房"), ([20.0, 12.0, 6.5], [8, 12, 6.5], "东走廊")]),
    "KID": dict(style="圆明园：月洞门（白墙正圆+灰砖框）、青绿+金+朱红彩画藻井、朱红柱子、博古架、冰裂纹隔扇、福海楼阁壁画；小楼阁床（朱红柱+青绿横楣+回纹栏杆）；十二生肖毛绒沙发；藏宝阁塔和塔尖秘密基地",
                must=["小楼阁床台面 +2.1", "十二只毛绒生肖玩偶沙发（下有底座）", "博古架暗门", "十二生肖钟", "塔尖秘密基地小旋梯"], refs=["07-圆明园西洋楼与大水法/", "08-中式园林楼阁彩画藻井宫灯/", "11-高架床书房/", "12-毛绒玩偶沙发/"],
                dims=["房间 60 m²、净高 3.8", "楼阁 x 16.1~18.7、y 4.4~9.4"], cams=[([19.3, 10.1, 6.5], [18.5, 5.0, 6.3], "进门第一眼"), ([23.2, 4.4, 6.6], [17.3, 7.5, 6.8], "从窗边回看")]),
    "F2L": dict(style="左手：琴房（三角钢琴、吸音线脚护墙、采光井）、画室、滑梯出发台、积木手工室、杂物间、公共卫生间、西走廊；门楼二层楼梯厅和前厅两侧", must=["琴房采光井", "滑梯入口小门", "门楼塔楼梯（踏步归外壳，扶手装饰归本块）"],
                refs=["10-儿童游戏室/"], dims=["琴房 99 m²", "画室 76 m²"], cams=[([-7.9, 10.1, 6.5], [-13, 2, 6], "琴房"), ([-16.9, 10.1, 6.5], [-21, 4, 6], "画室")]),
    "RAIN": dict(style="雨林：多层植物（苔藓蕨类、龟背竹海芋、藤蔓），绿植墙、瀑布、雾；玻璃地板有金属格框和深色胶缝；景箱里藏小动物模型", must=["1 m 格金属框玻璃地板（36 mm）", "景箱 1.2 m 深：植物、小溪、雾", "西北塔瀑布", "检修板、防雾"],
                 refs=["09-雨林主题玻璃地板/"], dims=["雨林房 132 m²", "景箱 +3.75~+4.95"], cams=[([-12.9, 13.9, 6.8], [-20, 21, 5.0], "雨林玻璃地板房"), ([-22, 20, 6.6], [-22.3, 24.5, 6.0], "瀑布塔")]),
    "ROOF": dict(style="屋顶：抬高的无边泳池（深灰马赛克、暖光池壁灯、溢水堰、下沉接水台、透明池底）、星星镂空顶棚（2-3 层错开）、火烧面浅灰石材平台、躺椅、更衣淋浴间；门楼塔钟房和露天观星台",
                 must=["infinity_pool 各标高", "接水平台和低护栏", "泳池护栏和两扇自闭门", "顶棚 8 根柱", "门楼塔观星台垛口和望远镜"], refs=["06-屋顶无边泳池与镂空顶棚/"],
                 dims=["水面 10.75、平台 10.35", "池 x −13~13、y 20.4~26.2", "接水台 9.20、护栏顶 10.35"],
                 cams=[([0, 21.0, 11.2], [0, 75, 2], "池里看无边和大花园"), ([-13.4, 18.6, 12.0], [6, 24, 10.75], "屋顶泳池黄昏"), ([0, 1.9, 19.6], [0, -40, 2], "观星台看前庭")]),
}
MODULES = []
for code, (name, wave, deps, tri, texn, texmb, webmb, firstmb, grp) in MODINFO.items():
    t = MODTEXT[code]
    rooms = [r["id"] for r in ROOMS if r["module"] == code]
    wishes = sorted({w["id"] for w in WISH_J if code in w["modules"]})
    MODULES.append({"code": code, "name_zh": name, "wave": wave, "depends": deps, "zones": ZONES[code], "rooms": rooms,
                    "wishes": wishes, "tri_budget": tri, "tri_budget_mobile": round(tri * 0.29), "tex_sets": texn,
                    "tex_budget_mb": texmb, "web_mb": webmb, "first_screen_mb": firstmb, "load_group": grp,
                    "style_zh": t["style"], "must_zh": t["must"], "refs": [REF + x for x in t["refs"]], "key_dims_zh": t["dims"],
                    "check_cams": [{"pos": p, "target": q, "name_zh": nm} for p, q, nm in t["cams"]]})
BUDGET = {"desktop_tri_max": 3000000, "mobile_tri_max": 800000, "tex_sets_max": 60, "format": "glTF + KTX2 贴图 + meshopt",
          "first_screen_mb_max": 3.0, "outdoor_mb_max": 15.0, "per_level_mb_max": 10.0,
          "tex_desktop_px": 2048, "tex_hero_px": 4096, "tex_hero_sets_max": 8, "tex_mobile_px": 1024,
          "lightmaps_per_module": "≤2 张 2K", "panorama": "8K、每张 ≤6 MB、点开才下载", "renders": "效果图点开才下载",
          "hires_render_zh": "出效果图用的高精版不受网页预算限制；建模和 EEVEE 检查图的 Blender 进程 ≤4 GB；Cycles 用 GPU 出正式图按项目约定第三节的例外：全机同一时刻只许 1 个 GPU 出图进程，峰值 ≤13 GB，出完马上退",
          "server_kbps_zh": "服务器实测下载约 0.3 MB/s",
          "load_zh": "首屏只下各室外块的首屏简化版（≤3 MB）；逛室外再下完整室外（≤15 MB）；进哪层下哪层（每层 ≤10 MB，中庭块两层共用）"}

# ---------------- 效果图机位 ----------------
dp = TRACK4[drop0]
dp2 = TRACK4[drop0 + 15]
CAMS = [
    ("C01", "大门进来看城堡与喷泉", "exterior", [0, -104, 1.7], [0, -12, 9], 35, "day"),
    ("C02", "鸟瞰全景", "exterior", [110, -100, 90], [0, 10, 0], 28, "day"),
    ("C03", "喷泉与法式花坛", "exterior", [18, -66, 2.2], [0, -46, 3], 28, "day"),
    ("C04", "游乐场小过山车", "exterior", [-38, -80, 3.0], [-76, -63, 4], 24, "day"),
    ("C05", "小动物园·梅花鹿", "exterior", [-58, 78, 5], [-108, 66, 1], 24, "day"),
    ("C05B", "小动物园·羊驼", "exterior", [-72, 96, 2.2], [-100, 118, 1.2], 28, "day"),
    ("C06", "有鱼的大泳池", "exterior", [26, 50, 2.5], [0, 66, 0], 24, "day"),
    ("C07", "屋顶无边泳池·黄昏", "exterior", [-13.4, 18.6, 12.0], [6, 24, 10.75], 20, "dusk"),
    ("C07B", "池里看无边和大花园", "exterior", [0, 21.0, 11.2], [0, 75, 2], 24, "dusk"),
    ("C08", "城堡夜景", "exterior", [-40, -78, 1.7], [0, 0, 8], 28, "night"),
    ("C09", "中庭玻璃楼梯与透明电梯", "interior", [0, 1.2, 1.6], [0, 12, 5.5], 24, "day"),
    ("C09B", "二楼回廊俯看花柱", "interior", [4.5, 7.5, 6.6], [0, 12, 3], 20, "day"),
    ("C10", "餐厅与厨房", "interior", [8.5, 1.2, 1.6], [20, 12, 1.5], 20, "day"),
    ("C11", "儿童打闹区", "interior", [-8.5, 10.5, 1.6], [-20, 3, 1.5], 20, "day"),
    ("C12", "小设计师的圆明园房·进门第一眼", "interior", [19.3, 10.1, 6.5], [18.5, 5.0, 6.3], 18, "day"),
    ("C12B", "圆明园房·从窗边回看", "interior", [23.2, 4.4, 6.6], [17.3, 7.5, 6.8], 18, "day"),
    ("C13", "爸爸妈妈主卧", "interior", [20.5, 14.0, 6.5], [18, 23, 6.2], 18, "day"),
    ("C13B", "妹妹房", "interior", [15.0, 18.6, 6.5], [12.5, 24, 5.8], 18, "day"),
    ("C14", "琴房", "interior", [-7.9, 10.1, 6.5], [-13, 2, 6], 18, "day"),
    ("C15", "画室", "interior", [-16.9, 10.1, 6.5], [-21, 4, 6], 18, "day"),
    ("C16", "雨林玻璃地板房", "interior", [-12.9, 13.9, 6.8], [-20, 21, 5.0], 16, "day"),
    ("C17", "客厅", "interior", [-10.5, 19.9, 1.6], [6, 23, 1.5], 18, "day"),
    ("C18", "城堡后立面与大花园（鸟瞰）", "exterior", [40, 110, 45], [0, 20, 6], 28, "day"),
    ("C19", "室内小森林宠物角", "interior", [-13.9, 18.1, 1.6], [-21, 14, 1.2], 18, "day"),
    ("C20", "水下看鱼", "exterior", [0, 66, -0.9], [0, 72.3, -1.0], 20, "day"),
    ("C21", "门外看大铁门和白砖围墙", "exterior", [9, -124, 1.7], [0, -111, 3], 35, "day"),
    ("C22", "过山车车上视角（首降顶点）", "exterior", [dp[0], dp[1], round(dp[2] + 1.3, 2)], [dp2[0], dp2[1], round(dp2[2] + 0.5, 2)], 18, "day"),
]
CAMERAS = [{"id": i, "name_zh": n, "kind": k, "pos": p, "target": t, "lens_mm": l, "time": tm} for i, n, k, p, t, l, tm in CAMS]

# ---------------- 360° 全景点 ----------------
RMAP = {r["id"]: r for r in ROOMS}
LVZ = {"F1": F1_Z, "F2": F2_Z, "RF": RF_Z}


def pano_pos(rid, override=None):
    if override:
        return override
    r = RMAP[rid]
    c = r["_p"].centroid
    if not r["_p"].contains(c) or r["_p"].exterior.distance(c) < 0.8:
        c = r["_p"].representative_point()
    return [r3(c.x), r3(c.y), r3(LVZ[r["level"]] + 1.6)]


PANOS = [
    # 室外（相邻 ≤40 m）
    ("P01", "大门外", "outdoor", [0, -117, 1.6], ["P02"], 1),
    ("P02", "大铁门内·林荫道", "outdoor", [0, -100, 1.6], ["P01", "P03"], 1),
    ("P03", "喷泉南", "outdoor", [0, -64, 1.6], ["P02", "P04", "P06"], 1),
    ("P04", "喷泉北·前庭", "outdoor", [0, -28, 1.6], ["P03", "P05", "P06", "P40"], 1),
    ("P05", "正门前落客广场", "outdoor", [0, -9, 1.6], ["P04", "P10"], 1),
    ("P06", "前庭西·去游乐场", "outdoor", [-28, -46, 1.6], ["P03", "P04", "P07"], 1),
    ("P07", "过山车站台", "outdoor", [-43.6, -62, 2.6], ["P06"], 1),
    ("P40", "前庭东·去停车场", "outdoor", [34, -40, 1.6], ["P04", "P41"], 2),
    ("P41", "停车场", "outdoor", [64, -56, 1.6], ["P40"], 2),
    ("P42", "花园平台（客厅外）", "outdoor", [0, 31, 1.6], ["P20", "P43", "P50"], 1),
    ("P43", "后草坪回看城堡", "outdoor", [0, 46, 1.6], ["P42", "P44", "P51"], 1),
    ("P44", "有鱼的大泳池南岸", "outdoor", [0, 55.5, 1.6], ["P43", "P45"], 1),
    ("P45", "玫瑰花境", "outdoor", [0, 92, 1.6], ["P44", "P46", "P47"], 2),
    ("P46", "白桦林萤火虫步道（夜）", "outdoor", [0, 118, 1.6], ["P45"], 2),
    ("P47", "去锦鲤池", "outdoor", [26, 94, 1.6], ["P45", "P48"], 2),
    ("P48", "锦鲤池桥上", "outdoor", [52, 93, 2.0], ["P47", "P49", "P58"], 1),
    ("P49", "迷宫中心", "outdoor", [60, 55, 1.6], ["P48", "P56"], 2),
    ("P56", "迷宫和蝴蝶花园之间", "outdoor", [84, 55, 1.6], ["P49", "P57"], 2),
    ("P57", "蝴蝶屋", "outdoor", [106, 55, 1.6], ["P56", "P58"], 2),
    ("P58", "果园入口", "outdoor", [88, 84, 1.6], ["P57", "P48", "P59"], 2),
    ("P59", "树屋", "outdoor", [100, 110, 4.2], ["P58"], 1),
    ("P50", "宠物院边", "outdoor", [-30, 32, 1.6], ["P42", "P51"], 2),
    ("P51", "去动物园", "outdoor", [-30, 58, 1.6], ["P43", "P50", "P52"], 2),
    ("P52", "动物园大门", "outdoor", [-46, 82, 1.6], ["P51", "P53", "P54"], 1),
    ("P53", "喂食平台", "outdoor", [-56, 108, 1.8], ["P52", "P60"], 1),
    ("P60", "羊驼草场", "outdoor", [-80, 108, 1.6], ["P53", "P54"], 1),
    ("P54", "园内十字路口", "outdoor", [-70, 82, 1.6], ["P52", "P60", "P55"], 2),
    ("P55", "梅花鹿园边", "outdoor", [-90, 66, 1.6], ["P54"], 1),
    # 室内
    ("P10", "玄关门厅", "F1_FOYER", None, ["P05", "P11"], 1),
    ("P11", "中庭圆厅", "F1_HALL", [0, 6.8, 1.75], ["P10", "P12", "P14", "P20", "P30"], 1),
    ("P12", "餐厅", "F1_DINING", None, ["P11", "P13", "P15"], 1),
    ("P13", "早餐圆厅", "F1_TSE", None, ["P12"], 2),
    ("P15", "厨房", "F1_KITCHEN", None, ["P12"], 1),
    ("P14", "儿童打闹区", "F1_PLAY", None, ["P11", "P17"], 1),
    ("P17", "室内小森林宠物角", "F1_PETS", None, ["P14"], 1),
    ("P20", "客厅", "F1_LIVING", None, ["P11", "P21", "P42"], 1),
    ("P21", "家庭影音室", "F1_MEDIA", None, ["P20", "P22"], 2),
    ("P22", "故事塔", "F1_TNW", None, ["P21"], 2),
    ("P30", "二楼环廊", "F2_GALLERY", [0, 5.9, 6.55], ["P11", "P31", "P33", "P34", "P36", "P37", "P38", "P39", "P70"], 1),
    ("P31", "东走廊", "F2_CORR_E", None, ["P30", "P32", "P35", "P63"], 1),
    ("P32", "小设计师的圆明园房", "F2_KID", None, ["P31", "P61"], 1),
    ("P61", "藏宝阁塔", "F2_KID_TOWER", None, ["P32"], 1),
    ("P35", "爸爸妈妈主卧", "F2_MASTER", None, ["P31"], 1),
    ("P63", "妹妹房", "F2_SISTER", None, ["P31"], 1),
    ("P33", "外公外婆房", "F2_GP1", None, ["P30"], 2),
    ("P34", "爷爷奶奶房", "F2_GP2", None, ["P30"], 2),
    ("P36", "琴房", "F2_PIANO", None, ["P30"], 1),
    ("P37", "西走廊", "F2_CORR_W", None, ["P30", "P64", "P65"], 1),
    ("P64", "画室", "F2_ART", None, ["P37", "P66"], 1),
    ("P66", "滑梯出发台", "F2_TSW", None, ["P64"], 2),
    ("P65", "雨林玻璃地板房", "F2_RAIN", None, ["P37", "P67"], 1),
    ("P67", "雨林瀑布塔", "F2_TNW", None, ["P65"], 2),
    ("P38", "积木手工室", "F2_CRAFT", None, ["P30"], 2),
    ("P39", "二楼后起居角", "F2_REAR", None, ["P30"], 2),
    ("P70", "屋顶玻璃亭", "RF_PAVILION", [-5.6, 7.0, 11.95], ["P30", "P71", "P72"], 1),
    ("P71", "屋顶无边泳池南岸", "RF_POOLDECK", [0, 19.6, 11.95], ["P70"], 1),
    ("P72", "门楼塔顶观星台", "RF_GATE", [0, 1.9, 19.6], ["P70"], 1),
]
PANORAMAS = [{"id": i, "name_zh": n, "pos": pano_pos(rm, p) if rm != "outdoor" else p, "room": rm, "links": lk, "priority": pr}
             for i, n, rm, p, lk, pr in PANOS]

# ---------------- 写出 ----------------
for r in ROOMS:
    r.pop("_g")
    r.pop("_p")
ROOM_OUT = [{k: r[k] for k in ("id", "level", "name_zh", "side", "polygon", "area_m2", "module", "wish_ids", "style_zh",
                               "floor_finish", "notes_zh")} for r in ROOMS]
plan = {
    "version": "v1-定稿",
    "units": "m",
    "axes": "原点=城堡正门门槛中心，室外地坪 z=0，Z 朝上；+Y=进门面朝屋里（北），+X=进门右手（东），-X=左手（西）；房间多边形围到墙中心线",
    "site": {"bounds": SITE_B, "ground_z": 0.0, "area_ha": round(SITE_P.area / 10000, 2)},
    "levels": LEVELS,
    "interfaces": INTERFACES,
    "budget": BUDGET,
    "modules": MODULES,
    "building": BUILDING,
    "rooms": ROOM_OUT,
    "outdoor": OUTDOOR,
    "rooftop": ROOFTOP,
    "wishes": WISH_J,
    "cameras": CAMERAS,
    "panoramas": PANORAMAS,
}
OUT.write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
lv_area = {lv: round(sum(r["area_m2"] for r in ROOM_OUT if r["level"] == lv), 1) for lv in ("F1", "F2", "RF")}
print(f"写出 {OUT.name}（{plan['version']}）：房间 {len(ROOM_OUT)}，墙 {len(WALLS)}，门窗 {len(OPENINGS)}"
      f"（窗 {sum(o['kind'] == 'window' for o in OPENINGS)}），花坛 {len(FLOWERBEDS)}，过山车 {len(TRACK)} 点 {TRACK_L} m，"
      f"模块 {len(MODULES)}，机位 {len(CAMERAS)}，全景点 {len(PANORAMAS)}")
print("各层房间面积：", lv_area, "；三角形合计", sum(m["tri_budget"] for m in MODULES),
      "；手机", sum(m["tri_budget_mobile"] for m in MODULES), "；贴图套数", sum(m["tex_sets"] for m in MODULES))
print("过山车最快", round(max(CO_V), 2), "m/s；最大倾斜", max(CO_BANK), "°")

