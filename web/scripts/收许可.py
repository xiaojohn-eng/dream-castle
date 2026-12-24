#!/usr/bin/env python3
"""把网页里带着的程序库、字体的许可原文收成 web/public/licenses.txt（能重跑，不加新依赖）。

单独跑：python3 web/scripts/收许可.py；平时由 build_credits.py 顺手叫它。
读：web/node_modules 里各家的 LICENSE、package.json。three.js、Spark 肚子里带的小库没有单独的 LICENSE，
版权行和原文写在下面（2026-12-23 从各家仓库抄的）；升级 three.js 或 Spark 时要重对一遍。
缺一份就报错、不写文件，旧的 licenses.txt 不动。邮箱一律去掉（上线检查不许有）。
"""
import json
import os
import re

WEB = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
NM = os.path.join(WEB, 'node_modules')
OUT = os.path.join(WEB, 'public', 'licenses.txt')
# node_modules 里有 LICENSE 的：包名 → 页面上叫什么
PKGS = [('three', 'three.js'), ('three-mesh-bvh', 'three-mesh-bvh'), ('camera-controls', 'camera-controls'), ('n8ao', 'N8AO'), ('@sparkjsdev/spark', 'Spark'), ('vite', 'Vite（只有它放进网页的一小段辅助代码）')]
# three.js 里带的，许可都是 MIT
IN_THREE = [
    ('fflate', 'Copyright (c) 2026 Arjun Barrett'), ('meshoptimizer', 'Copyright (c) 2016-2026 Arseny Kapoulkine'),
    ('KTX-Parse', 'Copyright (c) 2020 Don McCurdy'), ('zstddec', 'Copyright (c) 2020 Don McCurdy'),
]
APACHE = [('Basis Universal（three.js 里带的）', 'Copyright (C) 2019-2026 Binomial LLC'), ('Draco（three.js 里带的）', 'Copyright 2016 The Draco Authors')]
# Spark 里打进去的 Rust 小库：名字、版本、版权行（没写的就是原文里没有版权行）。能选的都选 MIT
RUST = [
    ('adler2', '2.0.1', 'Copyright (C) Jonas Schievink'),
    ('ahash', '0.8.12', 'Copyright (c) 2018 Tom Kaitchuck'),
    ('anyhow', '1.0.98', ''),
    ('byteorder-lite', '0.1.0', 'Copyright (c) 2015 Andrew Gallant'),
    ('console_error_panic_hook', '0.1.7', 'Copyright (c) 2018 Nick Fitzgerald'),
    ('crc32fast', '1.5.0', 'Copyright (c) 2018 Sam Rijs, Alex Crichton and contributors'),
    ('fdeflate', '0.3.7', ''),
    ('flate2', '1.1.10', 'Copyright (c) 2014-2026 Alex Crichton'),
    ('glam', '0.30.8', ''),
    ('half', '2.6.0', ''),
    ('hashbrown', '0.16.1', "Copyright (c) 2016 Amanieu d'Antras"),
    ('hnsw', '0.11.0', 'Copyright (c) 2021 Rust CV'),
    ('image', '0.25.10', ''),
    ('image-webp', '0.2.4', ''),
    ('indexmap', '2.13.0', 'Copyright (c) 2016--2017'),
    ('itertools', '0.14.0', 'Copyright (c) 2015'),
    ('js-sys', '0.3.94', 'Copyright (c) 2014 Alex Crichton'),
    ('memchr', '2.7.6', 'Copyright (c) 2015 Andrew Gallant'),
    ('miniz_oxide', '0.9.1', 'Copyright (c) 2017 Frommi；Copyright (c) 2017-2024 oyvindln；Copyright (c) 2020 Frommi；Copyright 2010-2014 Rich Geldreich and Tenacious Software LLC；Copyright 2013-2014 RAD Game Tools and Valve Software'),
    ('ordered-float', '5.1.0', 'Copyright (c) 2015 Jonathan Reem'),
    ('png', '0.18.1', 'Copyright (c) 2015 nwin'),
    ('rand_core', '0.6.4', 'Copyright (c) 2014 The Rust Project Developers；Copyright 2018 Developers of the Rand project'),
    ('rand_pcg', '0.3.1', "Copyright (c) 2014-2017 Melissa O'Neill and PCG Project contributors；Copyright 2018 Developers of the Rand project"),
    ('ruzstd', '0.9.1', 'Copyright (c) 2019 Moritz Borcherding'),
    ('serde', '1.0.228', ''),
    ('serde-wasm-bindgen', '0.6.5', 'Copyright (c) 2019 Cloudflare, Inc.'),
    ('serde_core', '1.0.228', ''),
    ('serde_json', '1.0.145', ''),
    ('simd-adler32', '0.3.9', 'Copyright (c) [2021] [Marvin Countryman]'),
    ('smallvec', '1.15.1', 'Copyright (c) 2018 The Servo Project Developers'),
    ('space', '0.17.0', 'Copyright (c) 2021 Rust CV'),
    ('tsify', '0.5.8', 'Copyright (c) 2018 Madono Haru'),
    ('wasm-bindgen', '0.2.117', 'Copyright (c) 2014 Alex Crichton'),
    ('web-sys', '0.3.94', 'Copyright (c) 2014 Alex Crichton'),
    ('zrip', '0.8.31', 'Copyright (c) 2026 Patrik Wenger'),
]
MIT = '''Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
'''
ZIP = '''The MIT License (MIT)

Copyright (c) 2014 Mathijs van de Nes

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

Some files in the "tests/data" subdirectory of this repository are under other
licences; see files named LICENSE.*.txt for details.
'''
ZLIB = '''(C) 2024 Trifecta Tech Foundation 

This software is provided 'as-is', without any express or implied
warranty. In no event will the authors be held liable for any damages
arising from the use of this software.

Permission is granted to anyone to use this software for any purpose,
including commercial applications, and to alter it and redistribute it
freely, subject to the following restrictions:

1. The origin of this software must not be misrepresented; you must not
   claim that you wrote the original software. If you use this software
   in a product, an acknowledgment in the product documentation would be
   appreciated but is not required.

2. Altered source versions must be plainly marked as such, and must not be
   misrepresented as being the original software.

3. This notice may not be removed or altered from any source distribution.
'''
ZSTD = '''BSD License

For Zstandard software

Copyright (c) Meta Platforms, Inc. and affiliates. All rights reserved.

Redistribution and use in source and binary forms, with or without modification,
are permitted provided that the following conditions are met:

 * Redistributions of source code must retain the above copyright notice, this
   list of conditions and the following disclaimer.

 * Redistributions in binary form must reproduce the above copyright notice,
   this list of conditions and the following disclaimer in the documentation
   and/or other materials provided with the distribution.

 * Neither the name Facebook, nor Meta, nor the names of its contributors may
   be used to endorse or promote products derived from this software without
   specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND
ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED
WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE FOR
ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES
(INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES;
LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON
ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT
(INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS
SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
'''
OFL = '''Copyright 2018 The ZCOOL KuaiLe Project Authors (https://github.com/googlefonts/zcool-kuaile)

This Font Software is licensed under the SIL Open Font License, Version 1.1.
This license is copied below, and is also available with a FAQ at:
https://openfontlicense.org


-----------------------------------------------------------
SIL OPEN FONT LICENSE Version 1.1 - 26 February 2007
-----------------------------------------------------------

PREAMBLE
The goals of the Open Font License (OFL) are to stimulate worldwide
development of collaborative font projects, to support the font creation
efforts of academic and linguistic communities, and to provide a free and
open framework in which fonts may be shared and improved in partnership
with others.

The OFL allows the licensed fonts to be used, studied, modified and
redistributed freely as long as they are not sold by themselves. The
fonts, including any derivative works, can be bundled, embedded, 
redistributed and/or sold with any software provided that any reserved
names are not used by derivative works. The fonts and derivatives,
however, cannot be released under any other type of license. The
requirement for fonts to remain under this license does not apply
to any document created using the fonts or their derivatives.

DEFINITIONS
"Font Software" refers to the set of files released by the Copyright
Holder(s) under this license and clearly marked as such. This may
include source files, build scripts and documentation.

"Reserved Font Name" refers to any names specified as such after the
copyright statement(s).

"Original Version" refers to the collection of Font Software components as
distributed by the Copyright Holder(s).

"Modified Version" refers to any derivative made by adding to, deleting,
or substituting -- in part or in whole -- any of the components of the
Original Version, by changing formats or by porting the Font Software to a
new environment.

"Author" refers to any designer, engineer, programmer, technical
writer or other person who contributed to the Font Software.

PERMISSION & CONDITIONS
Permission is hereby granted, free of charge, to any person obtaining
a copy of the Font Software, to use, study, copy, merge, embed, modify,
redistribute, and sell modified and unmodified copies of the Font
Software, subject to the following conditions:

1) Neither the Font Software nor any of its individual components,
in Original or Modified Versions, may be sold by itself.

2) Original or Modified Versions of the Font Software may be bundled,
redistributed and/or sold with any software, provided that each copy
contains the above copyright notice and this license. These can be
included either as stand-alone text files, human-readable headers or
in the appropriate machine-readable metadata fields within text or
binary files as long as those fields can be easily viewed by the user.

3) No Modified Version of the Font Software may use the Reserved Font
Name(s) unless explicit written permission is granted by the corresponding
Copyright Holder. This restriction only applies to the primary font name as
presented to the users.

4) The name(s) of the Copyright Holder(s) or the Author(s) of the Font
Software shall not be used to promote, endorse or advertise any
Modified Version, except to acknowledge the contribution(s) of the
Copyright Holder(s) and the Author(s) or with their explicit written
permission.

5) The Font Software, modified or unmodified, in part or in whole,
must be distributed entirely under this license, and must not be
distributed under any other license. The requirement for fonts to
remain under this license does not apply to any document created
using the Font Software.

TERMINATION
This license becomes null and void if any of the above conditions are
not met.

DISCLAIMER
THE FONT SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,
EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO ANY WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT
OF COPYRIGHT, PATENT, TRADEMARK, OR OTHER RIGHT. IN NO EVENT SHALL THE
COPYRIGHT HOLDER BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY,
INCLUDING ANY GENERAL, SPECIAL, INDIRECT, INCIDENTAL, OR CONSEQUENTIAL
DAMAGES, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING
FROM, OUT OF THE USE OR INABILITY TO USE THE FONT SOFTWARE OR FROM
OTHER DEALINGS IN THE FONT SOFTWARE.
'''


def read(pkg, name=None):
    d = os.path.join(NM, pkg)
    f = name or next(x for x in sorted(os.listdir(d)) if re.match(r'licen[sc]e', x, re.I))
    return open(os.path.join(d, f), encoding='utf-8').read().replace('\r', '').strip()


def main():
    parts = ['这一页是网页里带着的程序库和字体的许可原文。\nLicense texts of the libraries and the font shipped with this site.']

    def add(head, text):
        parts.append('=' * 72 + f'\n{head}\n' + '=' * 72 + f'\n\n{text.strip()}')

    for pkg, name in PKGS:
        text = read(pkg)
        if pkg == 'vite':   # 后面十万字是它打包时用的别家库，没进网页
            text = re.split(r'\n#+ Licenses of bundled dependencies', text)[0]
            if len(text) > 4000:
                raise SystemError('Vite 的 LICENSE.md 换了写法，切不开')
        add(f"{name} {json.loads(read(pkg, 'package.json'))['version']}", text)
    add('three.js 里带的小库（MIT）', '\n'.join(f'{a}：{b}' for a, b in IN_THREE) + '\n\n' + MIT)
    add('Zstandard（three.js 的 zstddec 里带的，BSD）', ZSTD)
    add('Spark 里带的 Rust 小库（MIT）', '\n'.join(f'{a} {b}' + (f'：{c}' if c else '') for a, b, c in RUST) + '\n\n' + MIT)
    add('zip（Spark 里带的，MIT）', ZIP)
    add('zlib-rs（Spark 里带的，Zlib）', ZLIB)
    apache = read('detect-libc')
    if 'Apache License' not in apache[:200] or 'END OF TERMS AND CONDITIONS' not in apache:
        raise SystemError('找不到 Apache 2.0 全文')
    add('、'.join(a for a, _ in APACHE) + '（Apache 2.0）', '\n'.join(b for _, b in APACHE) + '\n\n' + apache)
    add('EZ-Tree（长出几种树的程序，花园里的树和绿篱的叶子用了它的贴图，MIT）', open(os.path.join(WEB, '..', '许可全文', 'EZ-Tree-MIT.txt'), encoding='utf-8').read())
    add('站酷快乐体 ZCOOL KuaiLe（SIL OFL 1.1；网页里的是只留用到的字、转了格式的版本）', OFL)
    text = re.sub(r'\s*[<(]?[\w.+-]+@[\w-]+\.[\w.]+[>)]?', '', '\n\n\n'.join(parts)) + '\n'
    with open(OUT + '.new', 'w', encoding='utf-8') as f:
        f.write(text)
    os.chmod(OUT + '.new', 0o644)
    os.replace(OUT + '.new', OUT)
    print(f'[许可] licenses.txt：{len(parts) - 1} 段，{len(text)} 字')


if __name__ == '__main__':
    main()
