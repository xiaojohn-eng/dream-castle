#!/usr/bin/env python3
"""在后台跑一个 Blender 建模脚本。
  python3 blender/run_blender.py blender/modules/KID.py                建一块
  python3 blender/run_blender.py [--timeout 秒] 脚本.py -- 脚本自己的参数
Blender 在哪：先看环境变量 BLENDER，没设就找 PATH 里的 blender，再找 Mac 的 /Applications/Blender.app。做这座城堡用的是 Blender 5.2。
成品写在 blender/out/。退出码照 Blender 的；脚本里报错是 3；超时是 124。"""
import os, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); a = sys.argv[1:]; limit = None
if '--timeout' in a[:a.index('--')] if '--' in a else '--timeout' in a:
    i = a.index('--timeout'); limit = float(a[i + 1]); del a[i:i + 2]
if not a or a[0] in ('-h', '--help'): print(__doc__); sys.exit(0 if a else 2)
script, rest = os.path.abspath(a[0]), a[2:] if a[1:2] == ['--'] else a[1:]
exe = os.environ.get('BLENDER') or shutil.which('blender') or '/Applications/Blender.app/Contents/MacOS/Blender'
if not os.path.exists(exe) and not shutil.which(exe): sys.exit('找不到 Blender。装好以后把它的位置写进环境变量 BLENDER')
if not os.path.exists(script): sys.exit('没有这个脚本：' + script)
os.makedirs(os.path.join(HERE, 'out'), exist_ok=True)
env = dict(os.environ); env.setdefault('CASTLE_ROOT', os.path.dirname(HERE))
try: sys.exit(subprocess.run([exe, '-b', '--factory-startup', '--python-exit-code', '3', '--python', script, '--', *rest], env=env, timeout=limit).returncode)
except subprocess.TimeoutExpired: print('超时，停了'); sys.exit(124)
