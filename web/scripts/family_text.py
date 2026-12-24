"""给家人看的文字：去掉设计内部注记（坐标、x/y、标高 +2.1、缝 ≤0.09、角度、改动号这类），只留白话。
build_words.py 生成 family.json 时用；check_dist.py 构建后扫页面要显示的文字时也用同一套规则。
"""
import re

# 一个分句里出现这些，就算内部注记，整句去掉
NOTE = re.compile(
    r'[xyzXYZ]\s*[=＝]\s*[-±]?\d'          # x=19.5
    r'|(?<![A-Za-z])[xyz]\s*-?\d+(\.\d+)?\s*[~～]'  # x 16.1~18.7
    r'|\d\s*[~～]\s*-?\d'                    # 6.3~8.2
    r'|[≤≥]'                                 # 缝 ≤0.09
    r'|[+＋±]\s?\d'                          # 台面 +2.1
    r'|\d\s*°'                               # 起始角 15°
    r'|\d\.\d+(?!\d)(?!\s*(?:m|米|平|公顷|万|%|倍|kW|km|g))'  # 不带单位的小数（标高、尺寸码）
    r'|起始角|净高|门下缝|改动|原点|墙中心线'
    r'|字幕用孩子原话|(?:^|。)\s*(?:开场|结尾)\s*[。：:]'  # 导览词草稿里的写作提示
    r'|(?<![A-Za-z])[EH]\d{1,3}(?![A-Za-z\d])'  # 改动号、约定号
    r'|(?<![A-Za-z])[WC]\d{2}[A-Z]?(?![A-Za-z\d])'  # 心愿号、镜头号
    r'|(?<![A-Za-z])v\d'                     # 版本号
    r'|\d\s*(?:mm|毫米)(?![A-Za-z])'         # 毫米规格（玻璃厚度、缝宽）
)
# 先换成白话再查注记：「16.76 mm 以上钢化夹层玻璃」→「加厚的钢化夹层玻璃」
PLAIN = [(re.compile(r'\d+(?:\.\d+)?\s*(?:mm|毫米)\s*以上的?'), '加厚的')]
# 括号里带数字或坐标的补充说明整段去掉
PAREN = re.compile(r'[（(][^（）()]*[）)]')


def clean(text):
    """去掉内部注记，返回白话；整段都是注记就返回空串"""
    if not text:
        return ''
    t = PAREN.sub(lambda m: '' if re.search(r'\d|[xyz]\s*[=＝]|原点', m.group(0)) else m.group(0), str(text))
    for pat, rep in PLAIN:
        t = pat.sub(rep, t)
    out = []
    for sent in re.split(r'(?<=[；;。])', t):
        if not sent.strip():
            continue
        end = sent[-1] if sent[-1] in '；;。' else ''
        body = sent[:-1] if end else sent
        # 冒号前是总说，冒号后按逗号顿号拆
        head, colon, rest = body.partition('：') if '：' in body else ('', '', body)
        parts = [p for p in re.split(r'[，,]', rest) if p.strip() and not NOTE.search(p)]
        if head and NOTE.search(head):
            head, colon = '', ''
        piece = (head + colon if head else '') + '，'.join(p.strip() for p in parts)
        piece = piece.strip('，、：; ')
        if piece:
            out.append(piece + ('；' if end in '；;' else '。' if end == '。' else '；'))
    s = ''.join(out).rstrip('；')
    s = re.sub(r'[，、]{2,}', '，', s).replace('：，', '：').replace('；。', '。')
    return s.strip()


def hits(text):
    """这段文字里还剩的内部注记（给构建检查用）"""
    return [m.group(0) for m in NOTE.finditer(str(text or ''))]


STAGE = re.compile(r'字幕用孩子原话\s*[：:]\s*|(?:^|(?<=。))\s*(?:开场|结尾)\s*[。：:]\s*')


def strip_stage(text):
    """导览字幕草稿里写给配音和剪辑看的提示（「开场。」「字幕用孩子原话：」「结尾：」）去掉，只留要念的话"""
    return STAGE.sub('', str(text or '')).strip()
