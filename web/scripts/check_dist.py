#!/usr/bin/env python3
"""构建后检查（npm run build 跑完自动跑，postbuild）：隐私扫描 + 不收录标记 + 权限。有一条不过就退 1，构建算失败。

扫 web/dist 下每个文件：
1. 本机路径：/Users/、/home/、C:\\Users、.blend 的绝对路径（字节里搜，glb、ktx2、图片都扫）
2. 邮箱地址（文本文件里搜）
3. source map：*.map 文件、sourceMappingURL
4. 图片元数据：JPEG 的 APP1(Exif/XMP)、APP13；PNG 的 tEXt/iTXt/zTXt/eXIf 块
5. 外链加载：index.html、css 里从别的网站拉的 src/href/url()（致谢页里的「来源」链接是文字链接，不算）
6. 不收录：index.html 要有 <meta name="robots" content="noindex…">
权限：dist 里文件改 644、目录 755；再查 web/public 里不是 644 的文件（别家目录只报不改）。
"""
import os
import re
import stat
import sys

WEB = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
DIST = os.path.abspath(os.environ.get('CASTLE_DIST') or os.path.join(WEB, 'dist'))  # CASTLE_DIST：构建到别处时给绝对路径
PUB = os.path.join(WEB, 'public')
TEXT = {'.html', '.js', '.css', '.json', '.txt', '.svg', '.md', '.vtt', '.srt', '.mjs'}
PATH_RE = re.compile(rb'(/Users/[A-Za-z0-9._-]+|/home/[A-Za-z0-9._-]+|[A-Z]:\\\\Users\\\\|/private/v[a]r/|/tmp/[A-Za-z0-9._-]+\.blend)')
MAIL_RE = re.compile(rb'[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.(?:com|net|org|cn|io|dev|edu|gov|co|me|ai)\b')
MAIL_OK = re.compile(rb'@(example\.com)$|^noreply@')
EXT_LOAD = re.compile(rb'''(?:<script[^>]+src|<link[^>]+href|<img[^>]+src|<iframe[^>]+src)\s*=\s*["'](https?:)?//''', re.I)
CSS_EXT = re.compile(rb'url\(\s*["\']?(https?:)?//', re.I)


def jpeg_meta(b):
    i, out = 2, []
    while i + 4 < len(b) and b[i] == 0xFF:
        mk = b[i + 1]
        if mk in (0xD9, 0xDA):
            break
        ln = int.from_bytes(b[i + 2:i + 4], 'big')
        seg = b[i + 4:i + 2 + ln]
        if mk == 0xE1:
            out.append('APP1 ' + ('Exif' if seg.startswith(b'Exif') else 'XMP' if b'xmp' in seg[:40].lower() else '?'))
        elif mk == 0xED:
            out.append('APP13 (IPTC/Photoshop)')
        elif mk == 0xFE:
            out.append('COM 注释')
        i += 2 + ln
    return out


def png_meta(b):
    i, out = 8, []
    while i + 8 <= len(b):
        ln = int.from_bytes(b[i:i + 4], 'big')
        t = b[i + 4:i + 8]
        if t in (b'tEXt', b'iTXt', b'zTXt', b'eXIf'):
            out.append(t.decode())
        if t == b'IEND':
            break
        i += 12 + ln
    return out


def main():
    if not os.path.isdir(DIST):
        print('[检查] 没有 dist，先 vite build')
        return 1
    bad, nfiles, fixed = [], 0, 0
    # 先剪掉 dist 里 scene.json 没指着的模型和光照图（public 里别家目录留着的旧件，不上线）
    import json
    sc = json.load(open(os.path.join(DIST, 'data', 'scene.json'), encoding='utf-8'))
    keep = {v for p in sc.get('packages', []) for v in (p.get('files') or {}).values()}
    keep |= {v for l in sc.get('lightmaps', []) for v in (l.get('files') or {}).values()}
    keep |= {v for l in sc.get('lightmaps', []) for v in ((l.get('lamp') or {}).get('files') or {}).values()}  # 灯光层
    keep |= {v for v in ((sc.get('ground') or {}).get('files') or {}).values()}
    pruned = []
    for sub in ('data/models', 'data/lm', 'data/lightmaps'):
        d = os.path.join(DIST, sub)
        if not os.path.isdir(d):
            continue
        for f in os.listdir(d):
            rel = f'{sub}/{f}'
            if rel not in keep and not f.endswith((".seg", ".json")):  # 切好的小段、小总表是构建时出的，留着
                os.remove(os.path.join(d, f)); pruned.append(rel)
        if not os.listdir(d):
            os.rmdir(d)
    for f in os.listdir(os.path.join(DIST, 'data')):  # 开发用的样例总图、样例场景不上线
        if f.startswith('_样例') and f.endswith('.json'):
            os.remove(os.path.join(DIST, 'data', f)); pruned.append(f'data/{f}')
    miss = [v for v in keep if not os.path.exists(os.path.join(DIST, v))]
    if miss:
        bad.append(f'scene.json 指的文件 dist 里没有 {len(miss)} 个，例：{miss[:3]}')
    print(f'[检查] 剪掉 scene.json 没指着的旧件 {len(pruned)} 个', ('例：' + '、'.join(pruned[:4])) if pruned else '')
    for root, dirs, files in os.walk(DIST):
        for d in dirs:
            p = os.path.join(root, d)
            if stat.S_IMODE(os.stat(p).st_mode) != 0o755:
                os.chmod(p, 0o755); fixed += 1
        for f in files:
            p = os.path.join(root, f)
            rel = os.path.relpath(p, DIST)
            nfiles += 1
            if stat.S_IMODE(os.stat(p).st_mode) != 0o644:
                os.chmod(p, 0o644); fixed += 1
            ext = os.path.splitext(f)[1].lower()
            if ext == '.map':
                bad.append(f'source map 文件：{rel}')
                continue
            b = open(p, 'rb').read()
            for m in set(PATH_RE.findall(b)):
                bad.append(f'本机路径 {m.decode(errors="replace")[:40]}…：{rel}')
            if ext in TEXT:
                for m in set(MAIL_RE.findall(b)):
                    if not MAIL_OK.search(m):
                        bad.append(f'邮箱地址（{len(m)} 个字符，不打印）：{rel}')
                if b'sourceMappingURL=' in b:
                    bad.append(f'sourceMappingURL：{rel}')
                if ext == '.html' and EXT_LOAD.search(b):
                    bad.append(f'从外站加载资源：{rel}')
                if ext == '.css' and CSS_EXT.search(b):
                    bad.append(f'css 从外站加载：{rel}')
            if ext in ('.jpg', '.jpeg') and b[:2] == b'\xff\xd8':
                for m in jpeg_meta(b):
                    bad.append(f'JPEG 元数据 {m}：{rel}')
            if ext == '.png' and b[:8] == b'\x89PNG\r\n\x1a\n':
                for m in png_meta(b):
                    bad.append(f'PNG 文字块 {m}：{rel}')
    # 页面要显示给家人的文字里不许有设计内部注记（坐标、x/y、标高 +2.1、缝 ≤0.09 这类）；设计说明书本身不在此列
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from family_text import hits
    shown = []
    fam = json.load(open(os.path.join(DIST, 'data', 'family.json'), encoding='utf-8'))
    shown += [(f'family 房间 {k}', t) for k, v in fam['rooms'].items() for t in [v.get('has_zh')] + list(v.get('added') or [])]
    shown += [(f'family 景点 {k}', v.get('has_zh')) for k, v in fam['pois'].items()]
    wd = json.load(open(os.path.join(DIST, 'data', 'words.json'), encoding='utf-8'))
    shown += [(f'原话第 {it["n"]} 句', t) for it in wd['items'] for t in it.get('design_zh', []) + it.get('why_zh', [])]
    md = json.load(open(os.path.join(DIST, 'data', 'media.json'), encoding='utf-8'))
    shown += [(f'媒体 {x.get("id")}', x.get(k)) for grp in ('panos', 'renders', 'videos', 'splats', 'tour') for x in md.get(grp, []) for k in ('name_zh', 'subtitle_zh') if x.get(k)]
    notes_left = [(w, h) for w, t in shown for h in hits(t)]
    if notes_left:
        bad.append(f'给家人看的文字里还有内部注记 {len(notes_left)} 处，例：{notes_left[:3]}')
    idx = os.path.join(DIST, 'index.html')
    html = open(idx, 'rb').read() if os.path.exists(idx) else b''
    if not re.search(rb'<meta\s+name="robots"\s+content="noindex', html):
        bad.append('index.html 没有不收录标记 <meta name="robots" content="noindex">')
    pub_bad = []
    for root, dirs, files in os.walk(PUB):
        if os.path.relpath(root, PUB) == 'media' and 'game' in dirs:
            dirs.remove('game')   # 归做游戏的人，不进现在的成品
        for f in files:
            p = os.path.join(root, f)
            if stat.S_IMODE(os.stat(p).st_mode) != 0o644:
                pub_bad.append(os.path.relpath(p, PUB))
    print(f'[检查] dist {nfiles} 个文件；改权限 {fixed} 处（文件 644、目录 755）')
    if pub_bad:
        bad.append(f'web/public 里不是 644 的文件 {len(pub_bad)} 个，例：{pub_bad[:3]}')
    if bad:
        print(f'[检查] 不过，{len(bad)} 条：')
        for x in bad[:60]:
            print('  -', x)
        return 1
    print(f'[检查] 过：没有本机路径、邮箱、source map、图片元数据、外站加载；有不收录标记；public 全是 644；给家人看的文字 {len(shown)} 段没有内部注记')
    return 0


if __name__ == '__main__':
    sys.exit(main())
