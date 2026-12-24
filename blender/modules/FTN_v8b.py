# -*- coding: utf-8 -*-
"""v8b：泳池小屋布置成更衣小屋；机房门做成两格木门；红桥立柱木纹转竖。
几何和 qa/R5/FTN/v8b/成 那两份 glb 是同一套点位（工程坐标：东 x、北 y、高 z）。"""
import math

import bpy
import numpy as np
from mathutils import Vector

V = lambda *a: np.array(a, float)

def 单位(v): return v/max(np.linalg.norm(v),1e-12)
class 堆:
    def __init__(s): s.d={}
    def 三(s,mat,p,n=None,uv=None,尺=1.0,顺=None):
        p=np.array(p,float)
        f=np.cross(p[1]-p[0],p[2]-p[0])
        if np.linalg.norm(f)<1e-12: return
        f=单位(f)
        if n is None: n=np.tile(f,(3,1))
        n=np.array(n,float)
        if uv is None:
            k=int(np.abs(f).argmax()); a,b=[d for d in range(3) if d!=k]
            if 顺 is not None and 顺 in (a,b) and 顺!=a: a,b=b,a
            uv=np.c_[p[:,a],p[:,b]]/尺
        s.d.setdefault(mat,[]).append((p,n,np.array(uv,float)))
    def 四(s,mat,a,b,c,d,朝=None,**kw):
        pts=[V(*a),V(*b),V(*c),V(*d)]
        if 朝 is not None and np.dot(np.cross(pts[1]-pts[0],pts[2]-pts[0]),V(*朝))<0: pts=pts[::-1]
        s.三(mat,[pts[0],pts[1],pts[2]],**kw); s.三(mat,[pts[0],pts[2],pts[3]],**kw)
    def 盒(s,mat,x0,x1,y0,y1,z0,z1,尺=1.0):
        lo=V(x0,y0,z0); hi=V(x1,y1,z1); 长=int((hi-lo).argmax())
        for a in range(3):
            b,c=(a+1)%3,(a+2)%3
            for 边,号 in ((lo,-1),(hi,1)):
                q=[]
                for u,v in ((0,0),(1,0),(1,1),(0,1)):
                    t=np.zeros(3); t[a]=边[a]; t[b]=(lo,hi)[u][b]; t[c]=(lo,hi)[v][c]; q.append(t)
                法=np.zeros(3); 法[a]=号
                s.四(mat,*q,朝=法,尺=尺,顺=长)
    def 柱(s,mat,a,b,r,seg=10,盖=True):
        a,b=V(*a),V(*b); d=单位(b-a); e=单位(np.cross(d,V(0,0,1) if abs(d[2])<.9 else V(1,0,0))); f=np.cross(d,e)
        ring=[math.cos(2*math.pi*i/seg)*e+math.sin(2*math.pi*i/seg)*f for i in range(seg+1)]
        for i in range(seg):
            n0,n1=ring[i],ring[i+1]; p=[a+r*n0,a+r*n1,b+r*n1,b+r*n0]
            s.三(mat,[p[0],p[1],p[2]],n=[n0,n1,n1]); s.三(mat,[p[0],p[2],p[3]],n=[n0,n1,n0])
            if 盖: s.三(mat,[b,b+r*n0,b+r*n1]); s.三(mat,[a,a+r*n1,a+r*n0])
    def 环(s,料们,心,R,r,e1,e2,nu=40,nv=10,扇=8):
        心,e1,e2=V(*心),V(*e1),V(*e2); e3=np.cross(e1,e2)
        def pt(i,k):
            u=2*math.pi*i/nu; v=2*math.pi*k/nv; o=math.cos(u)*e1+math.sin(u)*e2
            n=math.cos(v)*o+math.sin(v)*e3; return 心+R*o+r*n, n
        for i in range(nu):
            mat=料们[(i*扇//nu)%len(料们)]
            for k in range(nv):
                q=[pt(i,k),pt(i+1,k),pt(i+1,k+1),pt(i,k+1)]
                for t in ((0,1,2),(0,2,3)): s.三(mat,[q[x][0] for x in t],n=[q[x][1] for x in t])
    def 建(s, F, name, origin=None, coll=None):
        """把攒下的三角做成一个物体；点位减掉 origin 存成本地坐标。"""
        tris = [(m, t) for m, l in s.d.items() for t in l]
        allp = np.concatenate([t[0] for _, t in tris])
        o0 = V(*origin) if origin is not None else (allp.min(0) + allp.max(0)) / 2
        me = bpy.data.meshes.new(name)
        _fill(me, F, tris, o0)
        o = bpy.data.objects.new(name, me)
        o.location = Vector([float(v) for v in o0])
        (coll or F.kit.collection("FTN_泳池小屋")).objects.link(o)
        return o


def _fill(me, F, tris, o0):
    mats = list(dict.fromkeys(m for m, _ in tris))
    verts, index, faces = [], {}, []
    for _, (p, _n, _u) in tris:
        f = []
        for c in p - o0:
            k = tuple(np.round(c, 5))
            if k not in index:
                index[k] = len(verts)
                verts.append(tuple(float(v) for v in c))
            f.append(index[k])
        faces.append(f)
    me.from_pydata(verts, [], faces)
    for m in mats:
        me.materials.append(料(F, m))
    uvl = me.uv_layers.new(name="UVMap")
    for poly, (m, (_p, _n, u)) in zip(me.polygons, tris):
        poly.material_index = mats.index(m)
        poly.use_smooth = True
        for li, (a, b) in zip(poly.loop_indices, u):
            uvl.data[li].uv = (float(a), 1.0 - float(b))     # 和 glb 里的贴图坐标一致
    me.normals_split_custom_set([tuple(float(v) for v in n) for _, (_p, ns, _u) in tris for n in ns])


# ---------- 材质（贴图现算，不靠外部文件） ----------
def _砖():
    rng = np.random.default_rng(7)
    a = np.zeros((512, 512, 3))
    for i in range(2):
        for k in range(2):
            a[i * 256:(i + 1) * 256, k * 256:(k + 1) * 256] = (232, 232, 226) if (i + k) % 2 == 0 else (84, 138, 182)
    a += rng.normal(0, 4, (512, 512, 1))
    a[rng.random((512, 512)) < 0.035] -= 22
    for lo, hi in ((0, 2), (254, 258), (510, 512)):
        a[lo:hi, :] = (176, 176, 170)
        a[:, lo:hi] = (176, 176, 170)
    return a


def _裙():
    a = np.zeros((256, 256, 3)) + (164, 196, 212)
    for x in (0, 128):
        a[:, x:x + 4] = (108, 142, 162)
        a[:, x + 4:x + 7] = (198, 222, 234)
    return a


FLAT = {"FTN_小屋_白墙": ((0.83, 0.82, 0.79), 0.9), "FTN_小屋_白漆": ((0.86, 0.85, 0.82), 0.4),
        "FTN_小屋_胶红": ((0.62, 0.03, 0.03), 0.35), "FTN_小屋_胶蓝": ((0.02, 0.19, 0.55), 0.35),
        "FTN_小屋_胶黄": ((0.85, 0.52, 0.01), 0.4), "FTN_小屋_胶白": ((0.85, 0.85, 0.82), 0.35),
        "FTN_小屋_柜漆": ((0.28, 0.55, 0.48), 0.45), "FTN_小屋_深色": ((0.02, 0.025, 0.035), 0.2), "FTN_小屋_深木": ((0.20, 0.09, 0.03), 0.55)}
HEX = {"FTN_小桌木": ("#B08355", 0.5), "漆_B8BCC0_0.25_金1.0": ("#B8BCC0", 0.25), "漆_D9CDB8_0.50": ("#D9CDB8", 0.5),
       "FTN_毛巾_E8545F": ("#E8545F", 0.95), "FTN_毛巾_F7F2E8": ("#F7F2E8", 0.95), "FTN_毛巾_2F8FC4": ("#2F8FC4", 0.95),
       "FTN_毛巾_F2B431": ("#F2B431", 0.95), "FTN_毛巾_3FAE7E": ("#3FAE7E", 0.95)}


def 料(F, name):
    m = bpy.data.materials.get(name)
    if m:
        return m
    if name in HEX:
        return F.P(*HEX[name])
    if name in ("黄铜_拉丝", "玻璃_磨砂", "灯罩_2700K_6"):
        return F.mat.get(name)
    img = {"FTN_小屋_防滑砖": (_砖, 0.75), "FTN_小屋_墙裙": (_裙, 0.55)}.get(name)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bs = m.node_tree.nodes["Principled BSDF"]
    if img:
        rgb = img[0]()
        h, w = rgb.shape[:2]
        rgba = np.ones((h, w, 4), np.float32)
        rgba[..., :3] = np.clip(rgb, 0, 255)[::-1] / 255.0
        im = bpy.data.images.new(name + "图", w, h, alpha=True)
        im.pixels.foreach_set(rgba.ravel())
        im.pack()
        tx = m.node_tree.nodes.new("ShaderNodeTexImage")
        tx.image = im
        m.node_tree.links.new(tx.outputs["Color"], bs.inputs["Base Color"])
        bs.inputs["Roughness"].default_value = img[1]
    else:
        c, r = FLAT[name]
        bs.inputs["Base Color"].default_value = (*c, 1.0)
        bs.inputs["Roughness"].default_value = r
    return m


白='FTN_小屋_白墙'; 裙='FTN_小屋_墙裙'; 漆='FTN_小屋_白漆'; 深='FTN_小屋_深色'; 木='FTN_小桌木'; 深木='FTN_小屋_深木'; 铬='漆_B8BCC0_0.25_金1.0'; 铜='黄铜_拉丝'; 胶红,胶蓝,胶黄,胶白=('FTN_小屋_胶'+c for c in '红蓝黄白')
Z0,Z裙,Z顶=0.03,1.03,2.486
# ---------- 内墙面 ----------
def 内墙():
    墙=堆(); 裙堆=堆()
    def 面墙(轴,at,号,a0,a1,洞=(),让=(),线=True):
        法=V(号,0,0) if 轴=='x' else V(0,号,0)
        P=lambda a,z,off:(at+号*off,a,z) if 轴=='x' else (a,at+号*off,z)
        as_=sorted({a0,a1,*[v for h in 洞 for v in h[:2]],*[v for h in 让 for v in h]}); as_=[v for v in as_ if a0<=v<=a1]
        zs=sorted({Z0,Z裙,Z顶,*[v for h in 洞 for v in h[2:]]}); zs=[v for v in zs if Z0<=v<=Z顶]
        def 空(am,zm): return any(x<am<y for x,y in 让) or any(x<am<y and z0<zm<z1 for x,y,z0,z1 in 洞)
        for x,y in zip(as_,as_[1:]):
            for z0,z1 in zip(zs,zs[1:]):
                if 空((x+y)/2,(z0+z1)/2): continue
                下=z1<=Z裙+1e-6; off=0.009 if 下 else 0.006
                q=[P(x,z0,off),P(y,z0,off),P(y,z1,off),P(x,z1,off)]
                if 下: 裙堆.四(裙,*q,朝=法,uv=None,尺=0.3)
                else: 墙.四(白,*q,朝=法)
            if 线 and not 空((x+y)/2,Z裙-0.02):
                lo=V(*P(x,Z裙,0.0)); hi=V(*P(y,Z裙+0.045,0.024)); 裙堆.盒(漆,*[v for k in range(3) for v in (min(lo[k],hi[k]),max(lo[k],hi[k]))])
    门洞=[(59.925,61.325,0,2.32),(64.675,66.075,0,2.32)]; 窗=[(-26.5,-25.5,1.42,2.32)]; 隔=[(61.24,61.36),(64.54,64.66)]; 走洞=[(59.45,60.25,0,2.12),(62.65,63.45,0,2.12)]
    面墙('x',-22.25,-1,58.25,67.75,洞=门洞)
    面墙('x',-29.75,+1,58.25,67.75,洞=[(58.67,59.83,0,2.30)],让=隔)
    面墙('y',58.25,+1,-29.75,-22.25,洞=窗,让=[(-24.66,-24.54)])
    面墙('y',67.75,-1,-29.75,-22.25,洞=窗)
    for at,号 in ((61.24,-1),(61.36,1),(64.54,-1)): 面墙('y',at,号,-29.75,-24.66)
    面墙('y',64.66,+1,-29.75,-24.60)
    面墙('x',-24.54,+1,58.25,64.60,洞=走洞)
    面墙('x',-24.66,-1,58.25,64.54,洞=走洞,让=隔)
    面墙('y',64.60,+1,-24.60,-24.54,线=False); 面墙('x',-24.60,+1,64.60,64.66,线=False)
    for y0,y1 in ((59.45,60.25),(62.65,63.45)):           # 走道两个门口的侧面和顶
        for at,号 in ((y0,1),(y1,-1)): 面墙('y',at,号,-24.669,-24.531,线=False)
        墙.四(白,(-24.669,y0,2.114),(-24.531,y0,2.114),(-24.531,y1,2.114),(-24.669,y1,2.114),朝=(0,0,-1))
    墙.四(白,(-29.75,58.25,Z顶),(-22.25,58.25,Z顶),(-22.25,67.75,Z顶),(-29.75,67.75,Z顶),朝=(0,0,-1))
    return 墙,裙堆
def 地砖():
    s=堆(); s.四('FTN_小屋_防滑砖',(-29.75,58.25,0.032),(-22.25,58.25,0.032),(-22.25,67.75,0.032),(-29.75,67.75,0.032),朝=(0,0,1),尺=0.5); return s
# ---------- 长椅、木钩、浴巾 ----------
凳=dict(x0=-24.515,x1=-24.115,y0=60.45,y1=62.45,高=0.452)
def 长椅():
    s=堆(); x0,x1,y0,y1,h=(凳[k] for k in ('x0','x1','y0','y1','高'))
    for k in range(3):
        a=x0+k*(0.125+0.0125); s.盒(木,a,a+0.125,y0,y1,h-0.035,h)
    for y in (y0+0.10,(y0+y1)/2,y1-0.10):
        s.盒(深木,x0+0.02,x0+0.07,y-0.025,y+0.025,0.032,h-0.035); s.盒(深木,x1-0.07,x1-0.02,y-0.025,y+0.025,0.032,h-0.035)
        s.盒(深木,x0+0.07,x1-0.07,y-0.018,y+0.018,0.14,0.18)
    s.盒(深木,x1-0.055,x1-0.035,y0+0.08,y1-0.08,h-0.09,h-0.035)
    return s
钩位=(60.70,61.20,61.70,62.20)
def 木钩():
    s=堆(); s.盒(木,-24.534,-24.508,60.45,62.45,1.56,1.66)
    for y in 钩位:
        s.柱(深木,(-24.51,y,1.60),(-24.44,y,1.625),0.014,8)
        s.柱(深木,(-24.445,y,1.60),(-24.425,y,1.66),0.019,8)
    return s
def 浴巾():
    s=堆(); 色=[胶红,'FTN_毛巾_2F8FC4','FTN_毛巾_F2B431','FTN_毛巾_3FAE7E']; 色[0]='FTN_毛巾_E8545F'
    nw,nt=10,14
    for n,(y,c) in enumerate(zip(钩位,色)):
        长=0.80 if n%2==0 else 0.76
        def pt(i,k):
            u=i/nw; t=k/nt; 宽=0.07+0.29*min(1.0,t*3.2)**0.7
            x=-24.455+0.026*math.sin(u*3*math.pi+n)*min(1,t*2.5)-0.030*min(1,t*2)
            return V(x,y+(u-0.5)*宽,1.615-t*长-0.012*math.sin(u*5+n)*t)
        P=[[pt(i,k) for k in range(nt+1)] for i in range(nw+1)]
        def 法(i,k):
            du=P[min(i+1,nw)][k]-P[max(i-1,0)][k]; dt=P[i][min(k+1,nt)]-P[i][max(k-1,0)]; f=单位(np.cross(dt,du)); return f if f[0]>0 else -f
        for i in range(nw):
            for k in range(nt):
                mat=c if (k//2)%2==0 else 'FTN_毛巾_F7F2E8'
                q=[(i,k),(i+1,k),(i+1,k+1),(i,k+1)]
                for tri in ((0,1,2),(0,2,3)):
                    ij=[q[x] for x in tri]; p=[P[a][b] for a,b in ij]
                    if np.cross(p[1]-p[0],p[2]-p[0])[0]<0: ij=ij[::-1]; p=p[::-1]
                    s.三(mat,p,n=[法(a,b) for a,b in ij],uv=[(a/nw*0.36*3,b/nt*长*3) for a,b in ij])
    return s
# ---------- 置物架、泳圈、打水板、泳镜 ----------
架=dict(x0=-24.20,x1=-22.90,y0=58.26,y1=58.56)
def 置物架():
    s=堆(); x0,x1,y0,y1=(架[k] for k in ('x0','x1','y0','y1'))
    for x in (x0,x1-0.03): s.盒(木,x,x+0.03,y0,y1,0.032,1.72)
    for z in (0.22,0.74,1.24): s.盒(木,x0+0.03,x1-0.03,y0,y1,z-0.03,z)
    s.盒(木,x0,x1,y0,y1,1.72,1.75)
    return s
def 泳圈():
    s=堆()
    s.环([胶红,胶白],(-23.88,58.42,1.75+0.285),0.22,0.065,(1,0,0),(0,-0.10,0.995))
    s.环([胶黄,胶蓝],(-23.25,58.42,1.75+0.225),0.165,0.055,(1,0,0),(0,-0.10,0.995))
    s.环([胶蓝,胶白],(-23.85,58.415,1.29),0.14,0.050,(1,0,0),(0,1,0),32,8)
    return s
def 打水板():
    s=堆()
    for n,(x,mat) in enumerate(((-23.80,胶蓝),(-23.44,胶黄),(-23.12,胶红))):
        w=0.13; y=58.40+0.015*n; 圈=[(-w,0.22),( w,0.22),(w,0.52)]+[(w*math.cos(t),0.52+w*math.sin(t)*0.75) for t in np.linspace(0,math.pi,12)[1:-1]]+[(-w,0.52)]
        前=[V(x+a,y+0.02-(b-0.22)*0.12,b) for a,b in 圈]; 后=[p-V(0,0.035,0) for p in 前]
        c前=np.mean(前,0); c后=np.mean(后,0); K=len(圈)
        for i in range(K):
            a,b,c,d=前[i],前[(i+1)%K],后[(i+1)%K],后[i]
            for t,朝 in (([c前,a,b],V(0,1,0)),([c后,d,c],V(0,-1,0))):
                if np.dot(np.cross(t[1]-t[0],t[2]-t[0]),朝)<0: t=t[::-1]
                s.三(mat,t)
            s.四(胶白,a,b,c,d,朝=(a+b)/2-c前)
    return s
def 泳镜():
    s=堆()
    for x,mat in ((-23.55,胶蓝),(-23.20,胶红)):
        z=0.74; y=58.47
        for dx in (-0.045,0.045):
            s.环([mat],(x+dx,y,z+0.033),0.033,0.010,(1,0,0),(0,0,1),20,6)
            s.柱(深,(x+dx,y-0.006,z+0.033),(x+dx,y+0.006,z+0.033),0.030,16)
        s.盒(mat,x-0.013,x+0.013,y-0.004,y+0.004,z+0.03,z+0.04)
        s.盒(mat,x-0.082,x-0.078,y-0.12,y,z+0.0,z+0.02); s.盒(mat,x+0.078,x+0.082,y-0.12,y,z+0.0,z+0.02); s.盒(mat,x-0.08,x+0.08,y-0.124,y-0.12,z+0.0,z+0.02)
    return s
# ---------- 储物柜：三扇有缝、有把手 ----------
def 储物柜(yc):
    s=堆(); y0,y1=yc-0.6,yc+0.6; 料='FTN_小屋_柜漆'
    s.盒(深,-29.68,-29.25,y0+0.02,y1-0.02,0.033,0.11)
    s.盒(料,-29.70,-29.224,y0,y1,0.10,2.0)
    s.四(深,(-29.223,y0+0.012,0.112),(-29.223,y1-0.012,0.112),(-29.223,y1-0.012,1.988),(-29.223,y0+0.012,1.988),朝=(1,0,0))
    w=(1.2-0.008*4)/3
    for k in range(3):
        a=y0+0.008+k*(w+0.008); s.盒(料,-29.221,-29.198,a,a+w,0.118,1.982)
        for z in (1.76,1.80,1.84): s.盒(深,-29.199,-29.1965,a+0.10,a+w-0.10,z,z+0.016)
        h=a+w-0.055
        for z in (0.98,1.12): s.柱(铜,(-29.199,h,z),(-29.168,h,z),0.008,8)
        s.柱(铜,(-29.168,h,0.95),(-29.168,h,1.15),0.012,10)
    return s
# ---------- 淋浴间玻璃、地漏 ----------
def 淋浴门():
    s=堆()
    for y0,y1,开 in ((64.66,66.10,65.20),(66.12,67.60,66.66)):
        s.盒('玻璃_磨砂',-28.712,-28.700,y0+0.004,开,0.12,1.98)
        s.盒(铬,-28.724,-28.688,y0,y1,1.98,2.015)
        s.盒(铬,-28.722,-28.690,开,开+0.025,0.033,1.98)
        s.盒(铬,-28.722,-28.690,y0+0.004,开,0.10,0.12)
        s.柱(铜,(-28.700,开-0.06,1.02),(-28.655,开-0.06,1.02),0.012,8); s.柱(铜,(-28.655,开-0.06,0.93),(-28.655,开-0.06,1.11),0.012,8)
    return s
def 地漏():
    s=堆()
    for y in (65.40,66.90):
        s.盒(铬,-29.33,-29.17,y-0.08,y+0.08,0.031,0.037)
        for k in range(4): s.盒(深,-29.312,-29.188,y-0.058+k*0.033,y-0.058+k*0.033+0.014,0.0372,0.038)
    return s
# ---------- 房间里两张同款长凳（换掉原来那两张破面的红漆椅）：靠南墙 / 靠隔墙，长向东西 ----------
房凳=((-27.60,58.475),(-27.60,61.575))
def 房长凳(cx,cy):
    s=长椅(); 中=V((凳['x0']+凳['x1'])/2,(凳['y0']+凳['y1'])/2,0); R90=np.array([[0,-1,0],[1,0,0],[0,0,1]],float); k=0.9
    for mat,l in s.d.items():
        s.d[mat]=[(((p-中)*(1,k,1))@R90.T+(cx,cy,0),n@R90.T,u) for p,n,u in l]
    return s
def 龙头():
    s=堆()
    for y in (65.40,66.90):
        s.柱(铬,(-29.75,y,2.14),(-29.49,y,2.14),0.018,10); s.柱(铬,(-29.50,y,2.14),(-29.50,y,2.095),0.018,10)
        s.柱(铬,(-29.75,y,2.14),(-29.725,y,2.14),0.045,16)
        s.柱(铬,(-29.75,y+0.16,1.10),(-29.70,y+0.16,1.10),0.038,16); s.柱(铬,(-29.70,y+0.16,1.10),(-29.66,y+0.16,1.10),0.014,8)
        s.盒(铬,-29.668,-29.652,y+0.15,y+0.17,1.02,1.11)
    return s
# ---------- 顶上两盏暖灯（灯罩自发光，不加真光源） ----------
灯位=((-23.40,60.60),(-23.40,63.50))
def 顶灯():
    s=堆()
    for x,y in 灯位:
        s.柱(铜,(x,y,2.452),(x,y,2.486),0.20,32)
        seg=32; R_,H=0.17,0.06
        圈=lambda i,r,z:V(x+r*math.cos(2*math.pi*i/seg),y+r*math.sin(2*math.pi*i/seg),z)
        层=[(R_,2.452),(R_*0.86,2.452-H*0.6),(R_*0.5,2.452-H*0.92),(0.001,2.452-H)]
        for i in range(seg):
            for (r0,z0),(r1,z1) in zip(层,层[1:]):
                q=[圈(i,r0,z0),圈(i+1,r0,z0),圈(i+1,r1,z1),圈(i,r1,z1)]
                c=V(x,y,2.47)
                for t in ((0,1,2),(0,2,3)):
                    p=[q[k] for k in t]; f=np.cross(p[1]-p[0],p[2]-p[0])
                    if np.dot(f,p[0]-c)<0: p=p[::-1]
                    s.三('灯罩_2700K_6',p,n=[单位(v-c) for v in p])
    return s
# ---------- 机房门：两格木门（节点自己的坐标：x 宽，z 高，-y 朝外） ----------
def 木门():
    s=堆(); 前,后=0.0,-0.04
    s.盒(木,0.0,0.95,后,前,0.008,2.178)
    def 框(x0,x1,z0,z1,y,号):
        def 圈(d,h): return [V(x0+d,y+号*h,z0+d),V(x1-d,y+号*h,z0+d),V(x1-d,y+号*h,z1-d),V(x0+d,y+号*h,z1-d)]
        def 带(料,a,b):
            for k in range(4): s.四(料,a[k],a[(k+1)%4],b[(k+1)%4],b[k],朝=(0,号,0),顺=2)
        层=[圈(0,0.0005),圈(0.014,0.012),圈(0.030,0.012),圈(0.050,0.0015)]
        for a,b in zip(层,层[1:]): 带(深木,a,b)
        芯=[圈(0.085,0.0015),圈(0.115,0.010)]; 带(木,*芯); s.四(木,*芯[1],朝=(0,号,0),顺=2)
    for y,号 in ((前,1),(后,-1)):
        for z0,z1 in ((0.23,0.90),(1.13,2.06)): 框(0.12,0.83,z0,z1,y,号)
    return s


# ---------- 装进 FTN ----------
def locker(F, name, yc):
    return 储物柜(yc).建(F, name, origin=(-29.45, yc, 0.03))


def furnish(F):
    """在 FTN_v8.split_cabana 之后调用。"""
    墙, 裙堆 = 内墙()
    for n, s, kw in (("内墙面", 墙, {}), ("墙裙", 裙堆, {}), ("地砖", 地砖(), dict(label_zh="蓝白防滑地砖")),
                     ("更衣长凳", 长椅(), dict(label_zh="更衣长木凳", x_seat_h=0.42)), ("木钩", 木钩(), {}),
                     ("条纹浴巾", 浴巾(), dict(role="hanging")), ("置物架", 置物架(), {}),
                     ("游泳圈", 泳圈(), dict(label_zh="游泳圈")), ("打水板", 打水板(), dict(label_zh="打水板")),
                     ("泳镜", 泳镜(), dict(label_zh="泳镜")), ("淋浴间玻璃", 淋浴门(), dict(role="glass")),
                     ("更衣长凳_1", 房长凳(*房凳[0]), dict(label_zh="更衣长木凳", x_seat_h=0.42)),
                     ("更衣长凳_2", 房长凳(*房凳[1]), dict(label_zh="更衣长木凳", x_seat_h=0.42)),
                     ("淋浴龙头", 龙头(), dict(role="wall_mounted")),
                     ("地漏", 地漏(), {}), ("顶灯", 顶灯(), dict(label_zh="顶灯", web_role="lamp", x_kelvin=2700))):
        o = s.建(F, "FTN_泳池小屋_" + n)
        F.tg(o, float_ok=True, x_keep_web=True, x_keep_mob=True, **kw)
    # 机房门：门板换两格木门，铜把手的面原样留下
    door = bpy.data.objects["FTN_泳池小屋_机房门_扇"]
    old = door.data
    uv = old.uv_layers.active
    keep = []
    for p in old.polygons:
        m = old.materials[p.material_index] if old.materials else None
        if m is None or not m.name.startswith("黄铜"):
            continue
        vs, ls = list(p.vertices), list(p.loop_indices)
        for k in range(1, len(vs) - 1):
            pick = (0, k, k + 1)
            pts = np.array([old.vertices[vs[i]].co[:] for i in pick])
            f = np.cross(pts[1] - pts[0], pts[2] - pts[0])
            f = f / max(np.linalg.norm(f), 1e-12)
            uvs = np.array([(uv.data[ls[i]].uv[0], 1.0 - uv.data[ls[i]].uv[1]) if uv else (0.0, 0.0) for i in pick])
            keep.append(("黄铜_拉丝", (pts, np.tile(f, (3, 1)), uvs)))
    s = 木门()
    me = bpy.data.meshes.new(door.name)
    _fill(me, F, [(m, t) for m, l in s.d.items() for t in l] + keep, V(0, 0, 0))
    door.data = me


def vertical_grain(o):
    """红桥立柱：侧面的贴图 u 沿高度走（贴图条纹沿 u），木纹就是竖的。"""
    me = o.data
    uv = me.uv_layers.active or me.uv_layers.new(name="UVMap")
    for p in me.polygons:
        n = p.normal
        t = Vector((0, 0, 1)).cross(n)
        if abs(n.z) >= 0.7 or t.length < 1e-6:
            continue
        t.normalize()
        for li, vi in zip(p.loop_indices, p.vertices):
            co = me.vertices[vi].co
            uv.data[li].uv = (co.z, co.dot(t))
