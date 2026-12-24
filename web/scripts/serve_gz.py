#!/usr/bin/env python3
"""本地测试用的静态服务：照上线要求开 gzip、配 MIME，用来量「10 秒出画面」。只给 127.0.0.1。

用法：python3 web/scripts/serve_gz.py [端口，默认 4391] [目录，默认 web/dist] [--no-gzip] [--minutes 40]
到 --minutes 分钟自己停（默认 40，规矩是本地服务每段 ≤40 分钟）；提前停按 Ctrl+C。
上线时 nginx 要做的和这里一样：.glb .json .js .css .html .svg .wasm .txt 开 gzip；
MIME：.glb model/gltf-binary、.ktx2 image/ktx2、.wasm application/wasm、.json application/json。
"""
import gzip
import http.server
import os
import sys
from functools import lru_cache

PORT = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 4391
ROOT = next((a for i, a in enumerate(sys.argv[2:], 2) if not a.startswith('--') and sys.argv[i - 1] != '--minutes'), os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'dist'))
ROOT = os.path.abspath(ROOT)
GZ = '--no-gzip' not in sys.argv
MIN = next((float(sys.argv[i + 1]) for i, a in enumerate(sys.argv[:-1]) if a == '--minutes'), 40.0)
MIME = {'.glb': 'model/gltf-binary', '.ktx2': 'image/ktx2', '.wasm': 'application/wasm', '.json': 'application/json', '.js': 'text/javascript', '.mjs': 'text/javascript',
        '.css': 'text/css', '.html': 'text/html; charset=utf-8', '.svg': 'image/svg+xml', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png', '.webp': 'image/webp',
        '.mp4': 'video/mp4', '.webm': 'video/webm', '.m4a': 'audio/mp4', '.mp3': 'audio/mpeg', '.ogg': 'audio/ogg', '.txt': 'text/plain; charset=utf-8', '.spz': 'application/octet-stream'}
COMPRESS = {'.glb', '.json', '.js', '.mjs', '.css', '.html', '.svg', '.wasm', '.txt'}


@lru_cache(maxsize=4096)
def gz_bytes(path, mtime):
    with open(path, 'rb') as f:
        return gzip.compress(f.read(), compresslevel=6)


class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=ROOT, **k)

    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-cache')
        self.send_header('X-Robots-Tag', 'noindex, nofollow')
        super().end_headers()

    def guess_type(self, path):
        return MIME.get(os.path.splitext(path)[1].lower()) or super().guess_type(path)

    def do_GET(self):
        path = self.translate_path(self.path)
        if os.path.isdir(path):
            path = os.path.join(path, 'index.html')
        ext = os.path.splitext(path)[1].lower()
        if GZ and ext in COMPRESS and os.path.isfile(path) and 'gzip' in (self.headers.get('Accept-Encoding') or ''):
            body = gz_bytes(path, os.path.getmtime(path))
            self.send_response(200)
            self.send_header('Content-Type', self.guess_type(path))
            self.send_header('Content-Encoding', 'gzip')
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Vary', 'Accept-Encoding')
            self.end_headers()
            self.wfile.write(body)
            return
        return super().do_GET()


if __name__ == '__main__':
    import threading
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), H)
    threading.Timer(MIN * 60, srv.shutdown).start()
    print(f'[服务] 打开 http://127.0.0.1:{PORT}/  （只在这台 Mac 上能开）', flush=True)
    print(f'[服务] 目录 {ROOT}  gzip {"开" if GZ else "关"}  {MIN:g} 分钟后自己停，提前停按 Ctrl+C', flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    print('[服务] 已停', flush=True)
