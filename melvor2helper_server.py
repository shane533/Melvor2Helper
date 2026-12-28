#!/usr/bin/env python3
"""Melvor2Helper 本地小服务器。

用途：
  - 提供 melvor2helper.html
  - POST /api/update：读取最新 .sav，解码为 save_decoded.bin，重新生成 HTML

用法：
  python3 -I melvor2helper_server.py
  python3 -I melvor2helper_server.py --open
  python3 -I melvor2helper_server.py --save /path/to/save.sav
  python3 -I melvor2helper_server.py --save-dir /path/to/saves --port 8765
"""
import argparse
import glob
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
HTML = os.path.join(HERE, "melvor2helper.html")
DEFAULT_GLOBS = [
    os.path.expanduser("~/Library/Application Support/Games By Malcs/Melvor Idle 2/**/*.sav"),
    os.path.expanduser("~/Library/Application Support/Steam/steamapps/common/Melvor Idle 2/**/*.sav"),
]
if os.name == "nt" and os.environ.get("APPDATA"):
    DEFAULT_GLOBS.append(os.path.join(
        os.environ["APPDATA"], "Games By Malcs", "Melvor Idle 2", "steam", "**", "saves", "*.sav"))

_lock = threading.Lock()
LAST = {"ok": False, "message": "尚未更新"}


def find_latest_save(save=None, save_dir=None):
    if save:
        return os.path.abspath(os.path.expanduser(save))
    if save_dir:
        files = glob.glob(os.path.join(os.path.expanduser(save_dir), "**", "*.sav"), recursive=True)
    else:
        files = []
        for pat in DEFAULT_GLOBS:
            files.extend(glob.glob(pat, recursive=True))
    files = [f for f in files if not f.endswith(".bak")]
    if not files:
        raise FileNotFoundError("找不到 .sav 存档；请用 --save 或 --save-dir 指定")
    return max(files, key=os.path.getmtime)


def update_from_save(save=None, save_dir=None):
    with _lock:
        started = time.time()
        path = find_latest_save(save, save_dir)
        out_bin = os.path.join(HERE, "save_decoded.bin")
        decoded = False
        decode_error = None
        # On Windows the .sav file is already a raw Brotli stream. Use the
        # PowerShell decoder when available: it decompresses in memory and
        # avoids the temp-directory/dotnet path that can be denied by sandboxes.
        if os.name == "nt" and path.lower().endswith(".sav"):
            script = os.path.join(HERE, "decode_save_win.ps1")
            pwsh = shutil.which("pwsh")
            if os.path.exists(script) and pwsh:
                try:
                    proc = subprocess.run(
                        [pwsh, "-NoProfile", "-ExecutionPolicy", "Bypass",
                         "-File", script, "-Path", path, "-Out", "save_decoded.bin"],
                        cwd=HERE, capture_output=True, text=True,
                    )
                    if proc.returncode == 0 and os.path.exists(out_bin):
                        decoded = True
                    else:
                        decode_error = (proc.stdout + proc.stderr)[-1500:]
                except Exception as exc:
                    decode_error = str(exc)
        if not decoded:
            raw = open(path, "rb").read()
            try:
                if HERE not in sys.path:
                    sys.path.insert(0, HERE)
                import decode_save
                data = decode_save.decompress(raw)
            except Exception as exc:
                detail = decode_error or str(exc)
                raise RuntimeError("解码存档失败：%s" % detail)
            with open(out_bin, "wb") as f:
                f.write(data)
        proc = subprocess.run(
            [sys.executable, "-I", os.path.join(HERE, "melvor2helper.py"), "--bin", out_bin],
            cwd=HERE, capture_output=True, text=True,
        )
        if proc.returncode != 0:
            raise RuntimeError("重新生成页面失败：\n" + (proc.stdout + proc.stderr)[-3000:])
        msg = "已更新：%s（%.1fs）" % (os.path.basename(path), time.time() - started)
        LAST.update({"ok": True, "message": msg, "save": path})
        return dict(LAST)


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=HERE, **kwargs)

    def log_message(self, fmt, *args):
        sys.stderr.write("[melvor2helper] " + (fmt % args) + "\n")

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self.path = "/melvor2helper.html"
        return super().do_GET()

    def do_POST(self):
        if self.path != "/api/update":
            self.send_error(404)
            return
        try:
            result = update_from_save(ARGS.save, ARGS.save_dir)
            body = json.dumps(result, ensure_ascii=False).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except Exception as exc:
            body = json.dumps({"ok": False, "message": str(exc)}, ensure_ascii=False).encode()
            self.send_response(500)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)


def main():
    global ARGS
    ap = argparse.ArgumentParser(description="Melvor2Helper 本地服务器")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--save", help="指定 .sav 文件")
    ap.add_argument("--save-dir", help="指定存档目录；取最新 .sav")
    ap.add_argument("--open", action="store_true", help="启动后自动打开浏览器")
    ARGS = ap.parse_args()

    url = "http://%s:%d/" % (ARGS.host, ARGS.port)
    srv = ThreadingHTTPServer((ARGS.host, ARGS.port), Handler)
    print("Melvor2Helper server: %s" % url)
    print("存档：%s" % (ARGS.save or ARGS.save_dir or "自动查找最新 .sav"))
    if ARGS.open:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
