# -*- coding: utf-8 -*-
"""光影尺寸.py —— 每间多大的图、多大的包、哪几间上下通着。重烘.py 和 配压.py 都读这一处。"""
import os
FIRST = ["F2_KID", "F1_FOYER", "F1_LIVING", "F1_HALL", "F2_GALLERY", "RF_PAVILION", "F2_RAIN", "F1_PLAY", "F1_PETS", "F1_DINING", "F1_KITCHEN",
         "F2_PIANO", "F2_ART", "F2_SISTER", "F2_MASTER", "F2_TNW", "F2_KID_TOWER"]      # 主要房间，排在前面先烘；中庭三间挨着
# 档：桌面大面、桌面家具、手机大面、手机家具（边长），采样，上限（gzip 后字节）：桌面日光、桌面灯光、手机日光、手机灯光
SIZE = {
    "主": (2048, 1536, 1024, 512, 256, 2000000, 600000, 120000, 45000),    # FIRST 里的，和 60 m² 以上的
    "中": (1536, 1024, 768, 512, 256, 1200000, 400000, 75000, 30000),       # 20–60 m²
    "小": (1024, 512, 512, 256, 256, 600000, 200000, 40000, 16000),        # 20 m² 以下
}
CAND = {"d": [("d", 1), ("d", 5), ("d", 12), ("m", 255), ("m", 200), ("m", 160), ("m", 128)], "m": [("m", 255), ("m", 200), ("m", 160), ("m", 128)]}
ATRIUM = ("F1_HALL", "F2_GALLERY", "RF_PAVILION")      # 上下通着：烘的时候互相挡光、互相照；配光用同一个曝光
LEAD = ATRIUM[:2]                                       # 曝光照一楼大厅和二楼回廊定，玻璃亭跟着，自然比下面亮


def size_of(room, area):
    return SIZE["主" if room in FIRST or area > 60 else "中" if area > 20 else "小"]


def limits(room, area):
    s = size_of(room, area)
    return {"d": {"day": s[5], "lamp": s[6]}, "m": {"day": s[7], "lamp": s[8]}}


def same_arg(base, room):
    ds = ["%s/%s_d/出" % (base, r) for r in LEAD]
    if room not in ATRIUM:
        return []
    if not all(os.path.exists(d + "/记录.json") for d in ds):
        raise SystemExit("中庭三间要一起重烘：" + "、".join(ATRIUM))
    return ["同组=" + ",".join(ds)]
